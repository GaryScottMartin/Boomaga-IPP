#!/usr/bin/python3
"""Trusted in-container RI-I07d bootstrap capture; no installation on host."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time

ROOT = Path("/opt/bipp-texlive")
QUAL = Path("/opt/bipp-qualification")
PREFIX = Path("/usr/local/texlive")
REPOSITORY = "https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet"
BASELINE = "0f96617bf398b1d16a62b5c0b467354946a7db66"
BOOTSTRAP_SHA = "1dc81f417baf970d037cbdcc80321433b8cc341cb2e48bf8cf91802406ce130e"
MAX_LOG = 64 * 1024**2
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
ARGV = ["/bin/bash", "--noprofile", "--norc", str(ROOT / "install-texlive.sh"),
        "--install", "2026", REPOSITORY]
PENDING = None


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def interrupted(signum, _frame):
    global PENDING
    PENDING = signum


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def trusted(path, directory=False):
    s = path.lstat()
    need(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode),
         "untrusted file type: " + str(path))
    need(s.st_uid == s.st_gid == 0 and not s.st_mode & 0o7022,
         "untrusted ownership/mode: " + str(path))
    if not directory:
        need(s.st_nlink == 1, "untrusted hardlink: " + str(path))


def verify_inputs():
    for path in (Path("/"), Path("/opt"), ROOT, QUAL):
        trusted(path, True)
    manifest = QUAL / "CONTROLLED.sha256"
    trusted(manifest)
    records = {}
    for line in manifest.read_text(encoding="ascii").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._/-]+)", line)
        need(m and not m[2].startswith("/") and
             not any(x in ("", ".", "..") for x in m[2].split("/")) and
             m[2] not in records, "invalid control manifest")
        records[m[2]] = m[1]
    need(records.get("install-texlive.sh") == BOOTSTRAP_SHA and
         len(records) == 22, "unexpected controlled inventory")
    seen = set()
    for path in ROOT.rglob("*"):
        if path.is_dir() and not path.is_symlink():
            trusted(path, True)
        else:
            trusted(path)
            name = path.relative_to(ROOT).as_posix()
            need(name in records and sha(path) == records[name], "controlled input mismatch: " + name)
            seen.add(name)
    need(seen == set(records), "controlled input missing")
    for name in ("observe-texlive-RI-I07d.py", "verify-texlive-installation.py"):
        trusted(QUAL / name)
    need(sha(QUAL / "verify-texlive-installation.py") ==
         records["verify-texlive-installation.py"], "independent verifier mismatch")
    return {**records, "manifest": sha(manifest),
            "launcher": sha(QUAL / "observe-texlive-RI-I07d.py")}


def resources():
    work = sorted(p.name for p in Path("/tmp").glob("bipp-texlive-bootstrap.*"))
    agents = []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            d = dict(line.split(":", 1) for line in (p / "status").read_text().splitlines()
                     if ":" in line)
        except (FileNotFoundError, ProcessLookupError):
            continue
        if d.get("Name", "").strip() == "gpg-agent" and not d.get("State", "").strip().startswith("Z"):
            agents.append(p.name)
    return work, sorted(agents)


def capture(argv, directory, env, limit=MAX_LOG):
    """Capture actual merged bytes to a fresh file. Testable with a substitute child."""
    log = directory / "installation.log"
    with log.open("xb") as f:
        p = subprocess.Popen(argv, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             env=env, cwd="/", start_new_session=True)
        try:
            while True:
                try:
                    rc = p.wait(timeout=5)
                    break
                except subprocess.TimeoutExpired:
                    need(PENDING is None, "installation capture interrupted")
                    need(os.fstat(f.fileno()).st_size <= limit, "installation log exceeds bounded size")
            need(PENDING is None, "installation capture interrupted")
        except BaseException:
            if p.poll() is None:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    p.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    p.wait()
            raise
        finally:
            f.flush()
            os.fsync(f.fileno())
    need(0 < log.stat().st_size <= limit, "invalid captured log size")
    # A process retaining the bootstrap's process group may still write the log.
    try:
        os.killpg(p.pid, 0)
    except ProcessLookupError:
        pass
    else:
        raise RuntimeError("bootstrap process group remains after exit")
    return rc


def publish_status(directory, rc):
    log = directory / "installation.log"
    actual_digest = sha(log)
    meta = {"schema": "bipp-texlive-installation-evidence-v1",
            "bootstrap_baseline": BASELINE, "bootstrap_sha256": BOOTSTRAP_SHA,
            "mode": "--install", "year": "2026", "repository": REPOSITORY,
            "exit_status": rc, "log_sha256": actual_digest}
    target = directory / "installation-status.json"
    with target.open("x", encoding="ascii") as stream:
        json.dump(meta, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    log.chmod(0o444)
    target.chmod(0o444)
    return actual_digest


def process_policy():
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines()
                  if ":" in line)
    for key in ("Uid", "Gid", "CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb",
                "NoNewPrivs", "Seccomp"):
        print(key + ":" + status[key], flush=True)
    for key in ("Uid", "Gid"):
        need(status[key].split() == ["0"] * 4, "non-root installation identity")
    for key in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
        need(re.fullmatch(r"0+", status[key].strip()), "unexpected capability " + key)
    need(status["NoNewPrivs"].strip() == "1" and status["Seccomp"].strip() == "2",
         "missing no-new-privileges or seccomp")
    print("PASS: RI-I07d installation process restrictions", flush=True)


def main():
    need(len(sys.argv) == 1 and sys.platform == "linux" and os.uname().machine == "x86_64"
         and os.getuid() == os.geteuid() == 0, "invalid installation launcher invocation")
    os.umask(0o077)
    signal.signal(signal.SIGINT, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    process_policy()
    before = verify_inputs()
    need(not os.path.lexists(PREFIX), "installation prefix already exists")
    need(resources() == ([], []), "initial bootstrap resource inventory not empty")
    print("PASS: RI-I07d fresh destination and bootstrap resources absent", flush=True)
    print("Controlled manifest SHA-256: " + before["manifest"], flush=True)
    print("Launcher SHA-256: " + before["launcher"], flush=True)
    print("=== Runtime OS and package inventory ===", flush=True)
    print(Path("/etc/os-release").read_text(), flush=True)
    for command in (["/usr/bin/python3", "--version"], ["/usr/bin/perl", "-e", 'printf "Perl %vd\\n", $^V'],
                    ["/usr/bin/curl", "--version"], ["/usr/bin/gpg", "--version"],
                    ["/usr/bin/pdftotext", "-v"], ["/usr/bin/dpkg-query", "-W", "-f=${Package}\\t${Version}\\n"]):
        subprocess.run(command, env=ENV, stdin=subprocess.DEVNULL, check=True)
    evidence = QUAL / "evidence"
    evidence.mkdir(mode=0o755)
    evidence.chmod(0o755)
    print("Beginning actual authenticated installation; original log captured to private evidence.", flush=True)
    start = time.monotonic()
    rc = capture(ARGV, evidence, ENV)
    digest = publish_status(evidence, rc)
    print("Original bootstrap exit status: " + str(rc), flush=True)
    print("Original installation log SHA-256: " + digest, flush=True)
    print(f"Bootstrap elapsed seconds: {time.monotonic() - start:.1f}", flush=True)
    for _ in range(15):
        if resources() == ([], []):
            break
        time.sleep(1)
    need(resources() == ([], []), "bootstrap workspace or live GnuPG agent remains")
    need(verify_inputs() == before, "controlled input changed")
    for file in evidence.iterdir():
        trusted(file)
        need(file.stat().st_mode & 0o777 == 0o444, "evidence not read-only")
    need(rc == 0, "actual bootstrap failed; preserve original output and destination")
    for d in (PREFIX, PREFIX / "2026", PREFIX / "texmf-local"):
        trusted(d, True)
        need(d.stat().st_mode & 0o055 == 0o055, "installed prefix not readable/searchable: " + str(d))
    print("PASS: RI-I07d installed prefix directories readable and searchable by ordinary users", flush=True)
    need(PENDING is None, "interrupted")
    print("PASS: RI-I07d captured actual successful bootstrap; controlled inputs unchanged; private resources absent", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print("ERROR: RI-I07d installation observer: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
