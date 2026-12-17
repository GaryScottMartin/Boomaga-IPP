#!/usr/bin/env perl
# BIPP: regression test of the TeX Live fail-closed verification patch.
use strict;
use warnings;
use Cwd qw(abs_path);
use File::Spec;
use File::Temp qw(tempfile);
use Test::More;

BEGIN {
    die "Usage: perl $0 PATCHED_INSTALLER_DIRECTORY\n" unless @ARGV == 1;
    my $dir = abs_path($ARGV[0]);
    die "Installer module directory not found\n"
        unless defined($dir) && -f "$dir/tlpkg/TeXLive/TLCrypto.pm";
    unshift @INC, "$dir/tlpkg";
}
use TeXLive::TLCrypto ();

my @statuses = qw(VERIFIED CHECKSUM_ERROR SIGNATURE_ERROR CONNECTION_ERROR
    UNSIGNED GPG_UNAVAILABLE PUBKEY_MISSING EXPKEYSIG EXPSIG REVKEYSIG UNKNOWN);
my %status;
for my $name (@statuses) {
    no strict 'refs';
    my $value = ${"TeXLive::TLCrypto::VS_$name"};
    BAIL_OUT("Missing upstream status VS_$name") unless defined $value;
    $status{$name} = $value;
}

sub run_case {
    my ($name, $enforce, $main, $local, $expected_exit, $expected_result) = @_;
    my $label = "$name strict=$enforce main=$main local=$local";
    my ($log, $path) = tempfile(UNLINK => 1);
    my $pid = fork();
    BAIL_OUT("fork failed: $!") unless defined $pid;
    if ($pid == 0) {
        open STDOUT, '>&', $log or die "redirect stdout: $!";
        open STDERR, '>&', $log or die "redirect stderr: $!";
        $::gui_mode = 0;
        $ENV{BIPP_TEXLIVE_REQUIRE_VERIFICATION} = $enforce;
        no warnings 'redefine';
        local *TeXLive::TLCrypto::verify_checksum = sub {
            return ($status{$name}, 'BIPP injected verification result');
        };
        my ($ok, $returned) = TeXLive::TLCrypto::verify_checksum_and_check_return(
            'unused-test-file', 'https://example.invalid/texlive.tlpdb', $main, $local);
        exit 90 unless defined($expected_result) && defined($ok) && defined($returned)
            && $ok == $expected_result && $returned == $status{$name};
        exit 0;
    }
    waitpid($pid, 0) == $pid or BAIL_OUT("waitpid failed: $!");
    my $raw = $?;
    seek($log, 0, 0) or BAIL_OUT("seek failed: $!");
    my $output = do { local $/; <$log> } // '';
    is($raw, $expected_exit << 8, "$label: process exit") or diag($output);
    if ($enforce && $name ne 'VERIFIED') {
        like($output, qr/BIPP security policy: repository verification failed/,
            "$label: BIPP rejection diagnostic");
    } else {
        unlike($output, qr/BIPP security policy: repository verification failed/,
            "$label: no BIPP rejection");
    }
    close $log;
}

for my $main (0, 1) {
    for my $local (0, 1) {
        for my $name (@statuses) {
            my $good = $name eq 'VERIFIED';
            run_case($name, 1, $main, $local, $good ? 0 : 1, $good ? 1 : undef);
        }
    }
}
# Representative upstream compatibility paths with enforcement disabled.
run_case('VERIFIED', 0, 0, 0, 0, 1);
run_case('UNSIGNED', 0, 0, 0, 0, 0);
run_case('GPG_UNAVAILABLE', 0, 0, 0, 0, 0);
run_case('PUBKEY_MISSING', 0, 0, 0, 0, 0);
run_case('EXPKEYSIG', 0, 0, 0, 0, 0);
run_case('REVKEYSIG', 0, 0, 0, 0, 0);
run_case('CHECKSUM_ERROR', 0, 0, 1, 0, 0);
run_case('SIGNATURE_ERROR', 0, 0, 0, 1, undef);
done_testing();
