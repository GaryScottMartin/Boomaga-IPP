#!/usr/bin/env python3
"""RI-I03: real install-tl repository authentication, stopping before installation."""
import argparse
import hashlib
import http.server
import lzma
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading

DATABASE = "tlpkg/texlive.tlpdb"
PASS_RELEASE = "BIPP release policy: authenticated repository release 2026"
STOP = "Not doing installation due to --no-installation, terminating here."
PATH = "/usr/bin:/bin"
DIGESTS = {
    "install-tl": "00c8646c39398e30b23914c9f5ee4636954c62b6a0920e711c1f21222dcb2a8f",
    "tlpkg/TeXLive/TLPDB.pm": "7b1cde8d890e0436d3f0adbd017b0e63ffbcb9f920c1891349be60b40bdf51c0",
    "tlpkg/TeXLive/TLCrypto.pm": "0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd",
    "tlpkg/TeXLive/TLConfig.pm": "ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e",
    "tlpkg/TeXLive/TLUtils.pm": "9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23",
}


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def run(argv, env, **kwargs):
    result = subprocess.run([str(arg) for arg in argv], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=90, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{argv[0]} exited {result.returncode}:\n"
                           + result.stderr.decode(errors="replace"))
    return result.stdout


def directory(path):
    path.mkdir(mode=0o700)
    return path


def gpg(home, env, *args, **kwargs):
    return run(["gpg", "--no-options", "--homedir", home, "--batch",
                "--no-tty", *args], env, **kwargs)


def make_key(home, env, label):
    uid = f"RI-I03 {label} <{label}@example.invalid>"
    gpg(home, env, "--pinentry-mode", "loopback", "--passphrase", "",
        "--quick-generate-key", uid, "rsa2048", "cert", "0")
    def fingerprints():
        return [line.split(":")[9] for line in
                gpg(home, env, "--with-colons", "--with-subkey-fingerprint",
                    "--list-keys", uid).decode().splitlines()
                if line.startswith("fpr:")]
    primary, = fingerprints()
    gpg(home, env, "--pinentry-mode", "loopback", "--passphrase", "",
        "--quick-add-key", primary, "rsa2048", "sign", "0")
    p, sub = fingerprints()
    require(p == primary and p != sub, "signing subkey generation failed")
    return p, sub


def make_tls(root, env):
    ca = root / "ca.pem"
    key = root / "server.key"
    cert = root / "server.pem"
    cakey = root / "ca.key"
    csr = root / "server.csr"
    ext = root / "server.ext"
    ext.write_text("subjectAltName=IP:127.0.0.1\n"
                   "extendedKeyUsage=serverAuth\n"
                   "basicConstraints=critical,CA:FALSE\n")
    run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
         "-keyout", cakey, "-out", ca, "-days", "2", "-subj",
         "/CN=RI-I03 test CA", "-addext", "basicConstraints=critical,CA:TRUE"],
        env)
    run(["openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes",
         "-keyout", key, "-out", csr, "-subj", "/CN=RI-I03 test server"], env)
    run(["openssl", "x509", "-req", "-in", csr, "-CA", ca, "-CAkey", cakey,
         "-CAcreateserial", "-out", cert, "-days", "2", "-extfile", ext], env)
    return ca, cert, key


class FixtureServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, request, client_address):
        # Peer may close after a deliberately rejected TLS connection.
        import sys
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        self.errors.append(repr(sys.exc_info()[1]))
        super().handle_error(request, client_address)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        payload = self.server.routes.get(self.path)
        status = 200 if payload is not None else 404
        self.server.requests.append((self.path, status))
        self.send_response(status)
        self.send_header("Content-Length", str(len(payload or b"")))
        self.send_header("Connection", "close")
        self.end_headers()
        if payload is not None:
            self.wfile.write(payload)

    def log_message(self, *_):
        pass


def db(releases=("2026",), config=True, duplicate=False):
    record = ("name 00texlive.config\ncategory TLCore\nrevision 1\n"
              + "".join(f"depend release/{release}\n" for release in releases)
              + "depend revision/1\n\n")
    return ((record * (2 if duplicate else 1) if config else "") +
            "name scheme-full\ncategory Scheme\nrevision 1\n"
            "depend collection-basic\n\n"
            "name collection-basic\ncategory Collection\nrevision 1\n\n"
            "name tex.x86_64-linux\ncategory Package\nrevision 1\n\n").encode()


