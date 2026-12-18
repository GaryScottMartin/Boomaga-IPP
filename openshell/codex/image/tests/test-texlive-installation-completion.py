#!/usr/bin/env python3
"""Source-level RI-I07a regression. Never runs a normal installation.

Actual installer integration uses a private copy with an unconditional
first-persistent-mkdir sentinel; source-only mode substitutes authentication
for local development, not formal qualification. All metadata/postprocessing
tests use extracted unchanged candidate routines and private fixtures.
"""
import argparse
import hashlib
import lzma
import os
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading

INSTALLER = "f04cf1b4f123a0f78791291bbc9a46be10cd62e186728088e6662a49aafdcc74"
MODULES = {
    "TLPDB": "a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90",
    "TLCrypto": "0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd",
    "TLConfig": "ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e",
    "TLUtils": "24a694d9b4256b2fdb7fa86e0d7134b9088325ce1708f4dfbdf68610a4cc019a",
}
IG = "288bbe76a38f4074793d41fd836290310684404e1172e5fa43569afe17bb49cb"
PREFIX = Path("/usr/local/texlive")
MARKER = "BIPP installation completion: PASS"
EXPECTED = "alpha\t12\nzeta.x86_64-linux\t34\n"
DIGEST = hashlib.sha256(EXPECTED.encode()).hexdigest()

