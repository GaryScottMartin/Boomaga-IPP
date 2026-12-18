#!/usr/bin/env python3
"""RI-I01: test the release policy against the patched installer source.

No real installation or cryptographic verification is performed: download
and verification return values are controlled fixtures. CLI rejection tests
use an intentionally non-resolving repository and --no-installation.
The actual TLPDB constructor, from_file parser and BIPP gate are exercised.
The CLI rejection tests execute the actual installer before repository setup.
Run on a disposable, patched copy of the installer, not an installed TeX Live.
"""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

PERL = r'''
use strict;
use warnings;
use TeXLive::TLPDB;
use TeXLive::TLCrypto;
use File::Copy qw(copy);
$::opt_verbosity = 0;
my ($fixture, $root, $year, $verify, $status, $verified, $action) = @ARGV;
no warnings 'redefine';
local *TeXLive::TLUtils::download_file = sub {
    my ($url, $dest) = @_;
    die "unexpected fixture URL: $url\n"
        unless $url eq "$root/tlpkg/texlive.tlpdb";
    copy($fixture, $dest) or die "fixture copy: $!";
    return 1;
};
local *TeXLive::TLCrypto::verify_checksum_and_check_return = sub {
    return ($verified, $status eq "undef" ? undef : 0 + $status);
};
my %policy = $year eq 'off' ? () :
    (bipp_expected_year => ($year eq 'undef' ? undef : $year));
my $db = TeXLive::TLPDB->new(root => $root, verify => $verify, %policy);
die "no source DB\n" unless defined($db);
if ($action eq 'reuse') {
    $db->from_file("$root/tlpkg/texlive.tlpdb", verify => 1);
} elsif ($action eq 'replacement') {
    $db = TeXLive::TLPDB->new();
    $db->bipp_require_repository_release();
} elsif ($action eq 'fresh-mismatch') {
    open(my $fh, '>', $fixture) or die "replacement fixture: $!";
    print $fh "name 00texlive.config\ncategory TLCore\nrevision 1\ndepend release/2027\n\n";
    close($fh) or die "replacement fixture close: $!";
    $db = TeXLive::TLPDB->new(root => $root, verify => 1, %policy);
    $db->bipp_require_repository_release();
} elsif ($action eq 'changed-release') {
    $db->get_package('00texlive.config')->depends('release/2027');
    $db->bipp_require_repository_release();
} elsif ($action eq 'lost-verification') {
    $db->is_verified(0);
    $db->bipp_require_repository_release();
} elsif ($year ne 'off') {
    $db->bipp_require_repository_release();
}
print "ACCEPTED: ", $db->config_release, "\n";
'''

def cfg(*values):
    return ("name 00texlive.config\ncategory TLCore\nrevision 1\n"
            + "".join(f"depend {value}\n" for value in values) + "\n")

