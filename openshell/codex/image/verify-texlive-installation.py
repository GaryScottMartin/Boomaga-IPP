#!/usr/bin/env python3
"""RI-I07c: independent, offline verification of a fresh BIPP TeX Live 2026 tree.

The CLI deliberately has no root, ownership, tool, or test-mode overrides.
The fixture harness imports the verifier with an explicitly different Policy.
A trusted launcher must acquire the evidence and isolate the functional phase
from the network and concurrent installation writers. See README.md.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass

YEAR = "2026"
ARCH = "x86_64-linux"
MAN_ALIAS = "bin/" + ARCH + "/man"
MAN_TARGET = "texmf-dist/doc/man"
MAN_LINK = "../../" + MAN_TARGET
MAN_OWNER = "texlive-scripts." + ARCH
PREFIX = Path("/usr/local/texlive")
BASELINE = "0f96617bf398b1d16a62b5c0b467354946a7db66"
BOOTSTRAP_SHA = "1dc81f417baf970d037cbdcc80321433b8cc341cb2e48bf8cf91802406ce130e"
PASS = "PASS: independent TeX Live 2026 installed-tree verification completed"
INSTALL_PASS = "PASS: authenticated installation completed for release 2026; independent installed-tree verification pending"
GATE = "BIPP installation gate: approved profile and destination validated"
GATE_SIZE = "BIPP installation gate: selected installed bytes"
GATE_ESTIMATE = "Selected installed-size estimate"
GATE_RESERVE = "Minimum additional reserve"
GATE_REQUIRED = "Required capacity (rounded plus reserve)"
GATE_AVAILABLE = "Available capacity"
GATE_FRESH = ("PASS: fresh destination /usr/local/texlive/2026; read-only observation; "
              "no installation authorized or attempted")
MIB = 1024**2
RESERVE_MIB = 1024
MAX_FILESYSTEM_BYTES = 2**63 - 1
MAX_SELECTED_BYTES = MAX_FILESYSTEM_BYTES - RESERVE_MIB * MIB - (MIB - 1)
RELEASE = "BIPP release policy: authenticated repository release 2026"
STOP = "Not doing installation due to --no-installation, terminating here."
COMPLETE = "BIPP installation completion: PASS"
NAME = r"[A-Za-z0-9][A-Za-z0-9.+_-]*"
REV = r"[1-9][0-9]*"
HEX = r"[0-9a-f]{64}"
ADMIN = {"00texlive.config", "00texlive.installation"}
CATEGORIES = {"Package", "Collection", "Scheme", "TLCore", "ConTeXt"}
MAX_LOG = 64 * 1024**2
MAX_DB = 128 * 1024**2
MAX_RECORD = 4 * 1024**2
MAX_OUTPUT = 4 * 1024**2
MAX_ENTRIES = 500_000
URL = r"https://[A-Za-z0-9.-]+(?::[0-9]+)?(?:/[A-Za-z0-9._/-]+)?"
REQUIRED_OPTIONS = {
    "install_docfiles": "0", "install_srcfiles": "0", "autobackup": "0",
    "create_formats": "1", "desktop_integration": "0", "file_assocs": "0",
    "post_code": "1",
}
EXTRA_OPTIONS = {"backupdir", "generate_updmap", "sys_bin", "sys_info",
                 "sys_man", "w32_multi_user"}
TOOLS = ("kpsewhich", "lualatex", "latexmk", "biber", "makeindex",
         "makeglossaries", "tlmgr", "mktexlsr", "updmap-sys", "fmtutil-sys")
REQUIRED_FILES = (
    "install-tl.log", "tlpkg/texlive.profile", "texmf.cnf", "texmfcnf.lua",
    "release-texlive.txt",
    "texmf-dist/web2c/fmtutil.cnf", "texmf-dist/web2c/updmap.cfg",
    "texmf-var/tex/generic/config/language.dat",
    "texmf-var/tex/generic/config/language.def",
    "texmf-var/tex/generic/config/language.dat.lua",
)
FORMATS = ("lualatex.fmt", "pdflatex.fmt", "xelatex.fmt")
DIRS = ("bin", "bin/" + ARCH, "texmf-config", "texmf-dist", "texmf-var",
        "tlpkg", "tlpkg/tlpobj")

class Invalid(Exception):
    pass

_INTERRUPTED = None

def interrupted(signum, _frame):
    global _INTERRUPTED
    _INTERRUPTED = signum

def check_interrupt():
    if _INTERRUPTED is not None:
        raise Invalid("interrupted by signal " + str(_INTERRUPTED))

def need(test, message):
    if not test:
        raise Invalid(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def clean_absolute(path):
    s = os.fspath(path)
    need(s.startswith("/") and s != "/" and
         all(p not in ("", ".", "..") for p in s[1:].split("/")) and
         not any(ord(c) < 32 or ord(c) == 127 for c in s),
         "noncanonical absolute path: " + s)
    return Path(s)

def relative(s):
    need(s and not any(ord(c) < 32 or ord(c) == 127 for c in s)
         and all(p not in ("", ".", "..") for p in s.split("/"))
         and not s.startswith("RELOC/"),
         "unsafe installed relative path: " + repr(s))
    return s

def identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

@dataclass(frozen=True)
class Policy:
    prefix: Path = PREFIX
    owner: int = 0
    boundary: Path = Path("/")
    scratch: Path = Path("/tmp")
    pdf_text: Path = Path("/usr/bin/pdftotext")
    timeout: float = 300.0
    latexmk_timeout: float = 600.0
    fixture: bool = False

    @property
    def root(self):
        return self.prefix / YEAR

def trusted(st, policy, path):
    need(st.st_uid == policy.owner, "wrong owner: " + str(path))
    if not stat.S_ISLNK(st.st_mode):
        need(not st.st_mode & 0o022, "group/other writable: " + str(path))
        if stat.S_ISREG(st.st_mode):
            need(not st.st_mode & (stat.S_ISUID | stat.S_ISGID),
                 "set-id installed file: " + str(path))
        if not policy.fixture:
            need(not os.access(path, os.W_OK, effective_ids=True),
                 "verification user can modify: " + str(path))

def trusted_dir(path, policy):
    need(path.is_relative_to(policy.boundary), "outside trusted ancestry")
    for p in (policy.boundary, *[policy.boundary.joinpath(*path.relative_to(
            policy.boundary).parts[:i]) for i in range(1, len(
                path.relative_to(policy.boundary).parts) + 1)]):
        st = p.lstat()
        need(stat.S_ISDIR(st.st_mode), "not a real directory: " + str(p))
        trusted(st, policy, p)

def read_regular(path, limit, policy=None):
    if policy:
        trusted_dir(path.parent, policy)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= limit,
             "invalid regular file or size: " + str(path))
        if policy:
            trusted(before, policy, path)
        data = f.read(limit + 1)
        need(len(data) == before.st_size and identity(os.fstat(f.fileno())) ==
             identity(before) and identity(path.lstat()) == identity(before),
             "file changed while reading: " + str(path))
    return data

def unique_json(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON key: " + k)
        out[k] = v
    return out

@dataclass(frozen=True)
class Evidence:
    packages: dict
    digest: str
    repository: str
    log_digest: str
    selected_bytes: int
    required_bytes: int
    available_bytes: int
    repository_observation_sha256: str

def capacity_record(line, prefix, suffix="", maximum=MAX_FILESYSTEM_BYTES):
    # Match the canonical decimal grammar and bound before int conversion.
    match = re.fullmatch(re.escape(prefix) + r" ([1-9][0-9]{0,18})" +
                         re.escape(suffix), line)
    need(match is not None, "invalid installation capacity record: " + prefix)
    value = int(match[1])
    need(value <= maximum, "installation capacity exceeds supported range: " + prefix)
    return value

def repository_evidence(raw, repository):
    def check(ok):
        if not ok:
            raise ValueError("invalid repository observation evidence")
    lines = raw.split(b"\n")
    host = b"BIPP host repository observation: "
    actual = b"BIPP repository policy: authorized authenticated "
    records = [(i, line[len(host):]) for i, line in enumerate(lines) if line.startswith(host)]
    verified = [(i, line) for i, line in enumerate(lines) if line.startswith(actual)]
    check(len(records) == len(verified) == 1)
    i, data = records[0]
    j, observed = verified[0]
    check(len(data) <= 65535)
    obj = json.loads(data)
    check(isinstance(obj, dict) and data == json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"))
    check(set(obj) == {"schema", "repository", "identity", "expiration", "observed_epoch", "checksum_sha256", "signature_sha256", "signature_age_seconds"})
    check(obj["schema"] == "bipp-texlive-repository-observation-v1" and obj["repository"] == repository ==
          "https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet")
    identity = obj["identity"]
    check(isinstance(identity, dict) and set(identity) == {"release", "revision", "signature_epoch", "database_sha512"})
    check(type(identity["release"]) is int and identity["release"] == 2026)
    for value in (identity["revision"], identity["signature_epoch"], obj["observed_epoch"], obj["expiration"]):
        check(type(value) is int and 0 <= value < 2**63)
    check(identity["revision"] >= 81647 and identity["signature_epoch"] >= 1797727783)
    original = "a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c"
    digest = identity["database_sha512"]
    check(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{128}", digest))
    if identity["revision"] == 81647:
        check(digest == original)
    else:
        check(digest != original and identity["signature_epoch"] > 1797727783)
    age = obj["observed_epoch"] - identity["signature_epoch"]
    check(type(obj["signature_age_seconds"]) is int and obj["signature_age_seconds"] == age and -300 <= age <= 259200)
    check(obj["expiration"] == 0 or obj["expiration"] > max(obj["observed_epoch"], identity["signature_epoch"]))
    for name in ("checksum_sha256", "signature_sha256"):
        check(isinstance(obj[name], str) and re.fullmatch(r"[0-9a-f]{64}", obj[name]))
    expected = (f"BIPP repository policy: authorized authenticated 2026 database; revision {identity['revision']}; "
                f"SHA-512 {digest}; signature epoch {identity['signature_epoch']}").encode("ascii")
    package = [k for k, line in enumerate(lines) if line.startswith(b"BIPP expected package:")]
    check(observed == expected and package and i < j < min(package))
    return obj

def evidence(directory, policy):
    trusted_dir(directory, policy)
    need(not directory.is_relative_to(policy.prefix), "evidence inside installed tree")
    meta = json.loads(read_regular(directory / "installation-status.json", 65536,
                                   policy), object_pairs_hook=unique_json)
    expected = {"schema": "bipp-texlive-installation-evidence-v1",
                "bootstrap_baseline": BASELINE, "bootstrap_sha256": BOOTSTRAP_SHA,
                "mode": "--install", "year": YEAR, "exit_status": 0}
    need(isinstance(meta, dict) and set(meta) == set(expected) |
         {"repository", "log_sha256"}, "unexpected evidence status fields")
    for key, val in expected.items():
        need(type(meta[key]) is type(val) and meta[key] == val,
             "invalid evidence status: " + key)
    repository = meta["repository"]
    need(isinstance(repository, str) and re.fullmatch(URL, repository)
         and repository.endswith("/tlnet") and not any(
             p in (".", "..") for p in repository.split("/")[3:]),
         "invalid evidence repository (canonical HTTPS tlnet URL required)")
    raw = read_regular(directory / "installation.log", MAX_LOG, policy)
    need(meta["log_sha256"] == sha(raw), "installation log digest mismatch")
    need(raw.endswith(b"\n"), "unterminated installation transcript")
    # RI-DD-53/54: independently bind evidence to the authenticated frozen installer.
    frozen_marker = b"Using qualified frozen installer source"
    frozen_sha = b"536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74  install-tl-unx.tar.gz"
    lines = raw.split(b"\n")
    archive_records = [x for x in lines if re.fullmatch(rb"[0-9a-f]{128}  install-tl-unx\.tar\.gz", x)]
    need(lines.count(frozen_marker) == 1 and archive_records == [frozen_sha]
         and lines.index(frozen_marker) < lines.index(frozen_sha)
         and not any(x.startswith(b"BIPP release policy:") for x in lines[:lines.index(frozen_sha)]),
         "invalid frozen installer source evidence")
    packages = {}
    previous = ""
    phase = "release"
    digest = hashlib.sha256()
    summary = None
    selected_bytes = required_bytes = available_bytes = None
    # Raw bytes: ignore unrelated logging bytes; structured lines are ASCII.
    for raw_line in raw.split(b"\n")[:-1]:
        check_interrupt()
        need(len(raw_line) <= 1024**2, "oversized installation log line")
        line = raw_line.decode("ascii", errors="replace")
        if line.startswith("BIPP release policy:"):
            need(phase == "release" and line == RELEASE, "invalid release evidence")
            phase = "packages"
        elif line.startswith("BIPP expected package:"):
            m = re.fullmatch(r"BIPP expected package: (" + NAME + r")\t(" + REV + ")", line)
            need(phase == "packages" and m and m[1] > previous and m[1] not in ADMIN,
                 "invalid, duplicate or unordered expected package record")
            previous = m[1]
            packages[m[1]] = m[2]
            need(len(packages) <= 50000, "oversized package selection")
            digest.update((m[1] + "\t" + m[2] + "\n").encode("ascii"))
        elif line.startswith(GATE_SIZE):
            need(phase == "selected", "invalid installation capacity order: selected bytes")
            selected_bytes = capacity_record(line, GATE_SIZE, maximum=MAX_SELECTED_BYTES)
            phase = "size"
        elif line.startswith(GATE_ESTIMATE):
            need(phase == "size", "invalid installation capacity order: estimate")
            estimate = capacity_record(line, GATE_ESTIMATE + ":", " bytes",
                                       maximum=MAX_SELECTED_BYTES)
            need(estimate == selected_bytes, "installation capacity estimate mismatch")
            phase = "estimate"
        elif line.startswith(GATE_RESERVE):
            need(phase == "estimate" and line == GATE_RESERVE + f": {RESERVE_MIB} MiB",
                 "invalid installation capacity reserve or order")
            phase = "reserve"
        elif line.startswith(GATE_REQUIRED):
            need(phase == "reserve", "invalid installation capacity order: required")
            required_bytes = capacity_record(line, GATE_REQUIRED + ":", " bytes")
            need(required_bytes == ((selected_bytes + MIB - 1) // MIB + RESERVE_MIB) * MIB,
                 "installation capacity required bytes mismatch")
            phase = "required"
        elif line.startswith(GATE_AVAILABLE):
            need(phase == "required", "invalid installation capacity order: available")
            available_bytes = capacity_record(line, GATE_AVAILABLE + ":", " bytes")
            need(available_bytes >= required_bytes, "installation capacity insufficient")
            phase = "available"
        elif line.startswith("PASS: fresh destination"):
            need(phase == "available" and line == GATE_FRESH,
                 "invalid fresh destination evidence")
            phase = "fresh"
        elif line.startswith("BIPP installation gate:"):
            need(phase == "fresh" and line == GATE, "invalid installation gate")
            phase = "gate"
        elif line.startswith("BIPP installation completion:"):
            if line == COMPLETE:
                need(phase == "reconciled", "invalid installer completion order")
                phase = "complete"
                continue
            m = re.fullmatch(r"BIPP installation completion: (selected|reconciled) ("
                             + REV + r") packages; SHA-256 (" + HEX + ")", line)
            need(m, "malformed completion summary")
            pair = (m[2], m[3])
            if m[1] == "selected":
                need(phase == "packages" and packages and pair ==
                     (str(len(packages)), digest.hexdigest()), "selected digest/count mismatch")
                summary = pair
                phase = "selected"
            else:
                need(phase == "gate" and pair == summary, "reconciled digest/count mismatch")
                phase = "reconciled"
        elif line.startswith("Verified installation completion evidence:"):
            need(phase == "complete" and line ==
                 "Verified installation completion evidence: " + summary[0] +
                 " packages; SHA-256 " + summary[1], "invalid supervisor evidence")
            phase = "supervised"
        elif line.startswith("PASS: authenticated installation"):
            need(phase == "supervised" and line == INSTALL_PASS,
                 "invalid bootstrap completion marker")
            phase = "done"
        elif line == STOP or line.startswith(("ERROR:", "PASS: authenticated installer prepared")):
            raise Invalid("failure or non-installation evidence")
        elif phase == "done":
            need(not line, "unexpected output after bootstrap completion")
    need(phase == "done", "incomplete installation evidence")
    try:
        observation = repository_evidence(raw, repository)
    except (ValueError, TypeError, KeyError) as exc:
        raise Invalid("invalid repository observation evidence") from exc
    expected_observation = (json.dumps(observation, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")
    observation_path = (policy.boundary / "repository-observation.json" if policy.fixture
                        else Path("/opt/bipp-texlive/repository-observation.json"))
    persisted_observation = read_regular(observation_path, 65536, policy)
    need(persisted_observation == expected_observation, "persisted repository observation differs")
    return Evidence(packages, digest.hexdigest(), repository, sha(raw),
                    selected_bytes, required_bytes, available_bytes, sha(persisted_observation))

@dataclass
class Record:
    fields: dict
    depends: list
    files: dict
    actions: list

    @property
    def category(self):
        return self.fields["category"]

    @property
    def revision(self):
        return self.fields.get("revision")

    @property
    def paths(self):
        return {p for paths in self.files.values() for p in paths}

def parse_record(data, *, database_scheme_metadata=False):
    need(0 < len(data) <= MAX_RECORD and data.endswith(b"\n") and
         b"\r" not in data and b"\0" not in data, "invalid database record bytes")
    # Descriptive text is opaque (upstream metadata may contain non-ASCII).
    lines = data.decode("utf-8", errors="surrogateescape").split("\n")[:-1]
    need(lines and re.fullmatch("name " + NAME, lines[0]), "record does not start with name")
    fields, deps, files, actions = {}, [], {}, []
    section = None
    for line in lines:
        need(line and not any(ord(c) < 32 and c != "\t" for c in line),
             "malformed database directive")
        if line.startswith(" "):
            need(section is not None, "unexpected file-list continuation")
            path = relative(line[1:])
            need(not path.startswith(" ") and path not in files[section],
                 "invalid/duplicate file-list entry")
            files[section].append(path)
            continue
        section = None
        key, sep, val = line.partition(" ")
        need(sep and re.fullmatch(r"[A-Za-z0-9_-]+", key),
             "malformed database directive")
        if key == "depend":
            need(val and not val.startswith(" "), "empty dependency")
            deps.append(val)
        elif key in ("execute", "postaction"):
            need(val, "empty package action")
            actions.append((key, val))
        elif key == "longdesc":
            continue
        elif key in ("runfiles", "binfiles", "docfiles", "srcfiles"):
            need(key in ("runfiles", "binfiles"),
                 "unapproved source/documentation file list")
            if key == "binfiles":
                need(re.fullmatch(r"arch=" + ARCH + r" size=[0-9]+", val),
                     "unapproved binary architecture/file list")
            else:
                need(re.fullmatch(r"size=[0-9]+", val), "invalid runfiles descriptor")
            need(key not in files, "duplicate file-list descriptor")
            section = key
            files[key] = []
        else:
            need(key not in fields, "duplicate database directive: " + key)
            if key in ("name", "category", "revision", "relocated", "catalogue",
                       "shortdesc", "license") or key.startswith("catalogue-"):
                fields[key] = val
            elif re.fullmatch(r"(?:doc|src)?container(?:size|checksum|md5)", key):
                pattern = (r"[0-9]+" if key.endswith("size") else
                           r"[0-9a-f]{128}" if key.endswith("checksum") else r"[0-9a-f]{32}")
                need(re.fullmatch(pattern, val), "invalid container metadata")
                fields[key] = val
            else:
                raise Invalid("unknown database directive: " + key)
    name = fields.get("name")
    need(name and re.fullmatch(NAME, name) and fields.get("category") in CATEGORIES,
         "invalid package identity/category")
    reloc = fields.get("relocated", "0")
    # Fileless schemes copied directly from the source database may still
    # carry its relocation flag. Preserve the flag; never rewrite records.
    # Only the database parser may defer this case to reconciliation.
    need(reloc == "0" or (reloc == "1" and database_scheme_metadata and
         fields["category"] == "Scheme" and name.startswith("scheme-") and
         not files and not actions), "unresolved installed relocation")
    need(all(files.values()), "empty file-list descriptor")
    if name in ADMIN:
        need("revision" not in fields and not files and not actions and
             not any("container" in k for k in fields), "invalid administrative record")
    else:
        need(re.fullmatch(REV, fields.get("revision", "")), "invalid package revision")
    return Record(fields, deps, files, actions)

def parse_db(raw):
    need(b"\r" not in raw and b"\0" not in raw, "invalid database record bytes")
    need(raw.endswith(b"\n\n"), "truncated installed database")
    records = {}
    for part in raw[:-2].split(b"\n\n"):
        check_interrupt()
        r = parse_record(part + b"\n", database_scheme_metadata=True)
        n = r.fields["name"]
        need(n not in records, "duplicate installed package: " + n)
        records[n] = r
        need(len(records) <= 50000, "oversized installed package database")
    return records

def reconcile(records, ev):
    for name, revision in ev.packages.items():
        need(name in records and records[name].revision == revision,
             "missing or revision-mismatched package: " + name)
    need(ADMIN <= records.keys(), "missing administrative record")
    cfg = records["00texlive.config"]
    need(cfg.category == "TLCore" and len(cfg.depends) == 2 and
         "release/2026" in cfg.depends and sum(bool(re.fullmatch(
             r"minrelease/[0-9]{4}", d)) for d in cfg.depends) == 1,
         "invalid installed release configuration")
    minimum = next(d[11:] for d in cfg.depends if d.startswith("minrelease/"))
    need(1 <= int(minimum) <= int(YEAR), "invalid installed minimum release")
    inst = records["00texlive.installation"]
    need(inst.category == "TLCore", "invalid installation administrative category")
    opts = {}
    for d in inst.depends:
        key, sep, value = d.partition(":")
        need(sep and value and key not in opts and
             (key.startswith("opt_") or key.startswith("setting_")),
             "invalid or duplicate installation setting")
        opts[key] = value
    need(opts.get("setting_available_architectures") == ARCH, "wrong installed architecture")
    need(opts.get("setting_platform", ARCH) == ARCH and
         opts.get("setting_usertree", "0") == "0", "invalid installed platform/usertree")
    for key, value in REQUIRED_OPTIONS.items():
        need(opts.get("opt_" + key) == value, "wrong database option: " + key)
    need(opts.get("opt_location") == ev.repository, "persisted repository mismatch")
    need(all(k in {"setting_available_architectures", "setting_platform", "setting_usertree",
                   "opt_location"} or k.startswith("opt_") and
             k[4:] in REQUIRED_OPTIONS.keys() | EXTRA_OPTIONS for k in opts),
         "unknown installed administrative setting")
    schemes = set(records) - set(ev.packages) - ADMIN
    for name, record in records.items():
        if record.fields.get("relocated", "0") != "0":
            need(record.fields["relocated"] == "1" and name in schemes and
                 name.startswith("scheme-") and record.category == "Scheme" and
                 not record.files and not record.actions,
                 "unresolved installed relocation: " + name)
    # The source records fully covered schemes in source-list order. Verify a
    # dependency closure, not arbitrary unrelated or mutually dependent schemes.
    for name in schemes | {n for n in ev.packages if records[n].category == "Scheme"}:
        r = records[name]
        need(name.startswith("scheme-") and r.category == "Scheme" and
             not r.files and not r.actions and r.depends and
             all(re.fullmatch(NAME, d) for d in r.depends) and
             len(r.depends) == len(set(r.depends)),
             "unexpected payload or invalid scheme: " + name)
    need("scheme-full" in records and records["scheme-full"].category == "Scheme",
         "missing approved full-scheme metadata")
    covered = set(ev.packages) | {"00texlive.installation"}
    remaining = set(schemes)
    while remaining:
        eligible = {n for n in remaining if set(records[n].depends) <= covered}
        need(eligible, "uncovered or cyclic supplemental scheme dependency")
        covered |= eligible
        remaining -= eligible
    for name in ev.packages:
        if records[name].category == "Scheme":
            need(set(records[name].depends) <= covered, "uncovered selected scheme")
    actual = b"".join((n + "\t" + records[n].revision + "\n").encode("ascii")
                      for n in sorted(ev.packages))
    need(sha(actual) == ev.digest, "persisted manifest digest mismatch")
    return schemes, opts

def expected_profile(policy):
    root = str(policy.root)
    return {
        "selected_scheme": "scheme-full", "TEXDIR": root,
        "TEXMFLOCAL": str(policy.prefix / "texmf-local"),
        "TEXMFSYSCONFIG": root + "/texmf-config", "TEXMFSYSVAR": root + "/texmf-var",
        "TEXMFHOME": "~/texmf", "TEXMFCONFIG": "~/.texlive2026/texmf-config",
        "TEXMFVAR": "~/.texlive2026/texmf-var", "binary_" + ARCH: "1",
        "instopt_adjustpath": "0", "instopt_adjustrepo": "0", "instopt_letter": "1",
        "instopt_portable": "0", "instopt_write18_restricted": "1",
        **{"tlpdbopt_" + k: v for k, v in REQUIRED_OPTIONS.items()},
    }

def verify_profile(raw, opts, policy):
    need(raw.endswith(b"\n") and b"\r" not in raw and b"\0" not in raw,
         "malformed persisted profile")
    values = {}
    for line in raw.decode("ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"([A-Za-z0-9_-]+) ([!-~]+)", line)
        need(m and m[1] not in values, "malformed or duplicate persisted profile setting")
        values[m[1]] = m[2]
    expected = expected_profile(policy)
    for k, v in expected.items():
        need(values.get(k) == v, "persisted profile mismatch: " + k)
    for k in values.keys() - expected.keys():
        need(k.startswith("tlpdbopt_") and k[9:] in EXTRA_OPTIONS and
             opts.get("opt_" + k[9:]) == values[k],
             "unexpected persisted profile setting: " + k)
    for k in EXTRA_OPTIONS:
        if "opt_" + k in opts:
            need(values.get("tlpdbopt_" + k) == opts["opt_" + k],
                 "profile/database option mismatch: " + k)
    return values

def resolve_inside(path, prefix):
    """Resolve link chains without ever traversing outside the approved prefix."""
    need(path.is_relative_to(prefix), "path outside installation")
    parts = list(path.relative_to(prefix).parts)
    resolved = prefix
    hops = 0
    while parts:
        p = parts.pop(0)
        if p in ("", "."):
            continue
        if p == "..":
            need(resolved != prefix, "symlink escapes installed prefix")
            resolved = resolved.parent
            continue
        candidate = resolved / p
        st = candidate.lstat()
        if stat.S_ISLNK(st.st_mode):
            hops += 1
            need(hops <= 40, "cyclic/excessive installed symlink")
            target = os.readlink(candidate)
            need(not any(ord(c) < 32 or ord(c) == 127 for c in target),
                 "unsafe symlink target")
            if target.startswith("/"):
                base = str(prefix)
                need(target == base or target.startswith(base + "/"),
                     "absolute symlink escapes installed prefix")
                resolved = prefix
                target = target[len(base):].lstrip("/")
            parts = target.split("/") + parts
        else:
            resolved = candidate
            if parts:
                need(stat.S_ISDIR(st.st_mode), "non-directory path component")
    return resolved

def pending_manual_alias(path, policy, error):
    """Recognize only the observed physical alias; policy is checked later."""
    if path != policy.root / MAN_ALIAS or error.filename != str(policy.root / MAN_TARGET):
        return False
    trusted_dir(path.parent, policy)
    st = path.lstat()
    trusted(st, policy, path)
    if not stat.S_ISLNK(st.st_mode) or os.readlink(path) != MAN_LINK:
        return False
    target = policy.root / MAN_TARGET
    # The target must be absent, not inaccessible, a dangling symlink,
    # or reached through any symlink/non-directory ancestor.
    trusted_dir(target.parent, policy)
    try:
        target.lstat()
    except FileNotFoundError:
        return True
    return False


def scan(policy, *, pending=None):
    # Unless a caller explicitly collects the single provisional exception,
    # this inventory operation remains strict about every symlink.
    trusted_dir(policy.prefix, policy)
    inventory = {}
    links = []
    counts = Counter()
    regular = {}
    todo = [policy.prefix]
    while todo:
        check_interrupt()
        p = todo.pop()
        st = p.lstat()
        trusted(st, policy, p)
        link = ""
        if stat.S_ISDIR(st.st_mode):
            with os.scandir(p) as ds:
                for entry in ds:
                    relative(entry.name)
                    todo.append(Path(entry.path))
                    need(len(inventory) + len(todo) <= MAX_ENTRIES,
                         "installed filesystem inventory exceeds limit")
        elif stat.S_ISLNK(st.st_mode):
            link = os.readlink(p)
            links.append(p)
        elif stat.S_ISREG(st.st_mode):
            key = (st.st_dev, st.st_ino)
            counts[key] += 1
            regular[key] = st.st_nlink
        else:
            raise Invalid("special installed file: " + str(p))
        inventory[str(p.relative_to(policy.prefix))] = (*identity(st), link)
    need(all(counts[k] == n for k, n in regular.items()),
         "installed regular file has hard links outside prefix")
    for p in links:
        try:
            target = resolve_inside(p, policy.prefix)
        except FileNotFoundError as exc:
            if pending is not None and pending_manual_alias(p, policy, exc):
                pending.add(MAN_ALIAS)
                continue
            raise
        need(stat.S_ISREG(target.lstat().st_mode) or stat.S_ISDIR(target.lstat().st_mode),
             "invalid installed symlink target: " + str(p))
    return inventory

def required_file(path, policy, executable=False, allow_link=False):
    target = resolve_inside(path, policy.prefix) if allow_link else path
    if not allow_link:
        trusted_dir(path.parent, policy)
    st = target.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_size > 0 and
         os.access(target, os.R_OK), "missing/empty/unreadable required file: " + str(path))
    if executable:
        need(os.access(target, os.X_OK), "nonexecutable required tool: " + str(path))
    return target

def authorize_manual_alias(policy, ev, records, opts, profile, pending):
    if not pending:
        return frozenset()
    need(pending == {MAN_ALIAS}, "unexpected pending symbolic link")
    need(opts.get("opt_install_docfiles") == "0" and
         profile.get("tlpdbopt_install_docfiles") == "0",
         "manual alias requires documentation exclusion")
    owners = [(name, section) for name, record in records.items()
              for section, paths in record.files.items() if MAN_ALIAS in paths]
    need(owners == [(MAN_OWNER, "binfiles")] and MAN_OWNER in ev.packages,
         "manual alias has incorrect recorded package ownership")
    for record in records.values():
        need(not any(p == MAN_TARGET or p.startswith(MAN_TARGET + "/") or
                     p.startswith(MAN_ALIAS + "/") for p in record.paths),
             "manual alias has required target or descendant payload")
    # Revalidate the exact physical condition after package/object checks.
    path = policy.root / MAN_ALIAS
    try:
        resolve_inside(path, policy.prefix)
    except FileNotFoundError as exc:
        need(pending_manual_alias(path, policy, exc),
             "manual alias physical observation changed")
    else:
        raise Invalid("manual alias target no longer absent")
    return frozenset(pending)


def structure(policy, ev, inventory, pending):
    for d in (policy.root, policy.prefix / "texmf-local",
              *(policy.root / d for d in DIRS)):
        trusted_dir(d, policy)
    need({p.name for p in policy.prefix.iterdir()} == {YEAR, "texmf-local"},
         "unexpected top-level Tex Live prefix contents")
    need({p.name for p in (policy.root / "bin").iterdir()} == {ARCH},
         "unexpected installed binary architecture directory")
    for resid in ("temp", "tlpkg/texlive.tlpdb.tmp"):
        need(not os.path.lexists(policy.root / resid), "residual installation artifact: " + resid)
    raw = read_regular(policy.root / "tlpkg/texlive.tlpdb", MAX_DB, policy)
    records = parse_db(raw)
    schemes, opts = reconcile(records, ev)
    profile = read_regular(policy.root / "tlpkg/texlive.profile", 65536, policy)
    profile_values = verify_profile(profile, opts, policy)
    # The pinned Unix installer stores its generated profile under tlpkg.
    for path in REQUIRED_FILES:
        required_file(policy.root / path, policy)
    for path in ("texmf-dist/ls-R", "texmf-var/fonts/map/pdftex/updmap/pdftex.map"):
        target = required_file(policy.root / path, policy, allow_link=True)
        need(target.is_relative_to(policy.root), "generated map or index resolves outside release")
    release = read_regular(policy.root / "release-texlive.txt", 65536, policy)
    need(release.split(b"\n", 1)[0] == b"TeX Live (https://tug.org/texlive) version 2026",
         "invalid installed release file")
    for name in TOOLS + (("luametatex", "mtxrun", "context") if "context" in ev.packages else ()):
        target = required_file(policy.root / "bin" / ARCH / name, policy, True, True)
        need(target.is_relative_to(policy.root), "tool resolves outside installed release: " + name)
    # Every selected record is written by _post_install_pkg. Additional schemes
    # and admin records are written to the database, not necessarily tlpobj.
    objects = policy.root / "tlpkg/tlpobj"
    seen = set()
    for p in objects.iterdir():
        need(p.suffix == ".tlpobj" and p.stem in records and p.stem not in seen,
             "unexpected package record file: " + str(p))
        ref = records[p.stem]
        need(ref.fields.get("relocated", "0") == "0",
             "supplemental scheme relocation metadata has installed package object: " + p.stem)
        obj = parse_record(read_regular(p, MAX_RECORD, policy))
        need(obj == ref, "package record/database mismatch: " + p.stem)
        seen.add(p.stem)
    need(set(ev.packages) <= seen, "missing selected package record files")
    accepted = authorize_manual_alias(policy, ev, records, opts, profile_values, pending)
    files = {path for record in records.values() for path in record.paths}
    for item in sorted(files):
        check_interrupt()
        if item in accepted:
            continue  # Only the exact, fully reconciled optional alias.
        p = policy.root / item
        target = resolve_inside(p, policy.prefix)
        need(stat.S_ISREG(target.lstat().st_mode) and os.access(target, os.R_OK),
             "missing or invalid recorded payload file: " + item)
    # Locate generated formats, not an arbitrary user cache or host tree.
    for fmt in FORMATS:
        matches = [policy.prefix / n for n in inventory
                   if n.startswith(YEAR + "/texmf-var/web2c/") and n.endswith("/" + fmt)]
        need(len(matches) == 1, "missing or ambiguous generated format: " + fmt)
        required_file(matches[0], policy)
    print("Verified persisted package identity: " + str(len(ev.packages)) +
          " packages; SHA-256 " + ev.digest, flush=True)
    scheme_data = "".join(n + "\t" + records[n].revision + "\n" for n in sorted(schemes))
    for n in sorted(schemes):
        print("Supplemental scheme: " + n + "\t" + records[n].revision, flush=True)
    print("Supplemental scheme records: " + str(len(schemes)) +
          "; structural SHA-256 " + sha(scheme_data.encode("ascii")), flush=True)
    for n in sorted(schemes):
        if records[n].fields.get("relocated", "0") == "1":
            print("Accepted supplemental scheme relocation metadata: " + n, flush=True)
    if accepted:
        print("Accepted optional manual-page alias: " + MAN_ALIAS + " -> " + MAN_LINK +
              "; recorded owner " + MAN_OWNER + "; documentation excluded; target absent",
              flush=True)
    print("Recorded payload paths: " + str(len(files)), flush=True)
    print("Persisted database SHA-256: " + sha(raw), flush=True)
    print("Persisted profile SHA-256: " + sha(profile), flush=True)
    print("PASS: independent structural verification", flush=True)

def kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait(timeout=10)

def group_exists(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False

def command_diagnostic(reason, argv, output):
    # JSON escapes control characters; don't print the inherited environment.
    # Only the bounded tail of combined stdout/stderr is included on failure.
    return Invalid(reason + "; argv=" + json.dumps(argv, ensure_ascii=True) +
                   "; output_tail=" + json.dumps(bytes(output[-4000:]).decode(
                       "utf-8", errors="replace"), ensure_ascii=True))


def command(argv, cwd, env, timeout):
    argv = [os.fspath(a) for a in argv]
    out = bytearray()
    try:
        check_interrupt()
        proc = subprocess.Popen(argv, cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, start_new_session=True)
    except (Invalid, OSError, ValueError, subprocess.SubprocessError) as exc:
        raise command_diagnostic("functional launch failed: " + str(exc), argv, out) from exc
    deadline = time.monotonic() + timeout
    success = False
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout, selectors.EVENT_READ)
            while True:
                check_interrupt()
                remaining = deadline - time.monotonic()
                need(remaining > 0, "functional timeout: " + str(argv[0]))
                ready = sel.select(min(remaining, 0.25))
                if not ready:
                    continue
                data = os.read(proc.stdout.fileno(), 65536)
                if not data:
                    break
                out.extend(data)
                need(len(out) <= MAX_OUTPUT, "functional output limit exceeded")
        while proc.poll() is None:
            check_interrupt()
            need(time.monotonic() < deadline, "functional timeout: " + str(argv[0]))
            time.sleep(0.025)
        status = proc.returncode
        check_interrupt()
        need(status == 0, "functional command failed (" + str(status) + "): " +
             str(argv[0]))
        need(not group_exists(proc.pid), "functional command left a process group")
        success = True
        return bytes(out)
    except (Invalid, OSError, ValueError, subprocess.SubprocessError) as exc:
        raise command_diagnostic(str(exc), argv, out) from exc
    finally:
        try:
            if not success:
                try:
                    kill_group(proc)
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    raise command_diagnostic("functional process-group cleanup failed: " +
                                             str(exc), argv, out) from exc
        finally:
            proc.stdout.close()

def functional(policy, work):
    home = work / "home"
    for d in (home, home / "texmf", work / "tmp", work / "config", work / "cache",
              work / "data", work / "state", work / "doc", work / "auto"):
        d.mkdir(mode=0o700)
    bin_dir = policy.root / "bin" / ARCH
    env = {"PATH": str(bin_dir) + ":/usr/bin:/bin", "HOME": str(home),
           "TMPDIR": str(work / "tmp"), "XDG_CONFIG_HOME": str(work / "config"),
           "XDG_CACHE_HOME": str(work / "cache"), "XDG_DATA_HOME": str(work / "data"),
           "XDG_STATE_HOME": str(work / "state"), "LC_ALL": "C", "LANG": "C",
           "MKTEXFMT": "0"}
    need(os.getuid() != 0 and os.geteuid() != 0, "functional verification must be unprivileged")
    def run(tool, *args, cwd=work, timeout=None):
        return command([bin_dir / tool, *args], cwd, env, timeout or policy.timeout)
    expected = {"TEXMFROOT": policy.root, "TEXMFDIST": policy.root / "texmf-dist",
                "TEXMFLOCAL": policy.prefix / "texmf-local",
                "TEXMFSYSVAR": policy.root / "texmf-var",
                "TEXMFSYSCONFIG": policy.root / "texmf-config",
                "TEXMFHOME": home / "texmf",
                "TEXMFVAR": home / ".texlive2026/texmf-var",
                "TEXMFCONFIG": home / ".texlive2026/texmf-config"}
    for key, path in expected.items():
        answer = run("kpsewhich", "-var-value=" + key).rstrip(b"\n")
        need(answer == os.fsencode(path), "effective TeX path mismatch: " + key)
    for item in ("fontspec.sty", "biblatex.sty", "glossaries.sty",
                 "lmroman10-regular.otf", "lualatex.fmt", "pdftex.map"):
        args = ("-engine=luahbtex", "-progname=lualatex", "-format=fmt", item) if item == "lualatex.fmt" else (item,)
        path = clean_absolute(os.fsdecode(run("kpsewhich", *args).rstrip(b"\n")))
        need(path.is_relative_to(policy.root), "host package/format resolution: " + item)
        target = required_file(path, policy, allow_link=True)
        need(target.is_relative_to(policy.root), "package resolves outside installed release: " + item)
        if item == "lualatex.fmt":
            expected_format = policy.root / "texmf-var/web2c/luahbtex/lualatex.fmt"
            need(path == expected_format and target == expected_format,
                 "format resolved outside exact generated LuaHBTeX system format")
        if item == "pdftex.map":
            need(target.is_relative_to(policy.root / "texmf-var/fonts/map"),
                 "font map resolved outside generated system maps")
    need(run("kpsewhich", "-var-value=shell_escape").rstrip(b"\n") == b"p",
         "unexpected effective shell-escape setting")
    print("PASS: installed Kpathsea resolution", flush=True)
    version = run("lualatex", "--version")
    need(re.search(rb"\bTeX Live 2026\b", version), "wrong LuaLaTeX release")
    tlversion = run("tlmgr", "--version")
    need(b"tlmgr using installation: " + os.fsencode(policy.root) + b"\n" in tlversion
         and re.search(rb"TeX Live \([^\n]*\) version 2026\b", tlversion),
         "wrong tlmgr installation or release")
    print("PASS: installed LuaLaTeX and tlmgr versions", flush=True)
    doc = work / "doc"
    (doc / "probe.tex").write_text(r"""\documentclass{article}
