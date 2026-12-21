#!/usr/bin/env python3
"""RI-I07c fixture qualification: no real installation or installed TeX commands."""
import argparse
import contextlib
import dataclasses
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

sys.dont_write_bytecode = True
parser = argparse.ArgumentParser(allow_abbrev=False)
parser.add_argument("--verifier", type=Path, required=True)
args = parser.parse_args()
source = args.verifier.resolve(strict=True)
spec = importlib.util.spec_from_file_location("bipp_independent_verifier", source)
v = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = v
spec.loader.exec_module(v)
if os.getuid() == 0 or os.geteuid() == 0:
    raise SystemExit("Never run qualification as root")

REPO = "https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet"
APPROVED_OPTIONS = {
    "install_docfiles": "0", "install_srcfiles": "0", "autobackup": "0",
    "create_formats": "1", "desktop_integration": "0", "file_assocs": "0",
    "post_code": "1",
}
APPROVED_EXTRAS = {"backupdir", "generate_updmap", "sys_bin", "sys_info",
                   "sys_man", "w32_multi_user"}
TOOLS = ("kpsewhich", "lualatex", "latexmk", "biber", "makeindex", "makeglossaries",
         "tlmgr", "mktexlsr", "updmap-sys", "fmtutil-sys")
DIRS = ("bin", "bin/x86_64-linux", "texmf-config", "texmf-dist", "texmf-var",
        "tlpkg", "tlpkg/tlpobj")
GENERATED = (
    "install-tl.log", "tlpkg/texlive.profile", "texmf.cnf", "texmfcnf.lua",
    "release-texlive.txt",
    "texmf-dist/web2c/fmtutil.cnf", "texmf-dist/web2c/updmap.cfg",
    "texmf-var/tex/generic/config/language.dat",
    "texmf-var/tex/generic/config/language.def",
    "texmf-var/tex/generic/config/language.dat.lua",
)
FORMATS = ("lualatex.fmt", "pdflatex.fmt", "xelatex.fmt")
def fixture_profile(root):
    return {
        "selected_scheme": "scheme-full", "TEXDIR": str(root),
        "TEXMFLOCAL": str(root.parent / "texmf-local"),
        "TEXMFSYSCONFIG": str(root / "texmf-config"),
        "TEXMFSYSVAR": str(root / "texmf-var"), "TEXMFHOME": "~/texmf",
        "TEXMFCONFIG": "~/.texlive2026/texmf-config", "TEXMFVAR": "~/.texlive2026/texmf-var",
        "binary_x86_64-linux": "1", "instopt_adjustpath": "0", "instopt_adjustrepo": "0",
        "instopt_letter": "1", "instopt_portable": "0", "instopt_write18_restricted": "1",
        **{"tlpdbopt_" + k: val for k, val in APPROVED_OPTIONS.items()},
    }
INSTALL_PASS = "PASS: authenticated installation completed for release 2026; independent installed-tree verification pending"
RELEASE = "BIPP release policy: authenticated repository release 2026"
GATE = "BIPP installation gate: approved profile and destination validated"
# Actual RI-I07d capacity values, with a synthetic package closure below.
SIZE = "BIPP installation gate: selected installed bytes 5031833600"
ESTIMATE = "Selected installed-size estimate: 5031833600 bytes"
RESERVE = "Minimum additional reserve: 1024 MiB"
REQUIRED = "Required capacity (rounded plus reserve): 6105858048 bytes"
AVAILABLE = "Available capacity: 1406898700288 bytes"
FRESH = ("PASS: fresh destination /usr/local/texlive/2026; read-only observation; "
         "no installation authorized or attempted")
GATE_RECORDS = (SIZE, ESTIMATE, RESERVE, REQUIRED, AVAILABLE, FRESH, GATE)
COMPLETE = "BIPP installation completion: PASS"
STOP = "Not doing installation due to --no-installation, terminating here."
EXPECTED = {"alpha": "12", "collection-probe": "23", "texlive.infra.x86_64-linux": "34"}
DIGEST = hashlib.sha256(b"alpha\t12\ncollection-probe\t23\ntexlive.infra.x86_64-linux\t34\n").hexdigest()
assert DIGEST == v.sha(b"alpha\t12\ncollection-probe\t23\ntexlive.infra.x86_64-linux\t34\n")
TOOL_SCRIPT = r'''
#!/usr/bin/python3 -I
import os, pathlib, sys, time
from pathlib import Path
root = Path(ROOT)
case = Path(CASE)
work = Path(os.environ["HOME"]).parent
name = Path(sys.argv[0]).name
args = sys.argv[1:]
fault = FAULT
with (case / "calls").open("a") as f:
    f.write(name + " " + repr(args) + "\n")
assert os.environ["PATH"] == str(root / "bin/x86_64-linux") + ":/usr/bin:/bin"
assert os.environ["MKTEXFMT"] == "0"
assert os.environ["LC_ALL"] == "C"
assert "BIPP_UNTRUSTED_ENV" not in os.environ and "TEXINPUTS" not in os.environ
assert work.parent == case / "scratch"
assert os.geteuid() != 0
def put(path, data):
    Path(path).write_bytes(data)
if fault == "nonzero" and name == "lualatex":
    sys.exit(7)
if fault == "timeout" and name == "lualatex":
    time.sleep(30)
if fault == "output" and name == "lualatex":
    sys.stdout.buffer.write(b"x" * (5 * 1024**2)); sys.stdout.flush()
if fault == "lingering" and name == "lualatex":
    if os.fork() == 0:
        os.close(1); os.close(2); time.sleep(30); os._exit(0)
    sys.exit(0)
if fault == "signal" and name == "lualatex":
    time.sleep(30)
if name == "kpsewhich":
    if args[0].startswith("-var-value="):
        key = args[0].split("=")[1]
        values = {"TEXMFROOT": root, "TEXMFDIST": root / "texmf-dist",
                  "TEXMFLOCAL": root.parent / "texmf-local",
                  "TEXMFSYSVAR": root / "texmf-var", "TEXMFSYSCONFIG": root / "texmf-config",
                  "TEXMFHOME": Path(os.environ["HOME"]) / "texmf",
                  "TEXMFVAR": Path(os.environ["HOME"]) / ".texlive2026/texmf-var",
                  "TEXMFCONFIG": Path(os.environ["HOME"]) / ".texlive2026/texmf-config",
                  "shell_escape": "t" if fault == "bad-shell-escape" else "p"}
        answer = values[key]
        if fault == "bad-root" and key == "TEXMFROOT": answer = "/usr/share/texlive"
    elif args[-1] == "lualatex.fmt":
        # Model observed engine-specific Kpathsea behavior. Never let a fake
        # success mask the original missing-engine defect.
        if args != ["-engine=luahbtex", "-progname=lualatex", "-format=fmt", "lualatex.fmt"]:
            sys.exit(1)
        answer = root / "texmf-var/web2c/luahbtex/lualatex.fmt"
        if fault == "bad-format": answer = root / "texmf-dist/lualatex.fmt"
        if fault == "format-query-fail": sys.exit(1)
        if fault == "format-wrong-engine": answer = root / "texmf-var/web2c/luatex/other.fmt"
        if fault == "format-alias": answer = root / "texmf-var/web2c/format-alias"
        if fault == "format-foreign": answer = "/usr/share/texlive/lualatex.fmt"
        if fault == "format-noncanonical": answer = str(answer.parent) + "/./lualatex.fmt"
        if fault == "format-no-result": sys.exit(0)
        if fault == "format-multiple": print(answer)
    elif args[-1] == "pdftex.map":
        answer = root / "texmf-var/fonts/map/pdftex/updmap/pdftex.map"
        if fault == "bad-map": answer = root / "texmf-dist/fontspec.sty"
    else:
        answer = root / "texmf-dist" / args[-1]
        if fault == "host-package" and args[-1] == "fontspec.sty": answer = "/etc/passwd"
    print(answer)
elif name == "tlmgr":
    print("tlmgr revision 99999")
    print("tlmgr using installation:", root)
    print("TeX Live (https://tug.org/texlive) version", "2025" if fault == "wrong-tlmgr" else "2026")
elif name == "lualatex" and args == ["--version"]:
    print("LuaHBTeX, Version 1.99.0 (TeX Live " + ("2025" if fault == "wrong-lua" else "2026") + ")")
elif name in ("lualatex", "latexmk"):
    assert "-no-shell-escape" in args and "-halt-on-error" in args
    if name == "latexmk":
        assert "-norc" in args and "-lualatex" in args
        if fault == "latexmk-fail": sys.exit(3)
    stem = Path(args[-1]).stem
    put(stem + ".aux", b"\\newlabel{sec:probe}{{1}{1}}\n" if fault != "missing-aux" else b"no label\n")
    put(stem + ".log", b"There were undefined references\n" if fault == "unresolved" else b"Build complete\n")
    put(stem + ".fls", b"INPUT " + os.fsencode(root / "texmf-dist/fontspec.sty") + b"\n" +
        (b"INPUT /etc/passwd\n" if fault == "host-input" else b"INPUT " + os.fsencode(Path.cwd() / (stem + ".tex")) + b"\n"))
    if fault == "empty-recorder": put(stem + ".fls", b"OUTPUT file.pdf\n")
    if fault != "missing-pdf":
        put(stem + ".pdf", b"%PDF-1.7\n%%EOF\n" if fault != "bad-pdf" else b"not a pdf\n")
    if name == "lualatex":
        put("probe.idx", b"test\n"); put("probe.glo", b"test\n")
    if fault == "mutate-tree":
        (root / "texmf-dist/fontspec.sty").write_text("modified")
elif name == "biber":
    if fault == "biber-fail": sys.exit(4)
    put("probe.bbl", b"QualificationBibliography\n" if fault != "bad-bbl" else b"wrong\n")
elif name == "makeindex":
    if fault == "index-fail": sys.exit(5)
    put("probe.ind", b"QualificationIndex\n" if fault != "bad-ind" else b"wrong\n")
elif name == "makeglossaries":
    if fault == "glossary-fail": sys.exit(6)
    put("probe.gls", b"\\glossentry{probe}\n" if fault != "bad-gls" else b"wrong\n")
elif name == "pdftotext":
    if fault == "pdf-extract-fail": sys.exit(9)
    if fault == "wrong-pdf-content": print("unknown")
    elif args[-2].endswith("probe.pdf"):
        print("IndependentQualificationMarker QualificationBibliography QualificationIndex QualificationGlossary")
    else: print("AutomatedQualificationMarker")
    if fault != "bad-reference": print("Reference: 1.")
else:
    raise SystemExit("unexpected execution: " + name)
'''.lstrip()