DRIVER = r'''
use strict;
use warnings;
use TeXLive::TLConfig;
use TeXLive::TLPDB;
use TeXLive::TLPOBJ;
use TeXLive::TLCrypto;
use TeXLive::TLUtils qw(tldie tlwarn log info member install_packages);
use File::Path qw(make_path);
use IO::Handle;
my ($action,$root) = @ARGV;
my %vars = (TEXDIR=>$root, TEXMFSYSVAR=>"$root/texmf-var",
    tlpdbopt_install_srcfiles=>0, tlpdbopt_install_docfiles=>0,
    tlpdbopt_desktop_integration=>0, tlpdbopt_file_assocs=>0, tlpdbopt_post_code=>1);
my %install = ("alpha"=>1, "zeta.x86_64-linux"=>1);
my %bipp_repository_policy = (bipp_expected_year=>"2026");
my (%bipp_expected_packages, %bipp_expected_schemes);
my ($bipp_completion_config_category,$bipp_completion_minrelease,$bipp_completion_digest);
my ($opt_installation,$opt_strict,$opt_continue,$opt_debug_fakenet,$media,$opt_location,$location) = (1,1,0,0,"NET","","");
my ($tlpdb,$localtlpdb);
my $opt_in_place=0;
@::installation_failed_packages=();
$::opt_verbosity=0;
$::gui_mode=0;
sub short_time { return ""; }
sub create_profile { die "fixture: unexpected resume profile"; }
sub flushlog { die "fixture: unexpected resume log"; }
sub wndws { return 0; }
__SUBS__
sub pkg {
    my ($name,$category,$revision,@depends) = @_;
    my $p = TeXLive::TLPOBJ->new(name=>$name,category=>$category,revision=>$revision);
    $p->depends(@depends);
    return $p;
}
$tlpdb = TeXLive::TLPDB->new(bipp_expected_year=>2026);
$tlpdb->root("https://example.invalid/tlnet");
$tlpdb->{media}="NET";
$tlpdb->is_verified(1);
$tlpdb->verification_status($VS_VERIFIED);
$tlpdb->add_tlpobj(pkg("00texlive.config","TLCore",1,"release/2026","minrelease/2016"));
$tlpdb->add_tlpobj(pkg("alpha","Package",12));
$tlpdb->add_tlpobj(pkg("zeta.x86_64-linux","TLCore",34));
$tlpdb->add_tlpobj(pkg("scheme-small","Scheme",55,"alpha"));
$tlpdb->add_tlpobj(pkg("scheme-uncovered","Scheme",66,"absent"));
$tlpdb->add_tlpobj(pkg("not-selected","Package",99));
if ($action eq "predicate-legacy") {
    %bipp_repository_policy=();
    die "wrong mode" if bipp_actual_installation();
    print "PREDICATE OK\n"; exit 0;
}
if ($action eq "predicate-observe") {
    $opt_installation=0;
    die "wrong mode" if bipp_actual_installation();
    print "PREDICATE OK\n"; exit 0;
}
$opt_strict=0 if $action eq "no-strict";
$opt_continue=1 if $action eq "continue";
@::installation_failed_packages=("alpha") if $action eq "failed-package";
%install=() if $action eq "empty-selection";
$install{"absent"}=1 if $action eq "missing-source";
$install{"alpha"}=0 if $action eq "disabled-selection";
$install{"00texlive.config"}=1 if $action eq "admin-selected";
$tlpdb->get_package("alpha")->revision(undef) if $action eq "missing-source-revision";
$tlpdb->get_package("alpha")->revision("12x") if $action eq "invalid-source-revision";
$tlpdb->get_package("alpha")->revision(0) if $action eq "zero-source-revision";
$tlpdb->get_package("alpha")->category("Bad") if $action eq "invalid-source-category";
$tlpdb->get_package("00texlive.config")->depends("release/2026") if $action eq "missing-minrelease";
$tlpdb->is_verified(0) if $action eq "lost-authentication";
bipp_capture_completion_selection();
bipp_capture_completion_selection() if $action eq "double-capture";
$tlpdb->get_package("alpha")->revision(88) if $action eq "source-object-mutated";
$install{"alpha"}=0 if $action eq "changed-selection";
$install{"not-selected"}=1 if $action eq "expanded-selection";

$localtlpdb = TeXLive::TLPDB->new();
$localtlpdb->root($root);
$localtlpdb->add_tlpobj(pkg("00texlive.config","TLCore",undef,"release/2026","minrelease/2016"));
$localtlpdb->setting("available_architectures","x86_64-linux");
$localtlpdb->add_tlpobj(pkg("alpha","Package",12));
$localtlpdb->add_tlpobj(pkg("zeta.x86_64-linux","TLCore",34));
$localtlpdb->add_tlpobj(pkg("scheme-small","Scheme",55));
if ($action =~ /^package-stage-/) {
    my @calls;
    no warnings 'redefine';
    local *install_packages = sub {
        my ($source,$media,$dest,$list,$src,$doc,$retry,$cont) = @_;
        die "fixture: wrong package-stage flags" if $retry || $cont;
        push @calls, [@$list];
        print "PACKAGE STAGE ",scalar(@calls)," retry=$retry continue=$cont\n";
        return 0 if $action eq "package-stage-fail-first";
        return 0 if $action eq "package-stage-fail-second" && @calls==2;
        return 1;
    };
    local *TeXLive::TLPDB::save = sub { 1 };
    do_install_packages();
    die "fixture: stages" unless @calls == 2 && @{$calls[0]} == 0
        && join(",",@{$calls[1]}) eq "alpha,zeta.x86_64-linux";
    print "PACKAGE STAGES OK\n"; exit 0;
}
if ($action =~ /^real-command-/) {
    my $cmd = $action eq "real-command-pass" ? "/usr/bin/true"
      : $action eq "real-command-fail" ? "/usr/bin/false" : 'kill -TERM $$';
    die "nonzero command result" unless run_postinst_cmd($cmd)==0;
    print "REAL COMMAND OK\n"; exit 0;
}
if ($action =~ /^config-write-/) {
    local $ENV{'BIPP_TEXLIVE_REQUIRE_VERIFICATION'}="1";
    open(my $f,">","$root/header") or die $!;
    print $f "fixture header\n"; close $f or die $!;
    my $dest=$action eq "config-write-fail" ? "/dev/full" : "$root/generated";
    TeXLive::TLUtils::_create_config_files($localtlpdb,"header",$dest,undef,0,'#',["fixture content\n"]);
    print "CONFIG WRITE OK\n"; exit 0;
}
if ($action =~ /^postactions-/) {
    my @calls;
    no warnings 'redefine';
    local *TeXLive::TLUtils::do_postaction = sub {
        my ($how,$pkg)=@_;
        push @calls,$pkg->name;
        print "POSTACTION ",$pkg->name,"\n";
        return 0 if $action eq "postactions-fail";
        return 1;
    };
    die "postactions failed" unless do_tlpdb_postactions()==0;
    die "fixture: wrong postaction count" unless @calls==5;
    print "POSTACTIONS OK\n"; exit 0;
}
if ($action =~ /^command-/) {
    no warnings 'redefine';
    local *TeXLive::TLUtils::run_cmd_with_log = sub {
        return $action eq "command-fail" ? 1 : 0;
    };
    die "nonzero command result" unless run_postinst_cmd("fixture-command")==0;
    print "COMMAND OK\n"; exit 0;
}
if ($action =~ /^tools-/) {
    make_path("$root/bin");
    for my $name (qw(mktexlsr kpsewhich updmap-sys tlmgr fmtutil-sys)) {
        next if $action eq "tools-missing-$name";
        open(my $f,">","$root/bin/$name") or die $!;
        print $f "fixture\n"; close $f or die $!;
        chmod($action eq "tools-nonexec-$name" ? 0600 : 0700,"$root/bin/$name");
    }
    $bipp_expected_packages{"context"}=[1,"Package"] if $action eq "tools-context-missing";
    bipp_require_postinst_tools("$root/bin");
    print "TOOLS OK\n"; exit 0;
}
$localtlpdb->remove_tlpobj("alpha") if $action eq "missing-installed";
$localtlpdb->get_package("alpha")->revision(13) if $action eq "wrong-installed-revision";
$localtlpdb->get_package("alpha")->category("TLCore") if $action eq "wrong-installed-category";
$localtlpdb->add_tlpobj(pkg("not-selected","Package",99)) if $action eq "unexpected-installed";
$localtlpdb->add_tlpobj(pkg("scheme-uncovered","Scheme",66)) if $action eq "unexpected-scheme";
$localtlpdb->remove_tlpobj("scheme-small") if $action eq "missing-scheme";
$localtlpdb->get_package("scheme-small")->revision(56) if $action eq "wrong-scheme";
$localtlpdb->remove_tlpobj("00texlive.config") if $action eq "missing-config";
$localtlpdb->remove_tlpobj("00texlive.installation") if $action eq "missing-installation-record";
$localtlpdb->get_package("00texlive.config")->depends("release/2025","minrelease/2016") if $action eq "wrong-installed-year";
$localtlpdb->get_package("00texlive.config")->depends("release/2026","release/2026") if $action eq "duplicate-release";
$localtlpdb->get_package("00texlive.config")->revision(1) if $action eq "admin-revision";
$localtlpdb->get_package("00texlive.config")->runfiles("bad-file") if $action eq "admin-files";
$localtlpdb->setting("available_architectures","aarch64-linux") if $action eq "wrong-installed-arch";
$localtlpdb->setting("available_architectures","x86_64-linux","aarch64-linux") if $action eq "extra-installed-arch";
bipp_reconcile_completion_db($localtlpdb,"in-memory");
make_path("$root/tlpkg","$root/texmf-dist/web2c","$root/texmf-var/tex/generic/config");
my @files = ("install-tl.log","tlpkg/texlive.profile","texmf.cnf","texmfcnf.lua",
    "texmf-dist/web2c/fmtutil.cnf","texmf-dist/web2c/updmap.cfg",
    map { "texmf-var/tex/generic/config/$_" } qw(language.dat language.def language.dat.lua));
for my $file (@files) {
    next if $action eq "missing-file:$file";
    open(my $f,">","$root/$file") or die $!;
    print $f "fixture\n" unless $action eq "empty-file:$file";
    close($f) or die $!;
}
my $path = "$root/$DatabaseLocation";
open(my $dbfh, ">", $path) or die $!;
$localtlpdb->writeout($dbfh);
close($dbfh) or die $!;
if ($action =~ /^persisted-/) {
    open(my $in,"<",$path) or die $!;
    my $text = do { local $/; <$in> };
    close($in) or die $!;
    if ($action eq "persisted-revision") { $text =~ s/revision 12\n/revision 13\n/; }
    elsif ($action eq "persisted-missing") { $text =~ s/^name alpha\n.*?\n\n//ms; }
    elsif ($action eq "persisted-extra") { $text .= "name extra\ncategory Package\nrevision 1\n\n"; }
    elsif ($action eq "persisted-duplicate-name") { $text .= "name alpha\ncategory Package\nrevision 12\n\n"; }
    elsif ($action eq "persisted-duplicate-revision") { $text =~ s/revision 12\n/revision 12\nrevision 12\n/; }
    elsif ($action eq "persisted-duplicate-category") { $text =~ s/category Package\n/category Package\ncategory Package\n/; }
    elsif ($action eq "persisted-inner-name") { $text =~ s/revision 12\n/name alpha\nrevision 12\n/; }
    elsif ($action eq "persisted-no-revision") { $text =~ s/revision 12\n//; }
    elsif ($action eq "persisted-truncated") { chop $text; }
    elsif ($action eq "persisted-empty") { $text=""; }
    elsif ($action eq "persisted-invalid") { $text="not a database\n\n"; }
    elsif ($action eq "persisted-wrong-year") { $text =~ s/release\/2026/release\/2025/; }
    open(my $out,">",$path) or die $!;
    print $out $text; close($out) or die $!;
    if ($action eq "persisted-absent") { unlink $path or die $!; }
    if ($action eq "persisted-symlink") {
        rename($path,"$path.real") or die $!;
        symlink("$path.real",$path) or die $!;
    }
}
make_path("$root/temp") if $action eq "temp-remains";
@::installation_failed_packages=("alpha") if $action eq "failed-after-install";
bipp_finish_installation($action eq "nonzero-install-status" ? 1 : 0);
'''
def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract(text, name):
    # The qualified source uses column-zero closing braces for all these subs.
    matches = re.findall(r"^sub " + re.escape(name) + r" \{\n.*?^\}", text, re.M | re.S)
    require(len(matches) == 1, f"source anchor changed: {name}")
    return matches[0]


