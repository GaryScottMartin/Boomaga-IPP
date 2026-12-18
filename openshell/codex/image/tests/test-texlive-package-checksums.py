#!/usr/bin/env python3
"""RI-I02 candidate: exercise package checksums using real XZ/tar and SHA-512.

Network transport and repository authentication are controlled fixtures;
the real TLPDB parser, package dispatch and unpack/extraction path are used.
No TeX Live installation, network access, or host configuration changes.
"""
import argparse
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

PERL = r'''
use strict;
use warnings;
use TeXLive::TLPDB;
use TeXLive::TLCrypto;
use File::Copy ();
use File::Basename qw(basename);
my ($wd, $action, $digest, $size, $source, $method, $mode, $split) = @ARGV;
my $root = "https://example.invalid/tlnet";
$::opt_verbosity = 0;
no warnings 'redefine';
sub event {
    open(my $fh, '>>', "$wd/events") or die "events: $!";
    print $fh "$_[0]\n";
    close($fh) or die "events close: $!";
}
local *TeXLive::TLUtils::download_file = sub {
    my ($url, $dest) = @_;
    if ($url eq "$root/tlpkg/texlive.tlpdb") {
        File::Copy::copy("$wd/repository.tlpdb", $dest) or die "DB copy: $!";
        return 1;
    }
    event("download " . basename($url));
    return 0 if $source eq 'failed';
    return 1 if $source eq 'missing';
    if ($source eq 'symlink') {
        symlink("$wd/fixtures/fixture.tar.xz", $dest) or die "symlink: $!";
        return 1;
    }
    my $name = basename($url);
    my $file = "$wd/fixtures/$name";
    $file = "$wd/fixtures/altered.tar.xz" if $source eq 'altered';
    $file = "$wd/fixtures/same-size.tar.xz" if $source eq 'same-size';
    File::Copy::copy($file, $dest) or die "archive copy: $!";
    return 1;
};
local *TeXLive::TLCrypto::verify_checksum_and_check_return =
    sub { return (1, $VS_VERIFIED) };
my $db;
if ($action ne 'unpack') {
    my %policy = $mode eq 'off' ? () : (bipp_expected_year => 2026);
    $db = TeXLive::TLPDB->new(root => $root, verify => 1, %policy);
    die "no fixture db" unless $db;
    $db->is_verified(0) if $action eq 'unauthenticated';
    $db = TeXLive::TLPDB->new() if $action eq 'replacement';
}
$::progs{'working_compressors'} = ['xz'];
$::progs{'xz'} = $ENV{'TEST_XZ'};
$::progs{'tar'} = $ENV{'TEST_TAR'};
if ($method eq 'unavailable') {
    $::checksum_method = "";
} else {
    die "fixture requires Perl Digest::SHA"
        unless TeXLive::TLCrypto::setup_checksum_method() eq 'digest::sha';
}
my $real_checksum = \&TeXLive::TLCrypto::tlchecksum;
local *TeXLive::TLCrypto::tlchecksum = sub {
    event("checksum " . basename($_[0]));
    return "" if $method eq 'calculation-failure';
    return $real_checksum->(@_);
};
my $real_untar = \&TeXLive::TLUtils::untar;
local *TeXLive::TLUtils::untar = sub {
    event("untar " . basename($_[0]));
    return $real_untar->(@_);
};
# Use a private fixture path to make cached/prefetched inputs observable.
local *TeXLive::TLUtils::tl_tmpdir = sub { "$wd/cache" };
$::tl_prefetch_dir = "$wd/prefetch";
my $ok;
if ($action eq 'unpack') {
    my $url = "$root/archive/fixture.tar.xz";
    $url = "http://example.invalid/fixture.tar.xz" if $source eq 'http';
    $url = "ftp://example.invalid/fixture.tar.xz" if $source eq 'ftp';
    $url = "$wd/fixtures/fixture.tar.xz" if $source eq 'local';
    $url = "$wd/fixtures/plain.tar" if $source eq 'plain';
    my %opt = (tmpdir => "$wd/cache", size => $size, remove => 0);
    $opt{checksum} = $digest unless $digest eq 'undefined';
    $opt{bipp_require_package_checksum} = 1 if $mode eq 'explicit';
    ($ok) = TeXLive::TLUtils::unpack($url, "$wd/target", %opt);
} else {
    my $dest = TeXLive::TLPDB->new();
    $dest->root("$wd/target");
    $dest->option("install_srcfiles", $split eq 'yes' ? 1 : 0);
    $dest->option("install_docfiles", $split eq 'yes' ? 1 : 0);
    if ($action eq 'raw') {
        $ok = $db->_install_data(["main.txt"], 0, [], $dest, $size, $digest);
    } elsif ($action eq 'foreign') {
        $ok = $db->_install_data("https://other.invalid/archive/fixture.tar.xz",
                                0, [], $dest, $size, $digest);
    } else {
        $ok = $db->install_package("fixture", $dest);
    }
}
die "fixture installation failed without policy rejection\n" unless $ok;
print "ACCEPTED\n";
'''