class Fixture:
    def __init__(self, case, fault=""):
        self.case = case
        self.prefix = case / "texlive"
        self.root = self.prefix / "2026"
        self.evidence = case / "evidence"
        self.scratch = case / "scratch"
        self.policy = v.Policy(prefix=self.prefix, boundary=case, scratch=self.scratch,
                               owner=os.getuid(), pdf_text=case / "pdftotext",
                               timeout=2 if fault in ("timeout", "signal") else 15,
                               latexmk_timeout=15, fixture=True)
        for path in (self.evidence, self.scratch, self.prefix / "texmf-local",
                     *(self.root / path for path in DIRS)):
            path.mkdir(parents=True, exist_ok=True)
        self.options = dict(APPROVED_OPTIONS, location=REPO, backupdir="tlpkg/backups",
                            generate_updmap="0", sys_bin="/usr/local/bin",
                            sys_info="/usr/local/share/info", sys_man="/usr/local/man",
                            w32_multi_user="0")
        self.raw_records = {
            "alpha": ("name alpha\ncategory Package\nrevision 12\n"
                      "shortdesc Fixture record\nlongdesc Synthetic package\n"
                      "longdesc used to qualify independent parsing\n"
                      "containerchecksum " + "a" * 128 + "\n"
                      "runfiles size=1\n texmf-dist/biblatex.sty\n texmf-dist/fontspec.sty\n"
                      " texmf-dist/glossaries.sty\n texmf-dist/lmroman10-regular.otf\n"
                      " texmf-dist/zero-size\n texmf-dist/internal-link\n"),
            "collection-probe": ("name collection-probe\ncategory Collection\nrevision 23\n"
                                 "depend alpha\ndepend texlive.infra.x86_64-linux\n"),
            "texlive.infra.x86_64-linux": (
                "name texlive.infra.x86_64-linux\ncategory TLCore\nrevision 34\n"
                "binfiles arch=x86_64-linux size=1\n" +
                "".join(" bin/x86_64-linux/" + t + "\n" for t in sorted(TOOLS))),
            "scheme-full": ("name scheme-full\ncategory Scheme\nrevision 45\n"
                            "depend collection-probe\n"),
            "scheme-small": "name scheme-small\ncategory Scheme\nrevision 46\ndepend alpha\n",
            "00texlive.config": ("name 00texlive.config\ncategory TLCore\n"
                                 "depend minrelease/2016\ndepend release/2026\n"),
            "00texlive.installation": ("name 00texlive.installation\ncategory TLCore\n" +
                 "".join("depend opt_" + k + ":" + val + "\n"
                         for k, val in sorted(self.options.items())) +
                 "depend setting_available_architectures:x86_64-linux\n"),
        }
        self.db = self.root / "tlpkg/texlive.tlpdb"
        self.write_db()
        for n in EXPECTED:
            self.obj(n).write_text(self.raw_records[n])
        self.profile = self.root / "tlpkg/texlive.profile"
        profile = fixture_profile(self.root)
        profile.update({"tlpdbopt_" + k: val for k, val in self.options.items() if k in APPROVED_EXTRAS})
        self.profile.write_text("# generated fixture\n" +
                               "".join(k + " " + val + "\n" for k, val in sorted(profile.items())))
        for name in GENERATED:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            if p != self.profile:
                p.write_text("generated fixture\n")
        for path in ("texmf-dist/ls-R", "texmf-var/fonts/map/pdftex/updmap/pdftex.map"):
            self.file(path).parent.mkdir(parents=True, exist_ok=True)
            self.file(path).write_text("generated fixture\n")
        self.file("release-texlive.txt").write_text("TeX Live (https://tug.org/texlive) version 2026\n")
        for name in FORMATS:
            p = self.root / "texmf-var/web2c" / ("luahbtex" if name == "lualatex.fmt"
                 else "pdftex" if name == "pdflatex.fmt" else "xetex") / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("fixture format\n")
        for file in ("fontspec.sty", "biblatex.sty", "glossaries.sty", "lmroman10-regular.otf"):
            (self.root / "texmf-dist" / file).write_bytes(b"fixture")
        (self.root / "texmf-dist/zero-size").touch()
        (self.root / "texmf-dist/internal-link").symlink_to("fontspec.sty")
        script = TOOL_SCRIPT.replace("ROOT", repr(str(self.root)), 1).replace(
            "CASE", repr(str(case)), 1).replace("FAULT", repr(fault), 1)
        for p in [*(self.root / "bin/x86_64-linux" / t for t in TOOLS), self.policy.pdf_text]:
            p.write_text(script)
            p.chmod(0o755)
        # Model ordinary in-tree executable links and hard links.
        actual = self.root / "texmf-dist/tlmgr-real"
        (self.root / "bin/x86_64-linux/tlmgr").rename(actual)
        (self.root / "bin/x86_64-linux/tlmgr").symlink_to("../../texmf-dist/tlmgr-real")
        # Keep the stub dispatch tied to argv[0] (the symlink name).
        os.link(self.root / "texmf-dist/zero-size", self.root / "texmf-dist/hardlink")
        self.observation = case / "repository-observation.json"
        self.observation.write_text('{"checksum_sha256":"1111111111111111111111111111111111111111111111111111111111111111","expiration":0,"identity":{"database_sha512":"a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c","release":2026,"revision":81647,"signature_epoch":1797727783},"observed_epoch":1797727783,"repository":"https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet","schema":"bipp-texlive-repository-observation-v1","signature_age_seconds":0,"signature_sha256":"2222222222222222222222222222222222222222222222222222222222222222"}\n')
        self.log = self.evidence / "installation.log"
        self.status = self.evidence / "installation-status.json"
        self.log.write_text("Authenticating fixture\nUsing qualified frozen installer source\n536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74  install-tl-unx.tar.gz\n" + 'BIPP host repository observation: {"checksum_sha256":"1111111111111111111111111111111111111111111111111111111111111111","expiration":0,"identity":{"database_sha512":"a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c","release":2026,"revision":81647,"signature_epoch":1797727783},"observed_epoch":1797727783,"repository":"https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet","schema":"bipp-texlive-repository-observation-v1","signature_age_seconds":0,"signature_sha256":"2222222222222222222222222222222222222222222222222222222222222222"}\nBIPP repository policy: authorized authenticated 2026 database; revision 81647; SHA-512 a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c; signature epoch 1797727783\n' + RELEASE + "\n" +
            "".join("BIPP expected package: " + n + "\t" + r + "\n" for n, r in EXPECTED.items()) +
            "BIPP installation completion: selected 3 packages; SHA-256 " + DIGEST + "\n" +
            "\n".join(GATE_RECORDS) + "\nOrdinary installer output\n" +
            "BIPP installation completion: reconciled 3 packages; SHA-256 " + DIGEST + "\n" +
            COMPLETE + "\nVerified installation completion evidence: 3 packages; SHA-256 " +
            DIGEST + "\n" + INSTALL_PASS + "\n")
        self.meta = {"schema": "bipp-texlive-installation-evidence-v1",
                     "bootstrap_baseline": "0f96617bf398b1d16a62b5c0b467354946a7db66",
                     "bootstrap_sha256": "1dc81f417baf970d037cbdcc80321433b8cc341cb2e48bf8cf91802406ce130e",
                     "mode": "--install", "year": "2026", "exit_status": 0,
                     "repository": REPO}
        self.sync_log()
    def sync_log(self):
        self.meta["log_sha256"] = v.sha(self.log.read_bytes())
        self.status.write_text(json.dumps(self.meta) + "\n")
    def log_replace(self, old, new):
        old_data = self.log.read_text()
        assert old in old_data
        self.log.write_text(old_data.replace(old, new, 1))
        self.sync_log()
    def meta_change(self, key, value):
        self.meta[key] = value
        self.status.write_text(json.dumps(self.meta) + "\n")
    def obj(self, n):
        return self.root / "tlpkg/tlpobj" / (n + ".tlpobj")
    def write_db(self):
        self.db.write_text("".join(self.raw_records[n] + "\n" for n in sorted(self.raw_records)))
    def replace(self, name, old, new, obj=True):
        assert old in self.raw_records[name]
        self.raw_records[name] = self.raw_records[name].replace(old, new, 1)
        self.write_db()
        if obj and self.obj(name).exists():
            self.obj(name).write_text(self.raw_records[name])
    def profile_replace(self, old, new):
        s = self.profile.read_text()
        assert old in s
        self.profile.write_text(s.replace(old, new, 1))
    def file(self, name):
        return self.root / name

