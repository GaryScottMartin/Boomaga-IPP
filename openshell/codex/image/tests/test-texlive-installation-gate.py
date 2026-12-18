#!/usr/bin/env python3
"""RI-I05c: actual strict installer gate against signed HTTPS fixtures.

Ordinary user only. The unmodified five-patch installer is used for read-only
cases. For simulated validator results and first-write ordering, a private
copy replaces only the helper invocation and/or the first persistent mkdir
with a sentinel. No actual installation or privileged operation occurs.
"""
import argparse
import hashlib
import importlib.util
import lzma
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading

PROFILE = "a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd"
HELPER = "3ce757a6a68b0375c80338b7dfbd11c1196309c64051c9af436fd52a74a8f647"
INSTALLER = "3949c9e4e174631a63a99c863a863da2a2578c1962afcb252834138444a5ea10"
PF = "1ecd27754999a69772c71b8f5e214cfc0b5ec503188cac44bf4f1d844020a8b7"
AR = "da3f6cbe57d4267f051a83b0ce91ec1a9894ef313ee1cc261a52b9e37056ae55"
GATE = "BIPP installation gate: "
PASSED = GATE + "approved profile and destination validated"
STOP = "FIXTURE STOP: before first persistent mkdir"
BYTES = 15 * 4096
REAL_PREFIX = Path("/usr/local/texlive")
REQUIRED = ["--no-interaction", "--verify-downloads",
            "--no-persistent-downloads", "--no-prefetch", "--no-continue"]
OBS = ["--no-installation", "--bipp-installation-preflight-only"]
MODULES = {
    "tlpkg/TeXLive/TLPDB.pm": "a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90",
    "tlpkg/TeXLive/TLCrypto.pm": "0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd",
    "tlpkg/TeXLive/TLConfig.pm": "ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e",
    "tlpkg/TeXLive/TLUtils.pm": "9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23",
}


def require(cond, message):
    if not cond:
        raise RuntimeError(message)


def verify(path, digest):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f"unqualified input: {path}")
    return data


def load(path, digest, name):
    verify(path, digest)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fixture_data(pf, mutation="", blocks="5", binary="7"):
    base = pf.db(mutation)
    # An independent, small arithmetic oracle: 5 run blocks, 3 binary
    # package run blocks, 7 matching architecture blocks, 999 unselected.
    def add(name, text):
        nonlocal base
        token = f"name {name}\n".encode()
        require(base.count(token) == 1, f"fixture name {name}")
        start = base.index(token)
        end = base.index(b"\n\n", start)
        base = base[:end] + b"\n" + text.encode() + base[end:]
    add("leaf", f"runfiles size={blocks}\n texmf-dist/tex/fixture.tex")
    add("tex.x86_64-linux", f"runfiles size=3\n texmf-dist/fixture.txt\n"
        f"binfiles arch=x86_64-linux size={binary}\n bin/x86_64-linux/fixture")
    add("tex.aarch64-linux", "runfiles size=999\n texmf-dist/unselected.txt")
    return base


def replace_once(text, old, new):
    require(text.count(old) == 1, "instrumentation anchor changed")
    return text.replace(old, new, 1)


def tree_copy(original, path, validator, mode):
    shutil.copytree(original, path)
    helper = path / "bipp" / "validate-texlive-destination.py"
    helper.parent.mkdir(mode=0o700)
    if mode != "missing":
        helper.write_bytes(validator if mode != "modified" else b"X" + validator[1:])
        helper.chmod(0o600)
    if mode == "symlink":
        target = helper.with_name("actual.py")
        helper.rename(target)
        helper.symlink_to(target.name)
    if mode == "hardlink":
        os.link(helper, helper.with_name("alias.py"))
    if mode == "writable":
        helper.chmod(0o666)
    source = path / "install-tl"
    text = source.read_text()
    if mode not in ("real", "missing", "modified", "symlink", "hardlink", "writable"):
        text = replace_once(text, '  mkdirhier "$vars{\'TEXDIR\'}";',
                            '  print "FIXTURE STOP: before first persistent mkdir\\n"; exit 42;')
        if mode != "real-stop":
            original_call = '''  return system { "/usr/bin/python3" } "/usr/bin/python3", "-I", $helper,
    "--year", "2026", "--profile", $opt_profile, "--selected-bytes", $bytes;'''
            status = {"ok": 0, "exit1": 256, "signal": 15, "execfail": -1,
                      "effective": 0, "other-arch": 0, "collection": 0,
                      "lost": 0}[mode]
            text = replace_once(text, original_call,
                f'  info("FIXTURE VALIDATOR: $helper | 2026 | $opt_profile | $bytes\\n");\n  return {status};')
            changes = {"effective": '$vars{"instopt_adjustpath"} = 1;',
                       "other-arch": '$vars{"binary_aarch64-linux"} = 1;',
                       "collection": '$vars{"collection-unapproved"} = 1;',
                       "lost": '$tlpdb->is_verified(0);'}
            if mode in changes:
                text = replace_once(text, "  bipp_check_effective_profile();",
                                    "  " + changes[mode] + "\n  bipp_check_effective_profile();") if mode != "lost" else replace_once(
                    text, '  bipp_gate_die("installation gate not configured") unless $bipp_installation_gate;',
                    '  bipp_gate_die("installation gate not configured") unless $bipp_installation_gate;\n  ' + changes[mode])
        source.write_text(text)
    return path


