#!/usr/bin/env python3
"""RI-I07b and permission correction ordinary-user qualification. No normal installer invocation.

Production CLI rejection is tested without changes; the runtime path is tested
in private copies with an explicit fixture UID, trust anchor, destination,
signing key and TLS trust, and an argv/environment observer replacing only the
normal installer process. The seven real patches and syntax checks still run.
--local-structural-only substitutes transport and GPG as well, and is NOT
qualification evidence.
"""
import argparse
import hashlib
import http.server
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import ssl
import stat
import subprocess
import tempfile
import threading
import time

KEY_PIN = "2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877"
MANIFEST_PIN = "0bdf2fac04e2f9b60d4434c1a7f589d45fc7a52ca1470d1f650a8dc5a26bc3fa"
PROFILE_PIN = "a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd"
VALIDATOR_PIN = "3ce757a6a68b0375c80338b7dfbd11c1196309c64051c9af436fd52a74a8f647"
ARCHIVE_SHA = "536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74"
NAME = "install-tl-unx.tar.gz"
PASS = "PASS: authenticated installation preflight completed"
GATE = "BIPP installation gate: approved profile and destination validated"
STOP = "Not doing installation due to --no-installation, terminating here."
CLEAN = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
COMMON_FLAGS = ["--no-interaction", "--verify-downloads", "--no-persistent-downloads",
                "--no-prefetch", "--no-continue"]
FLAGS = COMMON_FLAGS + ["--no-installation", "--bipp-installation-preflight-only"]
INSTALL_FLAGS = COMMON_FLAGS + ["--installation", "--strict"]
INSTALL_PASS = "PASS: authenticated installation completed for release 2026; independent installed-tree verification pending"
FINAL = {
    "install-tl": "691f0da78aa93430b09028795378ad7210ec51156916de0473aa8437fb151587",
    "tlpkg/TeXLive/TLCrypto.pm": "0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd",
    "tlpkg/TeXLive/TLConfig.pm": "ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e",
    "tlpkg/TeXLive/TLPDB.pm": "b100232483c2954271b5cd7c93a3a36d11427c020e69f9e358a74d94e798a8d2",
    "tlpkg/TeXLive/TLUtils.pm": "524d3e8ab1080ef120d9715c5fa7bbdeaf6f86122d9176246a8e64f7d682b422",
}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def once(s, old, new):
    if s.count(old) != 1:
        raise RuntimeError("unexpected instrumentation anchor: " + old)
    return s.replace(old, new, 1)

def cmd(argv, env=CLEAN, **kwargs):
    return subprocess.run([str(x) for x in argv], env=env, check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=90, **kwargs).stdout

def inventory():
    return {p for p in Path("/tmp").glob("bipp-texlive-bootstrap.*")
            if p.is_dir() and p.stat().st_uid == os.getuid()}

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        self.server.requests.append(self.path)
        super().do_GET()
    def log_message(self, *args):
        pass