count = 0
failures = 0

def check(condition, message):
    if not condition:
        raise AssertionError(message)

def test(label, mutate=None, *, fault="", error=None, functional=False, positive=False, markers=(), result_check=None):
    global count, failures
    count += 1
    with tempfile.TemporaryDirectory(prefix="bipp-iv-case.", dir=workspace) as name:
        f = Fixture(Path(name), fault)
        if mutate:
            mutate(f)
        out = io.StringIO()
        result = None
        try:
            with contextlib.redirect_stdout(out):
                v.verify(f.policy, f.evidence)
        except (v.Invalid, OSError, ValueError, subprocess.SubprocessError) as exc:
            result = str(exc)
        try:
            if positive:
                check(result is None and v.PASS in out.getvalue(), "positive control failed: " + repr(result))
                for marker in markers:
                    check(marker in out.getvalue().splitlines(), "missing exception evidence: " + marker)
                calls = (f.case / "calls").read_text()
                for tool in ("kpsewhich", "lualatex", "tlmgr", "latexmk", "biber", "makeindex", "makeglossaries", "pdftotext"):
                    check(tool + " " in calls, "functional coverage missing: " + tool)
            else:
                check(result is not None and error in result, "wrong failure: " + repr(result))
                check(v.PASS not in out.getvalue(), "false success marker")
                if not functional:
                    check(not (f.case / "calls").exists(), "functional executable ran before structural pass")
            if result_check is not None:
                result_check(f, result)
            check(not list(f.scratch.iterdir()), "private functional directory leaked")
            check(f.prefix.is_dir(), "installed destination removed")
            print(f"ok {count} - {label}", flush=True)
        except Exception as exc:
            failures += 1
            print(f"not ok {count} - {label}\n# {exc}\n# {out.getvalue()}", flush=True)

def delete_record(f, n):
    del f.raw_records[n]
    f.write_db()

def add_record(f, n, category="Package", depends=""):
    f.raw_records[n] = f"name {n}\ncategory {category}\nrevision 1\n{depends}"
    f.write_db()

def symlink(p, target):
    p.unlink()
    p.symlink_to(target)

def fifo(p):
    p.unlink()
    os.mkfifo(p)

def malformed(f, raw):
    f.db.write_bytes(raw)