def qualify(args, root):
    pf = load(args.preflight_harness, PF, "pf")
    h = load(args.repository_harness, AR, "ar")
    rendered = verify(args.profile, PROFILE)
    validator = verify(args.validator, HELPER)
    verify(args.tree / "install-tl", INSTALLER)
    for filename, digest in MODULES.items():
        verify(args.tree / filename, digest)
    require(not (args.tree / "bipp").exists(), "reference tree already contains helper")
    modes = ("real", "real-stop", "ok", "exit1", "signal", "execfail",
             "missing", "modified", "symlink", "hardlink", "writable",
             "effective", "other-arch", "collection", "lost")
    trees = {mode: tree_copy(args.tree, root / ("tree-" + mode), validator, mode)
             for mode in modes}
    base = {"PATH": h.PATH, "LC_ALL": "C", "HOME": str(h.directory(root/"home")),
            "TMPDIR": str(h.directory(root/"tmp"))}
    agents = []
    server = thread = None
    count = 0
    prefix_before = os.path.lexists(REAL_PREFIX)
    try:
        env0 = dict(base, BIPP_TEXLIVE_REQUIRE_VERIFICATION="1",
                    BIPP_TEXLIVE_EXPECTED_YEAR="2026", TEXLIVE_INSTALL_NO_RESUME="1",
                    TEXLIVE_DOWNLOADER="curl")
        signatures = {}
        if args.source_only:
            stub = h.directory(root/"stub")
            (stub/"BIPPFixture.pm").write_text(pf.STUB)
        else:
            signer = h.directory(root / "sign")
            agents.append(signer)
            pair = h.make_key(signer, base, "installation-gate")
            public = h.gpg(signer, base, "--export", pair[0])
            public_home = h.directory(root / "public")
            agents.append(public_home)
            h.gpg(public_home, base, "--import", input=public)
            ca, cert, key = h.make_tls(root, base)
            server = h.FixtureServer(("127.0.0.1", 0), h.Handler)
            server.routes, server.requests, server.errors = {}, [], []
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, key)
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            manifest = root / "signers.conf"
            manifest.write_text(" ".join(pair) + "\n")
            env0.update(GNUPGHOME=str(public_home), TL_GNUPGHOME=str(public_home),
                        TL_GNUPG="/usr/bin/gpg",
                        TL_GNUPGARGS="--no-options --batch --no-tty --no-auto-key-retrieve --no-auto-key-import --lock-never",
                        BIPP_TEXLIVE_AUTHORIZED_SIGNERS=str(manifest),
                        CURL_CA_BUNDLE=str(ca), SSL_CERT_FILE=str(ca))

        def test(label, mode="real", expect=1, diagnostic="", early=False,
                 flags=None, add=(), omit=(), env_changes=None, profile_change=None,
                 mutation="", blocks="5", binary="7", tamper=False,
                 expected_bytes=BYTES, success=False, boundary=False, historical=False):
            nonlocal count
            case = h.directory(root / f"case-{count+1:02}")
            profile = case / "profile"
            profile.write_bytes(rendered)
            profile.chmod(0o600)
            if profile_change == "modified":
                profile.write_bytes(rendered.replace(b"scheme-full", b"scheme-small"))
            elif profile_change == "mode":
                profile.chmod(0o644)
            elif profile_change == "link":
                profile.rename(case/"actual")
                profile.symlink_to("actual")
            elif profile_change == "hardlink":
                os.link(profile, case/"alias")
            elif profile_change == "missing":
                profile.unlink()
            data = fixture_data(pf, mutation, blocks, binary)
            env = dict(env0, HOME=str(h.directory(case/"home")),
                       TMPDIR=str(h.directory(case/"tmp")), XDG_CONFIG_HOME=str(h.directory(case/"xdg")))
            if args.source_only:
                fixture = case/"fixture.tlpdb"
                fixture.write_bytes(data)
                events = case/"events"
                env.update(PERL5LIB=f"{trees[mode]/'tlpkg'}:{stub}", PERL5OPT="-MBIPPFixture",
                           BIPP_TEST_DATABASE=str(fixture), BIPP_TEST_EVENTS=str(events))
                repo = "https://example.invalid/tlnet"
            else:
                checksum = hashlib.sha512(data).hexdigest().encode() + b"  texlive.tlpdb\n"
                if checksum not in signatures:
                    signatures[checksum] = h.gpg(signer, base, "--armor", "--detach-sign",
                                                 "--local-user", pair[1]+"!", input=checksum)
                prefix = f"/case-{count+1:02}/tlnet/"
                server.routes = {prefix+h.DATABASE+".xz": lzma.compress(data + (b"\n" if tamper else b"")),
                                 prefix+h.DATABASE+".sha512": checksum,
                                 prefix+h.DATABASE+".sha512.asc": signatures[checksum]}
                server.requests.clear()
                repo = f"https://127.0.0.1:{server.server_port}{prefix.rstrip('/')}"
            for k, v in (env_changes or {}).items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = v
            cli = [x for x in REQUIRED if x not in omit] + (OBS if flags is None else flags)
            cli += ["--profile", str(profile), "--repository", repo, *add]
            # Any actual-install fixture is instrumented at the first mkdir;
            # the real unmodified tree is never invoked with installation enabled.
            require("--no-installation" in cli or mode not in
                    ("real", "missing", "modified", "symlink", "hardlink", "writable"),
                    "unsafe actual-install fixture")
            result = pf.call(["/usr/bin/perl", str(trees[mode]/"install-tl"), *cli], env, case)
            out = result.stdout.decode(errors="replace")
            try:
                require(result.returncode == expect, f"exit {result.returncode} != {expect}")
                require(diagnostic in out, f"missing diagnostic {diagnostic!r}")
                require((PASSED in out) == success, "unexpected gate acceptance state")
                require((STOP in out) == boundary, "unexpected first-write boundary")
                if success or mode in ("exit1", "signal", "execfail"):
                    marker = f"FIXTURE VALIDATOR: {trees[mode]}/bipp/validate-texlive-destination.py | 2026 | {profile} | {expected_bytes}"
                    require(marker in out, "validator argument mismatch")
                    require(GATE+f"selected installed bytes {expected_bytes}" in out, "size mismatch")
                    require(out.index("BIPP package preflight: validated ") < out.index(marker),
                            "validator preceded metadata preflight")
                    if boundary:
                        require(out.index(marker) < out.index(PASSED) < out.index(STOP), "invalid gate/write ordering")
                else:
                    require("FIXTURE VALIDATOR:" not in out, "unexpected simulated validator invocation")
                if historical:
                    require(GATE not in out, "historical mode changed")
                if args.source_only:
                    expected = [] if early else [repo+"/"+h.DATABASE+".xz", repo+"/"+h.DATABASE]
                    observed = events.read_text().splitlines() if events.exists() else []
                    require(observed == expected, f"unexpected fixture requests {observed}")
                else:
                    expected = [] if early else [(prefix+h.DATABASE+s, 200) for s in (".xz",".sha512",".sha512.asc")]
                    require(server.requests == expected, f"unexpected requests {server.requests}")
                    require(not server.errors, f"server errors {server.errors}")
                require(os.path.lexists(REAL_PREFIX) == prefix_before, "production prefix inventory changed")
                require(not (case/"destination").exists(), "private destination created")
            except BaseException:
                print(out, flush=True)
                raise
            count += 1
            print(f"ok {count} - {label}", flush=True)

        test("IG-01: unmodified observational gate refuses ordinary user",
             diagnostic="production destination guard requires effective UID 0")
        test("IG-02: observational positive control (simulated validator)", mode="ok",
             expect=0, diagnostic=pf.STOP, success=True)
        test("IG-03: actual first-write boundary (simulated validator)", mode="ok",
             flags=["--installation"], expect=42, diagnostic=STOP, success=True, boundary=True)
        test("IG-04: actual gate propagates real unprivileged validator rejection", mode="real-stop",
             flags=["--installation"], diagnostic="production destination guard requires effective UID 0")
        for mode in ("exit1", "signal", "execfail"):
            for actual in (False, True):
                test(f"IG-05: validator {mode}; actual={actual}", mode=mode,
                     flags=["--installation"] if actual else OBS, diagnostic="destination validator failed")
        for mode in ("missing", "modified", "symlink", "hardlink", "writable"):
            test(f"IG-06: {mode} validator", mode=mode, diagnostic="destination validator")
        for change in ("modified", "mode", "link", "hardlink", "missing"):
            test(f"IG-07: {change} rendered profile", profile_change=change, early=True, diagnostic=GATE)
        for flag in REQUIRED:
            # Verification and interaction have earlier release-policy checks.
            # Remove verification only with explicit negative option to avoid default.
            alt = ("--no-verify-downloads",) if flag == "--verify-downloads" else ()
            test(f"IG-08: missing required {flag}", omit=(flag,), add=alt, early=True, diagnostic="BIPP ")
        for extra in ("--texdir", "--scheme", "--force-platform", "--init-from-profile",
                      "--texmfhome", "--texmflocal", "--texmfsysvar", "--texmfsysconfig",
                      "--texmfconfig", "--texmfvar", "--paper", "--custom-bin"):
            test(f"IG-09: unauthorized {extra}", add=(extra,"fixture"), early=True, diagnostic=GATE)
        for extra in ("--portable", "--src-install", "--doc-install", "--no-warn-checksums",
                      "--no-interaction", "--prefetch", "--persistent-downloads",
                      "--continue", "--bipp-preflight-only"):
            test(f"IG-10: conflicting or duplicate {extra}", add=(extra,), early=True, diagnostic="--prefetch= and --no-prefetch are incompatible" if extra=="--prefetch" else GATE)
        for key in ("TEXLIVE_INSTALL_PREFIX", "TEXLIVE_INSTALL_TEXMFHOME", "TEXLIVE_INSTALL_PAPER",
                    "TEXLIVE_INSTALL_NO_DISKCHECK", "TL_INSTALL_NO_DISKCHECK",
                    "TEXLIVE_DOWNLOAD_PROGRAM", "TL_DOWNLOAD_ARGS", "TEXMFCNF", "TEXMFHOME"):
            test(f"IG-11: environment override {key}", env_changes={key:"fixture"}, early=True, diagnostic=GATE)
        test("IG-12: downloader not curl", env_changes={"TEXLIVE_DOWNLOADER":"wget"}, early=True, diagnostic=GATE)
        test("IG-13: strict installation must explicitly opt in", mode="ok", flags=[], early=True, diagnostic=GATE)
        test("IG-14: observation requires strict policy", env_changes={"BIPP_TEXLIVE_REQUIRE_VERIFICATION":None}, early=True, diagnostic=GATE)
        test("IG-15: observation conflicts with actual installation", mode="ok",
             flags=["--installation","--bipp-installation-preflight-only"], early=True, diagnostic=GATE)
        for mode in ("effective","other-arch","collection","lost"):
            test(f"IG-16: simulated changed {mode} state", mode=mode,
                 flags=["--installation"], diagnostic="BIPP ")
        for mutation in ("missing-leaf","unresolved","year","unsplit"):
            test(f"IG-17: authenticated metadata fault {mutation}", mode="ok",
                 flags=["--installation"], mutation=mutation, diagnostic="BIPP ")
        if not args.source_only:
            test("IG-18: changed signed database rejected before gate", mode="ok",
                 flags=["--installation"], tamper=True, diagnostic="BIPP security policy")
        for blocks in ("-1","1e3","01","9223372036854775807"):
            test(f"IG-19: invalid or out-of-range run blocks {blocks}", mode="ok",
                 blocks=blocks, diagnostic=GATE)
        test("IG-20: exact large integer capacity without floating point", mode="ok",
             blocks="2199023255552", binary="7",
             expected_bytes=(2199023255552+10)*4096, expect=0, success=True)
        test("IG-21: historical repository-only mode", flags=["--no-installation"],
             expect=0, diagnostic=pf.STOP, historical=True)
        test("IG-22: historical package-preflight-only mode", flags=["--no-installation","--bipp-preflight-only"],
             expect=0, diagnostic="BIPP package preflight: validated", historical=True)
    finally:
        if server is not None:
            if thread is not None:
                server.shutdown()
            server.server_close()
            if thread is not None:
                thread.join(timeout=5)
        for home in agents:
            h.run(["gpgconf","--homedir",home,"--kill","gpg-agent"], base)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("tree", type=Path)
    for name in ("profile","validator","preflight-harness","repository-harness"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--source-only", action="store_true", help="controlled authentication, not a cryptographic qualification")
    args = parser.parse_args()
    require(os.geteuid() != 0, "run as ordinary user, never sudo")
    for name in ("tree","profile","validator","preflight_harness","repository_harness"):
        setattr(args,name,getattr(args,name).resolve(strict=True))
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory(prefix="bipp-ri-i05c.", dir="/tmp") as temp:
        count = qualify(args, Path(temp))
    mode = "controlled authentication (source only)" if args.source_only else "signed HTTPS"
    print(f"1..{count}\n# {count}/{count} passed; {mode}; no actual installation attempted")


if __name__ == "__main__":
    main()