def execute(argv, cwd, env=None):
    return subprocess.run(argv, cwd=cwd, env=env or {"PATH":"/usr/bin:/bin","LC_ALL":"C"},
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=120)


def unit(tree, root, report):
    text = (tree/"install-tl").read_text()
    names = ("bipp_actual_installation","bipp_completion_die","bipp_completion_result",
             "bipp_completion_identity","bipp_capture_completion_selection","bipp_reconcile_completion_db",
             "bipp_read_completion_db","bipp_require_completion_file","bipp_require_postinst_tools",
             "bipp_finish_installation","run_postinst_cmd","do_install_packages","do_tlpdb_postactions")
    driver = root/"driver.pl"
    driver.write_text(DRIVER.replace("__SUBS__", "\n\n".join(extract(text,n) for n in names)))
    positive = {"complete": MARKER, "source-object-mutated": MARKER,
                "predicate-legacy":"PREDICATE OK", "predicate-observe":"PREDICATE OK",
                "package-stage-pass":"PACKAGE STAGES OK", "command-pass":"COMMAND OK",
                "tools-pass":"TOOLS OK", "real-command-pass":"REAL COMMAND OK",
                "config-write-pass":"CONFIG WRITE OK", "postactions-pass":"POSTACTIONS OK"}
    negative = {
        "no-strict":"strict installation controls lost","continue":"strict installation controls lost",
        "failed-package":"failed packages recorded","empty-selection":"empty selected package closure",
        "missing-source":"invalid package identity","disabled-selection":"invalid selected package",
        "admin-selected":"invalid selected package","missing-source-revision":"invalid package identity",
        "invalid-source-revision":"invalid package identity","zero-source-revision":"invalid package identity",
        "invalid-source-category":"invalid package identity","missing-minrelease":"invalid authenticated minimum release",
        "lost-authentication":"repository database not authenticated","double-capture":"selection already captured",
        "changed-selection":"selected closure changed","expanded-selection":"selected closure changed",
        "missing-installed":"invalid package identity","wrong-installed-revision":"revision or category mismatch",
        "wrong-installed-category":"revision or category mismatch","unexpected-installed":"unexpected package",
        "unexpected-scheme":"unexpected package","missing-scheme":"invalid package identity",
        "wrong-scheme":"revision or category mismatch","missing-config":"invalid administrative record",
        "missing-installation-record":"invalid administrative record","wrong-installed-year":"invalid installed release record",
        "duplicate-release":"invalid installed release record","admin-revision":"invalid administrative record",
        "admin-files":"invalid administrative record","wrong-installed-arch":"invalid installed architecture",
        "extra-installed-arch":"invalid installed architecture","persisted-revision":"revision or category mismatch",
        "persisted-missing":"invalid package identity","persisted-extra":"unexpected package",
        "persisted-duplicate-name":"duplicate installed package","persisted-duplicate-revision":"ambiguous installed database record",
        "persisted-duplicate-category":"ambiguous installed database record","persisted-inner-name":"ambiguous installed database record",
        "persisted-no-revision":"ambiguous installed database record","persisted-truncated":"malformed installed database record",
        "persisted-empty":"invalid installed database file","persisted-invalid":"malformed installed database record",
        "persisted-wrong-year":"invalid installed release record","persisted-absent":"cannot open installed database",
        "persisted-symlink":"cannot open installed database","temp-remains":"temporary container directory remains",
        "failed-after-install":"failed packages recorded","nonzero-install-status":"installation reported failure",
        "package-stage-fail-first":"package installation failed","package-stage-fail-second":"package installation failed",
        "command-fail":"exiting since --strict was specified",
        "real-command-fail":"exiting since --strict was specified","real-command-signal":"exiting since --strict was specified",
        "config-write-fail":"cannot write or close /dev/full","postactions-fail":"package-specific postaction failed",
        "tools-context-missing":"required ConTeXt executable missing",
    }
    for name in ("mktexlsr","kpsewhich","updmap-sys","tlmgr","fmtutil-sys"):
        for kind in ("missing","nonexec"):
            negative[f"tools-{kind}-{name}"]="required post-install executable missing"
    for file in ("install-tl.log","tlpkg/texlive.profile","texmf.cnf","texmfcnf.lua",
                 "texmf-dist/web2c/fmtutil.cnf","texmf-dist/web2c/updmap.cfg",
                 *(f"texmf-var/tex/generic/config/{n}" for n in ("language.dat","language.def","language.dat.lua"))):
        for kind in ("missing","empty"):
            negative[f"{kind}-file:{file}"]="missing or invalid required file"
    for expected, cases in ((0,positive),(1,negative)):
        for label, diagnostic in cases.items():
            case = Path(tempfile.mkdtemp(prefix="unit-",dir=root))
            result = execute(["/usr/bin/perl","-I",str(tree/"tlpkg"),str(driver),label,str(case)],case)
            out = result.stdout.decode(errors="replace")
            try:
                require(result.returncode==expected, f"exit {result.returncode} != {expected}")
                require(diagnostic in out, f"missing diagnostic {diagnostic!r}")
                require((MARKER in out)==(expected==0 and diagnostic==MARKER),"unexpected completion marker")
                if diagnostic==MARKER:
                    require(f"selected 2 packages; SHA-256 {DIGEST}" in out,"snapshot digest mismatch")
                    require(f"reconciled 2 packages; SHA-256 {DIGEST}" in out,"reconciliation digest mismatch")
                    require([x.removeprefix("BIPP expected package: ") for x in out.splitlines() if x.startswith("BIPP expected package: ")]==EXPECTED.splitlines(),"manifest mismatch")
                if label=="postactions-fail":
                    require(out.count("POSTACTION ")==1,"continued after failed postaction")
                if label=="package-stage-fail-first":
                    require("PACKAGE STAGE 2" not in out,"continued after first failure")
                if label=="package-stage-fail-second":
                    require("PACKAGE STAGE 2" in out,"second stage not exercised")
            except BaseException:
                print(f"FAILED {label}\n{out}",flush=True)
                raise
            finally:
                shutil.rmtree(case)
            report("IC unit: "+label)

    # Exact-source ordering controls supplement the executed unit routines.
    install = extract(text,"do_installation")
    for ordered in (
        ("bipp_preflight_selection()", "bipp_capture_completion_selection()", "bipp_validate_installation()", 'mkdirhier "$vars{\'TEXDIR\'}"'),
        ("do_install_packages();", 'bipp_reconcile_completion_db($localtlpdb, "installed")', "do_postinst_stuff();", "bipp_completion_result($errcount"),
    ):
        indices = [install.index(token) for token in ordered]
        require(indices==sorted(indices),f"invalid install order: {ordered}")
        report("IC source: "+ordered[0]+" precedes "+ordered[-1])
    require(text.index("  $status = do_installation();") < text.index("  bipp_completion_result($status) if bipp_actual_installation();") < text.index("  do_cleanup(); # sets") < text.index("bipp_finish_installation($status) if bipp_actual_installation();") < text.index("exit $status;\n\n\f"),"invalid main completion order")
    report("IC source: completion after cleanup and before process success")