def run_cases():
    test("IV-01.01: complete original evidence and full functional fixture", positive=True)
    for key, val in (("exit_status", 1), ("exit_status", True), ("mode", "--installation-preflight-only"),
                     ("year", "2025"), ("bootstrap_baseline", "0"*40), ("bootstrap_sha256", "0"*64),
                     ("schema", "wrong")):
        test("IV-01: reject status " + key + "=" + str(val), lambda f,k=key,x=val: f.meta_change(k,x),
             error="invalid evidence status")
    # RI-DD-39: the old pair and either mixed pair must be refused.
    # Keep independent literal identities rather than deriving them from v.
    for diagnostic, prior_baseline, prior_sha, error in (
        ("historical pair", True, True, "bootstrap_baseline"),
        ("historical baseline/current digest", True, False, "bootstrap_baseline"),
        ("current baseline/historical digest", False, True, "bootstrap_sha256"),
    ):
        def prior_identity(f, pb=prior_baseline, ps=prior_sha):
            if pb:
                f.meta_change("bootstrap_baseline", "9d40d066e061140616375c3a8a4b21ea9a17bc4e")
            if ps:
                f.meta_change("bootstrap_sha256", "61aaa43515f129702bbe6bded9f633a5e2ecce2d2e25aea0d025d58ad95d62a8")
        test("IV-01 RI-DD-39: reject " + diagnostic, prior_identity,
             error="invalid evidence status: " + error)
    test("IV-01: reject incoherent log digest", lambda f:f.meta_change("log_sha256", "0"*64), error="digest mismatch")
    test("IV-01: reject extra status field", lambda f:f.meta_change("success", True), error="unexpected evidence status fields")
    test("IV-01: reject duplicate JSON key", lambda f:f.status.write_text(f.status.read_text().replace(
        '"exit_status": 0', '"exit_status": 1, "exit_status": 0')), error="duplicate JSON key")
    for repo in ("http://fixture.invalid/tlnet", "https://user@fixture.invalid/tlnet", "https://fixture.invalid/../tlnet",
                 "https://fixture.invalid/tlnet/"):
        test("IV-01: reject repository " + repo, lambda f,r=repo:f.meta_change("repository",r), error="invalid evidence repository")
    for old,new,err in (
        (RELEASE, "", "expected package record"),
        (RELEASE, RELEASE+"\n"+RELEASE, "invalid release evidence"),
        (RELEASE, RELEASE.replace("2026","2027"), "invalid release evidence"),
        ("alpha\t12", "alpha\t012", "expected package record"),
        ("alpha\t12", "alpha\t0", "expected package record"),
        ("alpha\t12", "alpha\t12x", "expected package record"),
        ("alpha\t12", "00texlive.config\t12", "expected package record"),
        ("alpha\t12", "a/b\t12", "expected package record"),
        ("alpha\t12", "zeta\t12", "expected package record"),
        ("collection-probe\t23", "alpha\t12", "expected package record"),
        ("selected 3 packages", "selected 2 packages", "selected digest/count mismatch"),
        ("selected 3 packages; SHA-256 "+DIGEST, "selected 3 packages; SHA-256 "+"0"*64, "selected digest/count mismatch"),
        (GATE, "", "reconciled digest/count mismatch"),
        (GATE, GATE+"\n"+GATE, "invalid installation gate"),
        (GATE, "BIPP installation gate: wrong", "invalid installation gate"),
        ("reconciled 3 packages", "reconciled 4 packages", "reconciled digest/count mismatch"),
        (COMPLETE, "", "invalid supervisor evidence"),
        (COMPLETE, COMPLETE+"\n"+COMPLETE, "invalid installer completion order"),
        (COMPLETE, STOP, "failure or non-installation evidence"),
        ("Verified installation completion evidence: 3", "Verified installation completion evidence: 4", "invalid supervisor evidence"),
        (INSTALL_PASS, "", "incomplete installation evidence"),
        (INSTALL_PASS, INSTALL_PASS+"\n"+INSTALL_PASS, "invalid bootstrap completion marker"),
        (INSTALL_PASS, INSTALL_PASS+"\nERROR: cleanup failed", "failure or non-installation evidence"),
        (INSTALL_PASS, INSTALL_PASS+"\nextra output", "unexpected output after bootstrap completion"),
        (INSTALL_PASS, "PASS: authenticated installation preflight completed for release 2026; no installation authorized or attempted", "invalid bootstrap completion marker"),
    ):
        test("IV-01: " + err + " (" + old[:49] + ")", lambda f,o=old,n=new:f.log_replace(o,n), error=err)
    # RI-I07c corrective qualification: the actual gate contract was absent
    # from the original synthetic transcript. Preserve all original cases.
    for i, record in enumerate(GATE_RECORDS[:-1]):
        successor = GATE_RECORDS[i+1]
        # Missing, repeated, and reversed adjacent records cannot advance
        # the parser. Every record is mandatory, not a tolerated diagnostic.
        for label, old, new, diagnostic in (
            ("missing", record + "\n", "", "invalid"),
            ("duplicate", record, record+"\n"+record, "invalid"),
            ("out of order", record+"\n"+successor, successor+"\n"+record, "invalid"),
        ):
            test("IV-GATE: " + label + " " + record.split(":")[0],
                 lambda f,o=old,n=new:f.log_replace(o,n), error=diagnostic)
    for old, new, diagnostic in (
        (SIZE, SIZE.replace("5031833600","0"), "invalid installation capacity record"),
        (SIZE, SIZE.replace("5031833600","05031833600"), "invalid installation capacity record"),
        (SIZE, SIZE.replace("5031833600","+5031833600"), "invalid installation capacity record"),
        (SIZE, SIZE.replace("5031833600","-1"), "invalid installation capacity record"),
        (SIZE, SIZE.replace("5031833600","5.031"), "invalid installation capacity record"),
        (SIZE, SIZE.replace("5031833600","５０３１８３３６００"), "invalid installation capacity record"),
        (SIZE, SIZE+" bytes", "invalid installation capacity record"),
        (SIZE, SIZE.replace("5031833600","9223372036854775807"), "exceeds supported range"),
        (SIZE, SIZE.replace("5031833600","9"*20), "invalid installation capacity record"),
        (ESTIMATE, ESTIMATE.replace("5031833600","5031833601"), "estimate mismatch"),
        (ESTIMATE, ESTIMATE.replace(" bytes",""), "invalid installation capacity record"),
        (RESERVE, RESERVE.replace("1024","1023"), "invalid installation capacity reserve"),
        (RESERVE, RESERVE.replace("1024","01024"), "invalid installation capacity reserve"),
        (RESERVE, RESERVE.replace("MiB","MB"), "invalid installation capacity reserve"),
        (REQUIRED, REQUIRED.replace("6105858048","6104809472"), "required bytes mismatch"),
        (REQUIRED, REQUIRED.replace("6105858048","6106906624"), "required bytes mismatch"),
        (REQUIRED, REQUIRED.replace("6105858048","9223372036854775808"), "exceeds supported range"),
        (AVAILABLE, AVAILABLE.replace("1406898700288","6105858047"), "installation capacity insufficient"),
        (AVAILABLE, AVAILABLE.replace("1406898700288","0"), "invalid installation capacity record"),
        (AVAILABLE, AVAILABLE.replace("1406898700288","9223372036854775808"), "exceeds supported range"),
        (FRESH, FRESH.replace("/2026","/2025"), "invalid fresh destination evidence"),
        (FRESH, FRESH.replace("no installation authorized","installation authorized"), "invalid fresh destination evidence"),
        (GATE, "BIPP installation gate: unexplained record\n"+GATE, "invalid installation gate"),
        (GATE, GATE+"\n"+SIZE, "invalid installation capacity order"),
        (GATE, GATE+"\n"+ESTIMATE, "invalid installation capacity order"),
        (GATE, GATE+"\n"+RESERVE, "invalid installation capacity reserve"),
        (GATE, GATE+"\n"+REQUIRED, "invalid installation capacity order"),
        (GATE, GATE+"\n"+AVAILABLE, "invalid installation capacity order"),
        (GATE, GATE+"\n"+FRESH, "invalid fresh destination evidence"),
        (INSTALL_PASS, INSTALL_PASS+"\n"+SIZE, "invalid installation capacity order"),
    ):
        test("IV-GATE: " + diagnostic + " (" + new[:55] + ")",
             lambda f,o=old,n=new:f.log_replace(o,n), error=diagnostic)
    test("IV-GATE: exact required capacity is sufficient",
         lambda f:f.log_replace(AVAILABLE, "Available capacity: 6105858048 bytes"), positive=True)
    # Boundary case: one byte over one MiB must round up to two MiB.
    def rounding_fixture(f, wrong=False):
        f.log_replace(SIZE, "BIPP installation gate: selected installed bytes 1048577")
        f.log_replace(ESTIMATE, "Selected installed-size estimate: 1048577 bytes")
        f.log_replace(REQUIRED, "Required capacity (rounded plus reserve): " +
                      str((1025 if wrong else 1026)*1024**2) + " bytes")
    test("IV-GATE: exact ceiling rounding", rounding_fixture, positive=True)
    test("IV-GATE: reject truncating fractional MiB", lambda f:rounding_fixture(f,True),
         error="required bytes mismatch")
    test("IV-GATE: unrelated progress logging between valid records",
         lambda f:f.log_replace(SIZE, SIZE+"\nordinary progress message"), positive=True)
    test("IV-GATE: legacy incomplete gate transcript rejected",
         lambda f:f.log_replace("\n".join(GATE_RECORDS[:-1])+"\n", ""),
         error="invalid installation gate")
    test("IV-01: reject unterminated transcript", lambda f:(f.log.write_bytes(f.log.read_bytes()[:-1]),f.sync_log()),
         error="unterminated installation transcript")
    test("IV-01: reject symlink evidence log", lambda f:symlink(f.log, "/etc/passwd"), error="Too many levels")
    test("IV-01: reject FIFO evidence", lambda f:fifo(f.status), error="invalid regular file")
    test("IV-01: reject writable evidence ancestry",lambda f:f.evidence.chmod(0o777),error="group/other writable")
    test("IV-01: reject writable status", lambda f:f.status.chmod(0o666), error="group/other writable")
    for name, old, new, err in (
        ("alpha", "revision 12\n", "revision 12\nrevision 12\n", "duplicate database directive"),
        ("alpha", "name alpha\n", "name alpha\nname alpha\n", "duplicate database directive"),
        ("alpha", "category Package\n", "category Package\ncategory Package\n", "duplicate database directive"),
        ("alpha", "category Package\n", "category Unknown\n", "invalid package identity/category"),
        ("alpha", "revision 12\n", "revision 0\n", "invalid package revision"),
        ("alpha", "revision 12\n", "", "invalid package revision"),
        ("alpha", "revision 12\n", "revision +12\n", "invalid package revision"),
        ("alpha", "revision 12\n", "revision 12\nunknown value\n", "unknown database directive"),
        ("alpha", "revision 12\n", "revision 12\nrelocated 1\n", "unresolved installed relocation"),
        ("alpha", "runfiles size=1", "runfiles size=x", "invalid runfiles descriptor"),
        ("alpha", " texmf-dist/zero-size\n", " texmf-dist/zero-size\n texmf-dist/zero-size\n", "duplicate file-list entry"),
        ("alpha", " texmf-dist/zero-size\n", " /etc/passwd\n", "unsafe installed relative path"),
        ("alpha", " texmf-dist/zero-size\n", " texmf-dist/../passwd\n", "unsafe installed relative path"),
        ("alpha", " texmf-dist/zero-size\n", " texmf-dist//file\n", "unsafe installed relative path"),
        ("alpha", " texmf-dist/zero-size\n", " RELOC/file\n", "unsafe installed relative path"),
        ("alpha", " texmf-dist/zero-size\n", "srcfiles size=1\n texmf-dist/file\n", "unapproved source/documentation"),
        ("alpha", " texmf-dist/zero-size\n", "docfiles size=1\n texmf-dist/file\n", "unapproved source/documentation"),
        ("texlive.infra.x86_64-linux", "arch=x86_64-linux", "arch=aarch64-linux", "unapproved binary architecture"),
        ("alpha", "containerchecksum "+"a"*128, "containerchecksum "+"a"*64, "invalid container metadata"),
    ):
        test("IV-02: " + err + " (" + old[:30].strip() + ")", lambda f,n=name,o=old,x=new:f.replace(n,o,x), error=err)
    test("IV-02: reject duplicate database record", lambda f:f.db.write_bytes(f.db.read_bytes()+f.raw_records["alpha"].encode()+b"\n"),
         error="duplicate installed package")
    test("IV-02: reject truncated database", lambda f:f.db.write_bytes(f.db.read_bytes()[:-1]), error="truncated installed database")
    test("IV-02: reject CRLF database", lambda f:f.db.write_bytes(f.db.read_bytes().replace(b"\n",b"\r\n")), error="invalid database record bytes")
    test("IV-02: reject NUL database", lambda f:f.db.write_bytes(f.db.read_bytes().replace(b"Fixture",b"\0Fixture")), error="invalid database record bytes")
    test("IV-03: missing selected package", lambda f:delete_record(f,"alpha"), error="missing or revision-mismatched package")
    test("IV-03: wrong selected revision", lambda f:f.replace("alpha","revision 12","revision 13"), error="missing or revision-mismatched package")
    test("IV-03: unexpected package", lambda f:add_record(f,"extra"), error="unexpected payload or invalid scheme")
    test("IV-03: missing per-package record", lambda f:f.obj("alpha").unlink(), error="missing selected package record files")
    test("IV-03: changed per-package revision", lambda f:f.obj("alpha").write_text(f.raw_records["alpha"].replace("revision 12","revision 13")), error="record/database mismatch")
    test("IV-03: extra per-package record", lambda f:(f.root/"tlpkg/tlpobj/extra.tlpobj").write_text("name extra\n"), error="unexpected package record file")
    test("IV-03: per-package file-list discrepancy", lambda f:f.obj("alpha").write_text(f.raw_records["alpha"].replace(" texmf-dist/zero-size\n","")), error="record/database mismatch")
    for name in ("00texlive.config","00texlive.installation"):
        test("IV-04: missing "+name, lambda f,n=name:delete_record(f,n), error="missing administrative record")
    for name,old,new,err in (
        ("00texlive.config","release/2026","release/2025","invalid installed release"),
        ("00texlive.config","minrelease/2016","minrelease/2016x","invalid installed release"),
        ("00texlive.config","minrelease/2016","minrelease/2027","invalid installed minimum release"),
        ("00texlive.config","minrelease/2016","release/2026","invalid installed release"),
        ("00texlive.config","category TLCore","category Package","invalid installed release"),
        ("00texlive.config","category TLCore\n","category TLCore\nrevision 1\n","invalid administrative record"),
        ("00texlive.installation","setting_available_architectures:x86_64-linux","setting_available_architectures:x86_64-linux aarch64-linux","wrong installed architecture"),
        ("00texlive.installation","opt_install_docfiles:0","opt_install_docfiles:1","wrong database option"),
        ("00texlive.installation","opt_install_srcfiles:0","opt_install_srcfiles:1","wrong database option"),
        ("00texlive.installation","opt_create_formats:1","opt_create_formats:0","wrong database option"),
        ("00texlive.installation","opt_post_code:1","opt_post_code:0","wrong database option"),
        ("00texlive.installation","opt_location:"+REPO,"opt_location:https://other.invalid/tlnet","persisted repository mismatch"),
        ("00texlive.installation","opt_autobackup:0","opt_autobackup:0\ndepend opt_autobackup:0","duplicate installation setting"),
        ("00texlive.installation","opt_autobackup:0","opt_autobackup:0\ndepend opt_unknown:1","unknown installed administrative setting"),
        ("scheme-small","depend alpha","depend absent","uncovered or cyclic"),
        ("scheme-small","depend alpha","depend scheme-small","uncovered or cyclic"),
        ("scheme-small","depend alpha","depend alpha\nexecute foo","unexpected payload or invalid scheme"),
        ("scheme-small","depend alpha","depend alpha\nrunfiles size=1\n texmf-dist/zero-size","unexpected payload or invalid scheme"),
        ("scheme-small","category Scheme","category Package","unexpected payload or invalid scheme"),
    ):
        test("IV-04: "+err+" ("+old[:42]+")",lambda f,n=name,o=old,x=new:f.replace(n,o,x),error=err)
    test("IV-04: missing selected full scheme",lambda f:delete_record(f,"scheme-full"),error="missing approved full-scheme")
    test("IV-04: additional fileless fully covered scheme",lambda f:add_record(f,"scheme-other","Scheme","depend scheme-small\n"),positive=True)
    for d in ("texmf-config","texmf-var","texmf-dist","bin/x86_64-linux","tlpkg/tlpobj"):
        test("IV-05: missing required directory "+d,lambda f,d=d:f.file(d).rename(f.case/"moved"),error=(
            "No such file" if d != "texmf-dist" else "No such file"))
    test("IV-05: reject extra architecture",lambda f:f.file("bin/aarch64-linux").mkdir(),error="unexpected installed binary architecture")
    test("IV-05: reject extra release",lambda f:(f.prefix/"2027").mkdir(),error="unexpected top-level")
    test("IV-05: reject group-writable directory",lambda f:f.file("texmf-dist").chmod(0o775),error="group/other writable")
    test("IV-05: reject world-writable file",lambda f:f.file("texmf-dist/fontspec.sty").chmod(0o666),error="group/other writable")
    test("IV-05: reject set-id binary",lambda f:f.file("bin/x86_64-linux/lualatex").chmod(0o4755),error="set-id installed file")
    test("IV-05: reject wrong trusted owner",lambda f:setattr(f,"policy",dataclasses.replace(f.policy,owner=0)),error="wrong owner")
    test("IV-06: missing payload",lambda f:f.file("texmf-dist/biblatex.sty").unlink(),error="No such file")
    test("IV-06: escaping absolute symlink",lambda f:symlink(f.file("texmf-dist/internal-link"),"/etc/passwd"),error="absolute symlink escapes")
    test("IV-06: escaping relative symlink",lambda f:symlink(f.file("texmf-dist/internal-link"),"../../../evidence/installation.log"),error="symlink escapes")
    test("IV-06: dangling symlink",lambda f:symlink(f.file("texmf-dist/internal-link"),"missing"),error="No such file")
    test("IV-06: cyclic symlink",lambda f:symlink(f.file("texmf-dist/internal-link"),"internal-link"),error="cyclic/excessive")
    test("IV-06: outside hard link",lambda f:os.link(f.file("texmf-dist/zero-size"),f.case/"outside"),error="hard links outside")
    test("IV-06: FIFO installed payload",lambda f:fifo(f.file("texmf-dist/biblatex.sty")),error="special installed file")
    test("IV-06: database symlink",lambda f:(f.db.rename(f.file("tlpkg/otherdb")),f.db.symlink_to("otherdb")),error="Too many levels")
    test("IV-06: nonexecutable installed tool",lambda f:f.file("bin/x86_64-linux/biber").chmod(0o644),error="nonexecutable required tool")
    test("IV-06: internal absolute symlink supported",lambda f:symlink(f.file("texmf-dist/internal-link"),str(f.file("texmf-dist/fontspec.sty"))),positive=True)
    test("IV-06: temporary installation directory remains",lambda f:f.file("temp").mkdir(),error="residual installation artifact")
    test("IV-06: temporary database remains",lambda f:f.file("tlpkg/texlive.tlpdb.tmp").touch(),error="residual installation artifact")
    for key in ("selected_scheme","TEXDIR","TEXMFLOCAL","TEXMFSYSVAR","TEXMFSYSCONFIG","TEXMFHOME","TEXMFCONFIG","TEXMFVAR",
                "binary_x86_64-linux","instopt_adjustpath","instopt_adjustrepo","instopt_portable","instopt_letter","instopt_write18_restricted",
                *("tlpdbopt_"+k for k in APPROVED_OPTIONS)):
        test("IV-07: persisted profile mismatch "+key,lambda f,k=key:f.profile_replace(k+" "+fixture_profile(f.root)[k],k+" bad"),
             error="persisted profile mismatch")
    test("IV-07: duplicate profile option",lambda f:f.profile_replace("selected_scheme scheme-full","selected_scheme scheme-full\nselected_scheme scheme-full"),
         error="duplicate persisted profile")
    test("IV-07: unexpected profile setting",lambda f:f.profile_replace("selected_scheme scheme-full","selected_scheme scheme-full\nbinary_aarch64-linux 1"),
         error="unexpected persisted profile")
    test("IV-07: profile/database extra-option conflict",lambda f:f.profile_replace("tlpdbopt_backupdir tlpkg/backups","tlpdbopt_backupdir other"),
         error="unexpected persisted profile setting")
    for file in GENERATED:
        if file == "tlpkg/texlive.profile":
            continue
        test("IV-07: required generated file empty "+file,lambda f,p=file:f.file(p).write_bytes(b""),error="missing/empty/unreadable")
    test("IV-07: missing generated map",lambda f:f.file("texmf-var/fonts/map/pdftex/updmap/pdftex.map").unlink(),error="No such file")
    test("IV-07: missing generated filename index",lambda f:f.file("texmf-dist/ls-R").unlink(),error="No such file")
    test("IV-07: wrong release file",lambda f:f.file("release-texlive.txt").write_text("TeX Live (https://tug.org/texlive) version 2025\n"),error="invalid installed release file")
    test("IV-07: missing generated lualatex format",lambda f:f.file("texmf-var/web2c/luahbtex/lualatex.fmt").unlink(),error="missing or ambiguous generated format")
    test("IV-07: duplicate generated lualatex format",lambda f:f.file("texmf-var/web2c/pdftex/lualatex.fmt").write_bytes(b"duplicate"),error="missing or ambiguous generated format")
    for fault,err in (("bad-root","effective TeX path mismatch"),("bad-format","No such file"),("host-package","host package/format resolution"),
                     ("bad-shell-escape","unexpected effective shell-escape"),("bad-map","font map resolved outside"),("wrong-lua","wrong LuaLaTeX release"),("wrong-tlmgr","wrong tlmgr installation"),
                     ("bad-bbl","missing expected generated content"),("bad-ind","missing expected generated content"),
                     ("bad-gls","missing expected generated content"),("unresolved","unresolved multipass build"),
                     ("missing-aux","missing cross-reference data"),("missing-pdf","No such file"),("bad-pdf","invalid PDF envelope"),
                     ("host-input","unapproved TeX recorder input"),("empty-recorder","incomplete TeX recorder input evidence"),("wrong-pdf-content","missing expected PDF text"),("bad-reference","missing resolved PDF cross-reference"),
                     ("mutate-tree","installed tree changed")):
        test("IV-08: "+fault,fault=fault,error=err,functional=True)
    for fault,err in (("nonzero","functional command failed (7)"),("timeout","functional timeout"),("output","functional output limit"),
                     ("lingering","functional command left a process group"),("latexmk-fail","functional command failed (3)"),
                     ("biber-fail","functional command failed (4)"),("index-fail","functional command failed (5)"),
                     ("glossary-fail","functional command failed (6)"),("pdf-extract-fail","functional command failed (9)")):
        test("IV-09: "+fault,fault=fault,error=err,functional=True)
    for sig in (signal.SIGINT,signal.SIGTERM):
        def interrupt_fixture(f,sig=sig):
            def send():
                end = time.monotonic()+8
                while time.monotonic()<end:
                    if (f.case/"calls").exists() and "lualatex " in (f.case/"calls").read_text():
                        os.kill(os.getpid(),sig)
                        return
                    time.sleep(.02)
            t = threading.Thread(target=send,daemon=True)
            t.start()
        test("IV-09: interruption "+sig.name,interrupt_fixture,fault="signal",
             error="interrupted by signal",functional=True)
        v._INTERRUPTED = None
    test("IV-10: final complete fixture; exact private cleanup",positive=True)