def archive(path, label, payload, mode="w:xz"):
    with tarfile.open(path, mode) as tf:
        entry = tarfile.TarInfo(label)
        entry.size = len(payload)
        entry.mode = 0o644
        tf.addfile(entry, io.BytesIO(payload))


def sha(path):
    return hashlib.sha512(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("installer", type=Path)
    args = parser.parse_args()
    tree = args.installer.resolve(strict=True)
    for path in ("tlpkg/TeXLive/TLUtils.pm", "tlpkg/TeXLive/TLPDB.pm"):
        if not (tree / path).is_file():
            parser.error(f"missing {path}")
    programs = {name: shutil.which(name) for name in ("perl", "xz", "tar")}
    if not all(programs.values()):
        parser.error("perl, xz and tar required")
    total = passed = 0

    def case(name, *, action="unpack", digest="good", method="normal",
             source="good", cache=None, prefetch=None, mode="strict",
             split=False, badfield=None, rejection=None, extracted=(),
             downloads=None, verify_count=None):
        nonlocal total, passed
        total += 1
        with tempfile.TemporaryDirectory(prefix="bipp-package-test.") as td:
            wd = Path(td)
            for d in ("fixtures", "cache", "prefetch", "home", "target"):
                (wd / d).mkdir()
            fixtures = wd / "fixtures"
            containers = {"": ("fixture.tar.xz", "main.txt"),
                          "src": ("fixture.source.tar.xz", "source.txt"),
                          "doc": ("fixture.doc.tar.xz", "doc.txt")}
            for file, label in containers.values():
                archive(fixtures / file, label, b"authentic payload\n")
            archive(fixtures / "altered.tar.xz", "wrong.txt", b"altered payload\n")
            archive(fixtures / "plain.tar", "main.txt", b"authentic payload\n", "w")
            good = fixtures / "fixture.tar.xz"
            altered = bytearray(good.read_bytes())
            altered[len(altered) // 2] ^= 1
            (fixtures / "same-size.tar.xz").write_bytes(altered)
            checksum = {"good": sha(good), "wrong": "0"*128,
                        "uppercase": sha(good).upper(),
                        "short": "0"*127, "long": "0"*129,
                        "nonhex": "g"*128}.get(digest, digest)
            data = ("name 00texlive.config\ncategory TLCore\nrevision 1\n"
                    "depend release/2026\ndepend container_split_src_files/1\n"
                    "depend container_split_doc_files/1\n\n"
                    "name fixture\ncategory Package\nrevision 1\n"
                    "runfiles size=1\n main.txt\n"
                    "srcfiles size=1\n source.txt\n"
                    "docfiles size=1\n doc.txt\n")
            for prefix, (file, _) in containers.items():
                path = fixtures / file
                data += f"{prefix}containersize {path.stat().st_size}\n"
                if badfield != (prefix, "missing"):
                    h = "0"*128 if badfield == (prefix, "wrong") else sha(path)
                    data += f"{prefix}containerchecksum {h}\n"
            (wd / "repository.tlpdb").write_text(data + "\n", encoding="ascii")
            for directory, choice in (("cache", cache), ("prefetch", prefetch)):
                dest = wd / directory / good.name
                if choice == "good":
                    shutil.copyfile(good, dest)
                elif choice == "altered":
                    shutil.copyfile(fixtures / "altered.tar.xz", dest)
                elif choice == "symlink":
                    dest.symlink_to(good)
                elif choice == "dangling":
                    dest.symlink_to(wd / "nonexistent")
                elif choice == "directory":
                    dest.mkdir()

            env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                   "HOME": str(wd / "home"), "TMPDIR": str(wd), "LC_ALL": "C",
                   "TEST_XZ": programs["xz"], "TEST_TAR": programs["tar"]}
            if mode == "strict":
                env["BIPP_TEXLIVE_REQUIRE_VERIFICATION"] = "1"
            proc = subprocess.run([programs["perl"], "-I", str(tree / "tlpkg"),
                                   "-e", PERL, str(wd), action, checksum,
                                   str(good.stat().st_size), source, method,
                                   mode, "yes" if split else "no"],
                                  cwd=wd, env=env, text=True, capture_output=True,
                                  timeout=30)
            transcript = proc.stdout + proc.stderr
            events = (wd / "events").read_text().splitlines() if (wd / "events").exists() else []
            untars = [e.split(" ", 1)[1] for e in events if e.startswith("untar ")]
            actual_files = sorted(p.name for p in (wd / "target").glob("*.txt"))
            expected_containers = [file for file, label in containers.values() if label in extracted]
            if source == "plain" and extracted:
                expected_containers = ["plain.tar"]
            accepted = (proc.returncode == 0 and "ACCEPTED" in transcript
                        if rejection is None else
                        proc.returncode == 1 and rejection in transcript and "ACCEPTED" not in transcript)
            good_extraction = (actual_files == sorted(extracted)
                               and untars == expected_containers
                               and all((wd / "target" / f).read_bytes() == b"authentic payload\n"
                                       for f in extracted))
            good_download = downloads is None or sum(e.startswith("download ") for e in events) == downloads
            good_checksum = verify_count is None or sum(e.startswith("checksum ") for e in events) == verify_count
            if accepted and good_extraction and good_download and good_checksum:
                passed += 1
                print(f"ok {total} - {name}", flush=True)
            else:
                print(f"not ok {total} - {name}", flush=True)
                print(f"# status={proc.returncode}; events={events}; files={actual_files}")
                print("# " + transcript.replace("\n", "\n# "))

    policy = "BIPP package policy:"
    mainfile = ("main.txt",)
    case("PC-01 valid downloaded archive", extracted=mainfile, downloads=1, verify_count=1)
    case("PC-02a altered downloaded archive", source="altered", rejection=policy, downloads=1, verify_count=1)
    case("PC-02b same-size corruption", source="same-size", rejection=policy, downloads=1, verify_count=1)
    for i, digest in enumerate(("undefined", "", "-1", "short", "long", "uppercase", "nonhex"), 1):
        case(f"PC-03.{i} missing or malformed digest ({digest!r})",
             digest=digest, rejection="missing or invalid SHA-512", downloads=0, verify_count=0)
    case("PC-04 valid-format wrong digest", digest="wrong", rejection="checksum mismatch", verify_count=1)
    case("PC-05 absent checksum method", method="unavailable", rejection="checksum method unavailable", downloads=0)
    case("PC-06 checksum calculation failure", method="calculation-failure", rejection="calculation failure", verify_count=1)
    for i, src in enumerate(("http", "ftp", "local", "plain"), 1):
        case(f"PC-07.{i} unsupported input ({src})", source=src, rejection=policy, downloads=0)
    case("PC-08 valid cached archive", cache="good", extracted=mainfile, downloads=0, verify_count=1)
    case("PC-09 altered cached archive", cache="altered", rejection=policy, downloads=0, verify_count=1)
    case("PC-10 valid prefetched archive", prefetch="good", extracted=mainfile, downloads=0, verify_count=1)
    case("PC-11a altered prefetched archive", prefetch="altered", rejection=policy, downloads=0, verify_count=1)
    case("PC-11b prefetched symlink", prefetch="symlink", rejection=policy, downloads=0)
    for i, kind in enumerate(("symlink", "dangling", "directory"), 1):
        case(f"PC-12.{i} invalid cached object ({kind})", cache=kind, rejection=policy, downloads=0)
    case("PC-13 downloaded symlink", source="symlink", rejection=policy, downloads=1)
    case("PC-14 missing download", source="missing", rejection=policy, downloads=1)
    case("PC-15 download failure", source="failed", rejection=policy, downloads=1)
    case("PC-16 explicit strict option", mode="explicit", digest="", rejection=policy, downloads=0)
    case("PC-17 legacy size-only check unaffected", mode="off", digest="", extracted=mainfile, downloads=1, verify_count=0)
    case("PC-18 package install through verified source", action="install", extracted=mainfile, downloads=1, verify_count=1)
    case("PC-19 all split containers", action="install", split=True,
         extracted=("main.txt", "source.txt", "doc.txt"), downloads=3, verify_count=3)
    for i, (prefix, expected) in enumerate((("", ()), ("src", mainfile),
                                             ("doc", ("main.txt", "source.txt"))), 1):
        for problem in ("missing", "wrong"):
            case(f"PC-20.{i}{'a' if problem == 'missing' else 'b'} {prefix or 'main'} checksum {problem}", action="install", split=True,
                 badfield=(prefix, problem), rejection=policy, extracted=expected,
                 downloads=len(expected) + (problem == "wrong"))
    case("PC-21 disabled split containers not required", action="install",
         badfield=("src", "missing"), extracted=mainfile, downloads=1)
    case("PC-22 source lost authentication", action="unauthenticated",
         rejection="repository database not authenticated", downloads=0)
    case("PC-23 unqualified replacement source", action="replacement",
         rejection="invalid expected release year", downloads=0)
    case("PC-24 uncompressed file-copy bypass", action="raw", rejection=policy, downloads=0)
    case("PC-25 foreign repository URL", action="foreign", rejection=policy, downloads=0)
    case("PC-26 source policy persists without env", action="install", mode="explicit",
         badfield=("", "missing"), rejection=policy, downloads=0)
    print(f"1..{total}\n# {passed}/{total} passed", flush=True)
    return int(total != passed)


if __name__ == "__main__":
    raise SystemExit(main())
