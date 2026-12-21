#!/usr/bin/python3
"""RI-DD-45 in-container preflight; exec the unchanged independent verifier."""
import hashlib
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys
import tempfile

SIZE = 2147483648
VERIFIER = "/opt/bipp-qualification/verify-texlive-installation.py"
VERIFIER_SHA = "fb0f38675076f6c262eb3ae46635ba2e31d3b3305568e31e97148b82c9a0c318"
EVIDENCE = "/opt/bipp-qualification/evidence"
MOUNT = "RI-DD-45 effective /tmp mount: "
POLICY = "PASS: RI-DD-45 effective private tmpfs rw,exec,nosuid,nodev; 2147483648 bytes; mode 1777"
PROBE = "PASS: RI-DD-45 trusted temporary binary executed; private probe workspace removed"
LAUNCH = "PASS: RI-DD-45 launching unchanged independent verifier SHA-256 " + VERIFIER_SHA

def need(condition, message):
    if not condition:
        raise ValueError(message)

def mount_line(info):
    rows = [line for line in info.splitlines() if len(line.split()) >= 5 and line.split()[4] == "/tmp"]
    need(len(rows) == 1, "expected exactly one /tmp mount")
    return rows[0]

def validate_mount(line, flags, capacity, mode, owner):
    fields = line.split()
    need(len(fields) >= 10 and fields[3:5] == ["/", "/tmp"] and fields.count("-") == 1,
         "unexpected temporary mount")
    sep = fields.index("-")
    need(sep >= 6 and fields[sep+1:sep+3] == ["tmpfs", "tmpfs"] and len(fields) == sep + 4,
         "temporary mount is not dedicated tmpfs")
    opts = set(fields[5].split(","))
    need({"rw", "nosuid", "nodev"} <= opts and not opts & {"ro", "noexec", "suid", "dev"},
         "unsafe or non-executable effective tmpfs mount")
    need(not any(x.startswith(("shared:", "master:", "propagate_from:")) for x in fields[6:sep]),
         "temporary mount propagation is not private")
    superopts = set(fields[sep+3].split(","))
    need("rw" in superopts and not superopts & {"ro", "noexec"} and
         "size=2097152k" in superopts, "unexpected tmpfs size or superblock options")
    need(flags & os.ST_NOSUID and flags & os.ST_NODEV and
         not flags & (os.ST_NOEXEC | os.ST_RDONLY), "statvfs disagrees with required flags")
    need(capacity == SIZE and mode == 0o1777 and owner == (0, 0), "unexpected capacity/mode/owner")

def validate_isolation(uid, gid, interfaces, status, rootflags):
    need(uid == gid == (65534,)*3, "unexpected verifier user")
    need(set(interfaces) == {"lo"}, "network isolation required")
    need(rootflags & os.ST_RDONLY, "root filesystem must be read-only")
    for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
        value = status.get(k, "").strip()
        need(value and set(value) == {"0"}, "capability set not empty: " + k)
    need(status.get("NoNewPrivs", "").strip() == "1", "no-new-privileges required")
    need(status.get("Seccomp", "").strip() == "2", "seccomp filter required")

def run_probe(tmp=Path("/tmp"), source=Path("/usr/bin/true")):
    st = source.stat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and st.st_gid == 0 and
         not st.st_mode & 0o022 and st.st_mode & 0o111, "untrusted base probe binary")
    with tempfile.TemporaryDirectory(prefix="bipp-dd45-probe.", dir=tmp) as name:
        work = Path(name)
        need(stat.S_IMODE(work.stat().st_mode) == 0o700, "probe workspace not private")
        target = work / "true"
        shutil.copyfile(source, target)
        target.chmod(0o700)
        result = subprocess.run([str(target)], env={"PATH":"/usr/bin:/bin","LC_ALL":"C"},
                                cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=10)
        need(result.returncode == 0 and result.stdout == b"", "temporary binary execution failed")
    need(not os.path.lexists(name), "probe workspace remains")

def runtime():
    need(sys.platform == "linux" and os.uname().machine == "x86_64", "unexpected platform")
    need(sys.argv == ["-c"], "unexpected preflight arguments")
    status = dict(x.split(":",1) for x in Path("/proc/self/status").read_text().splitlines() if ":" in x)
    validate_isolation(os.getresuid(), os.getresgid(), [n for _,n in socket.if_nameindex()],
                       status, os.statvfs("/").f_flag)
    tmp = Path("/tmp")
    st = tmp.lstat()
    need(stat.S_ISDIR(st.st_mode), "temporary path not a directory")
    fs = os.statvfs(tmp)
    line = mount_line(Path("/proc/self/mountinfo").read_text())
    validate_mount(line, fs.f_flag, fs.f_blocks * fs.f_frsize, stat.S_IMODE(st.st_mode), (st.st_uid, st.st_gid))
    print(MOUNT + line, flush=True)
    print(POLICY, flush=True)
    run_probe()
    print(PROBE, flush=True)
    path = Path(VERIFIER)
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid == st.st_gid == 0 and
         stat.S_IMODE(st.st_mode) == 0o644, "unexpected verifier mode/owner")
    with path.open("rb") as f:
        need(hashlib.file_digest(f, "sha256").hexdigest() == VERIFIER_SHA, "verifier bytes changed")
    print(LAUNCH, flush=True)
    os.execve("/usr/bin/python3", ["/usr/bin/python3", "-I", "-B", VERIFIER, "--evidence-dir", EVIDENCE],
              {"PATH":"/usr/bin:/bin", "LC_ALL":"C"})

if __name__ == "__main__":
    try:
        runtime()
    except Exception as exc:
        print("ERROR: RI-DD-45 runtime execution-policy guard: " + repr(exc), flush=True)
        sys.exit(1)
