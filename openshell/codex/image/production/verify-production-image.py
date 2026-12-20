#!/usr/bin/python3
"""Read-only ordinary-user verification of a production candidate image."""
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

Q = Path("/opt/bipp-qualification")
ROOT = Path("/usr/local/texlive/2026")
BIN = ROOT / "bin/x86_64-linux"
FONT_ROOT = Path("/usr/local/share/fonts/e")
MANIFEST_SHA = "2128b62cd54e83b86226b228b1d5ec9af595cd232551ead9ab6ecf14008fa48d"
GUARD_SHA = "011ae63f1d7982f68223d6393c558ad08bd27adef621f90df23c551328029b84"
SEPARATOR = "=== Production toolchain and font verification ==="
PASS = "PASS: production toolchain and all ten specification font identities verified"
FONT_DIRS = {
    "EBGaramond_Italic_VariableFont_wght.ttf": FONT_ROOT,
    "EBGaramond_VariableFont_wght.ttf": FONT_ROOT,
    "EBGaramond-Bold.otf": ROOT / "texmf-dist/fonts/opentype/public/ebgaramond",
    "EBGaramond-BoldItalic.otf": ROOT / "texmf-dist/fonts/opentype/public/ebgaramond",
    "FontAwesome5Free-Solid-900.otf": ROOT / "texmf-dist/fonts/opentype/public/fontawesome5",
    "Garamond-Math.otf": ROOT / "texmf-dist/fonts/opentype/public/garamond-math",
    **{name: ROOT / "texmf-dist/fonts/opentype/public/lm" for name in
       ("lmmono10-regular.otf", "lmmono12-regular.otf", "lmsans10-bold.otf",
        "lmsans10-boldoblique.otf")},
}
WRAPPERS = ("lualatex", "latexmk", "kpsewhich", "biber", "makeindex", "xindy",
            "texindy", "makeglossaries", "tlmgr", "texlua", "pdflatex", "luahbtex", "bibtex")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def trusted(path):
    for item in (*reversed(path.parents), path):
        s = item.lstat()
        need(s.st_uid == s.st_gid == 0 and not s.st_mode & 0o7022,
             "untrusted installed path " + str(item))
        need(stat.S_ISREG(s.st_mode) if item == path else stat.S_ISDIR(s.st_mode),
             "unexpected installed path type " + str(item))

def font_records(raw):
    records = {}
    for line in raw.decode("ascii").splitlines():
        m = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9_.-]+)", line)
        need(m and m[2] in FONT_DIRS and m[2] not in records, "invalid font record")
        records[m[2]] = m[1]
    need(set(records) == set(FONT_DIRS), "font inventory mismatch")
    return records

def wrapper(name):
    return ('#!/bin/sh\nset -eu\nexport PATH="/usr/local/texlive/2026/bin/x86_64-linux:$PATH"\n'
            'exec /usr/local/texlive/2026/bin/x86_64-linux/' + name + ' "$@"\n').encode()