def profile(case):
    dest = case / "destination"
    values = {
        "TEXDIR": dest / "2026",
        "TEXMFLOCAL": dest / "texmf-local",
        "TEXMFSYSCONFIG": dest / "2026/texmf-config",
        "TEXMFSYSVAR": dest / "2026/texmf-var",
        "TEXMFHOME": dest / "home/texmf",
        "TEXMFCONFIG": dest / "home/texmf-config",
        "TEXMFVAR": dest / "home/texmf-var",
    }
    p = case / "profile"
    p.write_text("selected_scheme scheme-full\nbinary_x86_64-linux 1\n"
                 + "".join(f"{name} {value}\n" for name, value in values.items())
                 + "instopt_adjustpath 0\ninstopt_adjustrepo 0\n"
                   "instopt_letter 1\ninstopt_portable 0\n"
                   "tlpdbopt_install_docfiles 0\ntlpdbopt_install_srcfiles 0\n"
                   "tlpdbopt_desktop_integration 0\ntlpdbopt_file_assocs 0\n"
                   "tlpdbopt_autobackup 0\n")
    return p, dest, {f"TEXLIVE_INSTALL_{k}": str(v)
                     for k, v in values.items() if k != "TEXDIR"}


def qualify(tree, root, agents):
    base = {"PATH": PATH, "LC_ALL": "C", "HOME": str(directory(root / "home")),
            "TMPDIR": str(directory(root / "tmp"))}
    signer = directory(root / "sign")
    agents.append(signer)
    authorized = make_key(signer, base, "authorized")
    known = make_key(signer, base, "known")
    unknown = make_key(signer, base, "unknown")
    public = gpg(signer, base, "--export", authorized[0], known[0])
    ca, cert, key = make_tls(root, base)

    server = FixtureServer(("127.0.0.1", 0), Handler)
    server.routes = {}
    server.requests = []
    server.errors = []
    sslctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    sslctx.load_cert_chain(cert, key)
    server.socket = sslctx.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    count = 0
    signatures = {}

    def signed(data, signing):
        checksum = hashlib.sha512(data).hexdigest().encode() + b"  texlive.tlpdb\n"
        k = (checksum, signing)
        if k not in signatures:
            signatures[k] = gpg(signer, base, "--armor", "--detach-sign",
                                "--local-user", signing[1] + "!", input=checksum)
        return checksum, signatures[k]

    def test(label, *, data=None, signing=authorized, manifest="authorized",
             mode="xz", change=None, reject=None, expected_status=None,
             trust=True, hostname="127.0.0.1", cli=None):
        nonlocal count
        count += 1
        case = directory(root / f"case-{count:02}")
        home = directory(case / "home")
        temp = directory(case / "tmp")
        directory(case / "xdg")
        public_home = directory(case / "gpg")
        agents.append(public_home)
        # No private keys enter the installer process.
        gpg(public_home, base, "--import", input=public)
        conf = case / "signers.conf"
        pair = " ".join(authorized)
        manifest_data = {
            "authorized": pair + "\n",
            "multiple": " ".join(known) + "\n" + pair + "\n",
            "wrong": authorized[0] + " " + known[1] + "\n",
            "empty": "# no authorized keys\n",
            "malformed": pair + "\ninvalid row\n",
        }
        if manifest != "missing":
            conf.write_text(manifest_data[manifest])
        p, dest, envpaths = profile(case)
        env = dict(base, HOME=str(home), TMPDIR=str(temp),
                   XDG_CONFIG_HOME=str(case / "xdg"),
                   GNUPGHOME=str(public_home), TL_GNUPGHOME=str(public_home),
                   TL_GNUPG="/usr/bin/gpg",
                   TL_GNUPGARGS="--no-options --batch --no-tty --no-auto-key-retrieve --no-auto-key-import --lock-never",
                   BIPP_TEXLIVE_REQUIRE_VERIFICATION="1",
                   BIPP_TEXLIVE_EXPECTED_YEAR="2026",
                   BIPP_TEXLIVE_AUTHORIZED_SIGNERS=str(conf),
                   TEXLIVE_INSTALL_NO_RESUME="1",
                   TEXLIVE_DOWNLOADER="curl",
                   TEXLIVE_INSTALL_PREFIX=str(dest),
                   **envpaths)
        if trust:
            env["CURL_CA_BUNDLE"] = str(ca)
            env["SSL_CERT_FILE"] = str(ca)
        else:
            (home / ".curlrc").write_text("insecure\n")
        data = db() if data is None else data
        digest, sig = signed(data, signing)
        prefix = f"/case-{count:02}/tlnet/"
        payload = data
        if change == "data":
            payload = data + b"# unsigned mutation\n"
        if change == "bad-before-parse":
            payload = b"definitely not a TLPDB\n"
        routes = {DATABASE + ".sha512": digest,
                  DATABASE + ".sha512.asc": sig}
        if mode == "xz":
            routes[DATABASE + ".xz"] = lzma.compress(payload)
        elif mode == "plain":
            routes[DATABASE] = payload
        elif mode == "bad-xz":
            # A recognized XZ stream with its trailer truncated: xz -dcf
            # must report decompression failure, allowing the plain fallback.
            routes[DATABASE + ".xz"] = lzma.compress(payload)[:-8]
            routes[DATABASE] = payload
        elif mode == "unrecognized-xz":
            # xz -dcf can copy unrecognized bytes through unchanged, with
            # status zero. The signed database digest must still reject them.
            # A valid plain database is available but must not be requested
            # after the cryptographic failure.
            routes[DATABASE + ".xz"] = b"not compressed data"
            routes[DATABASE] = payload
        else:
            raise RuntimeError("invalid fixture mode")
        if change == "checksum":
            routes[DATABASE + ".sha512"] = digest + b"changed\n"
        elif change == "signature":
            routes[DATABASE + ".sha512.asc"] = signed(db(("2025",)), signing)[1]
        elif change == "missing-signature":
            del routes[DATABASE + ".sha512.asc"]
        elif change == "missing-checksum":
            del routes[DATABASE + ".sha512"]
        server.routes = {prefix + k: v for k, v in routes.items()}
        server.requests.clear()
        repo = f"https://{hostname}:{server.server_port}{prefix.rstrip('/')}"
        args = ["/usr/bin/perl", str(tree / "install-tl"),
                "--no-installation", "--no-interaction", "--verify-downloads",
                "--no-persistent-downloads", "--no-prefetch",
                "--repository", repo, "--profile", str(p)]
        if cli == "disable-verification":
            args[4] = "--no-verify-downloads"
        elif cli == "wrong-year":
            env["BIPP_TEXLIVE_EXPECTED_YEAR"] = "2027"
        result = subprocess.run(args, env=env, cwd=case, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=90)
        out = result.stdout.decode(errors="replace")
        requests = list(server.requests)
        try:
            require(not os.path.lexists(dest), "installation destination created")
            allowed = {prefix + DATABASE + suffix for suffix in
                       ("", ".xz", ".sha512", ".sha512.asc")}
            require(all(path in allowed for path, _ in requests),
                    f"unexpected HTTP request: {requests}")
            require(not server.errors, f"server errors: {server.errors}")
            if reject is None:
                require(result.returncode == 0, "positive control returned nonzero")
                require(PASS_RELEASE in out, "missing authenticated-release diagnostic")
                require("(verified)" in out, "missing verified installer report")
                require(f"Installing to: {dest / '2026'}" in out,
                        "missing expected private target")
                require(STOP in out, "missing no-installation termination")
                expected = {(prefix + DATABASE + ".sha512", 200),
                            (prefix + DATABASE + ".sha512.asc", 200)}
                if mode == "xz":
                    expected.add((prefix + DATABASE + ".xz", 200))
                else:
                    expected.update({(prefix + DATABASE, 200),
                                     (prefix + DATABASE + ".xz",
                                      404 if mode == "plain" else 200)})
                require(set(requests) == expected and len(requests) == len(expected),
                        f"incorrect request sequence/inventory: {requests}")
            else:
                require(result.returncode == 1, "negative case did not exit via expected policy failure (1)")
                require(reject in out, "missing rejection diagnostic: " + reject)
                require(PASS_RELEASE not in out and STOP not in out
                        and "Installing to:" not in out,
                        "negative case advanced past repository acceptance")
                if expected_status is not None:
                    require(f"(status {expected_status})" in out, "wrong verification status")
                if not trust or hostname != "127.0.0.1":
                    require(not requests, "TLS rejection unexpectedly reached HTTP handler")
                    require("curl: (60)" in out, "failure was not a TLS certificate rejection")
                elif cli is not None:
                    require(not requests, "CLI rejection unexpectedly reached repository")
                else:
                    fetches = [(prefix + DATABASE + ".xz", 200 if mode != "plain" else 404)]
                    if mode in ("plain", "bad-xz"):
                        fetches.append((prefix + DATABASE, 200))
                    fetches.append((prefix + DATABASE + ".sha512",
                                    404 if change == "missing-checksum" else 200))
                    if change != "missing-checksum":
                        fetches.append((prefix + DATABASE + ".sha512.asc",
                                        404 if change == "missing-signature" else 200))
                    require(requests == fetches,
                            f"negative case did not exercise expected request path: {requests}")
            print(f"ok {count} - {label}", flush=True)
        except Exception:
            print(f"not ok {count} - {label}\n# exit={result.returncode}\n"
                  f"# requests={requests}\n{out}", flush=True)
            raise

    policy = "BIPP release policy: "
    crypto = "BIPP security policy: repository verification failed"
    auth = "BIPP signer authorization: "
    try:
        test("AR-01: authenticated exact-year compressed database")
        test("AR-02: authenticated plain database fallback", mode="plain")
        test("AR-03: authenticated plain fallback after truncated XZ stream", mode="bad-xz")
        test("AR-04: authenticated earlier year", data=db(("2025",)),
             reject=policy + "repository release mismatch (expected 2026, found release/2025)")
        test("AR-05: authenticated later year", data=db(("2027",)),
             reject=policy + "repository release mismatch (expected 2026, found release/2027)")
        test("AR-06: authenticated missing config", data=db(config=False),
             reject=policy + "missing 00texlive.config record")
        test("AR-07: authenticated missing release", data=db(()),
             reject=policy + "expected exactly one release dependency")
        test("AR-08: authenticated release suffix", data=db(("2026-test",)),
             reject=policy + "invalid repository release dependency")
        test("AR-09: authenticated duplicate release", data=db(("2026", "2026")),
             reject=policy + "expected exactly one release dependency")
        test("AR-10: authenticated conflicting release", data=db(("2026", "2027")),
             reject=policy + "expected exactly one release dependency")
        test("AR-11: authenticated duplicate config", data=db(duplicate=True),
             reject=policy + "duplicate 00texlive.config record")
        test("AR-12: modified database", change="data", reject=crypto, expected_status=1)
        test("AR-13: modified checksum", change="checksum", reject=crypto, expected_status=2)
        test("AR-14: missing checksum", change="missing-checksum", reject=crypto, expected_status=-1)
        test("AR-15: missing signature", change="missing-signature", reject=crypto, expected_status=-2)
        test("AR-16: signature over different checksum", change="signature", reject=crypto, expected_status=2)
        test("AR-17: unknown signing key", signing=unknown, reject=crypto, expected_status=-4)
        test("AR-18: known unauthorized signer", signing=known, reject=auth + "unauthorized fingerprint pair", expected_status=2)
        test("AR-19: wrong signing fingerprint", manifest="wrong", reject=auth + "unauthorized fingerprint pair", expected_status=2)
        test("AR-20: missing signer manifest", manifest="missing", reject=auth + "manifest unavailable", expected_status=2)
        test("AR-21: empty signer manifest", manifest="empty", reject=auth + "empty manifest", expected_status=2)
        test("AR-22: malformed signer manifest", manifest="malformed", reject=auth + "malformed manifest", expected_status=2)
        test("AR-23: authorized signer among multiple pairs", manifest="multiple")
        test("AR-24: authentication before database parsing", change="bad-before-parse", reject=crypto, expected_status=1)
        test("AR-25: modified plain fallback database", mode="plain", change="data",
             reject=crypto, expected_status=1)
        test("AR-26: certificate untrusted despite insecure curlrc", trust=False,
             reject="could not get texlive.tlpdb")
        test("AR-27: certificate hostname mismatch", hostname="localhost",
             reject="could not get texlive.tlpdb")
        test("AR-28: CLI disables verification", cli="disable-verification",
             reject=policy + "require --verify-downloads")
        test("AR-29: CLI expected year differs from installer", cli="wrong-year",
             reject=policy + "invalid expected release year")
        test("AR-30: unrecognized compressed-endpoint bytes rejected by checksum",
             mode="unrecognized-xz", reject=crypto, expected_status=1)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patched_tree", type=Path)
    args = parser.parse_args()
    require(os.geteuid() != 0, "run as an ordinary, unprivileged user")
    tree = args.patched_tree.resolve(strict=True)
    for filename, expected in DIGESTS.items():
        require(hashlib.sha256((tree / filename).read_bytes()).hexdigest() == expected,
                f"unqualified source: {filename}")
    for cmd in ("perl", "curl", "gpg", "gpgconf", "openssl", "xz"):
        require(shutil.which(cmd, path=PATH), f"required program missing: {cmd}")
    with tempfile.TemporaryDirectory(prefix="bipp-ri-i03.", dir="/tmp") as temp:
        agents = []
        try:
            count = qualify(tree, Path(temp), agents)
        finally:
            failures = []
            for home in agents:
                try:
                    run(["gpgconf", "--homedir", home, "--kill", "gpg-agent"],
                        {"PATH": PATH, "HOME": str(Path(temp) / "home"), "LC_ALL": "C"})
                except Exception as exc:
                    failures.append(f"{home}: {exc}")
            require(not failures, "isolated GnuPG agent cleanup failed: " + "; ".join(failures))
    print(f"1..{count}\n# {count}/{count} passed; private destinations remained absent")


if __name__ == "__main__":
    main()