# The following independent fixture additions model the two exact upstream
# observations. Constants are deliberately independent of the verifier.
ALIAS = "bin/x86_64-linux/man"
TARGET = "texmf-dist/doc/man"
LINK = "../../texmf-dist/doc/man"
OWNER = "texlive-scripts.x86_64-linux"
ALIAS_MARKER = ("Accepted optional manual-page alias: " + ALIAS + " -> " + LINK +
                "; recorded owner " + OWNER + "; documentation excluded; target absent")
RELOC_MARKER = "Accepted supplemental scheme relocation metadata: "
OBSERVED_SCHEMES = ("scheme-basic", "scheme-context", "scheme-full", "scheme-gust",
                    "scheme-infraonly", "scheme-medium", "scheme-minimal",
                    "scheme-small", "scheme-tetex")


def select_extra(f, name):
    # Synthetic transcript reconciles the original test packages plus name.
    expected = dict(EXPECTED, **{name: "45" if name == "scheme-full" else "1"})
    old_manifest = "".join("BIPP expected package: " + n + "\t" + r + "\n"
                           for n, r in EXPECTED.items())
    new_manifest = "".join("BIPP expected package: " + n + "\t" + r + "\n"
                           for n, r in sorted(expected.items()))
    digest = hashlib.sha256("".join(n + "\t" + r + "\n"
                                    for n, r in sorted(expected.items())).encode()).hexdigest()
    log = f.log.read_text()
    assert log.count(old_manifest) == 1
    log = log.replace(old_manifest, new_manifest).replace("3 packages", "4 packages").replace(DIGEST, digest)
    f.log.write_text(log)
    f.sync_log()


