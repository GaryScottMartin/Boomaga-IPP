#!/usr/bin/env bash
# OSQ-03.4d.1 / RI-I06a: authenticated five-patch preparation only.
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
# Exact accepted patch order and bytes (RI-DD-06).
patch_names=(
    texlive-enforce-installation-security.patch
    texlive-enforce-repository-release.patch
    texlive-enforce-package-checksums.patch
    texlive-enforce-package-preflight.patch
    texlive-enforce-installation-gate.patch
)
patch_hashes=(
    ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f
    698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed
    aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252
    975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec
    7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd
)
for file in "$key" "$manifest"; do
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
# Copy and authenticate patches before any network activity. Apply only the
# verified private snapshots, not files reopened from the checkout.
mkdir -m 700 "$work/patches"
for i in "${!patch_names[@]}"; do
    python3 -I - "$image_dir/patches/${patch_names[i]}" \
        "$work/patches/${patch_names[i]}" "${patch_hashes[i]}" <<'PYCODE'
import hashlib, os, pathlib, stat, sys
source, target, expected = sys.argv[1:]
try:
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("not a regular file")
        data = stream.read(1048577)
    if len(data) > 1048576 or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("SHA-256 mismatch or size limit exceeded")
    with pathlib.Path(target).open("xb") as stream:
        stream.write(data)
    print("Verified controlled patch: " + pathlib.Path(source).name)
except (OSError, ValueError) as exc:
    raise SystemExit("ERROR: controlled patch " + pathlib.Path(source).name + ": " + str(exc))
PYCODE
done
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
# RI-DD-07: all controlled source files must match the accepted pristine
# baseline. At every checkpoint check the complete five-file state, not just
# the files modified by that patch.
source_files=(
    install-tl
    tlpkg/TeXLive/TLCrypto.pm
    tlpkg/TeXLive/TLConfig.pm
    tlpkg/TeXLive/TLPDB.pm
    tlpkg/TeXLive/TLUtils.pm
)
source_hashes=(
    ef45eadc5938c17c9eb22793a10019fe5c9f83d02e7bdd41eaf1a41b4b1509f0
    70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c
    78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b
    e5d6174ef65d0d5416cc1fbfd5e573ee4cb360c10c167bb802a94d1e65c9854e
    d91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1
)
verify_sources() {
    local stage=$1 i
    printf 'Source integrity checkpoint: %s\n' "$stage"
    for i in "${!source_files[@]}"; do
        printf '%s  %s\n' "${source_hashes[i]}" "${source_files[i]}"
    done | sha256sum --check --strict
}
apply_patch() {
    local i=$1 patch=$work/patches/${patch_names[$1]}
    printf 'Applying controlled patch %d/5: %s\n' "$((i+1))" "${patch_names[i]}"
    # Recheck the exact private snapshot immediately before use.
    printf '%s  %s\n' "${patch_hashes[i]}" "$patch" | sha256sum --check --strict
    git apply --check "$patch"
    git apply "$patch"
}
verify_sources pristine

apply_patch 0
source_hashes[1]=0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd
source_hashes[2]=ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e
verify_sources patch-1

apply_patch 1
source_hashes[0]=00c8646c39398e30b23914c9f5ee4636954c62b6a0920e711c1f21222dcb2a8f
source_hashes[3]=ff3c281b44c5e258d49414f353d35688e06aac5d2769f7b1ace256026b79c286
verify_sources patch-2

apply_patch 2
source_hashes[3]=7b1cde8d890e0436d3f0adbd017b0e63ffbcb9f920c1891349be60b40bdf51c0
source_hashes[4]=9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23
verify_sources patch-3

apply_patch 3
source_hashes[0]=6509075f527c92b3b17d66e6e65021af2052b08c79fa5e98f51823f1def06403
source_hashes[3]=a7a21ca7ea54418539aee0a95671150170aa00093cb2c9c2cf714a1145c42c90
verify_sources patch-4

apply_patch 4
source_hashes[0]=3949c9e4e174631a63a99c863a863da2a2578c1962afcb252834138444a5ea10
verify_sources patch-5

# RI-DD-08: syntax checking only. Perl may evaluate compile-time code;
# no normal installer invocation or repository/package processing is allowed.
for file in "${source_files[@]}"; do
    perl -I tlpkg -c "$file"
done
verify_sources final
printf 'PASS: authenticated installer prepared for requested release %s; five patches verified; repository year not yet verified; no normal installation invocation\n' "$year"