OTHER = "name fixture\ncategory Package\nrevision 1\n\n"
ROOT = "https://example.invalid/tlnet"
GOOD = cfg("release/2026", "minrelease/2026") + OTHER


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("installer", type=Path, help="patched installer tree")
    args = parser.parse_args()
    installer = args.installer.resolve(strict=True)
    if not (installer / "install-tl").is_file():
        parser.error("install-tl not found")
    if not (installer / "tlpkg/TeXLive/TLPDB.pm").is_file():
        parser.error("TLPDB.pm not found")

    passed = total = 0
    with tempfile.TemporaryDirectory(prefix="bipp-texlive-release-tests.") as temp:
        wd = Path(temp)
        (wd / "home").mkdir()
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "HOME": str(wd / "home"), "TMPDIR": str(wd), "LC_ALL": "C",
               "TEXLIVE_INSTALL_NO_RESUME": "1",
               "BIPP_TEXLIVE_REQUIRE_VERIFICATION": "1"}

        def check(name, cmd, expected, output, extra=None):
            nonlocal passed, total
            total += 1
            proc = subprocess.run(cmd, cwd=wd, env=env | (extra or {}),
                                  capture_output=True, text=True, timeout=20)
            transcript = proc.stdout + proc.stderr
            if proc.returncode == expected and output in transcript:
                passed += 1
                print(f"ok {total} - {name}", flush=True)
            else:
                print(f"not ok {total} - {name}", flush=True)
                print(f"# status {proc.returncode}, expected {expected}")
                print("# " + transcript.replace("\n", "\n# "))

        def db(name, data=GOOD, year="2026", verify=1, status=0,
               verified=1, root=ROOT, action="", reject=None):
            fixture = wd / "fixture.tlpdb"
            fixture.write_text(data, encoding="ascii")
            check(name, ["perl", "-I", str(installer / "tlpkg"), "-e", PERL,
                         str(fixture), root, year, str(verify), str(status),
                         str(verified), action],
                  1 if reject else 0,
                  "BIPP release policy: " + reject if reject
                  else "ACCEPTED: " + ("2026-custom" if "2026-custom" in data else "2026"))

        db("RY-01: authenticated exact release")
        db("RY-02: earlier release", cfg("release/2025"), reject="repository release mismatch")
        db("RY-03: later release", cfg("release/2027"), reject="repository release mismatch")
        db("RY-04a: no configuration record", OTHER, reject="missing 00texlive.config")
        db("RY-04b: no release dependency", cfg("minrelease/2026"), reject="expected exactly one release")
        db("RY-05a: suffix prohibited", cfg("release/2026-custom"), reject="invalid repository release")
        db("RY-05b: extra digits prohibited", cfg("release/20260"), reject="invalid repository release")
        db("RY-05c: whitespace prohibited", cfg("release/2026 "), reject="invalid repository release")
        db("RY-05d: empty release", cfg("release/"), reject="invalid repository release")
        db("RY-05e: duplicate same release", cfg("release/2026", "release/2026"), reject="expected exactly one release")
        db("RY-05f: conflicting release dependencies", cfg("release/2026", "release/2027"),
           reject="expected exactly one release")
        db("RY-05g: duplicate configuration records", GOOD + cfg("release/2026"),
           reject="duplicate 00texlive.config")
        db("RY-06a: unauthenticated matching year", verified=0, status=2,
           reject="repository database not authenticated")
        db("RY-06b: contradictory verification result", verified=1, status=2,
           reject="repository database not authenticated")
        db("RY-06c: undefined verification status", status="undef",
           reject="repository database not authenticated")
        db("RY-06d: invalid auth rejected before parsing", "not valid TLPDB\n",
           verified=0, status=2, reject="repository database not authenticated")
        db("RY-06e: verification disabled", verify=0,
           reject="require an authenticated HTTPS repository")
        db("RY-07: undefined expected year", year="undef", reject="invalid expected release year")
        db("RY-08a: malformed expected year", year="2026x", reject="invalid expected release year")
        db("RY-08b: installer-year mismatch", year="2027", reject="invalid expected release year")
        db("RY-09a: reuse of previous source object", action="reuse",
           reject="source database reuse is prohibited")
        db("RY-09b: unqualified replacement object", action="replacement",
           reject="invalid expected release year")
        db("RY-09c: changed release before use", action="changed-release",
           reject="repository release mismatch")
        db("RY-09d: lost verification before use", action="lost-verification",
           reject="repository database not authenticated")
        db("RY-09e: fresh replacement with mismatched year", action="fresh-mismatch",
           reject="repository release mismatch")
        db("RY-10a: upstream accessor accepts suffix without policy", cfg("release/2026-custom"), year="off")
        db("RY-10b: upstream no-verification behavior without policy", year="off", verify=0)
        db("RY-10c: HTTP source refused under policy", root="http://example.invalid/tlnet",
           reject="require an authenticated HTTPS repository")
        db("RY-10d: FTP source refused under policy", root="ftp://example.invalid/tlnet",
           reject="require an authenticated HTTPS repository")

        cli = ["perl", str(installer / "install-tl"), "--no-installation",
               "--no-interaction", "--no-gui", "--verify-downloads", "--repository", ROOT]
        check("RY-11a: CLI missing expected year", cli, 1,
              "BIPP release policy: invalid expected release year")
        check("RY-11b: CLI invalid expected year", cli, 1,
              "BIPP release policy: invalid expected release year",
              {"BIPP_TEXLIVE_EXPECTED_YEAR": "2026x"})
        check("RY-11c: CLI incompatible installer year", cli, 1,
              "BIPP release policy: invalid expected release year",
              {"BIPP_TEXLIVE_EXPECTED_YEAR": "2027"})
        check("RY-11d: CLI verification disabled", [*cli, "--no-verify-downloads"], 1,
              "BIPP release policy: require --verify-downloads",
              {"BIPP_TEXLIVE_EXPECTED_YEAR": "2026"})
        check("RY-11e: CLI interaction refused", [*cli, "--interaction"], 1,
              "BIPP release policy: interactive and in-place",
              {"BIPP_TEXLIVE_EXPECTED_YEAR": "2026"})
        check("RY-11f: CLI HTTP repository refused", [*cli[:-1], "http://example.invalid/tlnet"], 1,
              "BIPP release policy: require --verify-downloads",
              {"BIPP_TEXLIVE_EXPECTED_YEAR": "2026"})
        check("RY-11g: informational version command", ["perl", str(installer / "install-tl"), "--version"],
              0, "version 2026")

    print(f"1..{total}")
    print(f"# {passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