def link_only(f):
    f.file("texmf-dist/doc").mkdir()
    f.file(ALIAS).symlink_to(LINK)


def manual(f, selected=True):
    link_only(f)
    f.raw_records[OWNER] = ("name " + OWNER + "\ncategory TLCore\nrevision 1\n"
                            "binfiles arch=x86_64-linux size=0\n " + ALIAS + "\n")
    f.write_db()
    f.obj(OWNER).write_text(f.raw_records[OWNER])
    if selected:
        select_extra(f, OWNER)


def marked_scheme(f, name="scheme-small"):
    f.replace(name, "category Scheme\n", "category Scheme\nrelocated 1\n")


def all_marked(f):
    for name in OBSERVED_SCHEMES:
        if name not in f.raw_records:
            add_record(f, name, "Scheme", "depend alpha\n")
        marked_scheme(f, name)


def with_manual(f, fn):
    manual(f)
    fn(f)


def with_scheme(f, fn):
    marked_scheme(f)
    fn(f)


def add_path(f, name, item):
    old = f.raw_records[name]
    f.replace(name, old, old + " " + item + "\n")


def wrong_owner(f):
    link_only(f)
    add_path(f, "texlive.infra.x86_64-linux", ALIAS)


def owner_wrong_section(f):
    manual(f)
    f.replace(OWNER, "binfiles arch=x86_64-linux size=0", "runfiles size=0")


def alias_target_parent_link(f):
    manual(f)
    f.file("texmf-dist/doc").rename(f.file("texmf-dist/alternate-doc"))
    f.file("texmf-dist/doc").symlink_to("alternate-doc")


def alias_target_link(f):
    manual(f)
    f.file(TARGET).symlink_to("not-present")


def marker_selected(f):
    marked_scheme(f, "scheme-full")
    f.obj("scheme-full").write_text(f.raw_records["scheme-full"])
    select_extra(f, "scheme-full")


