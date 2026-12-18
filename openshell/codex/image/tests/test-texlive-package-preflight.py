#!/usr/bin/env python3
"""RI-I04: selected container metadata and real installer write ordering.

Default: exercise the actual installer against controlled signed HTTPS
repositories, plus source-level fixture tests. --source-only runs the
controlled-authentication fixture tests only (not a crypto qualification).
All destinations are private and must remain absent. No successful actual
installation is attempted. Uses the unmodified accepted RI-I03 helpers.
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
from dataclasses import dataclass

DIGESTS = {
    "install-tl": "6509075f527c92b3b17d66e6e65021af2052b08c79fa5e98f51823f1def06403",
    "tlpkg/TeXLive/TLPDB.pm": "a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90",
    "tlpkg/TeXLive/TLCrypto.pm": "0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd",
    "tlpkg/TeXLive/TLConfig.pm": "ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e",
    "tlpkg/TeXLive/TLUtils.pm": "9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23",
}
HELPER_DIGEST = "da3f6cbe57d4267f051a83b0ce91ec1a9894ef313ee1cc261a52b9e37056ae55"
CHECKSUM = "a" * 128
POLICY = "BIPP package preflight: "
PASS = POLICY + "validated {n} packages; {n} main, {src} source, {doc} doc containers"
STOP = "Not doing installation due to --no-installation, terminating here."

# Source-only fixture: interpose only transport and authentication.
# The actual installer parser, dependency resolver, gate and CLI run intact.
# Never permit a package fetch or a real external connection.
STUB = r'''
package BIPPFixture;
use strict;
use warnings;
use TeXLive::TLUtils;
use TeXLive::TLCrypto;
use File::Copy qw(copy);
no warnings 'redefine';
*TeXLive::TLUtils::download_file = sub {
    my ($url, $dest) = @_;
    open(my $fh, '>>', $ENV{'BIPP_TEST_EVENTS'}) or die "event: $!";
    print $fh "$url\n";
    close($fh) or die "event close: $!";
    return 0 if $url eq 'https://example.invalid/tlnet/tlpkg/texlive.tlpdb.xz';
    die "Unexpected fixture URL: $url\n"
      unless $url eq 'https://example.invalid/tlnet/tlpkg/texlive.tlpdb';
    copy($ENV{'BIPP_TEST_DATABASE'}, $dest) or die "fixture copy: $!";
    return 1;
};
my $real_mkdirhier = \&TeXLive::TLUtils::mkdirhier;
*TeXLive::TLUtils::mkdirhier = sub {
    my ($path) = @_;
    my $dest = $ENV{'BIPP_TEST_DESTINATION'};
    if (defined($dest) && ($path eq $dest || index($path, "$dest/") == 0)) {
        print "FIXTURE STOP: before first persistent mkdir\n";
        exit 42;
    }
    return $real_mkdirhier->(@_);
};
*TeXLive::TLCrypto::setup_gpg = sub { return 1 };
*TeXLive::TLCrypto::verify_checksum_and_check_return =
    sub { return (1, $TeXLive::TLCrypto::VS_VERIFIED) };
1;
'''

# Direct source-object controls isolate the actual TLPDB gate and test
# states which the normal parser would reject or which need simulated mutation.
OBJECT_DRIVER = r'''
use strict;
use warnings;
use TeXLive::TLPDB;
use TeXLive::TLCrypto;
use File::Copy qw(copy);
my ($fixture,$action) = @ARGV;
my $root = "https://example.invalid/tlnet";
no warnings 'redefine';
local *TeXLive::TLUtils::download_file = sub {
    my ($url,$path)=@_;
    die "unexpected download: $url" unless $url eq "$root/tlpkg/texlive.tlpdb";
    copy($fixture,$path) or die "fixture copy: $!";
    return 1;
};
local *TeXLive::TLCrypto::verify_checksum_and_check_return =
    sub { return (1, $VS_VERIFIED) };
my $db = TeXLive::TLPDB->new(root=>$root, verify=>1, bipp_expected_year=>2026);
die "fixture database not loaded" unless $db;
my %selected = ('leaf'=>1);
$db->get_package('leaf')->containerchecksum('A' x 128) if $action eq 'uppercase';
$db->get_package('leaf')->containerchecksum('a' x 127) if $action eq 'short';
$db->get_package('leaf')->containerchecksum(('a' x 128)."\n") if $action eq 'newline';
$db->get_package('leaf')->containersize('-1') if $action eq 'size';
$db->is_verified(0) if $action eq 'lost-verification';
$db = TeXLive::TLPDB->new() if $action eq 'replacement';
$selected{'leaf'} = 0 if $action eq 'disabled';
$selected{'absent'} = 1 if $action eq 'unknown';
%selected=() if $action eq 'empty';
$::checksum_method = "" if $action eq 'no-method';
$db->bipp_preflight_selected_packages(\%selected,0,0);
print "OBJECT ACCEPTED\n";
'''


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def helpers(path):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == HELPER_DIGEST,
            "RI-I03 helper source is not the accepted baseline")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("ri03_helpers", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def db(mutation=""):
    def record(name, category="Package", deps=(), files=False, selected=True):
        out = [f"name {name}", f"category {category}", "revision 1"]
        out += [f"depend {d}" for d in deps]
        if selected:
            main_sum = CHECKSUM
            main_size = "256"
            if mutation == f"missing-{name}":
                main_sum = None
            if mutation == "bad-checksum" and name == "leaf":
                main_sum = "bad"
            if mutation == "uppercase-checksum" and name == "leaf":
                main_sum = "A" * 128
            if mutation == "missing-size" and name == "leaf":
                main_size = None
            if mutation == "zero-size" and name == "leaf":
                main_size = "0"
            if main_size is not None:
                out.append(f"containersize {main_size}")
            if main_sum is not None:
                out.append(f"containerchecksum {main_sum}")
        if files:
            for kind, field in (("src", "source"), ("doc", "doc")):
                if mutation == f"no-{field}-files":
                    continue
                if mutation not in (f"missing-{field}-size", "unsplit"):
                    out.append(f"{kind}containersize " +
                               ("0" if mutation == f"zero-{field}-size" else "128"))
                if mutation not in (f"missing-{field}-checksum", "unsplit"):
                    out.append(f"{kind}containerchecksum {CHECKSUM}")
                out += [f"{kind}files size=1", f" texmf-dist/{kind}/fixture.txt"]
        return "\n".join(out) + "\n\n"

    split = "0" if mutation == "unsplit" else "1"
    config = record("00texlive.config", "TLCore", [
        "release/" + ("2025" if mutation == "year" else "2026"),
        "container_split_src_files/" + ("2" if mutation == "bad-split" else split),
        "container_split_doc_files/" + split], selected=False)
    parts = [config,
             record("scheme-full", "Scheme", ["collection-basic"], selected=False),
             record("collection-basic", "Collection", ["rootpkg","texworks"]),
             record("rootpkg", deps=["leaf","tex.ARCH","texworks.ARCH"] +
                    (["missing-required"] if mutation == "unresolved" else [])),
             record("leaf", files=True),
             record("tex.x86_64-linux"),
             record("texworks"),
             # Unselected packages lack metadata; must not become preflight requirements.
             record("tex.aarch64-linux", selected=False),
             record("unselected", selected=False)]
    if mutation == "present-optional-arch":
        parts.append(record("texworks.x86_64-linux"))
    for name in ("texlive-scripts","kpathsea","hyphen-base"):
        if mutation == "missing-extra" and name == "hyphen-base":
            continue
        parts.append(record(name, "TLCore"))
    return "".join(parts).encode("ascii")


@dataclass(frozen=True)
class Case:
    label: str
    mutation: str = ""
    src: int = 0
    doc: int = 0
    reject: str = ""
    mode: str = "preflight"
    early: bool = False
    parser: bool = False

    def accepted(self):
        if self.mode in ("legacy", "repository-only"):
            return STOP
        src = int(self.src == 1 and self.mutation not in ("unsplit", "no-source-files"))
        doc = int(self.doc == 1 and self.mutation not in ("unsplit", "no-doc-files"))
        n=9 if self.mutation=="present-optional-arch" else 8
        return PASS.format(n=n,src=src,doc=doc)


CASES = [
    Case("complete closure including fileless collection and both selected binaries", "present-optional-arch"),
    Case("optional omitted .ARCH and unselected metadata are not required"),
    Case("enabled split source and documentation", src=1, doc=1),
    Case("disabled split metadata not required", "missing-source-checksum"),
    Case("disabled doc metadata not required", "missing-doc-checksum"),
    Case("no source files needs no source container", "no-source-files", src=1),
    Case("no doc files needs no doc container", "no-doc-files", doc=1),
    Case("unsplit containers need only main", "unsplit", src=1, doc=1),
    Case("missing selected ordinary checksum", "missing-leaf", reject=POLICY+"missing or invalid SHA-512 checksum for leaf (main)"),
    Case("missing fileless collection checksum", "missing-collection-basic", reject=POLICY+"missing or invalid SHA-512 checksum for collection-basic (main)"),
    Case("missing selected binary checksum", "missing-tex.x86_64-linux", reject=POLICY+"missing or invalid SHA-512 checksum for tex.x86_64-linux (main)"),
    Case("missing installer supplemental checksum", "missing-hyphen-base", reject=POLICY+"missing or invalid SHA-512 checksum for hyphen-base (main)"),
    Case("late selected package missing checksum", "missing-texworks", reject=POLICY+"missing or invalid SHA-512 checksum for texworks (main)"),
    Case("unresolved normal dependency", "unresolved", reject=POLICY+"unresolved selected dependency missing-required"),
    Case("missing supplemental dependency", "missing-extra", reject=POLICY+"unresolved selected dependency hyphen-base"),
    Case("missing main size", "missing-size", reject=POLICY+"missing or nonpositive container size for leaf (main)"),
    Case("zero main size", "zero-size", reject=POLICY+"missing or nonpositive container size for leaf (main)"),
    Case("required source checksum missing", "missing-source-checksum", src=1, reject=POLICY+"missing or invalid SHA-512 checksum for leaf (source)"),
    Case("required doc checksum missing", "missing-doc-checksum", doc=1, reject=POLICY+"missing or invalid SHA-512 checksum for leaf (doc)"),
    Case("required source size missing", "missing-source-size", src=1, reject=POLICY+"missing or nonpositive container size for leaf (source)"),
    Case("required doc size zero", "zero-doc-size", doc=1, reject=POLICY+"missing or nonpositive container size for leaf (doc)"),
    Case("invalid split option", "bad-split", reject=POLICY+"invalid repository container split option"),
    Case("invalid source option", src=2, reject=POLICY+"invalid source or documentation option"),
    Case("malformed checksum rejected by parser", "bad-checksum", reject="Invalid checksum value", parser=True),
    Case("uppercase checksum rejected by parser", "uppercase-checksum", reject="Invalid checksum value", parser=True),
    Case("actual install rejects late missing digest before mkdir", "missing-texworks", mode="install", reject=POLICY+"missing or invalid SHA-512 checksum for texworks (main)"),
    Case("actual install rejects unresolved dependency before mkdir", "unresolved", mode="install", reject=POLICY+"unresolved selected dependency missing-required"),
    Case("actual install rejects missing split checksum before mkdir", "missing-source-checksum", src=1, mode="install", reject=POLICY+"missing or invalid SHA-512 checksum for leaf (source)"),
    Case("repository-only historical path remains unchanged", "missing-leaf", mode="repository-only"),
    Case("preflight requires explicit no-installation", mode="unsafe-flag", early=True, reject=POLICY+"require strict --no-installation"),
    Case("preflight requires strict policy", mode="no-policy-flag", early=True, reject=POLICY+"require strict --no-installation"),
    Case("preflight requires readable profile", mode="no-profile", early=True, reject=POLICY+"require strict --no-installation"),
    Case("repository release still enforced", "year", reject="BIPP release policy: repository release mismatch"),
    Case("non-strict repository-only behavior preserved", "missing-leaf", mode="legacy"),
]
SOURCE_EXTRA = Case("actual install positive gate precedes first persistent mkdir",
                    mode="install-stop")


def case_env(h, base, case, tree, item):
    p, dest, envpaths = h.profile(case)
    s = p.read_text().replace("tlpdbopt_install_docfiles 0",
                              f"tlpdbopt_install_docfiles {item.doc}")
    s = s.replace("tlpdbopt_install_srcfiles 0", f"tlpdbopt_install_srcfiles {item.src}")
    p.write_text(s)
    env = dict(base, HOME=str(h.directory(case/"home")), TMPDIR=str(h.directory(case/"tmp")),
               XDG_CONFIG_HOME=str(h.directory(case/"xdg")), BIPP_TEXLIVE_REQUIRE_VERIFICATION="1",
               BIPP_TEXLIVE_EXPECTED_YEAR="2026", TEXLIVE_INSTALL_NO_RESUME="1",
               TEXLIVE_DOWNLOADER="curl", TEXLIVE_INSTALL_PREFIX=str(dest), **envpaths)
    if item.mode in ("no-policy-flag", "legacy"):
        del env["BIPP_TEXLIVE_REQUIRE_VERIFICATION"]
    args = ["/usr/bin/perl", str(tree/"install-tl"), "--no-interaction",
            "--verify-downloads", "--no-persistent-downloads", "--no-prefetch", "--no-continue"]
    if item.mode not in ("install", "install-stop", "unsafe-flag"):
        args.append("--no-installation")
    if item.mode not in ("install", "install-stop", "repository-only", "legacy"):
        args.append("--bipp-preflight-only")
    if item.mode != "no-profile":
        args += ["--profile", str(p)]
    return args, env, dest


def check_result(result, item, dest):
    out = result.stdout.decode(errors="replace")
    require(not os.path.lexists(dest), "private destination was created")
    if item.mode == "install-stop":
        marker="FIXTURE STOP: before first persistent mkdir"
        require(result.returncode==42 and marker in out and item.accepted() in out,
                "did not reach the controlled pre-write stop")
        require(out.index(item.accepted()) < out.index(marker),
                "preflight did not precede first persistent mkdir")
        return out
    if item.reject:
        require(result.returncode != 0, "negative control succeeded")
        if not item.parser:
            require(result.returncode == 1, "policy failure did not exit 1")
        require(item.reject in out, f"missing diagnostic: {item.reject}")
        require(POLICY+"validated " not in out and STOP not in out, "rejection advanced too far")
    else:
        require(result.returncode == 0, "positive control returned nonzero")
        require(item.accepted() in out and STOP in out, "missing positive diagnostic")
        if item.mode != "legacy":
            require("BIPP release policy: authenticated repository release 2026" in out,
                    "missing release authentication")
        if item.mode in ("repository-only", "legacy"):
            require(POLICY+"validated " not in out, "historical repository-only mode changed")
    return out


def call(args, env, cwd):
    return subprocess.run(args, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)


def source_cases(h, tree, root, emit):
    base = {"PATH": h.PATH, "LC_ALL":"C", "HOME":str(h.directory(root/"home"))}
    stub = h.directory(root/"stub")
    (stub/"BIPPFixture.pm").write_text(STUB)
    for i,item in enumerate([*CASES, SOURCE_EXTRA],1):
        case = h.directory(root/f"case-{i:02}")
        args,env,dest = case_env(h,base,case,tree,item)
        fixture = case/"fixture.tlpdb"
        fixture.write_bytes(db(item.mutation))
        events = case/"events"
        env.update(PERL5LIB=f"{tree/'tlpkg'}:{stub}", PERL5OPT="-MBIPPFixture",
                   BIPP_TEST_DATABASE=str(fixture), BIPP_TEST_EVENTS=str(events))
        if item.mode == "install-stop":
            env["BIPP_TEST_DESTINATION"]=str(dest)
        args += ["--repository","https://example.invalid/tlnet"]
        result = call(args,env,case)
        try:
            check_result(result,item,dest)
            actual = events.read_text().splitlines() if events.exists() else []
            # Exactly the database fetch(es); no package or other URL.
            expected = [] if item.early else ["https://example.invalid/tlnet/tlpkg/texlive.tlpdb.xz",
                                              "https://example.invalid/tlnet/tlpkg/texlive.tlpdb"]
            require(actual == expected, f"unexpected source requests: {actual}")
        except Exception:
            print(result.stdout.decode(errors="replace"))
            raise
        emit(f"PF-S{i:02}: {item.label}")
    objdir=h.directory(root/"objects")
    fixture=objdir/"fixture"
    fixture.write_bytes(db())
    for action, diagnostic in [
        ("good","OBJECT ACCEPTED"),
        ("uppercase", POLICY+"missing or invalid SHA-512 checksum"),
        ("short", POLICY+"missing or invalid SHA-512 checksum"),
        ("newline", POLICY+"missing or invalid SHA-512 checksum"),
        ("size", POLICY+"missing or nonpositive container size"),
        ("lost-verification","BIPP release policy: repository database not authenticated"),
        ("replacement","BIPP release policy: invalid expected release year"),
        ("disabled",POLICY+"unresolved selected dependency leaf"),
        ("unknown",POLICY+"unresolved selected dependency absent"),
        ("empty",POLICY+"empty or invalid selection"),
        ("no-method",POLICY+"SHA-512 checksum method unavailable"),
    ]:
        result=call(["/usr/bin/perl","-I",str(tree/"tlpkg"),"-e",OBJECT_DRIVER,str(fixture),action],
                    dict(base,TMPDIR=str(objdir),BIPP_TEXLIVE_REQUIRE_VERIFICATION="1"),objdir)
        out=result.stdout.decode(errors="replace")
        require(result.returncode == (0 if action=="good" else 1) and diagnostic in out,
                f"object {action}: {result.returncode}\n{out}")
        emit(f"PF-O: {action}")


def signed_cases(h,tree,root,emit):
    base={"PATH":h.PATH,"LC_ALL":"C","HOME":str(h.directory(root/"home")),
          "TMPDIR":str(h.directory(root/"tmp"))}
    agents=[]
    server=None
    thread=None
    try:
        signer=h.directory(root/"sign")
        agents.append(signer)
        pair=h.make_key(signer,base,"preflight")
        public=h.gpg(signer,base,"--export",pair[0])
        ca,cert,key=h.make_tls(root,base)
        server=h.FixtureServer(("127.0.0.1",0),h.Handler)
        server.routes={}
        server.requests=[]
        server.errors=[]
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert,key)
        server.socket=ctx.wrap_socket(server.socket,server_side=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        # Real authentication plus all required metadata branches,
        # including the actual-install negative controls. No positive
        # actual-install invocation is made in this network fixture.
        signatures={}
        for i,item in enumerate(CASES,1):
            case=h.directory(root/f"case-{i:02}")
            args,env,dest=case_env(h,base,case,tree,item)
            public_home=h.directory(case/"gpg")
            agents.append(public_home)
            h.gpg(public_home,base,"--import",input=public)
            conf=case/"signers.conf"
            conf.write_text(" ".join(pair)+"\n")
            env.update(GNUPGHOME=str(public_home), TL_GNUPGHOME=str(public_home),
                       TL_GNUPG="/usr/bin/gpg",
                       TL_GNUPGARGS="--no-options --batch --no-tty --no-auto-key-retrieve --no-auto-key-import --lock-never",
                       BIPP_TEXLIVE_AUTHORIZED_SIGNERS=str(conf),
                       CURL_CA_BUNDLE=str(ca), SSL_CERT_FILE=str(ca))
            data=db(item.mutation)
            checksum=hashlib.sha512(data).hexdigest().encode()+b"  texlive.tlpdb\n"
            if checksum not in signatures:
                signatures[checksum]=h.gpg(signer,base,"--armor","--detach-sign",
                                           "--local-user",pair[1]+"!",input=checksum)
            prefix=f"/case-{i:02}/tlnet/"
            server.routes={prefix+h.DATABASE+".xz":lzma.compress(data),
                           prefix+h.DATABASE+".sha512":checksum,
                           prefix+h.DATABASE+".sha512.asc":signatures[checksum]}
            server.requests.clear()
            repo=f"https://127.0.0.1:{server.server_port}{prefix.rstrip('/')}"
            args += ["--repository",repo]
            result=call(args,env,case)
            try:
                check_result(result,item,dest)
                expected=[] if item.early else [(prefix+h.DATABASE+s,200)
                          for s in (".xz",".sha512",".sha512.asc")]
                require(server.requests==expected, f"unexpected requests: {server.requests}")
                require(not server.errors,f"server errors: {server.errors}")
            except Exception:
                print(result.stdout.decode(errors="replace"))
                raise
            emit(f"PF-A{i:02}: {item.label}")
    finally:
        if server is not None:
            if thread is not None:
                server.shutdown()
            server.server_close()
            if thread is not None:
                thread.join(timeout=5)
        failures=[]
        for home in agents:
            try:
                h.run(["gpgconf","--homedir",home,"--kill","gpg-agent"],
                      {"PATH":h.PATH,"HOME":base["HOME"],"LC_ALL":"C"})
            except Exception as exc:
                failures.append(f"{home}: {exc}")
        require(not failures,"agent cleanup failed: "+"; ".join(failures))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patched_tree",type=Path)
    parser.add_argument("--ri-i03-harness",type=Path,
                        default=Path(__file__).with_name("test-texlive-authenticated-repository.py"))
    parser.add_argument("--source-only",action="store_true")
    args=parser.parse_args()
    require(os.geteuid()!=0,"run as an ordinary user")
    tree=args.patched_tree.resolve(strict=True)
    for path,digest in DIGESTS.items():
        require(hashlib.sha256((tree/path).read_bytes()).hexdigest()==digest,
                f"unqualified source: {path}")
    h=helpers(args.ri_i03_harness.resolve(strict=True))
    count=0
    def emit(label):
        nonlocal count
        count+=1
        print(f"ok {count} - {label}",flush=True)
    with tempfile.TemporaryDirectory(prefix="bipp-ri-i04.",dir="/tmp") as temp:
        root=Path(temp)
        source_cases(h,tree,h.directory(root/"source"),emit)
        if not args.source_only:
            signed_cases(h,tree,h.directory(root/"signed"),emit)
    mode="source only (controlled authentication)" if args.source_only else "source and signed HTTPS"
    print(f"1..{count}\n# {count}/{count} passed; {mode}; private destinations remained absent")


if __name__=="__main__":
    main()
