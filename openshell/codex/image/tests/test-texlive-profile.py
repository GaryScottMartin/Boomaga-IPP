#!/usr/bin/env python3
"""RI-I05a black-box regression tests. No network or TeX Live installation."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

TEMPLATE_SHA = "7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff"
RENDERED_SHA = "a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd"
GOOD = "PASS: rendered authorized TeX Live 2026 profile; 21 settings validated; no installation attempted"
EXPECTED_PATHS = {
    "TEXDIR": "/usr/local/texlive/2026",
    "TEXMFLOCAL": "/usr/local/texlive/texmf-local",
    "TEXMFSYSCONFIG": "/usr/local/texlive/2026/texmf-config",
    "TEXMFSYSVAR": "/usr/local/texlive/2026/texmf-var",
    "TEXMFHOME": "~/texmf",
    "TEXMFCONFIG": "~/.texlive2026/texmf-config",
    "TEXMFVAR": "~/.texlive2026/texmf-var",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise RuntimeError(reason)


def inventory(root: Path) -> dict[str, tuple]:
    """Inventory bytes, modes and links without following symbolic links."""
    result = {}
    for path in root.rglob("*"):
        rel = str(path.relative_to(root))
        info = path.lstat()
        mode = info.st_mode
        if stat.S_ISREG(mode):
            content = path.read_bytes()
        elif stat.S_ISLNK(mode):
            content = os.readlink(path)
        else:
            content = None
        result[rel] = (mode, info.st_uid, content)
    return result


class Suite:
    def __init__(self, renderer: Path, template: Path, root: Path):
        self.renderer = renderer
        self.template = template
        self.original = template.read_bytes()
        self.root = root
        self.count = 0
        require(sha(self.original) == TEMPLATE_SHA, "unqualified reference template")

    def run(self, title, *, payload=None, year="2026", diagnostic=None,
            setup=None, env_extra=None, extra_args=(), omit=(),
            real_template=False, success=False, concurrent=False):
        self.count += 1
        case = self.root / f"case-{self.count:03d}"
        case.mkdir(mode=0o700)
        case.chmod(0o700)
        home = case / "home"
        home.mkdir(mode=0o700)
        (home / "sentinel").write_bytes(b"untouched home\n")
        fake_dest = case / "destination"
        (case / "template.in").write_bytes(
            self.original if payload is None else payload)
        source = self.template if real_template else case / "template.in"
        target = case / "profile"
        if setup:
            source, target = setup(case, source, target)
        before = inventory(case)
        env = {
            "PATH": "/usr/bin:/bin", "HOME": str(home),
            "LC_ALL": "C", "TMPDIR": str(case),
        }
        if env_extra:
            env.update(env_extra)
        args = [sys.executable, "-I", str(self.renderer)]
        for option, val in (("--year", year), ("--template", str(source)),
                            ("--output", str(target))):
            if option not in omit:
                # Equals form makes values beginning with '-' unambiguous.
                args.append(option + "=" + val)
        args.extend(extra_args)
        try:
            if concurrent:
                children = [
                    subprocess.Popen(args, cwd=case, env=env, text=True,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    for _ in range(2)
                ]
                try:
                    results = []
                    for child in children:
                        out, err = child.communicate(timeout=15)
                        results.append((child.returncode, out, err))
                finally:
                    for child in children:
                        if child.poll() is None:
                            child.kill()
                            child.wait()
                require(sorted(code for code, _, _ in results) == [0, 1],
                        f"expected exactly one publisher, got {results}")
                require(any(GOOD in out for _, out, _ in results), str(results))
                require(any("already exists" in err or "File exists" in err
                            for _, _, err in results), str(results))
            else:
                result = subprocess.run(args, cwd=case, env=env, text=True,
                                        capture_output=True, timeout=15)
                combined = result.stdout + result.stderr
                if success:
                    require(result.returncode == 0 and GOOD in result.stdout, combined)
                    require("SHA-256: " + RENDERED_SHA in result.stdout, combined)
                else:
                    # argparse syntax rejection is 2, policy and OS rejection 1.
                    require(result.returncode in (1, 2), combined)
                    require("Traceback" not in combined, combined)
                    require(diagnostic in combined, combined)
            after = inventory(case)
            if success or concurrent:
                info = target.lstat()
                require(stat.S_ISREG(info.st_mode), "output is not a regular file")
                require(stat.S_IMODE(info.st_mode) == 0o600, "output mode not 0600")
                require(info.st_nlink == 1, "temporary publication link remains")
                rendered = target.read_bytes()
                require(sha(rendered) == RENDERED_SHA, "wrong rendered digest")
                require(rendered == self.original.replace(b"@TEXLIVE_YEAR@", b"2026"),
                        "not an exact token substitution")
                settings = dict(line.split(" ", 1) for line in
                                rendered.decode("ascii").splitlines()
                                if line and not line.startswith("#"))
                require(len(settings) == 21, "incorrect record count")
                for key, expected in EXPECTED_PATHS.items():
                    require(settings.get(key) == expected, "incorrect path " + key)
                del after[str(target.relative_to(case))]
            require(after == before, "unexpected modification or extra output in private case")
            require(not fake_dest.exists(), "installation destination created")
            require(sha(self.template.read_bytes()) == TEMPLATE_SHA,
                    "original reference template changed")
        except Exception as error:
            print(f"not ok {self.count} - {title}", flush=True)
            print(f"# {error}", flush=True)
            raise
        print(f"ok {self.count} - {title}", flush=True)


def changed(data: bytes, old: bytes, new: bytes) -> bytes:
    require(data.count(old) == 1, f"mutation not unique: {old!r}")
    return data.replace(old, new, 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--renderer", required=True, type=Path)
    parser.add_argument("--template", required=True, type=Path)
    args = parser.parse_args()
    renderer = args.renderer.resolve(strict=True)
    template = args.template.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="bipp-ri-i05a-", dir="/tmp") as temporary:
        suite = Suite(renderer, template, Path(temporary))
        run = suite.run
        raw = suite.original

        run("PV-01a: approved original template; exact rendered bytes", success=True,
            real_template=True)
        run("PV-01b/PV-13/PV-14: private copy; exact substitution and no other writes",
            success=True)
        for year in ("2025", "2027", "026", "20260", " 2026", "2026 ",
                     "２０２６", "2026;touch sentinel", "", "../2026"):
            run(f"PV-02: reject release {year!r}", year=year,
                diagnostic="unsupported TeX Live release")
        run("PV-02: missing year", omit=("--year",), diagnostic="required")
        run("PV-02: unknown argument", extra_args=("--install",), diagnostic="unrecognized")
        run("PV-02: missing template", omit=("--template",), diagnostic="required")
        run("PV-02: missing output", omit=("--output",), diagnostic="required")
        for key, value in (("year", "2026"), ("template", "template.in"),
                           ("output", "profile")):
            run("PV-02: duplicate argument " + key,
                extra_args=("--" + key + "=" + value,),
                diagnostic="duplicate argument: --" + key)
        run("PV-02: reject abbreviated argument", omit=("--template",),
            extra_args=("--templ=template.in",), diagnostic="required")

        # Each required setting independently missing, not just a representative.
        for record in raw.splitlines():
            if not record or record.startswith(b"#"):
                continue
            key = record.split(b" ", 1)[0].decode("ascii")
            run(f"PV-03: missing {key}",
                payload=changed(raw, record + b"\n", b""),
                diagnostic="missing profile keys: " + key)

        for record in (b"selected_scheme scheme-full", b"instopt_adjustpath 1",
                       b"TEXDIR /usr/local/texlive/@TEXLIVE_YEAR@"):
            run("PV-04: duplicate " + record.decode("ascii"), payload=raw + record + b"\n",
                diagnostic="duplicate profile key")
        for record in (b"option_path 1", b"option_write18_restricted 0",
                       b"option_doc 1", b"collection-basic 1",
                       b"tlpdbopt_location https://example.invalid", b"unknown_option 0",
                       b"binary_aarch64-linux 1", b"TEXDIRW /tmp/example"):
            run("PV-05: reject " + record.decode("ascii"), payload=raw + record + b"\n",
                diagnostic="unauthorized profile key")

        # Exercise every one of the 21 allowlisted values.
        for record in raw.splitlines():
            if not record or record.startswith(b"#"):
                continue
            key, value = record.split(b" ", 1)
            if value in (b"0", b"1"):
                replacement = b"1" if value == b"0" else b"0"
            elif key == b"selected_scheme":
                replacement = b"scheme-basic"
            else:
                replacement = b"/tmp/unauthorized"
            run("PV-06: unauthorized value " + key.decode("ascii"),
                payload=changed(raw, record + b"\n", key + b" " + replacement + b"\n"),
                diagnostic="unauthorized profile value: " + key.decode("ascii"))

        for value in (b"/usr/share/texmf-dist", b"/usr/local/texlive/2026",
                      b"/usr/local/texlive/@TEXLIVE_YEAR@/../other",
                      b"/usr/local/texlive// @TEXLIVE_YEAR@", b"~/texlive/@TEXLIVE_YEAR@"):
            run("PV-07: reject TEXDIR " + repr(value),
                payload=changed(raw, b"TEXDIR /usr/local/texlive/@TEXLIVE_YEAR@\n",
                                b"TEXDIR " + value + b"\n"),
                diagnostic=("malformed profile record" if b" " in value
                            else "unauthorized profile value: TEXDIR"))
        run("PV-08: replace native binary with different architecture",
            payload=changed(raw, b"binary_x86_64-linux 1\n", b"binary_aarch64-linux 1\n"),
            diagnostic="unauthorized profile key")
        run("PV-08: disable required binary",
            payload=changed(raw, b"binary_x86_64-linux 1\n", b"binary_x86_64-linux 0\n"),
            diagnostic="unauthorized profile value")
        run("PV-09: unknown placeholder in path",
            payload=changed(raw, b"TEXDIR /usr/local/texlive/@TEXLIVE_YEAR@\n",
                            b"TEXDIR /usr/local/texlive/@OTHER_YEAR@\n"),
            diagnostic="unexpected template placeholder")
        run("PV-09: unknown placeholder in comment",
            payload=raw + b"# @OTHER@\n", diagnostic="unexpected template placeholder")
        run("PV-09: extra authorized placeholder", payload=raw + b"# @TEXLIVE_YEAR@\n",
            diagnostic="unexpected template placeholder count")
        run("PV-09: remove required comment placeholder",
            payload=changed(raw, b"# TeX Live @TEXLIVE_YEAR@ unattended", b"# TeX Live 2026 unattended"),
            diagnostic="unexpected template placeholder count")
        run("PV-09: digest guard rejects otherwise equivalent comment change",
            payload=raw + b"# Additional comment\n", diagnostic="template SHA-256 differs")
        run("PV-10: literal paths unaffected by environment overrides", success=True,
            env_extra={"TEXLIVE_YEAR": "2027", "BIPP_TEXLIVE_EXPECTED_YEAR": "2025",
                       "TEXLIVE_INSTALL_PREFIX": "/tmp/override", "TEXMFHOME": "/tmp/override",
                       "TEXLIVE_INSTALL_TEXMFHOME": "/tmp/override",
                       "TEXLIVE_INSTALL_PAPER": "a4", "TEXLIVE_INSTALL_NO_DISKCHECK": "1"})

        for label, payload, diagnostic in (
            ("CRLF", raw.replace(b"\n", b"\r\n"), "printable ASCII and LF"),
            ("NUL", raw + b"#\x00\n", "printable ASCII and LF"),
            ("TAB", raw.replace(b"selected_scheme ", b"selected_scheme\t"), "printable ASCII and LF"),
            ("Unicode", raw + "# é\n".encode(), "printable ASCII and LF"),
            ("no final LF", raw[:-1], "end with LF"),
            ("indented setting", raw.replace(b"selected_scheme ", b" selected_scheme "), "malformed profile record"),
            ("double separator", raw.replace(b"selected_scheme ", b"selected_scheme  "), "malformed profile record"),
            ("trailing space", raw.replace(b"scheme-full\n", b"scheme-full \n"), "malformed profile record"),
            ("inline comment", raw.replace(b"scheme-full\n", b"scheme-full # comment\n"), "malformed profile record"),
            ("empty value", raw.replace(b"scheme-full\n", b"\n"), "malformed profile record"),
            ("non-record", raw + b"badrecord\n", "malformed profile record"),
            ("empty input", b"", "template size outside permitted bounds"),
            ("oversized input", b"#" * 16385, "template size outside permitted bounds"),
        ):
            run("PV-11: reject " + label, payload=payload, diagnostic=diagnostic)

        def existing(case, source, target):
            target.write_bytes(b"do not overwrite\n")
            return source, target

        def existing_dir(case, source, target):
            target.mkdir()
            return source, target

        def final_link(case, source, target):
            target.symlink_to(case / "home" / "sentinel")
            return source, target

        def dangling(case, source, target):
            target.symlink_to(case / "missing")
            return source, target

        def hardlink(case, source, target):
            os.link(case / "home" / "sentinel", target)
            return source, target

        def parent_link(case, source, target):
            (case / "alias").symlink_to(case / "home", target_is_directory=True)
            return source, case / "alias" / "profile"

        def unsafe_parent(case, source, target):
            parent = case / "public"
            parent.mkdir()
            parent.chmod(0o755)
            return source, parent / "profile"

        def source_link(case, source, target):
            alias = case / "template-link"
            alias.symlink_to(source)
            return alias, target

        def source_fifo(case, source, target):
            fifo = case / "fifo"
            os.mkfifo(fifo, 0o600)
            return fifo, target

        for label, setup, diag in (
            ("existing file", existing, "output already exists"),
            ("existing directory", existing_dir, "output already exists"),
            ("symlink to existing file", final_link, "output already exists"),
            ("dangling symlink", dangling, "output already exists"),
            ("existing hard link", hardlink, "output already exists"),
            ("symlink ancestor", parent_link, "ERROR: BIPP profile"),
            ("nonprivate parent", unsafe_parent, "output parent must be private"),
            ("nonexistent parent", lambda c,s,t: (s,c/"missing"/"profile"), "ERROR: BIPP profile"),
            ("relative output", lambda c,s,t: (s,"profile"), "output path must be absolute"),
            ("dot-dot path", lambda c,s,t: (s,str(c)+"/home/../profile"), "traversal component"),
            ("dot path", lambda c,s,t: (s,str(c)+"/./profile"), "traversal component"),
            ("duplicate slash", lambda c,s,t: (s,str(c)+"//profile"), "traversal component"),
            ("output aliases input", lambda c,s,t: (s,s), "output already exists"),
            ("source symlink", source_link, "ERROR: BIPP profile"),
            ("missing input", lambda c,s,t: (c/"missing.in",t), "ERROR: BIPP profile"),
            ("directory input", lambda c,s,t: (c/"home",t), "template is not a regular file"),
            ("FIFO input", source_fifo, "template is not a regular file"),
        ):
            run("PV-12: reject " + label, setup=setup, diagnostic=diag)
        run("PV-12: competing writers publish exactly one complete output", concurrent=True)
        run("PV-13/PV-14: repeat positive control against original input",
            success=True, real_template=True)
        print(f"1..{suite.count}")
        print(f"# {suite.count}/{suite.count} passed; input preserved; private output only")
        count = suite.count
    require(not Path(temporary).exists(), "qualification directory not removed")
    print("PASS: RI-I05a profile renderer qualification; "
          f"{count} assertions; private qualification directory removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