def supplemental_cases():
    test("DD40: exact optional manual alias and selected owner",
         manual, positive=True, markers=(ALIAS_MARKER,))
    test("DD40+41: exact manual alias and all nine observed supplemental schemes",
         lambda f: (manual(f), all_marked(f)), positive=True,
         markers=(ALIAS_MARKER, *(RELOC_MARKER+n for n in OBSERVED_SCHEMES)))
    test("DD40: unrecorded alias refused", link_only, error="manual alias has incorrect recorded package ownership")
    test("DD40: wrong selected owner", wrong_owner, error="manual alias has incorrect recorded package ownership")
    test("DD40: owner must be selected", lambda f:manual(f, False), error="unexpected payload or invalid scheme")
    test("DD40: owner must record binary payload", owner_wrong_section, error="manual alias has incorrect recorded package ownership")
    test("DD40: duplicate owner in another record", lambda f:with_manual(f, lambda f:add_path(f,"alpha",ALIAS)),
         error="manual alias has incorrect recorded package ownership")
    test("DD40: duplicate alias in another section of same record",
         lambda f:with_manual(f, lambda f:add_path(f,OWNER,ALIAS)), error="invalid/duplicate file-list entry")
    test("DD40: duplicate alias across run and binary sections",
         lambda f:with_manual(f,lambda f:f.replace(OWNER,f.raw_records[OWNER],f.raw_records[OWNER]+"runfiles size=0\n "+ALIAS+"\n")),
         error="manual alias has incorrect recorded package ownership")
    test("DD40: missing owner object",lambda f:with_manual(f,lambda f:f.obj(OWNER).unlink()),
         error="missing selected package record files")
    test("DD40: owner object differs",lambda f:with_manual(f,lambda f:f.obj(OWNER).write_text(f.raw_records[OWNER].replace(ALIAS,"bin/x86_64-linux/other"))),
         error="package record/database mismatch")
    test("DD40: documented target recorded as payload",
         lambda f:with_manual(f,lambda f:add_path(f,"alpha",TARGET)), error="required target or descendant payload")
    test("DD40: target descendant required",
         lambda f:with_manual(f,lambda f:add_path(f,"alpha",TARGET+"/man1/example.1")), error="required target or descendant payload")
    test("DD40: alias descendant required",
         lambda f:with_manual(f,lambda f:add_path(f,"alpha",ALIAS+"/man1/example.1")), error="required target or descendant payload")
    test("DD40: database enables documentation",lambda f:with_manual(f,lambda f:f.replace("00texlive.installation","opt_install_docfiles:0","opt_install_docfiles:1")),
         error="wrong database option")
    test("DD40: profile enables documentation",lambda f:with_manual(f,lambda f:f.profile_replace("tlpdbopt_install_docfiles 0","tlpdbopt_install_docfiles 1")),
         error="persisted profile mismatch")
    for label, target, err in (
        ("wrong target", "../../texmf-dist/doc/info", "No such file"),
        ("different spelling same target", "../../texmf-dist/doc/./man", "No such file"),
        ("absolute escaping target", "/etc/not-present", "absolute symlink escapes"),
        ("cycle", "man", "cyclic/excessive"),
    ):
        test("DD40: "+label, lambda f,t=target:with_manual(f,lambda f:symlink(f.file(ALIAS),t)),error=err)
    test("DD40: absolute in-prefix target is not the exact relative alias",
         lambda f:with_manual(f,lambda f:symlink(f.file(ALIAS),str(f.file(TARGET)))),error="No such file")
    test("DD40: unrelated dangling link remains prohibited",
         lambda f:with_manual(f,lambda f:f.file("texmf-dist/extra-link").symlink_to("missing")),error="No such file")
    test("DD40: another link through missing manual alias remains prohibited",
         lambda f:with_manual(f,lambda f:f.file("bin/x86_64-linux/other").symlink_to("man")),error="No such file")
    test("DD40: missing alias remains a missing payload",
         lambda f:with_manual(f,lambda f:f.file(ALIAS).unlink()),error="No such file")
    test("DD40: target parent missing",
         lambda f:with_manual(f,lambda f:f.file("texmf-dist/doc").rmdir()),error="No such file")
    test("DD40: target parent symlink",alias_target_parent_link,error="No such file")
    test("DD40: dangling target is not absent",alias_target_link,error="No such file")
    test("DD40: target parent unsafe permissions",
         lambda f:with_manual(f,lambda f:f.file("texmf-dist/doc").chmod(0o777)),error="group/other writable")
    test("DD40: existing directory is not the missing-target exception",
         lambda f:with_manual(f,lambda f:f.file(TARGET).mkdir()),error="missing or invalid recorded payload file")
    test("DD40: fixture mutation still detected with allowed alias",manual,fault="mutate-tree",
         error="installed tree changed",functional=True)
    test("DD41: fileless supplemental scheme with retained flag",marked_scheme,positive=True,
         markers=(RELOC_MARKER+"scheme-small",))
    test("DD41: all nine observed schemes",all_marked,positive=True,
         markers=tuple(RELOC_MARKER+n for n in OBSERVED_SCHEMES))
    test("DD41: selected scheme cannot retain relocation",marker_selected,error="unresolved installed relocation")
    test("DD41: fileless non-Scheme may not retain relocation",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","category Scheme","category Collection")),
         error="unresolved installed relocation")
    test("DD41: flag must be exact 1 or 0",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","relocated 1","relocated 01")),
         error="unresolved installed relocation")
    test("DD41: duplicate relocation flag",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","relocated 1","relocated 1\nrelocated 1")),
         error="duplicate database directive")
    test("DD41: flag does not permit payload files",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha","depend alpha\nrunfiles size=1\n texmf-dist/zero-size")),
         error="unresolved installed relocation")
    test("DD41: flag does not permit empty file section",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha","depend alpha\nrunfiles size=0")),
         error="unresolved installed relocation")
    test("DD41: flag does not permit execute",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha","depend alpha\nexecute foo")),
         error="unresolved installed relocation")
    test("DD41: flag does not permit postaction",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha","depend alpha\npostaction foo")),
         error="unresolved installed relocation")
    test("DD41: flag does not permit uncovered dependency",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha","depend missing")),
         error="uncovered or cyclic")
    test("DD41: flag does not permit self-dependency",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha","depend scheme-small")),
         error="uncovered or cyclic")
    test("DD41: flag does not permit duplicate dependency",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha","depend alpha\ndepend alpha")),
         error="unexpected payload or invalid scheme")
    test("DD41: flag does not permit empty dependency closure",
         lambda f:with_scheme(f,lambda f:f.replace("scheme-small","depend alpha\n","")),
         error="unexpected payload or invalid scheme")
    test("DD41: flag not permitted on non-scheme name",
         lambda f:add_record(f,"other","Scheme","relocated 1\ndepend alpha\n"),
         error="unresolved installed relocation")
    test("DD41: flagged supplemental scheme cannot have an installed object",
         lambda f:with_scheme(f,lambda f:f.obj("scheme-small").write_text(f.raw_records["scheme-small"])),
         error="supplemental scheme relocation metadata has installed package object")
    test("DD41: matching object without flag still prohibited",
         lambda f:with_scheme(f,lambda f:f.obj("scheme-small").write_text(f.raw_records["scheme-small"].replace("relocated 1\n",""))),
         error="supplemental scheme relocation metadata has installed package object")
    test("DD41: real selected payload with relocated flag remains prohibited",
         lambda f:f.replace("alpha","revision 12","revision 12\nrelocated 1"),
         error="unresolved installed relocation")
    test("DD41: flag cannot conceal actual payload relocation prefix",
         lambda f:f.replace("alpha"," texmf-dist/zero-size"," RELOC/zero-size"),
         error="unsafe installed relative path")


# DD42 and DD43: actual observed argument tuple, exact result and bounded,
# escaped diagnostics. Direct test commands below invoke only Python substitutes.
FORMAT_ARGS = ["-engine=luahbtex", "-progname=lualatex", "-format=fmt", "lualatex.fmt"]


def format_call(f, result):
    calls = (f.case / "calls").read_text().splitlines()
    formats = [line for line in calls if line.startswith("kpsewhich ") and "lualatex.fmt" in line]
    check(formats == ["kpsewhich " + repr(FORMAT_ARGS)], "unexpected format query or retry")


def query_failure(f, result):
    format_call(f, result)
    expected = [str(f.root / "bin/x86_64-linux/kpsewhich"), *FORMAT_ARGS]
    check("; argv=" + json.dumps(expected, ensure_ascii=True) in result, "missing exact argument vector")
    check(result.endswith('; output_tail=""'), "missing empty captured output record")


def alternate_format(f):
    path = f.file("texmf-var/web2c/luatex/other.fmt")
    path.parent.mkdir()
    path.write_text("fixture alternative engine format")


def alternate_alias(f):
    f.file("texmf-var/web2c/format-alias").symlink_to("luahbtex/lualatex.fmt")


def diagnostic_case(label, argv, expected, *, output=None, timeout=5, extra=None, env=None, mock=None):
    global count, failures
    count += 1
    try:
        with tempfile.TemporaryDirectory(prefix="bipp-iv-diagnostic.", dir=workspace) as name:
            actual_env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
            actual_env.update(env or {})
            result = None
            try:
                with mock if mock is not None else contextlib.nullcontext():
                    v.command(argv, Path(name), actual_env, timeout)
            except v.Invalid as exc:
                result = str(exc)
            check(result is not None and expected in result, "wrong diagnostic: " + repr(result))
            _, body = result.rsplit("; argv=", 1)
            vector, tail = body.split("; output_tail=", 1)
            check(json.loads(vector) == [os.fspath(a) for a in argv], "wrong argument vector")
            value = json.loads(tail)
            check(len(value) <= 4000, "diagnostic exceeds output tail")
            check("\n" not in result and "\x1b" not in result, "raw control character in diagnostic")
            if output is not None:
                check(value == output, "wrong output tail: " + repr(value))
            if extra:
                extra(result, value)
        print(f"ok {count} - {label}", flush=True)
    except Exception as exc:
        failures += 1
        print(f"not ok {count} - {label}\n# {exc}", flush=True)