\usepackage{fontspec}
\setmainfont{lmroman10-regular.otf}
\usepackage[backend=biber]{biblatex}
\addbibresource{probe.bib}
\usepackage{makeidx}
\makeindex
\usepackage[nonumberlist]{glossaries}
\makeglossaries
\newglossaryentry{probe}{name={QualificationGlossary},description={GlossaryDescription}}
\begin{document}
IndependentQualificationMarker
\section{Qualification}\label{sec:probe}
Reference: \ref{sec:probe}.
\cite{probe}
\index{QualificationIndex}
\gls{probe}
\printbibliography
\printindex
\printglossaries
\end{document}
""", encoding="ascii")
    (doc / "probe.bib").write_text(
        "@book{probe, author={Example, Alice}, title={QualificationBibliography}, year={2026}, publisher={Example Press}}\n",
        encoding="ascii")
    latex_args = ("-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                  "-file-line-error", "-recorder", "probe.tex")
    run("lualatex", *latex_args, cwd=doc)
    run("biber", "probe", cwd=doc)
    run("makeindex", "probe.idx", cwd=doc)
    run("makeglossaries", "probe", cwd=doc)
    for file, marker in (("probe.bbl", b"QualificationBibliography"),
                         ("probe.ind", b"QualificationIndex"), ("probe.gls", rb"\glossentry{probe}")):
        need(marker in read_regular(doc / file, MAX_OUTPUT),
             "missing expected generated content: " + file)
    print("PASS: bibliography, index and glossary processing", flush=True)
    for _ in range(2):
        run("lualatex", *latex_args, cwd=doc)
    auto = work / "auto"
    (auto / "auto.tex").write_text(r"""\documentclass{article}
