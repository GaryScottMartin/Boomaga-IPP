#!/usr/bin/python3
"""RI-I07d local Docker orchestration and fail-closed evidence validation."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

BASELINE = "8e53a0a2288d012d9915a679261324fb27ec9b09"
BOOTSTRAP_BASELINE = "0f96617bf398b1d16a62b5c0b467354946a7db66"
BOOTSTRAP_SHA = "1dc81f417baf970d037cbdcc80321433b8cc341cb2e48bf8cf91802406ce130e"
VERIFIER_SHA = "7180283405cc0fd59a3ac1f518d3952b75ff443509371c459102fdba510cdd1d"
HARNESS_SHA = "e9a76a302aeadfcee8a24325e792f804770df4b93b58cf509b444535077b547c"
BASE_IMAGE = "ghcr.io/nvidia/openshell-community/sandboxes/base@sha256:aeef1c63f00e2913ea002ccb3aaf925f338b5c5d70e63576f0d95c16a138044e"
BASE_ID = "sha256:65fa5d3d598a07d385ddbea41bf593be15af306337b76255b40705287cebcbbf"
REPOSITORY = "https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet"
LABEL = "org.bipp.ri-i07d.run"
ROLE = "org.bipp.ri-i07d.role"
PREFIX = "/usr/local/texlive"
QUAL = "/opt/bipp-qualification"
EVIDENCE = QUAL + "/evidence"
INSTALL_CMD = ["-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "/usr/bin/python3", "-I", "-B",
               QUAL + "/observe-texlive-RI-I07d.py"]
VERIFY_CMD = ["-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "/usr/bin/python3", "-I", "-B",
              QUAL + "/verify-texlive-installation.py", "--evidence-dir", EVIDENCE]
TMPFS = "rw,nosuid,nodev,size=2147483648,mode=1777"
UID = "65534:65534"
HEX = r"[0-9a-f]{64}"
MAX_LOG = 64 * 1024**2
MIN_FREE = 30 * 1024**3
INSTALL_TIMEOUT = 4 * 60 * 60
VERIFY_TIMEOUT = 45 * 60
PATCHES = ["texlive-enforce-installation-security.patch", "texlive-enforce-repository-release.patch",
           "texlive-enforce-package-checksums.patch", "texlive-enforce-package-preflight.patch",
           "texlive-enforce-installation-gate.patch", "texlive-enforce-installation-completion.patch",
           "texlive-enforce-repository-policy.patch"]
INPUTS = ["keys/texlive.gpg", "keys/texlive-authorized-signers.conf", "texlive.profile.in",
          "render-texlive-profile.py", "validate-texlive-destination.py"] + ["patches/" + p for p in PATCHES]
FROZEN_SHA512 = "536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74"
FROZEN_MARKER = "Using qualified frozen installer source"
FROZEN = {'installer-source/install-tl-unx.tar.gz': '95be48c4f30ec0dc3e522f780c18aa75ce467ae5b49c9ff7cf29b9f83b11e9c4', 'installer-source/install-tl-unx.tar.gz.sha512': 'f8d02eb615b6b8fc4ab4dd9b50facf81d24d85ae92c84ea14b10ebe5d09282a3', 'installer-source/install-tl-unx.tar.gz.sha512.asc': '164eae56b9129fa93b6d26382ae496833983243d1a408847e32472c805221fd8'}
POLICY_INPUTS = ['repository-authorization.json', 'repository-runtime.py', 'repository-policy.py', 'inspect-repository-metadata.py']
INPUTS += POLICY_INPUTS + ["repository-observation.json"] + list(FROZEN)
INSTALL_PASS = "PASS: authenticated installation completed for release 2026; independent installed-tree verification pending"
VERIFY_PASS = "PASS: independent TeX Live 2026 installed-tree verification completed"
OBSERVER_PASS = "PASS: RI-I07d captured actual successful bootstrap; controlled inputs unchanged; private resources absent"
FINAL_PASS = "PASS: renewed RI-I07d actual authenticated unattended installation and independent offline installed-tree verification; dedicated resources removed; historical resources unchanged"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def unique(pairs):
    d = {}
    for k, v in pairs:
        require(k not in d, "duplicate JSON key: " + k)
        d[k] = v
    return d


def load_json(data):
    return json.loads(data, object_pairs_hook=unique)


def inspect_one(data):
    d = load_json(data)
    require(isinstance(d, list) and len(d) == 1 and isinstance(d[0], dict),
            "expected exactly one inspect record")
    return d[0]


def image(d, iid, run=None, role=None, parent=None):
    c = d["Config"]
    require(re.fullmatch("sha256:" + HEX, iid) and d["Id"] == iid and
            d["Os"] == "linux" and d["Architecture"] == "amd64", "wrong image identity/platform")
    require(not c.get("Volumes") and not c.get("OnBuild"), "image declares volumes or ONBUILD")
    layers = d["RootFS"]["Layers"]
    require(isinstance(layers, list) and layers and
            all(re.fullmatch("sha256:" + HEX, x) for x in layers), "invalid image layers")
    if run is not None:
        require(c["Labels"][LABEL] == run and c["Labels"][ROLE] == role,
                "wrong image qualification identity")
        require(c["User"] == ("0:0" if role == "qualification" else UID),
                "wrong image default user")
        require(not c.get("Entrypoint") and not c.get("Cmd"), "image has executable default command")
        require(parent is not None and len(layers) > len(parent) and layers[:len(parent)] == parent,
                "image does not extend the expected immutable parent layers")
    return layers


HISTORICAL_MANIFESTS = {
    "RI-I07d/run.0terczci": "b42092f8de901268026347c3cb0d3fb392fab91e07f2d4837e24eecf02e3c99c",
    "RI-I07d/continuations/run.2g0yc5q3": "68a76b0bf6c8de3b04372d0b584e7af660a955e977f9fd088fc94d0c22c32c75",
    "RI-I07c-correction/run.sgu1ia_q": "69abf572466e1438905a7ce2507e9586af5d588d491e9cacbda196653a6ee434",
    "RI-I07d/continuations/run.3r6ws1i5": "1269590a31452b47d6bf3f7367f42ab265ffac470c121f51455c165bdc4c0787",
    "RI-upstream-20261219/container-preflight/run.xh3JZwpE": "72c20be0b0f1944b5ce0d373d802df1cfd4bcdf31276e291ef337365dc8fd047",
    "RI-I07c-maintenance/run.y4o0hwhs": "5b23da670bf4fedbc498696529379330f4119b40ba62dc74e7f7f6fb53bb4814",
}

# Historical records and exact retained identities are read-only. Never
# execute, repair, tag, remove or stop any of these resources.
def historical_evidence(root):
    for name, pin in HISTORICAL_MANIFESTS.items():
        directory = root / name
        require(stat.S_ISDIR(directory.lstat().st_mode), "historical evidence directory missing")
        m = directory / "EVIDENCE.sha256"
        require(stat.S_ISREG(m.lstat().st_mode) and sha_file(m) == pin, "historical manifest mismatch: "+name)
        records = manifest(m)
        require(set(records) == {x.name for x in directory.iterdir()} - {"EVIDENCE.sha256"},
                "historical evidence inventory mismatch: "+name)
        for file, digest in records.items():
            p = directory / file
            st = p.lstat()
            require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and
                    stat.S_IMODE(st.st_mode) == 0o444 and sha_file(p) == digest,
                    "historical sealed evidence changed: "+str(p))
    parent = root / "RI-upstream-20261219"
    require(sha_file(parent/"SHA256SUMS") ==
            "ef82e2b1fd4f17dd6aab95c5b1ec7a865b755ecf311535ba7ae4f788570a9f92",
            "upstream candidate manifest changed")
    require(sha_file(parent/"bipp-texlive-RI-upstream-20261219.EYzLFIpq.log") ==
            "430665414ea10ebc52d7dd1977285059bcd09eee4bf333fff102e1d6252956c6",
            "upstream ordinary-user qualification log changed")
    for name, digest in manifest(parent/"SHA256SUMS").items():
        p = parent / name
        require(stat.S_ISREG(p.lstat().st_mode) and sha_file(p)==digest,
                "upstream retained input changed: "+name)
    maintained = root/"RI-I07c-maintenance/run.y4o0hwhs"
    require("PASS: RI-DD-39 independent verifier evidence identity maintenance; 256 regression assertions; historical actual evidence unchanged; no actual installation or real TeX invocation"
            in (maintained/"qualification.log").read_text().splitlines(),
            "missing RI-DD-39 qualified completion")
    return load_json((root / "RI-I07d/continuations/run.3r6ws1i5/resource-identities.json").read_bytes())


def historical_resources(r, recorded):
    ids, names, tags = recorded["ids"], recorded["names"], recorded["tags"]
    require(recorded["run"] == "0terczci" and set(ids) ==
            {"installation", "previous-verification", "verification", "network",
             "qualification", "snapshot", "normalized", "corrected"},
            "unexpected historical resource inventory")
    paths = {
        "installation": "RI-I07d/run.0terczci/installation-exited-container.json",
        "previous-verification": "RI-I07d/continuations/run.2g0yc5q3/verification-exited-container.json",
        "verification": "RI-I07d/continuations/run.3r6ws1i5/verification-exited-container.json",
    }
    result = {}
    for role in ("installation", "previous-verification", "verification"):
        cid = ids[role]
        d = r.inspect("container", cid)
        require(re.fullmatch(HEX,cid) and d["Id"] == cid and d["Name"] == "/"+names[role] and
                d["Config"]["Labels"][LABEL] == recorded["run"] and
                d["State"]["Status"] == "exited" and not d["State"]["Running"] and
                d["State"]["ExitCode"] == (0 if role=="installation" else 1),
                "historical container missing, restarted or altered: "+role)
        sanitized = safe_inspect(d)
        accepted = load_json((r.history_root/paths[role]).read_bytes())
        require(all(sanitized[key] == accepted[key] for key in ("Id", "Image", "Name", "State", "Config", "HostConfig")),
                "historical container differs from sealed stopped state: "+role)
        result[role] = sanitized
    for role in ("qualification", "snapshot", "normalized", "corrected"):
        d = r.inspect("image", tags[role])
        require(d["Id"] == ids[role] and tags[role] in d["RepoTags"] and
                d["Config"]["Labels"][LABEL] == recorded["run"],
                "historical image changed: "+role)
        result[role] = safe_inspect(d)
    d = r.inspect("network", ids["network"])
    require(d["Id"] == ids["network"] and d["Name"] == recorded["network"] and
            d["Labels"][LABEL] == recorded["run"], "historical bridge changed")
    result["network"] = d
    return result


def raw_snapshot(d, iid, run, parent, tag):
    layers = image(d, iid)
    c = d["Config"]
    require(d["RepoTags"] == [tag] and c["Labels"][LABEL] == run and
            c["Labels"][ROLE] == "snapshot" and c["User"] == UID and
            c.get("Healthcheck", {}).get("Test") == ["NONE"] and
            len(layers) == len(parent) + 1 and layers[:-1] == parent,
            "raw snapshot identity, user or filesystem lineage mismatch")
    # A previously observed Docker commit inherited the installation command
    # despite clear-command changes. Admit only that exact pair or no command.
    require((c.get("Entrypoint") in (None, []) and c.get("Cmd") in (None, [])) or
            (c.get("Entrypoint") == ["/usr/bin/env"] and c.get("Cmd") == INSTALL_CMD),
            "unexpected raw snapshot command")
    return layers


def normalized_image(d, iid, raw_iid, run, layers, tag):
    require(iid != raw_iid, "normalization did not establish distinct metadata identity")
    actual = image(d, iid, run, "normalized", layers[:-1])
    require(actual == layers and d["RepoTags"] == [tag] and
            d["Config"].get("Healthcheck", {}).get("Test") == ["NONE"],
            "normalized image differs in filesystem layers, tag or healthcheck")
    return actual


def normalization_dockerfile(tag, run):
    require(re.fullmatch(r"[a-z0-9_]+", run.lower()) and
            tag == "openshell/bipp-texlive-ri-i07d-renewed-snapshot:" + run.lower(),
            "unexpected normalization parent tag")
    return (f"FROM {tag}\nUSER 65534:65534\nHEALTHCHECK NONE\n"
            "ENTRYPOINT []\nCMD []\n"
            f"LABEL {ROLE}=normalized\n").encode("ascii")


def network(d, name, run, attachments=()):
    require(d["Name"] == name and re.fullmatch(HEX, d["Id"]) and d["Driver"] == "bridge" and
            d["Scope"] == "local" and d["Labels"][LABEL] == run and
            d["Internal"] is False and d["Ingress"] is False, "wrong dedicated bridge")
    require(set(d.get("Containers") or {}) == set(attachments), "unexpected bridge attachments")


def container(d, cid, iid, name, run, role, bridge, phase):
    c, h, s = d["Config"], d["HostConfig"], d["State"]
    verification = role == "verification"
    net = "none" if verification else bridge
    require(role in ("installation", "verification") and re.fullmatch(HEX, cid) and
            d["Id"] == cid and d["Image"] == iid and d["Name"] == "/" + name and
            c["Labels"][LABEL] == run and c["Labels"][ROLE] == role, "unexpected container identity")
    require(c["User"] == (UID if verification else "0:0") and c["WorkingDir"] == "/" and
            c["Entrypoint"] == ["/usr/bin/env"] and
            c["Cmd"] == (VERIFY_CMD if verification else INSTALL_CMD) and
            not c.get("Tty") and not c.get("OpenStdin") and not c.get("Volumes") and
            (not c.get("Healthcheck") or c["Healthcheck"].get("Test") == ["NONE"]),
            "unexpected container invocation")
    env = dict(x.split("=", 1) for x in c["Env"])
    require(len(env) == len(c["Env"]), "duplicate environment names")
    for key, val in env.items():
        if key.startswith(("LD_", "DYLD_")) or key in ("BASH_ENV", "ENV", "PYTHONHOME", "PYTHONPATH"):
            require(val == "", "unsafe inherited startup variable: " + key)
    require(h["Privileged"] is False and h["ReadonlyRootfs"] is verification and
            h["CapDrop"] == ["ALL"] and not h.get("CapAdd"), "unexpected container privileges")
    require(h["SecurityOpt"] in (["no-new-privileges"], ["no-new-privileges:true"],
                                 ["no-new-privileges=true"]), "unexpected security options")
    for key in ("Binds", "Mounts", "VolumesFrom", "Devices", "DeviceRequests",
                "DeviceCgroupRules", "PortBindings", "Links", "PublishAllPorts",
                "ExtraHosts", "GroupAdd"):
        require(not h.get(key), "unexpected HostConfig." + key)
    require((h.get("Tmpfs") or {}) == ({"/tmp": TMPFS} if verification else {}),
            "unexpected temporary filesystem configuration")
    # Docker versions may list a tmpfs in Mounts or only in HostConfig.Tmpfs.
    mounts = d.get("Mounts") or []
    require(not mounts or (verification and len(mounts) == 1 and
            mounts[0].get("Type") == "tmpfs" and mounts[0].get("Destination") == "/tmp"
            and not mounts[0].get("Source")), "unexpected persistent or host mount")
    require(h["NetworkMode"] == net and h["IpcMode"] == "private" and
            h.get("PidMode", "") in ("", "private") and h.get("UTSMode", "") in ("", "private") and
            h.get("UsernsMode", "") in ("", "private") and h["CgroupnsMode"] == "private" and
            h["Runtime"] == "runc" and h["Init"] is True and not h.get("AutoRemove") and
            h["RestartPolicy"]["Name"] in ("no", "") and
            h["LogConfig"]["Type"] == "json-file", "unexpected namespace/runtime/restart policy")
    require(set(d["NetworkSettings"].get("Networks") or {}) == {net},
            "unexpected container network")
    require(not any((d["NetworkSettings"].get("Ports") or {}).values()), "published ports")
    require(not s["Running"] and not s.get("Paused") and not s.get("Restarting"),
            "container is not stopped")
    if phase == "created":
        require(s["Status"] == "created", "container already executed")
    else:
        require(phase == "exited" and s["Status"] == "exited" and
                type(s["ExitCode"]) is int and s["ExitCode"] == 0 and
                s["OOMKilled"] is False and not s["Error"], "unsuccessful container exit")


def safe_regular(path, limit=MAX_LOG):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and 0 < s.st_size <= limit, "invalid evidence file: " + str(path))
    return path.read_bytes()


def manifest(path):
    result = {}
    for line in path.read_text(encoding="ascii").splitlines():
        m = re.fullmatch("(" + HEX + r")  ([A-Za-z0-9._/-]+)", line)
        require(m and not m[2].startswith("/") and
                not any(x in ("", ".", "..") for x in m[2].split("/")) and
                m[2] not in result, "invalid SHA-256 manifest")
        result[m[2]] = m[1]
    require(result, "empty SHA-256 manifest")
    return result


def check_manifest(directory, filename, required):
    data = manifest(directory / filename)
    require(set(data) == set(required), "unexpected manifest inventory: " + filename)
    for name, digest in data.items():
        require(stat.S_ISREG((directory / name).lstat().st_mode) and
                sha_file(directory / name) == digest, "digest mismatch: " + name)
    return data


class Transcript:
    def __init__(self, raw):
        require(raw and raw.endswith(b"\n") and len(raw) <= MAX_LOG, "invalid transcript size/termination")
        self.lines = [x.decode("ascii", errors="replace") for x in raw.split(b"\n")[:-1]]
        require(not any(s.startswith("ERROR:") for s in self.lines), "explicit error in transcript")

    def one(self, line):
        require(self.lines.count(line) == 1, "missing or duplicate marker: " + line)
        return self.lines.index(line)

    def match(self, pattern):
        found = [(i, m.groups()) for i, s in enumerate(self.lines) if (m := re.fullmatch(pattern, s))]
        require(len(found) == 1, "missing or duplicate record: " + pattern)
        return found[0]

    def seq(self, prefix, expected):
        observed = [s[len(prefix):] for s in self.lines if s.startswith(prefix)]
        require(observed == expected, "unexpected sequence: " + prefix)

    def terminal(self, line):
        i = self.one(line)
        require(not any(self.lines[i+1:]), "output following final success marker")
        return i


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

def validate_installation(raw, meta):
    expected = {"schema": "bipp-texlive-installation-evidence-v1",
                "bootstrap_baseline": BOOTSTRAP_BASELINE, "bootstrap_sha256": BOOTSTRAP_SHA,
                "mode": "--install", "year": "2026", "repository": REPOSITORY,
                "exit_status": 0, "log_sha256": hashlib.sha256(raw).hexdigest()}
    require(isinstance(meta, dict) and set(meta) == set(expected) and
            all(type(meta[k]) is type(v) and meta[k] == v for k, v in expected.items()),
            "installation status/evidence mismatch")
    t = Transcript(raw)
    t.seq("Verified runtime input: ", INPUTS)
    t.one("Authorized signer: C78B82D8C79512F79CC0D7C80D5E5D9106BAB6BC D8F2F86057A857E42A88106A4CE1877E19438C70")
    archive_index, (archive,) = t.match(r"([0-9a-f]{128})  install-tl-unx\.tar\.gz")
    require(archive == FROZEN_SHA512 and t.one(FROZEN_MARKER) < archive_index < t.one("Source integrity checkpoint: pristine"), "invalid frozen installer source evidence")
    t.match(r"Installer tree: (/tmp/bipp-texlive-bootstrap\.[A-Za-z0-9]+/extracted/install-tl-[0-9]{8})")
    t.seq("Applying controlled patch ", [f"{n}/7: {p}" for n, p in enumerate(PATCHES, 1)])
    stages = ["pristine"] + [f"patch-{n}" for n in range(1, 8)] + ["final", "runtime-ready"]
    t.seq("Source integrity checkpoint: ", stages)
    inventory = [f"{stage}; {88 if stage == 'runtime-ready' else 84} files; "
                 f"{14 if stage == 'runtime-ready' else 13} directories" for stage in stages]
    t.seq("PASS: complete source inventory ", inventory)
    sequence = []
    for j, stage in enumerate(stages):
        if 1 <= j <= 7:
            sequence.append(t.one(f"Applying controlled patch {j}/7: {PATCHES[j-1]}"))
        sequence += [t.one("Source integrity checkpoint: " + stage),
                     t.one("PASS: complete source inventory " + inventory[j])]
    require(sequence == sorted(sequence), "out-of-order complete source checkpoints")
    syntax = [t.one(name + " syntax OK") for name in (
        "install-tl", "tlpkg/TeXLive/TLCrypto.pm", "tlpkg/TeXLive/TLConfig.pm",
        "tlpkg/TeXLive/TLPDB.pm", "tlpkg/TeXLive/TLUtils.pm",
        "tlpkg/TeXLive/TLPOBJ.pm", "tlpkg/TeXLive/TLDownload.pm")]
    require(all(t.one("PASS: complete source inventory "+inventory[7]) < x <
                t.one("Source integrity checkpoint: final") for x in syntax),
            "out-of-order syntax validation")
    profile = t.one("Verified rendered profile and provisioned destination validator")
    ready = t.one("Source integrity checkpoint: runtime-ready")
    invocation = t.one("--- Controlled installer invocation: --install ---")
    release = t.one("BIPP release policy: authenticated repository release 2026")
    repository = t.one("Installing TeX Live 2026 from: " + REPOSITORY + " (verified)")
    pre, sizes = t.match(r"BIPP package preflight: validated ([1-9][0-9]*) packages; ([1-9][0-9]*) main, (0) source, (0) doc containers")
    n, main, _, _ = map(int, sizes)
    require(n == main, "package preflight/container count mismatch")
    records = []
    for i, line in enumerate(t.lines):
        if line.startswith("BIPP expected package:"):
            m = re.fullmatch(r"BIPP expected package: ([A-Za-z0-9][A-Za-z0-9.+_-]*)\t([1-9][0-9]*)", line)
            require(m and m[1] not in ("00texlive.config", "00texlive.installation"),
                    "invalid expected package")
            records.append((i, m[1], m[2]))
    require(0 < len(records) == n <= 50000 and
            all(a[1] < b[1] for a, b in zip(records, records[1:])), "invalid package closure")
    digest = hashlib.sha256("".join(a + "\t" + b + "\n" for _, a, b in records).encode("ascii")).hexdigest()
    pair = f"{n} packages; SHA-256 {digest}"
    selected = t.one("BIPP installation completion: selected " + pair)
    gate = t.one("BIPP installation gate: approved profile and destination validated")
    reconciled = t.one("BIPP installation completion: reconciled " + pair)
    complete = t.one("BIPP installation completion: PASS")
    supervisor = t.one("Verified installation completion evidence: " + pair)
    final = t.terminal(INSTALL_PASS)
    require(t.one("PASS: complete source inventory "+inventory[-2]) < profile < ready < sequence[-1] < invocation < release < repository < pre < records[0][0] <= records[-1][0] <
            selected < gate < reconciled < complete < supervisor < final,
            "out-of-order installation evidence")
    require(not any("Not doing installation due to --no-installation" in s for s in t.lines),
            "observational stop instead of installation")
    size_i, (size,) = t.match(r"BIPP installation gate: selected installed bytes ([1-9][0-9]*)")
    est_i, (estimate,) = t.match(r"Selected installed-size estimate: ([1-9][0-9]*) bytes")
    reserve = t.one("Minimum additional reserve: 1024 MiB")
    req_i, (required,) = t.match(r"Required capacity \(rounded plus reserve\): ([1-9][0-9]*) bytes")
    avail_i, (available,) = t.match(r"Available capacity: ([1-9][0-9]*) bytes")
    fresh = t.one("PASS: fresh destination /usr/local/texlive/2026; read-only observation; no installation authorized or attempted")
    mib = 2**20
    require(selected < size_i < est_i < reserve < req_i < avail_i < fresh < gate and
            size == estimate and int(required) == ((int(size) + mib - 1)//mib + 1024)*mib and
            int(available) >= int(required), "capacity or gate evidence inconsistent")
    # Reject extra malformed/conflicting policy records, not merely find a good one.
    for prefix, count in (("BIPP release policy:", 1), ("BIPP installation completion:", 3),
                          ("Verified installation completion evidence:", 1),
                          ("PASS: authenticated installation", 1), ("BIPP installation gate:", 2),
                          ("BIPP package preflight:", 1)):
        require(sum(s.startswith(prefix) for s in t.lines) == count, "unexpected record: " + prefix)
    observation = repository_evidence(raw, REPOSITORY)
    return {"packages": n, "manifest_sha256": digest, "log_sha256": expected["log_sha256"],
            "repository_observation": observation,
            "installer_sha512": archive, "selected_bytes": int(size), "available_bytes": int(available)}


def validate_observer(raw, installed, control_sha, launcher_sha):
    t = Transcript(raw)
    markers = ["PASS: RI-I07d installation process restrictions",
               "PASS: RI-I07d fresh destination and bootstrap resources absent",
               "Controlled manifest SHA-256: " + control_sha,
               "Launcher SHA-256: " + launcher_sha, "Original bootstrap exit status: 0",
               "Original installation log SHA-256: " + installed["log_sha256"],
               "PASS: RI-I07d installed prefix directories readable and searchable by ordinary users"]
    order = [t.one(s) for s in markers] + [t.terminal(OBSERVER_PASS)]
    require(order == sorted(order), "observer markers out of order")
    for key, pattern in (("Uid", r"0\s+0\s+0\s+0"), ("Gid", r"0\s+0\s+0\s+0"),
                         ("CapInh", "0+"), ("CapPrm", "0+"), ("CapEff", "0+"),
                         ("CapBnd", "0+"), ("CapAmb", "0+"), ("NoNewPrivs", "1"), ("Seccomp", "2")):
        t.match(key + r":\s*" + pattern)


def validate_verification(raw, installed):
    t = Transcript(raw)
    n = installed["packages"]
    d = installed["manifest_sha256"]
    log = t.one("Installation transcript SHA-256: " + installed["log_sha256"])
    observation_sha = hashlib.sha256((json.dumps(installed["repository_observation"],sort_keys=True,
                           separators=(",", ":"),ensure_ascii=True)+"\n").encode("ascii")).hexdigest()
    obs = t.one("Verified host repository observation SHA-256: " + observation_sha)
    _, (entries, invsha) = t.match(r"Installed inventory entries: ([1-9][0-9]*); metadata SHA-256 (" + HEX + ")")
    p = t.one(f"Verified persisted package identity: {n} packages; SHA-256 {d}")
    t.match(r"Supplemental scheme records: ([0-9]+); structural SHA-256 (" + HEX + ")")
    t.match(r"Recorded payload paths: ([1-9][0-9]*)")
    db_i, (dbsha,) = t.match(r"Persisted database SHA-256: (" + HEX + ")")
    prof_i, (profile,) = t.match(r"Persisted profile SHA-256: (" + HEX + ")")
    markers = ["PASS: independent structural verification", "PASS: installed Kpathsea resolution",
               "PASS: installed LuaLaTeX and tlmgr versions", "PASS: bibliography, index and glossary processing",
               "PASS: LuaLaTeX, fontspec, latexmk and PDF content",
               "PASS: functional workspace removed; installed inventory unchanged"]
    # The verifier prints structural observations before the metadata inventory.
    order = [log, obs, p, db_i, prof_i] + [t.one(x) for x in markers] + [t.terminal(VERIFY_PASS)]
    require(order == sorted(order), "verification markers out of order")
    for prefix in ("Installation transcript SHA-256:", "Verified host repository observation SHA-256:", "Verified persisted package identity:"):
        require(sum(x.startswith(prefix) for x in t.lines) == 1, "ambiguous verification identity")
    return {"inventory_entries": int(entries), "inventory_sha256": invsha, "database_sha256": dbsha,
            "profile_sha256": profile, "repository_observation_sha256": observation_sha}


def changes(raw, role):
    paths = []
    for line in raw.decode("utf-8").splitlines():
        m = re.fullmatch(r"([ACD]) (/[^\r\n]*)", line)
        require(m, "invalid docker diff record")
        op, path = m.groups()
        paths.append(path)
        if role == "installation":
            if path == "/opt/bipp-texlive" or path.startswith("/opt/bipp-texlive/"):
                raise ValueError("controlled source changed: " + line)
            if path == QUAL or path.startswith(QUAL + "/"):
                require((path == QUAL and op == "C") or
                        (path in (EVIDENCE, EVIDENCE + "/installation.log",
                                  EVIDENCE + "/installation-status.json") and op in ("A", "C")),
                        "unexpected qualification file change: " + line)
        else:
            # Docker may show only its own mount-point artifacts; no persisted
            # qualification or installed-tree writes are admitted.
            require(path in ("/tmp", "/etc", "/etc/hosts", "/etc/hostname", "/etc/resolv.conf")
                    and op in ("A", "C"), "persistent verification change: " + line)
    if role == "installation":
        require(PREFIX in paths and PREFIX + "/2026" in paths and
                EVIDENCE + "/installation.log" in paths and
                EVIDENCE + "/installation-status.json" in paths, "missing installed-tree/evidence diff")

CANDIDATE = ("README.md", "Dockerfile.RI-I07d", "CONTROLLED.sha256",
             "observe-texlive-RI-I07d.py", "verify-texlive-RI-I07d.py",
             "test-verify-texlive-RI-I07d.py", "qualify-texlive-RI-I07d.sh")
CONTROLS = ("install-texlive.sh", *(n for n in INPUTS if n != "repository-observation.json"), "verify-texlive-installation.py")


def proc(argv, env=None, timeout=120, stdin=None):
    return subprocess.run(argv, input=stdin, stdin=subprocess.DEVNULL if stdin is None else None,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, env=env,
                          timeout=timeout).stdout


def text(data):
    return data.decode("utf-8", errors="strict").strip()


def json_file(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def safe_inspect(d):
    # Keep executed configuration and security settings, not unrelated inherited
    # image ENV values which could include configuration secrets.
    retain = dict(d)
    c = dict(retain["Config"])
    if "Env" in c:
        c["Env"] = [x.split("=", 1)[0] + "=" +
                    ("" if x.endswith("=") else "[not retained]") for x in c["Env"]]
    retain["Config"] = c
    return retain


def assert_tap(raw, expected=None):
    lines = raw.decode("utf-8").splitlines()
    nums, plans = [], []
    for line in lines:
        if line.startswith("not ok "):
            raise ValueError("regression failed")
        if line.startswith("ok "):
            m = re.fullmatch(r"ok ([1-9][0-9]*) - .+", line)
            require(m and not plans, "malformed/out-of-order assertion")
            nums.append(int(m[1]))
        if re.fullmatch(r"1\.\.[0-9]+", line):
            plans.append(int(line[3:]))
    require(nums and nums == list(range(1, len(nums)+1)) and plans == [len(nums)] and
            (expected is None or len(nums) == expected), "incomplete regression record")
    return len(nums)


def native_state():
    require(not os.path.lexists(PREFIX), "host /usr/local/texlive exists; stop without changing it")
    state = {}
    for name in ("lualatex", "latexmk", "kpsewhich"):
        path = Path("/usr/bin") / name
        resolved = path.resolve(strict=True)
        s = resolved.stat()
        state[str(path)] = {"target": str(resolved), "sha256": sha_file(resolved),
                            "mode": s.st_mode, "owner": [s.st_uid, s.st_gid],
                            "inode": s.st_ino, "mtime_ns": s.st_mtime_ns}
    return state


class Run:
    def __init__(self, run, work, bundle, repo):
        self.run, self.work, self.bundle, self.repo = run, work, bundle, repo
        self.suffix = run.name.removeprefix("run.")
        require(re.fullmatch(r"[A-Za-z0-9_]+", self.suffix), "invalid run identity")
        self.network = "bipp-ri-i07d-renewed-" + self.suffix
        self.names = {role: self.network + "-" + role for role in ("installation", "verification")}
        self.tags = {role: "openshell/bipp-texlive-ri-i07d-renewed-" + role + ":" + self.suffix.lower()
                     for role in ("qualification", "snapshot", "normalized")}
        self.ids = {}
        self.host_before = None
        self.history_before = None
        self.history_root = self.run.parent.parent.parent
        self.controlled = None
        self.candidate = None
        self.env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C",
                    "HOME": str(work / "cli-home"), "DOCKER_CONFIG": str(work / "docker-config")}
        for d in ("cli-home", "docker-config"):
            (work / d).mkdir(mode=0o700)
        self.docker = ["/usr/bin/docker", "--host", "unix:///var/run/docker.sock"]
        self.save_ids()

    def log(self, msg):
        print(msg, flush=True)

    def section(self, msg):
        self.log("\n--- " + msg + " ---")

    def save_ids(self):
        json_file(self.run / "resource-identities.json",
                  {"run": self.suffix, "network": self.network,
                   "names": self.names, "tags": self.tags, "ids": self.ids})

    def d(self, *args, timeout=120):
        return proc(self.docker + [str(x) for x in args], self.env, timeout)

    def git(self, *args):
        return proc(["/usr/bin/git", "-C", str(self.repo), *args])

    def baseline(self):
        require(text(self.git("rev-parse", "HEAD")) == BASELINE and
                text(self.git("rev-parse", "origin/main")) == BASELINE and
                text(self.git("branch", "--show-current")) == "main" and
                not self.git("status", "--porcelain=v1", "--untracked-files=all"),
                "unexpected Git baseline or unclean working tree")
        require(not os.path.lexists(PREFIX), "host installation prefix exists")

    def capacity(self):
        root = Path(text(self.d("info", "--format", "{{.DockerRootDir}}")))
        require(root.is_absolute(), "invalid Docker storage root")
        try:
            usage = shutil.disk_usage(root)
        except OSError as e:
            raise ValueError("cannot measure host Docker storage filesystem; no installation authorized") from e
        require(usage.free >= MIN_FREE, "less than 30 GiB free on Docker storage filesystem")
        self.log(f"Docker storage root: {root}; available bytes: {usage.free}")
        return {"path": str(root), "total": usage.total, "free": usage.free}

    def inspect(self, kind, identifier):
        return inspect_one(self.d(kind, "inspect", identifier))

    def record(self, kind, role, phase, d):
        json_file(self.run / f"{role}-{phase}-{kind}.json",
                  safe_inspect(d) if kind in ("container", "image") else d)

    def names_absent(self):
        for name in self.names.values():
            require(not self.d("container", "ls", "-a", "--filter", "name=^/" + name + "$",
                               "--format", "{{.Names}}").strip(), "container name collision/remains")
        require(not self.d("network", "ls", "--filter", "name=^" + self.network + "$",
                           "--format", "{{.Name}}").strip(), "network name collision/remains")
        for tag in self.tags.values():
            require(not self.d("image", "ls", "--filter", "reference=" + tag,
                               "--format", "{{.Repository}}:{{.Tag}}").strip(), "image name collision/remains")

    def export(self):
        self.baseline()
        self.host_before = native_state()
        json_file(self.run / "native-before.json", self.host_before)
        (self.run / "baseline.txt").write_bytes(self.git("log", "-1", "--format=fuller"))
        self.log(text(self.git("log", "-1", "--format=oneline")))
        self.candidate = check_manifest(self.bundle, "SHA256SUMS", CANDIDATE)
        self.controlled = manifest(self.bundle / "CONTROLLED.sha256")
        require(set(self.controlled) == set(CONTROLS) and
                self.controlled["install-texlive.sh"] == BOOTSTRAP_SHA and
                self.controlled["verify-texlive-installation.py"] == VERIFIER_SHA,
                "unexpected controlled baseline manifest")
        bootstrap = self.git("show", BOOTSTRAP_BASELINE + ":openshell/codex/image/install-texlive.sh")
        require(hashlib.sha256(bootstrap).hexdigest() == BOOTSTRAP_SHA and
                bootstrap == self.git("show", BASELINE + ":openshell/codex/image/install-texlive.sh"),
                "renewed bootstrap source commit mismatch")
        context = self.work / "context"
        controlled = context / "controlled"
        controlled.mkdir(parents=True, mode=0o700)
        for name, digest in self.controlled.items():
            content = self.git("show", BASELINE + ":openshell/codex/image/" + name)
            require(hashlib.sha256(content).hexdigest() == digest, "Git blob digest mismatch: " + name)
            p = controlled / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content)
        for name in ("Dockerfile.RI-I07d", "CONTROLLED.sha256", "observe-texlive-RI-I07d.py"):
            p = context / name
            p.write_bytes((self.bundle / name).read_bytes())
            require(sha_file(p) == self.candidate[name], "candidate copy mismatch")
        for name, digest in self.controlled.items():
            require(sha_file(controlled / name) == digest, "exported file mismatch")
        for name in ("SHA256SUMS", "CONTROLLED.sha256"):
            shutil.copyfile(self.bundle / name, self.run / name)
        self.log("PASS: AI-Q01 exact accepted baseline and immutable input bytes")
        return context

    def regressions(self, context):
        self.section("Offline qualification-control and accepted RI-I07c regressions")
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": str(self.work / "cli-home"),
               "TMPDIR": str(self.work / "test-tmp")}
        Path(env["TMPDIR"]).mkdir(mode=0o700)
        harness = self.work / "test-texlive-installation-verification.py"
        harness.write_bytes(self.git("show", BASELINE + ":openshell/codex/image/tests/" + harness.name))
        require(sha_file(harness) == HARNESS_SHA, "accepted fixture harness digest mismatch")
        tests = [("qualification-control", [str(self.bundle / "test-verify-texlive-RI-I07d.py")], 180),
                 ("accepted-ri-i07c", [str(harness), "--verifier",
                                      str(context / "controlled/verify-texlive-installation.py")], 256)]
        for name, args, expected in tests:
            with (self.run / (name + "-regression.log")).open("xb") as f:
                result = subprocess.run(["/usr/bin/python3", "-I", "-B", *args], env=env,
                                        stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                                        timeout=600)
            raw = (self.run / (name + "-regression.log")).read_bytes()
            require(result.returncode == 0, "regression process failed: " + name)
            count = assert_tap(raw, expected)
            self.log(f"PASS: {name}: {count} sequential assertions")
        require(not list(Path(env["TMPDIR"]).iterdir()), "private regression workspace remains")

    def build(self, context):
        self.section("AI-Q02 local daemon, qualified base image and storage")
        require(stat.S_ISSOCK(Path("/var/run/docker.sock").stat().st_mode), "local daemon socket absent")
        for name, args in (("docker-version.txt", ("version",)),
                           ("docker-info.txt", ("info", "--format", "Server: {{.ServerVersion}}; OS: {{.OperatingSystem}}; Arch: {{.Architecture}}; Storage: {{.Driver}}; Root: {{.DockerRootDir}}; Security: {{json .SecurityOptions}}")),
                           ("builder.txt", ("buildx", "inspect", "default"))):
            (self.run / name).write_bytes(self.d(*args))
        require(re.search(r"^Driver:\s+docker\s*$", (self.run / "builder.txt").read_text(), re.M),
                "expected local Docker driver")
        require(text(self.d("info", "--format", "{{.OSType}}/{{.Architecture}}")) == "linux/x86_64",
                "unexpected Docker platform")
        base = self.inspect("image", BASE_IMAGE)
        parent = image(base, BASE_ID)
        require(BASE_IMAGE in base["RepoDigests"], "base registry digest mismatch")
        self.record("image", "base", "pinned", base)
        json_file(self.run / "capacity-before.json", self.capacity())
        self.names_absent()
        self.section("Build dedicated qualification image")
        cmd = self.docker + ["build", "--builder", "default", "--platform", "linux/amd64",
              "--pull=false", "--no-cache", "--progress", "plain", "--iidfile", str(self.work / "iid"),
              "--label", LABEL + "=" + self.suffix, "--label", ROLE + "=qualification",
              "--build-arg", "BASE_IMAGE=" + BASE_IMAGE, "--tag", self.tags["qualification"],
              "-f", str(context / "Dockerfile.RI-I07d"), str(context)]
        with (self.run / "build.log").open("xb") as f:
            result = subprocess.run(cmd, env=self.env, stdin=subprocess.DEVNULL, stdout=f,
                                    stderr=subprocess.STDOUT, timeout=3600)
        require(result.returncode == 0, "qualification image build failed")
        iid = (self.work / "iid").read_text().strip()
        d = self.inspect("image", self.tags["qualification"])
        self.ids["qualification"] = iid
        self.save_ids()
        layers = image(d, iid, self.suffix, "qualification", parent)
        self.record("image", "qualification", "built", d)
        json_file(self.run / "capacity-after-build.json", self.capacity())
        self.log("PASS: AI-Q02 qualification image: " + iid)
        return iid, layers

    def create_network(self):
        nid = text(self.d("network", "create", "--driver", "bridge", "--label",
                          LABEL + "=" + self.suffix, self.network))
        require(re.fullmatch(HEX, nid), "invalid network ID")
        self.ids["network"] = nid
        self.save_ids()
        d = self.inspect("network", nid)
        network(d, self.network, self.suffix)
        require(d["Id"] == nid, "network identity mismatch")
        self.record("network", "installation", "created", d)

    def create_container(self, role, iid):
        require(role in self.names, "unknown container role")
        verification = role == "verification"
        argv = ["create", "--name", self.names[role], "--label", LABEL + "=" + self.suffix,
                "--label", ROLE + "=" + role, "--platform", "linux/amd64",
                "--user", UID if verification else "0:0", "--workdir", "/",
                "--network", "none" if verification else self.network, "--ipc", "private",
                "--cgroupns", "private", "--runtime", "runc", "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges:true", "--init", "--no-healthcheck",
                "--stop-timeout", "60", "--log-driver", "json-file"]
        if verification:
            argv += ["--read-only", "--tmpfs", "/tmp:" + TMPFS]
        for key in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "LD_DEBUG", "LD_PROFILE",
                    "BASH_ENV", "ENV", "PYTHONHOME", "PYTHONPATH"):
            argv += ["--env", key + "="]
        argv += ["--entrypoint", "/usr/bin/env", iid] + (VERIFY_CMD if verification else INSTALL_CMD)
        cid = text(self.d(*argv))
        require(re.fullmatch(HEX, cid), "invalid created container ID")
        self.ids[role] = cid
        self.save_ids()
        d = self.inspect("container", cid)
        self.record("container", role, "observed", d)
        container(d, cid, iid, self.names[role], self.suffix, role, self.network, "created")
        self.record("container", role, "created", d)
        self.log("Verified before start: " + role + " " + cid)
        return cid

    def own_container(self, role):
        cid = self.ids[role]
        d = self.inspect("container", cid)
        require(d["Id"] == cid and d["Name"] == "/" + self.names[role] and
                d["Config"]["Labels"][LABEL] == self.suffix and
                d["Config"]["Labels"][ROLE] == role, "refusing unrelated container")
        return d

    def stop(self, role):
        d = self.own_container(role)
        if d["State"]["Running"]:
            self.d("stop", "--time", "60", self.ids[role], timeout=90)
        d = self.own_container(role)
        require(not d["State"]["Running"], "container still running")

    def execute(self, role, iid, timeout):
        cid = self.ids[role]
        # Revalidate immediately before starting the exact inspected ID.
        container(self.own_container(role), cid, iid, self.names[role], self.suffix,
                  role, self.network, "created")
        started = time.monotonic()
        path = self.run / (role + "-runtime.log")
        with path.open("xb") as f:
            p = subprocess.Popen(self.docker + ["start", "-a", cid], env=self.env,
                                 stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
            try:
                while True:
                    left = timeout - (time.monotonic() - started)
                    require(left > 0, role + " exceeded time limit")
                    try:
                        rc = p.wait(timeout=min(left, 30))
                        break
                    except subprocess.TimeoutExpired:
                        self.log(f"{role} still running: {int(time.monotonic()-started)} seconds")
            except BaseException:
                # Stopping the actual container is mandatory, not just attach.
                try:
                    self.stop(role)
                finally:
                    if p.poll() is None:
                        p.terminate()
                        try:
                            p.wait(timeout=15)
                        except subprocess.TimeoutExpired:
                            p.kill()
                            p.wait()
                raise
        d = self.own_container(role)
        self.record("container", role, "exited", d)
        rawdiff = self.d("diff", cid, timeout=240)
        (self.run / (role + "-diff.txt")).write_bytes(rawdiff)
        # The attached runtime log is supplemental. Original bootstrap output
        # is captured by the observer and copied independently.
        self.log(f"{role} attached exit status {rc}; actual state exit {d['State']['ExitCode']}")
        require(rc == 0, "unsuccessful Docker attached exit")
        container(d, cid, iid, self.names[role], self.suffix, role, self.network, "exited")
        changes(rawdiff, role)
        return safe_regular(path)

    def copy_evidence(self, role, prefix):
        cid = self.ids[role]
        self.own_container(role)
        result = {}
        for file in ("installation.log", "installation-status.json"):
            out = self.run / (prefix + file)
            require(not os.path.lexists(out), "evidence output already exists")
            self.d("cp", cid + ":" + EVIDENCE + "/" + file, str(out), timeout=120)
            result[file] = safe_regular(out, 65536 if file.endswith(".json") else MAX_LOG)
        return result

    def snapshot(self, parent):
        self.section("AI-Q10 stopped installation image transfer and metadata-only normalization")
        cid = self.ids["installation"]
        stopped = self.own_container("installation")
        container(stopped, cid, self.ids["qualification"],
                  self.names["installation"], self.suffix, "installation", self.network, "exited")
        iid = text(self.d("commit", "--change", "ENTRYPOINT []", "--change", "CMD []",
                          "--change", "USER " + UID, "--change", "LABEL " + ROLE + "=snapshot",
                          cid, self.tags["snapshot"], timeout=1800))
        self.ids["snapshot"] = iid
        self.save_ids()
        data = self.inspect("image", self.tags["snapshot"])
        layers = raw_snapshot(data, iid, self.suffix, parent, self.tags["snapshot"])
        self.record("image", "snapshot", "committed", data)
        # Proven first-continuation correction: metadata only, no RUN or COPY,
        # disabled build network, and exact full parent layer equality.
        ctx = self.work / "metadata-context"
        ctx.mkdir(mode=0o700)
        df = normalization_dockerfile(self.tags["snapshot"], self.suffix)
        (ctx / "Dockerfile").write_bytes(df)
        (self.run / "snapshot-normalization.Dockerfile").write_bytes(df)
        require(raw_snapshot(self.inspect("image", self.tags["snapshot"]), iid,
                             self.suffix, parent, self.tags["snapshot"]) == layers,
                "snapshot identity changed prior to normalization")
        cmd = ["build", "--builder", "default", "--platform", "linux/amd64",
               "--pull=false", "--network", "none", "--no-cache", "--progress", "plain",
               "--iidfile", str(self.work / "normalized-iid"), "--tag", self.tags["normalized"], str(ctx)]
        with (self.run / "snapshot-normalization.log").open("xb") as out:
            p = subprocess.run(self.docker + cmd, env=self.env, stdin=subprocess.DEVNULL,
                               stdout=out, stderr=subprocess.STDOUT, timeout=600)
        require(p.returncode == 0, "metadata-only build failed")
        normalized = (self.work / "normalized-iid").read_text().strip()
        require(re.fullmatch("sha256:" + HEX, normalized), "invalid normalized image ID")
        self.ids["normalized"] = normalized
        self.save_ids()
        normal = self.inspect("image", self.tags["normalized"])
        normalized_image(normal, normalized, iid, self.suffix, layers, self.tags["normalized"])
        self.record("image", "normalized", "built", normal)
        require(self.own_container("installation")["State"] == stopped["State"] and
                raw_snapshot(self.inspect("image", self.tags["snapshot"]), iid,
                             self.suffix, parent, self.tags["snapshot"]) == layers,
                "stopped container or raw snapshot changed")
        self.log(f"PASS: AI-Q10 metadata-only normalization; exact {len(layers)}-layer equality; no default executable")
        self.normalized_layers = layers
        return normalized

    def post(self):
        self.baseline()
        now = native_state()
        json_file(self.run / "native-after.json", now)
        require(self.host_before is not None, "initial native executable identity not established")
        require(now == self.host_before, "native executable identity changed")
        if self.candidate is not None:
            require(check_manifest(self.bundle, "SHA256SUMS", CANDIDATE) == self.candidate,
                    "candidate changed during qualification")
        if self.history_before is not None:
            recorded = historical_evidence(self.history_root)
            actual = historical_resources(self, recorded)
            json_file(self.run/"historical-after.json", actual)
            require(actual == self.history_before, "retained historical resources changed")
            self.log("PASS: all historical evidence and retained resource states unchanged")
        self.log("PASS: AI-Q16 host native executable identities, absent prefix and Git baseline unchanged")

    def cleanup_success(self):
        self.section("AI-Q15 precise dedicated resource cleanup")
        for role in ("verification", "installation"):
            self.stop(role)
            self.d("container", "rm", self.ids[role])
        nid = self.ids["network"]
        n = self.inspect("network", nid)
        network(n, self.network, self.suffix)
        require(n["Id"] == nid, "network identity changed")
        self.d("network", "rm", nid)
        for role in ("normalized", "snapshot", "qualification"):
            d = self.inspect("image", self.tags[role])
            require(d["Id"] == self.ids[role] and d["Config"]["Labels"][LABEL] == self.suffix and
                    d["Config"]["Labels"][ROLE] == role, "refusing unrelated image")
            self.d("image", "rm", self.tags[role], timeout=300)
            require(not self.d("image", "ls", "--no-trunc", "--format", "{{.ID}}").decode().splitlines().count(self.ids[role]),
                    "dedicated image ID remains")
        self.names_absent()
        self.log("PASS: AI-Q15 dedicated container, image and bridge resources removed")

    def preserve_failure(self):
        # Never remove failed resources. Best effort stop known exact containers
        # and copy diagnostic evidence; do not repair or continue installation.
        self.section("FAILED: retain run-scoped resources for explicit review")
        for role in ("verification", "installation"):
            if role not in self.ids:
                continue
            try:
                self.stop(role)
                d = self.own_container(role)
                self.record("container", role, "failed", d)
                (self.run / (role + "-failure-diff.txt")).write_bytes(self.d("diff", self.ids[role], timeout=240))
                if role == "installation":
                    self.copy_evidence(role, "failure-")
            except Exception as exc:
                self.log("Additional diagnostic collection incomplete: " + str(exc))
        self.log("Retained resource identities: " + str(self.run / "resource-identities.json"))
        self.log("No automatic resume, repair or cleanup of failed installation performed.")

    def main(self):
        self.section("AI-Q01 verify accepted baseline and controlled inputs")
        context = self.export()
        self.section("Revalidate historical evidence and retained resources without modifying them")
        recorded = historical_evidence(self.history_root)
        self.history_before = historical_resources(self, recorded)
        json_file(self.run/"historical-before.json", self.history_before)
        self.log("PASS: all historical manifests and retained resource identities revalidated")
        self.regressions(context)
        iid, layers = self.build(context)
        self.create_network()
        self.section("AI-Q03 create and inspect restricted installation container")
        self.create_container("installation", iid)
        self.section("AI-Q04 through AI-Q09 actual authenticated unattended installation")
        observer = self.execute("installation", iid, INSTALL_TIMEOUT)
        original = self.copy_evidence("installation", "")
        result = validate_installation(original["installation.log"], load_json(original["installation-status.json"]))
        validate_observer(observer, result, self.candidate["CONTROLLED.sha256"],
                          self.candidate["observe-texlive-RI-I07d.py"])
        json_file(self.run / "installation-observations.json", result)
        self.log("PASS: AI-Q04–09 actual authenticated installation and original evidence: " + json.dumps(result))
        snap = self.snapshot(layers)
        self.section("AI-Q11 create and inspect offline verification container")
        normalized_image(self.inspect("image", self.tags["normalized"]), snap,
                         self.ids["snapshot"], self.suffix, self.normalized_layers, self.tags["normalized"])
        self.create_container("verification", snap)
        require(self.copy_evidence("verification", "snapshot-") == original,
                "evidence changed during installed-tree transfer")
        self.section("AI-Q12 through AI-Q14 independent installed-tree verification")
        verifier = self.execute("verification", snap, VERIFY_TIMEOUT)
        report = validate_verification(verifier, result)
        require(self.copy_evidence("verification", "verified-") == original,
                "evidence changed during independent verification")
        json_file(self.run / "verification-observations.json", report)
        self.log("PASS: AI-Q12–14 actual independent structural and functional verification: " + json.dumps(report))
        self.post()
        self.cleanup_success()
        self.post()


class Tee:
    def __init__(self, out, file):
        self.out, self.file = out, file
    def write(self, data):
        self.file.write(data)
        self.file.flush()
        self.out.write(data)
        self.out.flush()
        return len(data)
    def flush(self):
        self.file.flush()
        self.out.flush()


def seal(run):
    paths = sorted(p for p in run.iterdir() if p.name != "EVIDENCE.sha256")
    require(paths and all(stat.S_ISREG(p.lstat().st_mode) for p in paths),
            "unexpected nonregular evidence entry")
    sums = "".join(sha_file(p) + "  " + p.name + "\n" for p in paths)
    target = run / "EVIDENCE.sha256"
    with target.open("x") as f:
        f.write(sums)
    require(all(sha_file(run / p) == digest for p, digest in manifest(target).items()),
            "evidence manifest verification failed")
    for path in paths + [target]:
        path.chmod(0o444)


def qualify():
    require(os.getuid() == os.geteuid() != 0 and sys.platform == "linux" and
            os.uname().machine == "x86_64", "run as ordinary Linux x86_64 user, never sudo")
    os.umask(0o077)
    home = Path(os.environ["HOME"])
    require(home.is_absolute() and home.is_dir(), "invalid HOME")
    repo = home / "Projects/Boomaga-IPP/git/boomaga-ipp"
    root = home / "Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I07/RI-I07d"
    root = root / "renewed"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    run = Path(tempfile.mkdtemp(prefix="run.", dir=root))
    bundle = Path(__file__).resolve().parent
    rc = 1
    print("Qualification evidence:", run, flush=True)
    original_stdout, original_stderr = sys.stdout, sys.stderr
    with (run / "qualification.log").open("x", encoding="utf-8") as log:
        sys.stdout = sys.stderr = Tee(original_stdout, log)
        try:
            with tempfile.TemporaryDirectory(prefix="bipp-ri-i07d.") as name:
                r = Run(run, Path(name), bundle, repo)
                try:
                    r.main()
                    rc = 0
                except BaseException as exc:
                    print("ERROR: RI-I07d qualification: " + repr(exc), flush=True)
                    if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
                        print(exc.stderr.decode("utf-8", errors="replace"), flush=True)
                    try:
                        r.preserve_failure()
                    except BaseException as diagnostic_error:
                        print("ERROR: failure evidence collection: " + repr(diagnostic_error), flush=True)
                    try:
                        r.post()
                    except Exception as post_error:
                        print("ERROR: post-condition verification: " + str(post_error), flush=True)
                # Capture exact completion after private host work is removed.
            if rc == 0:
                # The record is accepted only with a successful seal AND zero exit.
                print(FINAL_PASS, file=log, flush=True)
            else:
                print("FAIL: RI-I07d incomplete; retain evidence and inspect failure", flush=True)
        except BaseException as exc:
            rc = 1
            print("ERROR: qualification orchestration or private workspace cleanup: " +
                  repr(exc), flush=True)
        finally:
            sys.stdout, sys.stderr = original_stdout, original_stderr
    try:
        seal(run)
    except Exception as exc:
        print("ERROR: unable to seal qualification evidence:", exc, file=sys.stderr)
        return 1
    if rc == 0:
        print(FINAL_PASS)
    print("Qualification evidence:", run)
    print("Evidence manifest SHA-256:", sha_file(run / "EVIDENCE.sha256"))
    return rc


def interrupt(_sig, _frame):
    raise KeyboardInterrupt("qualification interrupted")


if __name__ == "__main__":
    try:
        require(sys.argv[1:] == ["qualify"], "expected qualify; no policy overrides")
        signal.signal(signal.SIGTERM, interrupt)
        sys.exit(qualify())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print("ERROR: RI-I07d: " + str(exc), file=sys.stderr)
        sys.exit(1)