def functional_correction_cases():
    test("DD42: exact LuaHBTeX query and full functional fixture", positive=True, result_check=format_call)
    test("DD42: silent format query failure is fail-closed with exact invocation",
         fault="format-query-fail", error="functional command failed (1)", functional=True, result_check=query_failure)
    test("DD42: reject existing alternative engine format",
         alternate_format, fault="format-wrong-engine", error="format resolved outside exact generated LuaHBTeX", functional=True)
    test("DD42: reject alternative alias even if it resolves to correct format",
         alternate_alias, fault="format-alias", error="format resolved outside exact generated LuaHBTeX", functional=True)
    for fault, reason in (
        ("format-foreign", "host package/format resolution"),
        ("format-noncanonical", "noncanonical absolute path"),
        ("format-no-result", "noncanonical absolute path"),
        ("format-multiple", "noncanonical absolute path"),
    ):
        test("DD42: reject " + fault, fault=fault, error=reason, functional=True)
    # Exercise the stand-in directly, independently of the corrected verifier.
    # The original defective query and explicit wrong engine must fail.
    global count, failures
    for label, query, expected in (
        ("original missing-engine query", FORMAT_ARGS[1:], 1),
        ("wrong engine", ["-engine=luatex", *FORMAT_ARGS[1:]], 1),
        ("missing program", [FORMAT_ARGS[0], *FORMAT_ARGS[2:]], 1),
        ("missing format selector", [*FORMAT_ARGS[:2], FORMAT_ARGS[-1]], 1),
        ("exact engine-specific query", FORMAT_ARGS, 0),
    ):
        count += 1
        try:
            with tempfile.TemporaryDirectory(prefix="bipp-iv-engine.", dir=workspace) as name:
                f = Fixture(Path(name))
                work = f.scratch / "probe"
                home = work / "home"
                home.mkdir(parents=True)
                tool = f.root / "bin/x86_64-linux/kpsewhich"
                env = {"PATH": str(tool.parent)+":/usr/bin:/bin", "HOME": str(home),
                       "MKTEXFMT": "0", "LC_ALL": "C"}
                proc = subprocess.run([str(tool), *query], cwd=work, env=env,
                                      capture_output=True, timeout=10)
                check(proc.returncode == expected, "incorrect synthetic engine behavior")
                if expected == 0:
                    check(proc.stdout == os.fsencode(f.file("texmf-var/web2c/luahbtex/lualatex.fmt"))+b"\n",
                          "wrong synthetic format location")
                else:
                    check(proc.stdout == b"", "unexpected synthetic format result")
            print(f"ok {count} - DD42: fixture models {label}", flush=True)
        except Exception as exc:
            failures += 1
            print(f"not ok {count} - DD42: fixture models {label}\n# {exc}", flush=True)
    py = [sys.executable, "-I", "-B", "-c"]
    diagnostic_case("DD43: nonzero status and complete argument vector",
                    py+["import sys; print('failure'); sys.exit(7)", "argument with spaces", "line\nbreak"],
                    "functional command failed (7)", output="failure\n")
    diagnostic_case("DD43: empty output recorded on failure",
                    py+["raise SystemExit(1)"], "functional command failed (1)", output="")
    diagnostic_case("DD43: combined stdout and stderr retained",
                    py+["import sys; print('out',flush=True); print('err',file=sys.stderr); sys.exit(2)"],
                    "functional command failed (2)", output="out\nerr\n")
    diagnostic_case("DD43: hostile output control bytes escaped",
                    py+["import os; os.write(1,b'\\x1b\\x00\\n\\xff'); raise SystemExit(3)"],
                    "functional command failed (3)", output="\x1b\x00\n\ufffd")
    diagnostic_case("DD43: output tail retains only last 4000 bytes",
                    py+["import os; os.write(1,b'prefix'+b'x'*4000); raise SystemExit(4)"],
                    "functional command failed (4)", output="x"*4000)
    diagnostic_case("DD43: missing executable includes exact vector",
                    [str(workspace/"nonexistent-command"), "arg"], "functional launch failed", output="")
    diagnostic_case("DD43: timeout includes complete vector and captured output",
                    py+["import time; print('before timeout',flush=True); time.sleep(10)","arg"],
                    "functional timeout", output="before timeout\n", timeout=1.5)
    diagnostic_case("DD43: output limit retains bounded tail",
                    py+["import os; os.write(1,b'x'*(5*1024**2));"],
                    "functional output limit exceeded", output="x"*4000)
    diagnostic_case("DD43: residual process group failure includes complete vector",
                    py+["import os,time; pid=os.fork(); (os.close(1),os.close(2),time.sleep(10),os._exit(0)) if pid==0 else None"],
                    "functional command left a process group", output="")
    diagnostic_case("DD43: diagnostic does not disclose environment",
                    py+["raise SystemExit(1)"], "functional command failed (1)", output="",
                    env={"BIPP_SENSITIVE_TEST": "DO_NOT_LOG_PRIVATE_TEST_VALUE"},
                    extra=lambda result,value:check("DO_NOT_LOG_PRIVATE_TEST_VALUE" not in result,"environment disclosure"))

with tempfile.TemporaryDirectory(prefix="bipp-texlive-IV.") as dirname:
    workspace = Path(dirname)
    os.environ["BIPP_UNTRUSTED_ENV"] = "caller contamination"
    os.environ["TEXINPUTS"] = "/untrusted"
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, v.interrupted)
    run_cases()
    for name, interfaces, statuses, expected in (
        ("isolated process", [(1,"lo")], "CapEff: 0000\nCapPrm: 0000\nCapAmb: 0000\nNoNewPrivs: 1\n", None),
        ("network interface present", [(1,"lo"),(2,"eth0")], "CapEff: 0000\nCapPrm: 0000\nCapAmb: 0000\nNoNewPrivs: 1\n", "network isolation"),
        ("effective capability present", [(1,"lo")], "CapEff: 0001\nCapPrm: 0001\nCapAmb: 0\nNoNewPrivs: 1\n", "capabilities"),
        ("permitted capability present", [(1,"lo")], "CapEff: 0\nCapPrm: 1\nCapAmb: 0\nNoNewPrivs: 1\n", "capabilities"),
        ("ambient capability present", [(1,"lo")], "CapEff: 0\nCapPrm: 0\nCapAmb: 1\nNoNewPrivs: 1\n", "capabilities"),
        ("no-new-privileges disabled", [(1,"lo")], "CapEff: 0\nCapPrm: 0\nCapAmb: 0\nNoNewPrivs: 0\n", "no-new-privileges"),
    ):
        count += 1
        result = None
        with patch.object(v.socket, "if_nameindex", return_value=interfaces), patch.object(v.Path, "read_text", return_value=statuses):
            try:
                v.runtime_isolation()
            except v.Invalid as exc:
                result = str(exc)
        if (expected is None and result is None) or (expected is not None and result is not None and expected in result):
            print(f"ok {count} - IV-10: runtime guard {name}")
        else:
            failures += 1
            print(f"not ok {count} - IV-10: runtime guard {name}: {result!r}")
    # The executable CLI has no testing/alternate-root mode.
    for extra in (["--root", str(workspace)], ["--fixture"], ["--evidence-d", str(workspace)],
                  ["--evidence-dir", str(workspace)]):
        count += 1
        r = subprocess.run([sys.executable, "-I", str(source), "--evidence-dir", str(workspace), *extra],
                           capture_output=True, timeout=10)
        if r.returncode == 2 and v.PASS.encode() not in r.stdout:
            print(f"ok {count} - IV-10: CLI rejects override/ambiguity {extra[0]}")
        else:
            failures += 1
            print(f"not ok {count} - IV-10: unexpected CLI result {r.returncode}")
    supplemental_cases()
    functional_correction_cases()
    frozen_marker='Using qualified frozen installer source'
    frozen_record='536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74  install-tl-unx.tar.gz'
    for label, old, new in (
        ("missing marker",frozen_marker,""),
        ("duplicate marker",frozen_marker,frozen_marker+"\n"+frozen_marker),
        ("missing archive identity",frozen_record,""),
        ("duplicate archive identity",frozen_record,frozen_record+"\n"+frozen_record),
        ("wrong archive identity",frozen_record,"0"*128+"  install-tl-unx.tar.gz"),
        ("reversed archive and marker",frozen_marker+"\n"+frozen_record,frozen_record+"\n"+frozen_marker),
    ):
        test("DD54: reject "+label,lambda f,o=old,n=new:f.log_replace(o,n),
             error="invalid frozen installer source evidence")
    test("DD54: reject preceding qualified bootstrap pair",
         lambda f:(f.meta_change("bootstrap_baseline","462642dec38ef7b98e7fe0c9595a3154132be5f9"),
                   f.meta_change("bootstrap_sha256","d0ca1dceb7e94d40872ccd9dcad07811ef36ad0a6ecdd81b4daae38b7797516a")),
         error="invalid evidence status: bootstrap_baseline")
    host_record = "BIPP host repository observation: " + '{"checksum_sha256":"1111111111111111111111111111111111111111111111111111111111111111","expiration":0,"identity":{"database_sha512":"a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c","release":2026,"revision":81647,"signature_epoch":1797727783},"observed_epoch":1797727783,"repository":"https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet","schema":"bipp-texlive-repository-observation-v1","signature_age_seconds":0,"signature_sha256":"2222222222222222222222222222222222222222222222222222222222222222"}'
    db_marker = 'BIPP repository policy: authorized authenticated 2026 database; revision 81647; SHA-512 a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c; signature epoch 1797727783'
    for label, old, new in (
        ("missing host observation", host_record, ""),
        ("duplicate host observation", host_record, host_record+"\n"+host_record),
        ("missing authenticated database", db_marker, ""),
        ("duplicate authenticated database", db_marker, db_marker+"\n"+db_marker),
        ("conflicting database revision", db_marker, db_marker.replace("81647","81648")),
        ("withdrawn repository", host_record,host_record.replace("mirror.math.princeton.edu","mirror.invalid")),
        ("stale observation",host_record,host_record.replace('"signature_age_seconds":0','"signature_age_seconds":259201')),
        ("duplicate JSON member",host_record,host_record.replace('"expiration":0','"expiration":0,"expiration":0')),
    ):
        test("DD57/58: reject "+label,lambda f,o=old,n=new:f.log_replace(o,n),
             error="invalid repository observation evidence")
    test("DD57/58: reject changed persisted host observation",
         lambda f:f.observation.write_text("{}\n"),error="persisted repository observation differs")
    test("DD57/58: reject missing persisted host observation",lambda f:f.observation.unlink(),
         error="repository-observation.json")
print("1.." + str(count), flush=True)
print(f"# {count-failures}/{count} passed; synthetic installed trees and executable substitutes; no actual installation or privileged execution", flush=True)
sys.exit(1 if failures else 0)