def integration(args, root, report):
    # Load accepted fixture helpers by digest. The prior gate harness is never
    # modified, and its historical normal-install flags are not re-used.
    import importlib.util
    require(digest(args.gate_harness)==IG,"unexpected gate harness digest")
    spec=importlib.util.spec_from_file_location("gate",args.gate_harness)
    ig=importlib.util.module_from_spec(spec)
    sys.modules["gate"]=ig
    spec.loader.exec_module(ig)
    pf=ig.load(args.preflight_harness,ig.PF,"pf")
    h=ig.load(args.repository_harness,ig.AR,"ar")
    profile=ig.verify(args.profile,ig.PROFILE)
    validator=ig.verify(args.validator,ig.HELPER)
    tree=ig.tree_copy(args.tree,root/"instrumented",validator,"ok")
    require(ig.STOP in (tree/"install-tl").read_text(),"first-write sentinel missing")
    real=ig.tree_copy(args.tree,root/"unmodified-observation",validator,"real")
    data=ig.fixture_data(pf).replace(b"depend release/2026\n",b"depend release/2026\ndepend minrelease/2016\n")
    require(b"depend minrelease/2016\n" in data,"minimum release fixture missing")
    base={"PATH":h.PATH,"LC_ALL":"C","HOME":str(h.directory(root/"home")),
          "TMPDIR":str(h.directory(root/"tmp"))}
    env0=dict(base,BIPP_TEXLIVE_REQUIRE_VERIFICATION="1",BIPP_TEXLIVE_EXPECTED_YEAR="2026",
              TEXLIVE_INSTALL_NO_RESUME="1",TEXLIVE_DOWNLOADER="curl")
    agents=[]
    server=thread=None
    try:
        if args.source_only:
            stub=h.directory(root/"stub")
            (stub/"BIPPFixture.pm").write_text(pf.STUB)
        else:
            signer=h.directory(root/"sign")
            agents.append(signer)
            pair=h.make_key(signer,base,"installation-completion")
            public=h.gpg(signer,base,"--export",pair[0])
            pub=h.directory(root/"public")
            agents.append(pub)
            h.gpg(pub,base,"--import",input=public)
            ca,cert,key=h.make_tls(root,base)
            server=h.FixtureServer(("127.0.0.1",0),h.Handler)
            server.routes,server.requests,server.errors={},[],[]
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert,key)
            server.socket=ctx.wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            manifest=root/"signers.conf"
            manifest.write_text(" ".join(pair)+"\n")
            env0.update(GNUPGHOME=str(pub),TL_GNUPGHOME=str(pub),TL_GNUPG="/usr/bin/gpg",
                        TL_GNUPGARGS="--no-options --batch --no-tty --no-auto-key-retrieve --no-auto-key-import --lock-never",
                        BIPP_TEXLIVE_AUTHORIZED_SIGNERS=str(manifest),CURL_CA_BUNDLE=str(ca),
                        SSL_CERT_FILE=str(ca))
        cases=[
            ("strict actual first-write boundary",["--installation","--strict"],42,ig.STOP,False,False,tree),
            ("actual without strict",["--installation"],1,"BIPP installation gate",True,False,tree),
            ("actual with no-strict",["--installation","--no-strict"],1,"BIPP installation gate",True,False,tree),
            ("actual duplicate strict",["--installation","--strict","--strict"],1,"BIPP installation gate",True,False,tree),
            ("actual abbreviated strict",["--installation","--stric"],2,"Unknown option: stric",True,False,tree),
            ("actual continue conflict",["--installation","--strict","--continue"],1,"BIPP installation gate",True,False,tree),
            ("preflight unchanged",ig.OBS,0,ig.PASSED,False,False,tree),
            ("preflight strict rejected",ig.OBS+["--strict"],1,"BIPP installation gate",True,False,tree),
            ("unmodified preflight refuses ordinary user",ig.OBS,1,"production destination guard requires effective UID 0",False,False,real),
            ("repository-only unchanged",["--no-installation"],0,pf.STOP,False,False,real),
            ("package-preflight-only unchanged",["--no-installation","--bipp-preflight-only"],0,"BIPP package preflight: validated",False,False,real),
            ("strict actual missing source revision",["--installation","--strict"],1,"invalid package identity",False,True,tree),
        ]
        for i,(label,flags,expected,diagnostic,early,badrev,selected_tree) in enumerate(cases,1):
            case=h.directory(root/f"case-{i:02}")
            filename=case/"profile"
            filename.write_bytes(profile)
            filename.chmod(0o600)
            dat=data.replace(b"name leaf\ncategory Package\nrevision 1\n",b"name leaf\ncategory Package\n") if badrev else data
            require(not badrev or dat!=data,"bad revision fixture unchanged")
            env=dict(env0,HOME=str(h.directory(case/"home")),TMPDIR=str(h.directory(case/"tmp")),XDG_CONFIG_HOME=str(h.directory(case/"xdg")))
            if args.source_only:
                fixture=case/"fixture.tlpdb"
                fixture.write_bytes(dat)
                events=case/"events"
                env.update(PERL5LIB=f"{selected_tree/'tlpkg'}:{stub}",PERL5OPT="-MBIPPFixture",
                           BIPP_TEST_DATABASE=str(fixture),BIPP_TEST_EVENTS=str(events))
                repo="https://example.invalid/tlnet"
            else:
                checksum=hashlib.sha512(dat).hexdigest().encode()+b"  texlive.tlpdb\n"
                signature=h.gpg(signer,base,"--armor","--detach-sign","--local-user",pair[1]+"!",input=checksum)
                prefix=f"/case-{i:02}/tlnet/"
                server.routes={prefix+h.DATABASE+".xz":lzma.compress(dat),
                               prefix+h.DATABASE+".sha512":checksum,prefix+h.DATABASE+".sha512.asc":signature}
                server.requests.clear()
                repo=f"https://127.0.0.1:{server.server_port}{prefix.rstrip('/')}"
            require("--no-installation" in flags or selected_tree==tree,"unsafe actual execution")
            result=pf.call(["/usr/bin/perl",str(selected_tree/"install-tl"),*ig.REQUIRED,*flags,
                            "--profile",str(filename),"--repository",repo],env,case)
            out=result.stdout.decode(errors="replace")
            try:
                require(result.returncode==expected,f"exit {result.returncode} != {expected}")
                require(diagnostic in out,f"missing diagnostic {diagnostic!r}")
                require(MARKER not in out,"false completion")
                require((ig.STOP in out)==(expected==42),"unexpected write boundary")
                if expected==42:
                    selected=[x for x in out.splitlines() if x.startswith("BIPP expected package: ")]
                    names=["collection-basic","hyphen-base","kpathsea","leaf","rootpkg","tex.x86_64-linux","texlive-scripts","texworks"]
                    manifest_text="".join(f"{name}\t1\n" for name in names)
                    require(selected==["BIPP expected package: "+x for x in manifest_text.splitlines()],"actual selection differs")
                    require(hashlib.sha256(manifest_text.encode()).hexdigest() in out,"actual selection digest mismatch")
                    require(out.index("BIPP package preflight: validated")<out.index("BIPP expected package:")<out.index(ig.PASSED)<out.index(ig.STOP),"wrong boundary order")
                elif not badrev:
                    require("BIPP expected package:" not in out,"selection snapshot in read-only/invalid mode")
                if args.source_only:
                    observed=events.read_text().splitlines() if events.exists() else []
                    require(observed==([] if early else [repo+"/"+h.DATABASE+".xz",repo+"/"+h.DATABASE]),f"unexpected downloads {observed}")
                else:
                    observed=server.requests
                    required=[] if early else [(prefix+h.DATABASE+s,200) for s in (".xz",".sha512",".sha512.asc")]
                    require(observed==required,f"unexpected downloads {observed}")
                    require(not server.errors,f"server errors {server.errors}")
                require(not os.path.lexists(PREFIX),"production destination appeared")
                require(not (case/"destination").exists(),"private destination appeared")
            except BaseException:
                print(f"FAILED {label}\n{out}",flush=True)
                raise
            report("IC installer: "+label)
    finally:
        if server is not None:
            if thread is not None:
                server.shutdown()
            server.server_close()
            if thread is not None:
                thread.join(timeout=5)
        for home in agents:
            h.run(["gpgconf","--homedir",home,"--kill","gpg-agent"],base)


