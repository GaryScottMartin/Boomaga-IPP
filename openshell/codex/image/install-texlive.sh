#!/usr/bin/env bash
# OSQ-03.4d.1: authenticated preparation only; no installation.
set -euo pipefail
umask 077
export LC_ALL=C
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
[[ $# == 3 && $1 == --prepare-only ]] || fail 'Usage: install-texlive.sh --prepare-only YEAR HTTPS_REPOSITORY'
year=$2
repository=${3%/}
[[ $year == 2026 ]] || fail 'Only the qualified 2026 patch baseline is supported'
[[ $repository =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._/-]+)?$ ]] || fail 'Invalid HTTPS repository URL'
for utility in curl gpg gpgconf git perl python3 sha256sum sha512sum mktemp rm dirname mkdir; do
    command -v "$utility" >/dev/null || fail "Missing utility: $utility"
done
image_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
key=$image_dir/keys/texlive.gpg
manifest=$image_dir/keys/texlive-authorized-signers.conf
patch=$image_dir/patches/texlive-enforce-installation-security.patch
for file in "$key" "$manifest" "$patch"; do
    [[ -f $file && -r $file ]] || fail "Missing controlled file: $file"
done
printf '%s  %s\n' 2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877 "$key" | sha256sum -c -
work=$(mktemp -d /tmp/bipp-texlive-bootstrap.XXXXXXXX)
cleanup() {
    local rc=$?
    trap - EXIT
    if [[ -d $work/gnupg ]]; then
        gpgconf --homedir "$work/gnupg" --kill all || {
            printf 'ERROR: isolated GnuPG cleanup failed\n' >&2
            if (( rc == 0 )); then rc=1; fi
        }
    fi
    rm -rf -- "$work" || {
        printf 'ERROR: cleanup failed: %s\n' "$work" >&2
        if (( rc == 0 )); then rc=1; fi
    }
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'printf "ERROR: bootstrap failed at line %s\n" "$LINENO" >&2' ERR
mkdir -m 700 "$work/home" "$work/gnupg"
export HOME=$work/home GNUPGHOME=$work/gnupg
unset GPG_AGENT_INFO TL_GNUPG TL_GNUPGHOME TL_GNUPGARGS TEXLIVE_DOWNLOAD_PROGRAM TEXLIVE_DOWNLOAD_ARGS
cd "$work"
archive=install-tl-unx.tar.gz
for file in "$archive" "$archive.sha512" "$archive.sha512.asc"; do
    limit=65536
    [[ $file != "$archive" ]] || limit=33554432
    curl --disable --max-filesize "$limit" --proto '=https' --proto-redir '=https' --fail --location --silent --show-error --retry 3 --connect-timeout 30 --max-time 300 --output "$file" "$repository/$file"
    python3 -c 'import os,sys; sys.exit(0 if os.path.getsize(sys.argv[1]) <= int(sys.argv[2]) else "ERROR: download size limit exceeded")' "$file" "$limit"
done
gpg --no-options --batch --no-auto-key-retrieve --no-auto-key-import --import "$key"
gpg --no-options --batch --no-auto-key-retrieve --no-auto-key-import --status-fd 1 --verify "$archive.sha512.asc" "$archive.sha512" > signature.status
python3 - "$manifest" signature.status "$archive.sha512" "$archive" <<'PY'
import pathlib, re, sys
manifest, status, checksum, archive = sys.argv[1:]
def reject(message):
    raise SystemExit('ERROR: ' + message)
pairs = set()
for line in pathlib.Path(manifest).read_text(encoding='ascii').splitlines():
    if not line.strip() or line.lstrip().startswith('#'):
        continue
    match = re.fullmatch(r'\s*([A-F0-9]{40})[ \t]+([A-F0-9]{40})\s*', line)
    if not match:
        reject('Malformed signer manifest')
    pairs.add(match.groups())
if not pairs:
    reject('Empty signer manifest')
valid = 0
for line in pathlib.Path(status).read_text().splitlines():
    fields = line.split()
    if len(fields) < 2 or fields[0] != '[GNUPG:]':
        reject('Unexpected GnuPG status record')
    if fields[1] in {'BADSIG','ERRSIG','NO_PUBKEY','EXPSIG','EXPKEYSIG','REVKEYSIG','KEYEXPIRED','SIGEXPIRED','KEYREVOKED','FAILURE','ERROR','NODATA','BADARMOR'}:
        reject('GnuPG rejection status: ' + fields[1])
    if fields[1] == 'VALIDSIG':
        if len(fields) != 12 or (fields[11], fields[2]) not in pairs:
            reject('Unauthorized signer fingerprint pair')
        valid += 1
        print('Authorized signer:', fields[11], fields[2])
if not valid:
    reject('Missing VALIDSIG')
# Accept exactly one checksum record naming the expected archive.
record = pathlib.Path(checksum).read_text(encoding='ascii').rstrip('\n')
match = re.fullmatch(r'([a-fA-F0-9]{128}) [ *]' + re.escape(archive), record)
if not match:
    reject('Unexpected authenticated checksum format')
pathlib.Path('archive.check').write_text(match[1] + '  ' + archive + '\n')
PY
sha512sum --check --strict archive.check
sha512sum "$archive"
# Python 3.12+ data filter; reject links and special files for this baseline.
python3 - "$archive" <<'PY'
import pathlib, sys, tarfile
with tarfile.open(sys.argv[1], 'r:gz') as tar:
    members = []
    roots = set()
    paths = {}
    total = 0
    for member in tar:
        if len(members) >= 1024:
            raise SystemExit('ERROR: archive member count limit exceeded')
        if member.size < 0 or member.size > 16777216:
            raise SystemExit('ERROR: archive member size limit exceeded')
        total += member.size
        if total > 134217728:
            raise SystemExit('ERROR: archive total size limit exceeded')
        path = pathlib.PurePosixPath(member.name)
        if path.is_absolute() or '..' in path.parts or not path.parts or not (member.isfile() or member.isdir()):
            raise SystemExit('ERROR: unsafe or unsupported archive member: ' + member.name)
        if member.isdir() and member.size != 0:
            raise SystemExit('ERROR: nonempty directory member')
        if path in paths:
            raise SystemExit('ERROR: conflicting archive member types' if paths[path] != member.isdir() else 'ERROR: duplicate archive member')
        paths[path] = member.isdir()
        members.append(member)
        roots.add(path.parts[0])
    for path in paths:
        if any(parent in paths and not paths[parent] for parent in path.parents):
            raise SystemExit('ERROR: regular file is archive ancestor')
    if len(roots) != 1 or not next(iter(roots)).startswith('install-tl-'):
        raise SystemExit('ERROR: unexpected archive root')
    tar.extractall('extracted', members=members, filter='data')
PY
shopt -s nullglob
roots=(extracted/install-tl-*)
[[ ${#roots[@]} == 1 && -d ${roots[0]} ]] || fail 'Unexpected installer tree'
cd "${roots[0]}"
[[ -f install-tl ]] || fail 'Missing installer entrypoint'
printf 'Installer tree: %s\n' "$PWD"
# Deliberately gate module compatibility to the qualified baseline.
sha256sum --check <<'SUMS'
70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c  tlpkg/TeXLive/TLCrypto.pm
78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b  tlpkg/TeXLive/TLConfig.pm
SUMS
git apply --check "$patch"
git apply "$patch"
sha256sum --check <<'SUMS'
0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd  tlpkg/TeXLive/TLCrypto.pm
ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e  tlpkg/TeXLive/TLConfig.pm
SUMS
perl -I tlpkg -c tlpkg/TeXLive/TLCrypto.pm
perl -I tlpkg -c tlpkg/TeXLive/TLConfig.pm
printf 'PASS: authenticated installer prepared for requested release %s; repository year not yet verified; install-tl not executed\n' "$year"