def command(args, env, work, timeout=60):
    p = subprocess.run(args, env=env, cwd=work, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    need(p.returncode == 0, "command failed: " + repr(args) + ": " + repr(p.stderr[-1024:]))
    need(0 < len(p.stdout) <= 4*1024**2, "empty or oversized command output")
    return p.stdout.decode("utf-8", errors="strict").strip()

def versions(codex, rust):
    need(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", codex) and
         re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", rust), "exact release versions required")

def main():
    need(len(sys.argv) == 3, "expected exact Codex and Rust release versions")
    codex, rust = sys.argv[1:]
    versions(codex, rust)
    guard = Q / "runtime-execution-policy.py"
    trusted(guard)
    need(sha(guard) == GUARD_SHA, "qualified runtime guard changed")
    # Preserve the exact invocation contract qualified in RI-DD-44--45.
    result = subprocess.run(["/usr/bin/python3", "-I", "-B", "-c", guard.read_text("ascii")],
                            env={"PATH":"/usr/bin:/bin","LC_ALL":"C"}, cwd="/",
                            stdin=subprocess.DEVNULL, timeout=35*60)
    need(result.returncode == 0, "independent TeX Live verification failed")
    print(SEPARATOR, flush=True)
    manifest = Q / "spec-fonts.sha256"
    trusted(manifest)
    need(sha(manifest) == MANIFEST_SHA, "specification font manifest changed")
    records = font_records(manifest.read_bytes())
    with tempfile.TemporaryDirectory(prefix="bipp-production-verification.", dir="/tmp") as name:
        work = Path(name)
        env = {"PATH":"/usr/local/bin:/usr/bin:/bin","LC_ALL":"C",
               "HOME":name,"CARGO_HOME":name+"/cargo","XDG_CACHE_HOME":name+"/cache",
               "TMPDIR":name,"TEXMFHOME":name+"/texmf","TEXMFVAR":name+"/texmf-var",
               "TEXMFCONFIG":name+"/texmf-config"}
        for font, digest in records.items():
            path = FONT_DIRS[font] / font
            trusted(path)
            need(sha(path) == digest, "font digest mismatch: " + font)
            if path.is_relative_to(ROOT):
                found = command(["/usr/local/bin/kpsewhich", font], env, work)
                need(found == str(path), "Kpathsea resolved wrong font: " + font)
            print("Verified production font: " + digest + "  " + str(path), flush=True)
        for style, filename in (("Regular","EBGaramond_VariableFont_wght.ttf"),
                                ("Italic","EBGaramond_Italic_VariableFont_wght.ttf")):
            result = command(["/usr/bin/fc-match","-f","%{file}\n","EB Garamond:style="+style],env,work)
            need(result == str(FONT_ROOT/filename), "Fontconfig resolved wrong EB Garamond " + style)
            print("Verified Fontconfig " + style + ": " + result, flush=True)
        for tool in WRAPPERS:
            public = Path("/usr/local/bin") / tool
            trusted(public)
            need(public.read_bytes() == wrapper(tool) and os.access(public, os.X_OK),
                 "invalid public TeX command: " + tool)
            # TeX scripts may be symlinks within the already independently
            # verified installed tree. Reject missing or escaping targets.
            resolved = (BIN/tool).resolve(strict=True)
            need(resolved.is_relative_to(ROOT) and resolved.is_file() and os.access(resolved,os.X_OK),
                 "invalid installed target: " + tool)
        for tool, prefix in (("codex","codex-cli "+codex), ("rustc","rustc "+rust),
                             ("cargo","cargo "+rust), ("rustfmt","rustfmt "),
                             ("cargo-clippy","clippy ")):
            line = command(["/usr/local/bin/"+tool, "--version"],env,work)
            need(line == prefix or line.startswith(prefix+" ") or
                 (prefix.endswith(" ") and line.startswith(prefix)), "wrong tool version: "+tool)
            print("Verified tool version: " + line,flush=True)
        for package in ("glib-2.0","cairo","poppler-glib","libqpdf"):
            result = command(["/usr/bin/pkg-config","--modversion",package],env,work)
            print("Verified native dependency: " + package + " " + result,flush=True)
        libclang=Path("/usr/local/lib/boomaga-ipp-libclang-path")
        trusted(libclang)
        path=Path(libclang.read_text().strip())
        need(path.is_absolute() and (path/"libclang.so").is_file(), "libclang missing")
        print("Verified libclang directory: " + str(path), flush=True)
        command(["/usr/local/bin/lualatex","--version"],env,work)
        command(["/usr/local/bin/latexmk","-v"],env,work)
        print("Verified public TeX command execution",flush=True)
    need(not os.path.lexists(name), "production verification workspace remains")
    print(PASS, flush=True)

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print("ERROR: production verification: " + repr(exc), file=sys.stderr, flush=True)
        sys.exit(1)