def main():
    ap=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    ap.add_argument("tree",type=Path)
    for name in ("profile","validator","gate-harness","repository-harness","preflight-harness"):
        ap.add_argument("--"+name,type=Path,required=True)
    ap.add_argument("--source-only",action="store_true")
    args=ap.parse_args()
    require(os.geteuid()!=0,"ordinary user only")
    require(not os.path.lexists(PREFIX),"production prefix must be absent")
    for field in ("tree","profile","validator","gate_harness","repository_harness","preflight_harness"):
        setattr(args,field,getattr(args,field).resolve(strict=True))
    require(digest(args.tree/"install-tl")==INSTALLER,"unexpected candidate installer digest")
    for module,expected in MODULES.items():
        require(digest(args.tree/"tlpkg/TeXLive"/(module+".pm"))==expected,"unexpected module digest: "+module)
    sys.dont_write_bytecode=True
    count=0
    def report(label):
        nonlocal count
        count+=1
        print(f"ok {count} - {label}",flush=True)
    with tempfile.TemporaryDirectory(prefix="bipp-ri-i07a.",dir="/tmp") as temp:
        root=Path(temp)
        unit(args.tree,root,report)
        integration(args,root,report)
    require(not os.path.lexists(PREFIX),"production prefix changed")
    mode="controlled authentication (development only)" if args.source_only else "signed HTTPS"
    print(f"1..{count}\n# {count}/{count} passed; {mode}; no actual installation attempted")

if __name__=="__main__":
    main()