\begin{document}
AutomatedQualificationMarker
\section{First}\label{sec:first}
Reference: \ref{sec:first}.
\end{document}
""", encoding="ascii")
    run("latexmk", "-norc", "-lualatex", "-no-shell-escape", "-interaction=nonstopmode",
        "-halt-on-error", "-file-line-error", "-recorder", "auto.tex", cwd=auto,
        timeout=policy.latexmk_timeout)
    for directory, stem in ((doc, "probe"), (auto, "auto")):
        final_log = read_regular(directory / (stem + ".log"), MAX_OUTPUT)
        need(not re.search(rb"(?i)(there were undefined (references|citations)|"
                           rb"label\(s\) may have changed|please \(re\)run biber)", final_log),
             "unresolved multipass build: " + stem)
        aux = read_regular(directory / (stem + ".aux"), MAX_OUTPUT)
        need(b"\\newlabel{sec:" in aux, "missing cross-reference data")
        pdf = directory / (stem + ".pdf")
        pdf_data = read_regular(pdf, MAX_OUTPUT)
        need(pdf_data.startswith(b"%PDF-") and pdf_data.rstrip().endswith(b"%%EOF"),
             "invalid PDF envelope: " + stem)
        text = command([policy.pdf_text, "-enc", "UTF-8", pdf, "-"], directory, env,
                       policy.timeout)
        markers = (b"IndependentQualificationMarker", b"QualificationBibliography",
                   b"QualificationIndex", b"QualificationGlossary") if stem == "probe" else (
                       b"AutomatedQualificationMarker",)
        need(all(m in text for m in markers), "missing expected PDF text: " + stem)
        need(re.search(rb"Reference:\s+1\.", text), "missing resolved PDF cross-reference: " + stem)
        # Recorder checks actual format/package inputs; only the installation,
        # private workspace and /dev/null may supply ordinary file inputs.
        recorder = read_regular(directory / (stem + ".fls"), MAX_OUTPUT)
        installed_input = False
        source_input = False
        for raw_line in recorder.split(b"\n"):
            if not raw_line.startswith(b"INPUT "):
                continue
            p = Path(os.fsdecode(raw_line[6:]))
            if not p.is_absolute():
                p = directory / p
            resolved = p.resolve(strict=True)
            installed_input |= resolved.is_relative_to(policy.root)
            source_input |= resolved == directory / (stem + ".tex")
            need(resolved.is_relative_to(policy.prefix) or resolved.is_relative_to(work)
                 or resolved == Path("/dev/null"),
                 "unapproved TeX recorder input: " + str(resolved))
        need(installed_input and source_input, "incomplete TeX recorder input evidence: " + stem)
    print("PASS: LuaLaTeX, fontspec, latexmk and PDF content", flush=True)

def runtime_isolation():
    # The verifier cannot create its own network namespace. Refuse a normal
    # connected container or privileged user, even if the launcher erred.
    need({name for _, name in socket.if_nameindex()} == {"lo"},
         "functional verification requires network isolation (loopback only)")
    status = dict(line.split(":", 1) for line in
                  Path("/proc/self/status").read_text().splitlines() if ":" in line)
    for key in ("CapEff", "CapPrm", "CapAmb"):
        need(key in status and re.fullmatch(r"0+", status[key].strip()),
             "functional verification requires no effective/permitted/ambient capabilities")
    need(status.get("NoNewPrivs", "").strip() == "1",
         "functional verification requires no-new-privileges")

def verify(policy, evidence_dir):
    need(os.getuid() != 0 and os.geteuid() != 0, "run as an unprivileged user")
    need(sys.platform == "linux" and os.uname().machine == "x86_64", "unsupported platform")
    clean_absolute(policy.prefix)
    if not policy.fixture:
        runtime_isolation()
    ev = evidence(clean_absolute(evidence_dir), policy)
    print("Installation transcript SHA-256: " + ev.log_digest, flush=True)
    print("Verified host repository observation SHA-256: " + ev.repository_observation_sha256, flush=True)
    pending = set()
    first = scan(policy, pending=pending)
    structure(policy, ev, first, pending)

    def unchanged():
        observed = set()
        return scan(policy, pending=observed) == first and observed == pending
    print("Installed inventory entries: " + str(len(first)) + "; metadata SHA-256 " +
          sha(json.dumps(first, sort_keys=True, separators=(",", ":")).encode("ascii")), flush=True)
    # No writable installed commands or writable source ancestors in production.
    # The independent external PDF utility must be from the trusted base image.
    if not policy.fixture:
        trusted_dir(policy.pdf_text.parent, policy)
        st = policy.pdf_text.lstat()
        need(stat.S_ISREG(st.st_mode) and os.access(policy.pdf_text, os.X_OK),
             "trusted base pdftotext is required")
        trusted(st, policy, policy.pdf_text)
    try:
        with tempfile.TemporaryDirectory(prefix="bipp-texlive-verification.", dir=policy.scratch) as name:
            work = Path(name)
            need(not work.is_relative_to(policy.prefix), "functional workspace inside installed tree")
            functional(policy, work)
        need(not os.path.lexists(name), "private functional workspace remains")
    except Exception:
        if _INTERRUPTED is None:
            need(unchanged(), "installed tree changed during failed verification")
        raise
    check_interrupt()
    need(unchanged(), "installed tree changed during verification")
    # Recheck exact evidence files were not changed during functional execution.
    need(evidence(evidence_dir, policy) == ev, "installation evidence changed during verification")
    print("PASS: functional workspace removed; installed inventory unchanged", flush=True)
    check_interrupt()
    print(PASS, flush=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--evidence-dir", required=True, action="append")
    args = parser.parse_args()
    if len(args.evidence_dir) != 1:
        parser.error("exactly one evidence directory is required")
    signal.signal(signal.SIGINT, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    try:
        verify(Policy(), clean_absolute(args.evidence_dir[0]))
    except (Invalid, OSError, ValueError, subprocess.SubprocessError) as exc:
        print("ERROR: independent installed-tree verification: " + str(exc), file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