OBSERVER = r"""
import hashlib, json, os, pathlib, signal, stat, sys, time
record, behavior, prefix, args = sys.argv[1:]
argv = json.loads(args)
cwd = pathlib.Path.cwd()
profile = pathlib.Path(argv[-1])
work = profile.parent.parent
helper = cwd / "bipp/validate-texlive-destination.py"
def info(path):
    st = path.stat()
    return [hashlib.sha256(path.read_bytes()).hexdigest(), st.st_size,
            stat.S_IMODE(st.st_mode), st.st_uid, st.st_nlink]
def umask_from_status(pid):
    for line in pathlib.Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("Umask:"):
            return int(line.split()[1], 8)
    raise RuntimeError("missing process umask")
def mode_of(path):
    return stat.S_IMODE(path.lstat().st_mode)
# Observe actual kernel-applied creation modes rather than relying on argv or
# an environment variable. All probe objects stay under the private workspace.
probe = work / "tmp" / "umask-probe"
probe.mkdir(mode=0o777)
for name, mode in (("data", 0o666), ("executable", 0o777)):
    fd = os.open(probe / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    os.close(fd)
data = dict(argv=argv, env=dict(os.environ), cwd=str(cwd), pid=os.getpid(),
            child_umask=umask_from_status(os.getpid()),
            supervisor_umask=umask_from_status(os.getppid()),
            creation_modes=[mode_of(probe), mode_of(probe/"data"),
                            mode_of(probe/"executable")],
            runtime_log_mode=mode_of(work/"runtime.log"),
            profile=info(profile), helper=info(helper), stdin=os.read(0, 1).hex(),
            dirs={str(p.relative_to(work)): stat.S_IMODE(p.stat().st_mode)
                  for p in (work, work/"home", work/"tmp", work/"xdg",
                            work/"gnupg", work/"profile", work/"inputs",
                            work/"patches", cwd/"bipp")},
            sources={n: hashlib.sha256((cwd/n).read_bytes()).hexdigest()
                     for n in ("install-tl", "tlpkg/TeXLive/TLCrypto.pm",
                               "tlpkg/TeXLive/TLConfig.pm", "tlpkg/TeXLive/TLPDB.pm",
                               "tlpkg/TeXLive/TLUtils.pm")},
            manifest=info(work/"inputs/texlive-authorized-signers.conf"))
with pathlib.Path(record).open("x") as f:
    f.write(json.dumps(data))
repo_marker = 'BIPP repository policy: authorized authenticated 2026 database; revision 81647; SHA-512 a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c; signature epoch 1797727783'
if behavior != "repository-missing":
    print(repo_marker.replace("81647", "81648") if behavior=="repository-mismatch" else repo_marker, flush=True)
    if behavior == "repository-duplicate":
        print(repo_marker, flush=True)
actual = "--installation" in argv
if actual:
    # Only this observer is launched. Never execute any real installation.
    expected = ["alpha\t123", "zeta.x86_64-linux\t456"]
    digest = hashlib.sha256(("\n".join(expected)+"\n").encode()).hexdigest()
    selected = f"BIPP installation completion: selected 2 packages; SHA-256 {digest}"
    reconciled = f"BIPP installation completion: reconciled 2 packages; SHA-256 {digest}"
    gate = "BIPP installation gate: approved profile and destination validated"
    marker = "BIPP installation completion: PASS"
    records = ["BIPP expected package: "+name for name in expected] + [selected, gate, reconciled, marker]
    if behavior == "actual-wait":
        pathlib.Path(prefix).mkdir()
        (pathlib.Path(prefix)/"partial").write_text("retain me")
        while True:
            time.sleep(.1)
    if behavior not in ("actual-no-prefix", "actual-before-write"):
        pathlib.Path(prefix).mkdir()
        (pathlib.Path(prefix)/"partial").write_text("retain me")
        if behavior == "actual-symlink-year":
            (pathlib.Path(prefix)/"2026").symlink_to("/")
        elif behavior not in ("actual-partial", "actual-missing-year"):
            (pathlib.Path(prefix)/"2026").mkdir()
    if behavior == "actual-before-write":
        raise SystemExit(42)
    if behavior == "actual-partial":
        raise SystemExit(42)
    if behavior == "actual-missing-manifest": records = records[2:]
    if behavior == "actual-duplicate": records.insert(1, records[0])
    if behavior == "actual-unordered": records[0], records[1] = records[1], records[0]
    if behavior == "actual-malformed": records[0] = "BIPP expected package: alpha 123"
    if behavior == "actual-zero-revision": records[0] = "BIPP expected package: alpha\t0"
    if behavior == "actual-admin": records[0] = "BIPP expected package: 00texlive.config\t123"
    if behavior == "actual-bad-digest": records[2] = selected.replace(digest, "0"*64)
    if behavior == "actual-bad-count": records[2] = selected.replace("2 packages", "3 packages")
    if behavior == "actual-missing-selected": records.remove(selected)
    if behavior == "actual-duplicate-selected": records.insert(3, selected)
    if behavior == "actual-missing-gate": records.remove(gate)
    if behavior == "actual-duplicate-gate": records.insert(4, gate)
    if behavior == "actual-missing-reconciled": records.remove(reconciled)
    if behavior == "actual-duplicate-reconciled": records.insert(-1, reconciled)
    if behavior == "actual-bad-reconciled": records[-2] = reconciled.replace(digest, "0"*64)
    if behavior == "actual-bad-reconciled-count": records[-2] = reconciled.replace("2 packages", "3 packages")
    if behavior == "actual-missing-marker": records.remove(marker)
    if behavior == "actual-duplicate-marker": records.append(marker)
    if behavior == "actual-premature-marker": records.insert(0, marker)
    if behavior == "actual-marker-suffix": records[-1] += " extra"
    if behavior == "actual-late-record": records.append(records[0])
    if behavior == "actual-preflight-stop": records.append("Not doing installation due to --no-installation, terminating here.")
    if behavior == "actual-no-newline":
        print("\n".join(records), end="")
    else:
        print("\n".join(records))
    if behavior == "actual-nonzero-after-pass": raise SystemExit(42)
    if behavior == "actual-term-after-pass":
        sys.stdout.flush()
        os.kill(os.getpid(), signal.SIGTERM)
    raise SystemExit(0)
if behavior == "wait":
    while True:
        time.sleep(0.1)
if behavior == "exit":
    raise SystemExit(42)
if behavior == "child-term":
    os.kill(os.getpid(), signal.SIGTERM)
if behavior == "child-int":
    os.kill(os.getpid(), signal.SIGINT)
if behavior == "prefix":
    pathlib.Path(prefix).mkdir()
if behavior != "missing-gate":
    print("BIPP installation gate: approved profile and destination validated")
if behavior != "missing-stop":
    print("Not doing installation due to --no-installation, terminating here.")
"""

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image-dir", type=Path, required=True)
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--local-structural-only", action="store_true")
    a = ap.parse_args()
    if os.geteuid() == 0 or os.uname().machine != "x86_64":
        raise SystemExit("Ordinary Linux x86-64 user required; never use sudo")
    if hashlib.sha512(a.archive.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise SystemExit("Unexpected reference archive digest")
    image = a.image_dir.resolve(strict=True)
    original_path = image / "install-texlive.sh"
    original = original_path.read_text()
    initial = inventory()
    n = 0
    def report(label, check, out=""):
        nonlocal n
        n += 1
        print(f'{"ok" if check else "not ok"} {n} - {label}', flush=True)
        if not check:
            print(out, flush=True)
            raise RuntimeError(label)
    with tempfile.TemporaryDirectory(prefix="bipp-runtime-tests-") as tmp:
        root = Path(tmp)
        repo = root/"repository"; repo.mkdir(mode=0o700)
        shutil.copyfile(a.archive, repo/NAME)
        checksum = repo/(NAME+".sha512")
        checksum.write_text(ARCHIVE_SHA+"  "+NAME+"\n")
        signer = root/"signer"; signer.mkdir(mode=0o700)
        signenv = dict(CLEAN, HOME=str(root), GNUPGHOME=str(signer))
        server = None
        try:
            if a.local_structural_only:
                fpr = "A"*40
                pub = b"structural fixture only\n"
                (repo/(NAME+".sha512.asc")).write_bytes(b"structural fixture only\n")
                url = "https://127.0.0.1:1"
                print("# LOCAL STRUCTURAL ONLY: transport and GnuPG substituted; NOT qualification")
            else:
                gp = ["gpg", "--no-options", "--homedir", signer, "--batch", "--yes"]
                cmd(gp+["--pinentry-mode", "loopback", "--passphrase", "",
                        "--quick-generate-key", "RI-I06b fixture <test@example.invalid>",
                        "rsa2048", "sign", "0"], signenv)
                listing = cmd(gp+["--with-colons", "--list-keys"], signenv).decode()
                fpr = next(l.split(":")[9] for l in listing.splitlines() if l.startswith("fpr:"))
                pub = cmd(gp+["--export", fpr], signenv)
                cmd(gp+["--pinentry-mode", "loopback", "--passphrase", "",
                        "--local-user", fpr+"!", "--armor", "--detach-sign",
                        "--output", repo/(NAME+".sha512.asc"), checksum], signenv)
                cert = root/"cert.pem"; secret = root/"tls.key"
                cmd(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
                     "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                     "-keyout", secret, "-out", cert])
                server = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                    lambda *v, **kw: Handler(*v, directory=str(repo), **kw))
                server.requests = []
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.load_cert_chain(cert, secret)
                server.socket = context.wrap_socket(server.socket, server_side=True)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                url = f"https://127.0.0.1:{server.server_port}"
            manifest = (fpr+" "+fpr+"\n").encode()
            mhash = hashlib.sha256(manifest).hexdigest()
            observer = root/"observer.py"; observer.write_text(OBSERVER)
            mode = "--installation-preflight-only"
            def invoke(script, args, env=CLEAN, sig=None, record=None, caller_umask=0o077):
                before = inventory()
                requests_before = len(server.requests) if server else 0
                p = subprocess.Popen(["/bin/bash", "--noprofile", "--norc", str(script), *args],
                                     cwd=root, env=env, start_new_session=True,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, umask=caller_umask)
                try:
                    if sig is not None:
                        deadline = time.monotonic()+60
                        while (not record.exists() or (sig and args[0]=="--install" and not (record.parent/"forbidden-prefix/partial").exists())) and p.poll() is None and time.monotonic()<deadline:
                            time.sleep(.05)
                        if not record.exists() or (args[0]=="--install" and not (record.parent/"forbidden-prefix/partial").exists()):
                            raise RuntimeError("observer was not reached")
                        os.kill(p.pid, sig)
                    out = p.communicate(timeout=90)[0].decode(errors="replace")
                except BaseException:
                    if p.poll() is None:
                        p.terminate()
                        try: p.communicate(timeout=10)
                        except subprocess.TimeoutExpired:
                            p.kill(); p.communicate()
                    raise
                if inventory() != before:
                    raise RuntimeError("bootstrap workspace inventory changed: "+out)
                req = server.requests[requests_before:] if server else []
                return p.returncode, out, req
            # Direct production CLI tests, without any source modifications.
            for label, args, match in [
                ("missing arguments", [], "Usage:"),
                ("unprivileged normal installation prohibited", ["--install","2026",url], "effective UID 0"),
                ("alternate production mode prohibited", ["--installation","2026",url], "Unsupported operating mode"),
                ("extra arguments prohibited", [mode,"2026",url,"--installation"], "Usage:"),
                ("unsupported year", [mode,"2027",url], "Only the qualified 2026"),
                ("HTTP rejected", [mode,"2026","http://127.0.0.1"], "Invalid HTTPS"),
                ("credentials rejected", [mode,"2026","https://user@host"], "Invalid HTTPS"),
                ("query rejected", [mode,"2026","https://host/path?q=x"], "Invalid HTTPS"),
                ("unprivileged execution rejected", [mode,"2026",url], "effective UID 0"),
            ]:
                rc,out,req=invoke(original_path,args)
                report("CI-Q02/03: "+label, rc!=0 and match in out and not req and PASS not in out,out)
            trusted = root/"trusted"; trusted.mkdir(mode=0o700)
            inputs=["keys/texlive.gpg","keys/texlive-authorized-signers.conf",
                    "texlive.profile.in","render-texlive-profile.py",
                    "validate-texlive-destination.py"] + [
                    "patches/"+p.name for p in sorted((image/"patches").glob("texlive-enforce-*.patch"))]
            if len(inputs)!=12: raise RuntimeError("unexpected patch inventory")
            inputs += ['repository-authorization.json', 'repository-runtime.py', 'repository-policy.py', 'inspect-repository-metadata.py']
            def testcase(label, *, behavior="ok", mutate=None, fault=None,
                         extra=None, direct=False, sig=None, expected=0, diagnostic=None,
                         invocation_mode=mode, retry=False, caller_umask=0o077):
                case=trusted/f"case-{n+1:03d}"; case.mkdir(mode=0o700)
                dest=case/"image"; dest.mkdir(mode=0o700)
                for path in inputs:
                    dst=dest/path; dst.parent.mkdir(mode=0o700,exist_ok=True)
                    if path==inputs[0]: dst.write_bytes(pub)
                    elif path==inputs[1]: dst.write_bytes(manifest)
                    else: shutil.copyfile(image/path,dst)
                    dst.chmod(0o600)
                (dest/"repository-observation.json").write_text('{"checksum_sha256":"1111111111111111111111111111111111111111111111111111111111111111","expiration":0,"identity":{"database_sha512":"a120837d393900ed66538c200b14dd5a17e75e99d6896bd4fcc5b0964970b1a04d26b40d7b7015765afd49c7a203f709ae4a0e8e19c8fdd4063d956aad3eae8c","release":2026,"revision":81647,"signature_epoch":1797727783},"observed_epoch":1797727783,"repository":"https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet","schema":"bipp-texlive-repository-observation-v1","signature_age_seconds":0,"signature_sha256":"2222222222222222222222222222222222222222222222222222222222222222"}\n')
                (dest/"repository-observation.json").chmod(0o600)
                frozen = dest/"installer-source"
                frozen.mkdir(mode=0o700)
                for name in (NAME, NAME+".sha512", NAME+".sha512.asc"):
                    shutil.copyfile(repo/name, frozen/name)
                    (frozen/name).chmod(0o600)
                script=dest/"install-texlive.sh"; prefix=case/"forbidden-prefix"
                record=case/"record.json"
                s=once(original,"(( EUID == 0 ))",f"(( EUID == {os.getuid()} ))")
                if not direct:
                    s=once(s,"uid = 0",f"uid = {os.getuid()}")
                    # Test-only anchor: absolute path is still checked, and
                    # every component under this trusted fixture is walked.
                    parts=trusted.parts[1:]
                    s=once(s,'fd = os.open("/", directory_flags)',
                        f'assert parts[:{len(parts)}] == {list(parts)!r}\n    parts = parts[{len(parts)}:]\n    fd = os.open({str(trusted)!r}, directory_flags)')
                s=once(s,"prefix=/usr/local/texlive","prefix="+shlex.quote(str(prefix)))
                s=once(s,KEY_PIN,hashlib.sha256(pub).hexdigest())
                s=once(s,MANIFEST_PIN,mhash)
                s=once(s,"164eae56b9129fa93b6d26382ae496833983243d1a408847e32472c805221fd8",hashlib.sha256((frozen/'install-tl-unx.tar.gz.sha512.asc').read_bytes()).hexdigest())
                s=once(s,"f8d02eb615b6b8fc4ab4dd9b50facf81d24d85ae92c84ea14b10ebe5d09282a3",hashlib.sha256((frozen/'install-tl-unx.tar.gz.sha512').read_bytes()).hexdigest())
                s=once(s,"95be48c4f30ec0dc3e522f780c18aa75ce467ae5b49c9ff7cf29b9f83b11e9c4",hashlib.sha256((frozen/'install-tl-unx.tar.gz').read_bytes()).hexdigest())
                if a.local_structural_only:
                    start=next(l for l in s.splitlines() if l.startswith("    curl --disable"))
                    s=once(s,start,"    cp -- "+shlex.quote(str(repo))+'/"$file" "$file"')
                    s=once(s,'gpg --no-options --batch --no-auto-key-retrieve --no-auto-key-import --import "$key"',"true")
                    start=next(l for l in s.splitlines() if l.startswith("gpg --no-options") and "--verify" in l)
                    s=once(s,start,"printf '%s\\n' "+shlex.quote(f"[GNUPG:] VALIDSIG {fpr} 2026-12-18 1 0 4 0 1 10 00 {fpr}")+" > signature.status")
                    s=once(s,'gpgconf --homedir "$work/gnupg" --kill all || {',"true || {")
                else:
                    s=once(s,"curl --disable --max-filesize","curl --disable --cacert "+shlex.quote(str(cert))+" --max-filesize")
                replacement=("process = subprocess.Popen([sys.executable, '-I', "+repr(str(observer))+
                             ", "+repr(str(record))+", "+repr(behavior)+", "+repr(str(prefix))+
                             ", __import__('json').dumps(argv)], env=env, cwd=installer,")
                s=once(s,"process = subprocess.Popen(argv, env=env, cwd=installer,",replacement)
                if fault:
                    anchor, insert=fault
                    s=once(s,anchor,insert+"\n"+anchor)
                script.write_text(s); script.chmod(0o700)
                if mutate: mutate(dest,prefix,script)
                rc,out,req=invoke(script,[invocation_mode,"2026",url], dict(CLEAN,**(extra or {})),sig,record,caller_umask)
                actual=invocation_mode=="--install"
                success=expected==0
                good=(rc==expected if isinstance(expected,int) else rc!=0)
                pass_marker=INSTALL_PASS if actual else PASS
                good=good and (pass_marker in out)==success and (not diagnostic or diagnostic in out)
                good=good and (PASS if actual else INSTALL_PASS) not in out
                if success: good=good and out.count(pass_marker)==1
                if record.exists():
                    data=json.loads(record.read_text())
                    work=Path(data["argv"][-1]).parent.parent
                    expect_env=dict(CLEAN, HOME=str(work/"home"), TMPDIR=str(work/"tmp"),
                          XDG_CONFIG_HOME=str(work/"xdg"), GNUPGHOME=str(work/"gnupg"),
                          TL_GNUPGHOME=str(work/"gnupg"), TL_GNUPG="/usr/bin/gpg",
                          TL_GNUPGARGS="--no-options --batch --no-tty --no-auto-key-retrieve --no-auto-key-import --lock-never",
                          BIPP_TEXLIVE_REQUIRE_VERIFICATION="1", BIPP_TEXLIVE_EXPECTED_YEAR="2026",
                          BIPP_TEXLIVE_AUTHORIZED_SIGNERS=str(work/"inputs/texlive-authorized-signers.conf"),
                          TEXLIVE_DOWNLOADER="curl", TEXLIVE_INSTALL_NO_RESUME="1", TEXLIVE_PREFETCH="0",
                          BIPP_TEXLIVE_REPOSITORY_CONTEXT=str(work/"inputs"))
                    cwd=Path(data["cwd"])
                    expect_argv=["/usr/bin/perl",str(cwd/"install-tl"),*(INSTALL_FLAGS if actual else FLAGS),"--repository",url,
                                 "--profile",str(work/"profile/texlive.profile")]
                    good=good and data["argv"]==expect_argv and data["env"]==expect_env
                    good=good and data["profile"]==[PROFILE_PIN,705,0o600,os.getuid(),1]
                    good=good and data["helper"]==[VALIDATOR_PIN,10056,0o600,os.getuid(),1]
                    good=good and data["manifest"]==[mhash,len(manifest),0o600,os.getuid(),1]
                    good=good and data["stdin"]=="" and set(data["dirs"].values())=={0o700}
                    good=good and data["child_umask"]==(0o022 if actual else 0o077)
                    good=good and data["supervisor_umask"]==0o077
                    good=good and data["runtime_log_mode"]==0o600
                    good=good and data["creation_modes"]==(
                        [0o755,0o644,0o755] if actual else [0o700,0o600,0o700])
                    # The child-created probes may have relaxed mode bits in
                    # actual mode; their full ancestry remains private.
                    good=good and data["sources"]==FINAL and not work.exists()
                    good=good and cwd.parent==work/"extracted"
                    try: os.kill(data["pid"],0)
                    except ProcessLookupError: pass
                    else: good=False
                    good=good and not req and "Using qualified frozen installer source" in out
                    if actual:
                        exists = behavior not in ("actual-no-prefix", "actual-before-write")
                        good=good and prefix.exists()==exists
                        if exists:
                            good=good and (prefix/"partial").read_text()=="retain me"
                            good=good and (stat.S_IMODE(prefix.lstat().st_mode)==0o755)
                            good=good and (stat.S_IMODE((prefix/"partial").lstat().st_mode)==0o644)
                            if (prefix/"2026").is_dir() and not (prefix/"2026").is_symlink():
                                good=good and stat.S_IMODE((prefix/"2026").lstat().st_mode)==0o755
                            if not success: good=good and "preserving destination without rollback or resume" in out
                        if retry:
                            rr, ro, rq=invoke(script,[invocation_mode,"2026",url])
                            good=good and rr!=0 and "prefix already exists" in ro and not rq
                            good=good and (prefix/"partial").read_text()=="retain me"
                        if success:
                            digest_expected=hashlib.sha256(b"alpha\t123\nzeta.x86_64-linux\t456\n").hexdigest()
                            result_line="Verified installation completion evidence: 2 packages; SHA-256 "+digest_expected
                            good=good and out.count(result_line)==1
                            good=good and out.index(result_line)<out.index(INSTALL_PASS)
                    else:
                        good=good and (prefix.exists()==(behavior=="prefix"))
                        if behavior=="prefix": prefix.rmdir()
                    good=good and out.count("Source integrity checkpoint:")==10
                else:
                    good=good and not success and behavior=="ok"
                    if fault is None: good=good and not req
                report(label,good,out+("\n"+record.read_text() if record.exists() else ""))
            testcase("CI-Q03: actual root ownership policy rejects unprivileged source",
                     direct=True,expected=None,diagnostic="requires root on Linux")
            for var in ("BASH_ENV","TEXLIVE_INSTALL_NO_DISKCHECK","TL_GNUPGHOME","HOME","CURL_CA_BUNDLE"):
                # BASH_ENV nonexisting path does not execute any code.
                testcase("CI-Q03: contaminated "+var,extra={var:"/nonexistent"},expected=None,
                         diagnostic="clean launch environment")
            testcase("CI-Q03: uncontrolled PATH",extra={"PATH":"/bin"},expected=None,
                     diagnostic="controlled PATH")
            def symlink_script(d,p,s):
                target=d/"alternate.sh"; s.rename(target); s.symlink_to(target)
            def symlink_ancestor(d,p,s):
                target=d.with_name("alternate-image"); d.rename(target); d.symlink_to(target)
            testcase("CI-Q03: symlink bootstrap refused",mutate=symlink_script,
                     expected=None,diagnostic="runtime input policy")
            testcase("CI-Q03: symlink source ancestor refused",mutate=symlink_ancestor,
                     expected=None,diagnostic="runtime input policy")
            testcase("CI-Q03: existing destination",mutate=lambda d,p,s:p.mkdir(),
                     expected=None,diagnostic="prefix already exists")
            testcase("CI-Q03: dangling destination symlink",mutate=lambda d,p,s:p.symlink_to(p.parent/"absent"),
                     expected=None,diagnostic="prefix already exists")
            testcase("CI-Q03: writable source ancestor",mutate=lambda d,p,s:d.chmod(0o770),
                     expected=None,diagnostic="untrusted directory")
            testcase("CI-Q03: group writable script",mutate=lambda d,p,s:s.chmod(0o720),
                     expected=None,diagnostic="untrusted file")
            for path in inputs:
                testcase("CI-Q04: missing "+path,mutate=lambda d,p,s,x=path:(d/x).unlink(),
                         expected=None,diagnostic="runtime input policy")
                testcase("CI-Q04: modified "+path,mutate=lambda d,p,s,x=path:(d/x).write_bytes(b"changed"),
                         expected=None,diagnostic="SHA-256 mismatch")
            for kind in ("symlink","hardlink","fifo","writable"):
                def change(d,p,s,k=kind):
                    x=d/"texlive.profile.in"
                    if k=="writable": x.chmod(0o622); return
                    target=d/"copy"; x.rename(target)
                    if k=="symlink": x.symlink_to(target)
                    elif k=="hardlink": os.link(target,x)
                    else: os.mkfifo(x)
                testcase("CI-Q04: template "+kind,mutate=change,expected=None,
                         diagnostic="runtime input policy")
            anchor="# Provision exactly the pinned helper at the gate's fixed location."
            testcase("CI-Q05: corrupted private rendered profile",fault=(anchor,'printf x >> "$profile"'),
                     expected=None,diagnostic="runtime profile or validator")
            testcase("CI-Q05: incorrect rendered profile mode",fault=(anchor,'chmod 0644 "$profile"'),
                     expected=None,diagnostic="runtime profile or validator")
            testcase("CI-Q05: corrupted private validator",fault=(anchor,'printf x >> "$work/inputs/validate-texlive-destination.py"'),
                     expected=None,diagnostic="runtime profile or validator")
            testcase("CI-Q05: existing installer bipp entry",fault=(anchor,'mkdir "$installer/bipp"'),
                     expected=None,diagnostic="runtime profile or validator")
            testcase("CI-Q05: renderer rejects mutated template snapshot",fault=('profile=$work/profile/texlive.profile','printf x >> "$work/inputs/texlive.profile.in"'),
                     expected=None,diagnostic="ERROR: BIPP profile:")
            testcase("CI-Q05: final source changes before invocation",fault=("verify_sources runtime-ready",'printf x >> "$installer/install-tl"'),
                     expected=None,diagnostic="FAILED")
            for label, injection, diagnostic in (
                ("unpatched module altered", 'printf x >> "$installer/tlpkg/TeXLive/TLPOBJ.pm"', "TLPOBJ.pm: FAILED"),
                ("extra payload file", 'printf x > "$installer/unapproved-file"', "unexpected path:"),
                ("extra helper directory", 'mkdir "$installer/bipp/extra-dir"', "unexpected directory:"),
                ("provisioned validator altered", 'printf x >> "$installer/bipp/validate-texlive-destination.py"', "validate-texlive-destination.py: FAILED"),
            ):
                testcase("UB-Q07: "+label, fault=("verify_sources runtime-ready", injection),
                         expected=None, diagnostic=diagnostic)
            testcase("CI-Q04/06: original inputs changed after private snapshots; runtime uses snapshots",
                     fault=('    key=$work/inputs/texlive.gpg',
                            '    for input in "$image_dir"/keys/* "$image_dir"/patches/* '
                            '"$image_dir"/texlive.profile.in "$image_dir"/render-texlive-profile.py '
                            '"$image_dir"/validate-texlive-destination.py; do printf x >> "$input"; done'))
            testcase("CI-Q06: exact argv, environment, profile, validator and source hashes")
            for behavior in ("repository-missing","repository-mismatch","repository-duplicate"):
                testcase("DD57/58: reject "+behavior,behavior=behavior,expected=1,
                         diagnostic="installer repository evidence invalid")
            testcase("DD57/58: missing host observation",mutate=lambda d,p,s:(d/"repository-observation.json").unlink(),
                     expected=None,diagnostic="repository-observation.json")
            testcase("DD57/58: unsafe host observation",mutate=lambda d,p,s:(d/"repository-observation.json").chmod(0o622),
                     expected=None,diagnostic="untrusted file type, owner, link count or permissions")
            testcase("DD57/58: changed private repository helper",
                     fault=("verify_sources runtime-ready",'printf x >> "$installer/bipp/repository-policy.py"'),
                     expected=None,diagnostic="repository-policy.py: FAILED")

            for behavior,rc,diagnostic in [
                ("exit",42,None),("child-term",143,None),("child-int",130,None),
                ("missing-gate",1,"did not report completed"),
                ("missing-stop",1,"did not report completed"),
                ("prefix",1,"prefix appeared")]:
                testcase("CI-Q07/08: "+behavior,behavior=behavior,expected=rc,diagnostic=diagnostic)
            for sig in (signal.SIGINT,signal.SIGTERM):
                testcase("CI-Q07/09: parent "+sig.name+" forwarded and cleanup",
                         behavior="wait",sig=sig,expected=128+sig)
            testcase("CI-Q09: final positive control and workspace cleanup")
            actual = "--install"
            testcase("IC-Q01: exact controlled actual argv, environment, seven patches and completion evidence",
                     invocation_mode=actual, behavior="actual-ok")
            testcase("IC-Q02: actual installation existing prefix refused",
                     invocation_mode=actual, mutate=lambda d,p,s:p.mkdir(),
                     expected=None,diagnostic="prefix already exists")
            testcase("IC-Q02: actual installation untrusted source refused",
                     invocation_mode=actual,direct=True,expected=None,diagnostic="requires root on Linux")
            testcase("IC-Q02: actual installation contaminated environment refused",
                     invocation_mode=actual,extra={"TEXLIVE_INSTALL_NO_DISKCHECK":"1"},
                     expected=None,diagnostic="clean launch environment")
            testcase("IC-Q02: actual installation sixth patch missing",
                     invocation_mode=actual,mutate=lambda d,p,s:(d/"patches/texlive-enforce-installation-completion.patch").unlink(),
                     expected=None,diagnostic="runtime input policy")
            testcase("IC-Q02: actual installation sixth patch modified",
                     invocation_mode=actual,mutate=lambda d,p,s:(d/"patches/texlive-enforce-installation-completion.patch").write_bytes(b"changed"),
                     expected=None,diagnostic="SHA-256 mismatch")
            for kind in (
                "missing-manifest", "duplicate", "unordered", "malformed", "zero-revision", "admin",
                "bad-digest", "bad-count", "missing-selected", "duplicate-selected",
                "missing-gate", "duplicate-gate", "missing-reconciled", "duplicate-reconciled",
                "bad-reconciled", "bad-reconciled-count", "missing-marker", "duplicate-marker",
                "premature-marker", "marker-suffix", "late-record", "preflight-stop", "no-newline",
            ):
                testcase("IC-Q03: reject "+kind, invocation_mode=actual, behavior="actual-"+kind,
                         expected=1,diagnostic="completion evidence invalid")
            testcase("IC-Q04: prefix missing despite completion", invocation_mode=actual,
                     behavior="actual-no-prefix",expected=1,diagnostic="expected installation directories")
            for kind in ("missing-year", "symlink-year"):
                testcase("IC-Q04: invalid installation directory "+kind, invocation_mode=actual,
                         behavior="actual-"+kind,expected=1,diagnostic="expected installation directories")
            testcase("IC-Q04: cleanup failure suppresses successful result", invocation_mode=actual,
                     behavior="actual-ok",expected=1,diagnostic="cleanup failed",
                     fault=("verify_sources runtime-ready",
                            'rm() { /usr/bin/rm "$@" || return $?; return 77; }'))
            testcase("IC-Q04: nonzero before write", invocation_mode=actual,
                     behavior="actual-before-write",expected=42)
            testcase("IC-Q04: partial destination preserved and retry refused", invocation_mode=actual,
                     behavior="actual-partial",expected=42,retry=True)
            testcase("IC-Q04: nonzero with apparently valid completion evidence", invocation_mode=actual,
                     behavior="actual-nonzero-after-pass",expected=42)
            testcase("IC-Q04: child signal with apparently valid completion evidence", invocation_mode=actual,
                     behavior="actual-term-after-pass",expected=143)
            for sig in (signal.SIGINT,signal.SIGTERM):
                testcase("IC-Q05: parent "+sig.name+" preserves partial destination and cleans workspace",
                         invocation_mode=actual,behavior="actual-wait",sig=sig,expected=128+sig)
            testcase("IC-Q06: final normal-mode positive control",invocation_mode=actual,behavior="actual-ok")
            # Independent caller masks exercise the explicit production
            # child umask and bootstrap parent reset in both runtime modes.
            for caller in (0o000, 0o022, 0o777):
                testcase(f"UM-Q01: preflight with caller umask {caller:03o}; child 077; private parent 077",
                         invocation_mode=mode, caller_umask=caller)
                testcase(f"UM-Q02: actual with caller umask {caller:03o}; child 022; private parent 077",
                         invocation_mode=actual, behavior="actual-ok", caller_umask=caller)
            report("CI-Q09/IC-Q06: no bootstrap workspaces remain",inventory()==initial)
            for name in (NAME, NAME+".sha512", NAME+".sha512.asc"):
                testcase("DD54: missing frozen "+name,
                         mutate=lambda d,p,s,n=name:(d/"installer-source"/n).unlink(),
                         expected=None,diagnostic="runtime input policy")
                testcase("DD54: altered frozen "+name,
                         mutate=lambda d,p,s,n=name:(d/"installer-source"/n).write_bytes(b"changed"),
                         expected=None,diagnostic="SHA-256 mismatch")
            for kind in ("symlink","hardlink","fifo","writable","writable-dir"):
                def change(d,p,s,k=kind):
                    f=d/"installer-source"/NAME
                    if k=="writable": f.chmod(0o622); return
                    if k=="writable-dir": f.parent.chmod(0o770); return
                    target=f.with_name("copy"); f.rename(target)
                    if k=="symlink": f.symlink_to(target)
                    elif k=="hardlink": os.link(target,f)
                    else: os.mkfifo(f)
                testcase("DD54: frozen source "+kind,mutate=change,
                         expected=None,diagnostic="runtime input policy")
            report("DD54: all private source workspaces removed",inventory()==initial)
        finally:
            if server:
                server.shutdown(); server.server_close()
            if not a.local_structural_only:
                cmd(["gpgconf","--homedir",signer,"--kill","all"],signenv)
    if n != 144:
        raise RuntimeError(f"unexpected corrected RI-I07b assertion count: {n}")
    print(f"1..{n}")
    print(f"# {n}/{n} passed; "+("LOCAL STRUCTURAL ONLY; NOT qualification" if a.local_structural_only else
          "signed frozen-source fixture; zero installer HTTPS requests; no normal installer invocation; no privileged execution"))

if __name__=="__main__":
    main()
