#!/usr/bin/env bash
# OSQ-03.4d.1 / RI-I07b: authenticated preparation, read-only preflight and controlled installation.
set -euo pipefail
umask 077
export LC_ALL=C
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
[[ $# == 3 ]] || fail 'Usage: install-texlive.sh {--prepare-only|--installation-preflight-only|--install} YEAR HTTPS_REPOSITORY'
mode=$1
[[ $mode == --prepare-only || $mode == --installation-preflight-only || $mode == --install ]] ||
    fail 'Unsupported operating mode'
runtime=0
[[ $mode == --prepare-only ]] || runtime=1
installation_completed=0
year=$2
repository=${3%/}
[[ $year == 2026 ]] || fail 'Only the qualified 2026 patch baseline is supported'
[[ $repository =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._/-]+)?$ ]] || fail 'Invalid HTTPS repository URL'
# The privileged branch is entered only from an externally clean, trusted
# launch (env -i ... /bin/bash --noprofile --norc ABSOLUTE_SCRIPT).
# A check here cannot undo shell/loader startup that already happened.
prefix=/usr/local/texlive
if (( runtime )); then
    (( EUID == 0 )) || fail 'Controlled installation requires effective UID 0'
    [[ $PATH == /usr/bin:/bin ]] || fail 'Controlled installation requires the controlled PATH'
    while IFS= read -r name; do
        case "$name" in PATH|LC_ALL|PWD|SHLVL|_) ;;
            *) fail "Controlled installation requires a clean launch environment: $name" ;;
        esac
    done < <(compgen -e)
    [[ ${BASH_SOURCE[0]} == /* ]] || fail 'Controlled installation requires an absolute bootstrap path'
    [[ ! -e $prefix && ! -L $prefix ]] || fail 'Production installation prefix already exists'
    # Do not inherit the caller's working directory.
    cd /
fi
for utility in curl gpg gpgconf git perl python3 sha256sum sha512sum mktemp rm dirname mkdir; do
    command -v "$utility" >/dev/null || fail "Missing utility: $utility"
done
if (( runtime )); then
    # Do not resolve away symlinks before checking the trusted ancestry.
    image_dir=${BASH_SOURCE[0]%/*}
else
    image_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
fi
key=$image_dir/keys/texlive.gpg
manifest=$image_dir/keys/texlive-authorized-signers.conf
# Exact accepted patch order and bytes (RI-DD-06).
patch_names=(
    texlive-enforce-installation-security.patch
    texlive-enforce-repository-release.patch
    texlive-enforce-package-checksums.patch
    texlive-enforce-package-preflight.patch
    texlive-enforce-installation-gate.patch
    texlive-enforce-installation-completion.patch
)
patch_hashes=(
    ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f
    698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed
    aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252
    975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec
    7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd
    a2f318c82b6d2868e6c5f84339e73b4b088ecc7a76fffd54c723777c4095dcc7
)
key_hash=2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877
manifest_hash=0bdf2fac04e2f9b60d4434c1a7f589d45fc7a52ca1470d1f650a8dc5a26bc3fa
template_hash=7e23ccf0ac260eaff6096f3cd04470cee4a65e4a7761e1776f3e6a7bec7160ff
renderer_hash=0bdd7610cf231882a59331ee7ca985760e7b9a45f31e6779640d569cd73e2c58
validator_hash=3ce757a6a68b0375c80338b7dfbd11c1196309c64051c9af436fd52a74a8f647
profile_hash=a38a9d578dbd232b0e986dc200abeaef9fe5ab3668286a2a533d4d1cc6c289dd
if (( ! runtime )); then
    # Preserve the accepted prepare-only interface and fixture policy.
    for file in "$key" "$manifest"; do
        [[ -f $file && -r $file ]] || fail "Missing controlled file: $file"
    done
    printf '%s  %s\n' "$key_hash" "$key" | sha256sum -c -
fi
work=$(mktemp -d /tmp/bipp-texlive-bootstrap.XXXXXXXX)
cleanup() {
    local rc=$?
    trap - EXIT
    if [[ $mode == --installation-preflight-only ]] && [[ -e $prefix || -L $prefix ]]; then
        printf 'ERROR: production prefix appeared during read-only preflight; not removing it\n' >&2
        if (( rc == 0 )); then rc=1; fi
    fi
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
    if [[ $mode == --install ]]; then
        if (( rc == 0 && installation_completed == 1 )); then
            printf 'PASS: authenticated installation completed for release %s; independent installed-tree verification pending\n' "$year"
        else
            if (( rc == 0 )); then rc=1; fi
            if [[ -e $prefix || -L $prefix ]]; then
                printf 'ERROR: installation failed; preserving destination without rollback or resume: %s\n' "$prefix" >&2
            fi
        fi
    fi
    exit "$rc"
}
trap cleanup EXIT
runtime_pid=
runtime_launching=0
runtime_previous_pid=
interrupt() {
    local rc=$1 pid=$runtime_pid
    trap '' INT TERM
    # The background supervisor forwards termination to its child process
    # group, waits/reaps, and only then permits workspace cleanup.
    if (( runtime_launching )) && [[ -z $pid ]]; then
        pid=${!:-}
        [[ $pid != "$runtime_previous_pid" ]] || pid=
    fi
    if [[ -n $pid ]]; then
        kill -TERM "$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
    fi
    exit "$rc"
}
trap 'interrupt 130' INT
trap 'interrupt 143' TERM
trap 'printf "ERROR: bootstrap failed at line %s\n" "$LINENO" >&2' ERR
if (( runtime )); then
    # RI-DD-10/11: walk the trusted source ancestry by directory descriptors.
    # Snapshot all controlled inputs before any network activity. In particular,
    # the root execution path must not later reopen checkout-owned key material,
    # the signer manifest or helper scripts.
    /usr/bin/python3 -I - "${BASH_SOURCE[0]}" "$work" \
        "$key_hash" "$manifest_hash" "$template_hash" "$renderer_hash" "$validator_hash" \
        "${patch_names[@]}" "${patch_hashes[@]}" <<'PYCODE'
import hashlib, os, pathlib, stat, sys
script, work, key, manifest, template, renderer, validator, *patches = sys.argv[1:]
uid = 0
directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
def check_directory(fd, label):
    st = os.fstat(fd)
    if st.st_uid != uid or st.st_mode & 0o022:
        raise ValueError("untrusted directory ownership or permissions: " + label)
def check_file(fd, label):
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != uid or st.st_nlink != 1 or st.st_mode & 0o7022:
        raise ValueError("untrusted file type, owner, link count or permissions: " + label)
def components(path):
    if not path.startswith("/") or any(c in ("", ".", "..") for c in path[1:].split("/")):
        raise ValueError("bootstrap path must be canonical and absolute")
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        raise ValueError("bootstrap path contains control characters")
    return path[1:].split("/")
def open_source(parts):
    fd = os.open("/", directory_flags)
    try:
        check_directory(fd, "/")
        for part in parts:
            next_fd = os.open(part, directory_flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            check_directory(fd, part)
        return fd
    except BaseException:
        os.close(fd)
        raise
def snapshot(parent, source, target, expected):
    parts = source.split("/")
    fd = os.dup(parent)
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, directory_flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            check_directory(fd, part)
        with os.fdopen(os.open(parts[-1], file_flags, dir_fd=fd), "rb") as stream:
            check_file(stream.fileno(), source)
            data = stream.read(1048577)
        if len(data) > 1048576 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("controlled input SHA-256 mismatch or size limit exceeded: " + source)
        with (pathlib.Path(work) / target).open("xb") as stream:
            stream.write(data)
        print("Verified runtime input: " + source)
    finally:
        os.close(fd)
try:
    if sys.platform != "linux" or os.uname().machine != "x86_64" or os.geteuid() != uid:
        raise ValueError("controlled installation requires root on Linux x86-64")
    parts = components(script)
    if parts[-1] != "install-texlive.sh":
        raise ValueError("unexpected bootstrap basename")
    parent = open_source(parts[:-1])
    try:
        with os.fdopen(os.open(parts[-1], file_flags, dir_fd=parent), "rb") as stream:
            check_file(stream.fileno(), script)
        private = os.stat(work, follow_symlinks=False)
        if not stat.S_ISDIR(private.st_mode) or private.st_uid != uid or stat.S_IMODE(private.st_mode) != 0o700:
            raise ValueError("runtime workspace must be private and owned by effective UID")
        for name in ("inputs", "patches"):
            (pathlib.Path(work) / name).mkdir(mode=0o700)
        entries = [
            ("keys/texlive.gpg", "inputs/texlive.gpg", key),
            ("keys/texlive-authorized-signers.conf", "inputs/texlive-authorized-signers.conf", manifest),
            ("texlive.profile.in", "inputs/texlive.profile.in", template),
            ("render-texlive-profile.py", "inputs/render-texlive-profile.py", renderer),
            ("validate-texlive-destination.py", "inputs/validate-texlive-destination.py", validator),
        ]
        if len(patches) != 12:
            raise ValueError("invalid controlled patch inventory")
        entries.extend(("patches/" + name, "patches/" + name, digest)
                       for name, digest in zip(patches[:6], patches[6:]))
        for source, target, digest in entries:
            snapshot(parent, source, target, digest)
    finally:
        os.close(parent)
except (OSError, ValueError) as exc:
    raise SystemExit("ERROR: runtime input policy: " + str(exc))
PYCODE
    key=$work/inputs/texlive.gpg
    manifest=$work/inputs/texlive-authorized-signers.conf
else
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
fi
mkdir -m 700 "$work/home" "$work/gnupg"
export HOME=$work/home GNUPGHOME=$work/gnupg
if (( runtime )); then
    mkdir -m 700 "$work/tmp" "$work/xdg" "$work/profile"
    export TMPDIR=$work/tmp XDG_CONFIG_HOME=$work/xdg
fi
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
    printf 'Applying controlled patch %d/6: %s\n' "$((i+1))" "${patch_names[i]}"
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

apply_patch 5
source_hashes[0]=f04cf1b4f123a0f78791291bbc9a46be10cd62e186728088e6662a49aafdcc74
source_hashes[4]=24a694d9b4256b2fdb7fa86e0d7134b9088325ce1708f4dfbdf68610a4cc019a
verify_sources patch-6

# RI-DD-08: syntax checking only. Perl may evaluate compile-time code;
# no normal installer invocation or repository/package processing is allowed.
for file in "${source_files[@]}"; do
    perl -I tlpkg -c "$file"
done
verify_sources final
if (( ! runtime )); then
    printf 'PASS: authenticated installer prepared for requested release %s; six patches verified; repository year not yet verified; no normal installation invocation\n' "$year"
    exit 0
fi

# RI-DD-09/10: use the already authenticated and completely patched tree.
# Render only the pinned approved profile, outside the installer tree.
installer=$PWD
profile=$work/profile/texlive.profile
printf '\n--- Render controlled installation profile ---\n'
/usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C HOME="$HOME" TMPDIR="$TMPDIR" \
    XDG_CONFIG_HOME="$XDG_CONFIG_HOME" /usr/bin/python3 -I \
    "$work/inputs/render-texlive-profile.py" --year "$year" \
    --template "$work/inputs/texlive.profile.in" --output "$profile"
# Provision exactly the pinned helper at the gate's fixed location.
# Never reuse any upstream bipp directory, including a symlink.
/usr/bin/python3 -I - "$installer" "$work" "$profile_hash" "$validator_hash" <<'PYCODE'
import hashlib, os, pathlib, stat, sys
installer, work, profile_hash, validator_hash = sys.argv[1:]
def checked(path, expected, length, exact_mode=None):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        st = os.fstat(stream.fileno())
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid() or st.st_nlink != 1
                or st.st_size != length or st.st_mode & 0o7022
                or (exact_mode is not None and stat.S_IMODE(st.st_mode) != exact_mode)):
            raise ValueError("invalid file metadata: " + str(path))
        data = stream.read(length + 1)
    if len(data) != length or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("SHA-256 mismatch: " + str(path))
    return data
try:
    checked(pathlib.Path(work) / "profile/texlive.profile", profile_hash, 705, 0o600)
    data = checked(pathlib.Path(work) / "inputs/validate-texlive-destination.py",
                   validator_hash, 10056)
    directory = pathlib.Path(installer) / "bipp"
    directory.mkdir(mode=0o700)
    helper = directory / "validate-texlive-destination.py"
    with helper.open("xb") as stream:
        stream.write(data)
    checked(helper, validator_hash, 10056)
    print("Verified rendered profile and provisioned destination validator")
except (OSError, ValueError) as exc:
    raise SystemExit("ERROR: runtime profile or validator: " + str(exc))
PYCODE
verify_sources runtime-ready
[[ ! -e $prefix && ! -L $prefix ]] || fail 'Production installation prefix already exists'

# RI-DD-12/RI-I07b: invoke the explicit controlled mode only. Supervise the
# installer as a separate process group; never release the private workspace
# while the child is running. No generic passthrough arguments or environment.
printf '\n--- Controlled installer invocation: %s ---\n' "$mode"
runtime_previous_pid=${!:-}
runtime_launching=1
/usr/bin/python3 -I - "$work" "$installer" "$profile" "$repository" "$mode" <<'PYCODE' &
import hashlib, os, pathlib, re, signal, subprocess, sys, time
work, installer, profile, repository, mode = sys.argv[1:]
actual = mode == "--install"
env = {
    "PATH": "/usr/bin:/bin", "LC_ALL": "C",
    "HOME": work + "/home", "TMPDIR": work + "/tmp",
    "XDG_CONFIG_HOME": work + "/xdg", "GNUPGHOME": work + "/gnupg",
    "TL_GNUPGHOME": work + "/gnupg", "TL_GNUPG": "/usr/bin/gpg",
    "TL_GNUPGARGS": "--no-options --batch --no-tty --no-auto-key-retrieve --no-auto-key-import --lock-never",
    "BIPP_TEXLIVE_REQUIRE_VERIFICATION": "1", "BIPP_TEXLIVE_EXPECTED_YEAR": "2026",
    "BIPP_TEXLIVE_AUTHORIZED_SIGNERS": work + "/inputs/texlive-authorized-signers.conf",
    "TEXLIVE_DOWNLOADER": "curl", "TEXLIVE_INSTALL_NO_RESUME": "1",
}
argv = [
    "/usr/bin/perl", installer + "/install-tl",
    "--no-interaction", "--verify-downloads", "--no-persistent-downloads",
    "--no-prefetch", "--no-continue",
] + (["--installation", "--strict"] if actual else [
    "--no-installation", "--bipp-installation-preflight-only",
]) + ["--repository", repository, "--profile", profile]
# Keep the child's output in private storage to avoid a blocked pipe if a
# descendant retains a descriptor. Replay it after the child has exited.
requested = None
def interrupted(signum, frame):
    global requested
    if requested is None:
        requested = signum
for signum in (signal.SIGINT, signal.SIGTERM):
    signal.signal(signum, interrupted)
def send_group(process, sig):
    try:
        os.killpg(process.pid, sig)
    except ProcessLookupError:
        pass
log = pathlib.Path(work) / "runtime.log"
process = None
try:
    with log.open("xb") as stream:
        if requested is not None:
            raise SystemExit(128 + requested)
        process = subprocess.Popen(argv, env=env, cwd=installer,
                                   stdin=subprocess.DEVNULL, stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        deadline = None
        while True:
            if requested is not None and deadline is None:
                send_group(process, signal.SIGTERM)
                deadline = time.monotonic() + 5
            if deadline is not None and time.monotonic() >= deadline:
                send_group(process, signal.SIGKILL)
            try:
                status = process.wait(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                continue
        if requested is not None:
            send_group(process, signal.SIGKILL)
except BaseException:
    if process is not None:
        send_group(process, signal.SIGKILL)
        process.wait()
    raise
# Reject a lingering child process group before removing the workspace,
# including a descendant that survived normal installer exit.
try:
    os.killpg(process.pid, 0)
except ProcessLookupError:
    pass
else:
    send_group(process, signal.SIGKILL)
    if requested is None:
        raise SystemExit("ERROR: installer left a running process group")
gate = b"BIPP installation gate: approved profile and destination validated"
stop = b"Not doing installation due to --no-installation, terminating here."
required = {gate, stop}
observed = set()
# Parse the source-produced exact, sorted selection, not a second selection
# or a list synthesized from installed state. Keep only a streaming digest.
phase = "manifest"
manifest_hash = hashlib.sha256()
previous = b""
count = 0
selected = None
problem = None
def accept_record(line):
    global phase, previous, count, selected
    if line == stop:
        raise ValueError("observational stop in actual installation")
    if line.startswith(b"BIPP expected package:"):
        m = re.fullmatch(rb"BIPP expected package: ([A-Za-z0-9][A-Za-z0-9.+_-]*)\t([1-9][0-9]*)", line)
        if (phase != "manifest" or not m or m[1] <= previous
                or m[1] in (b"00texlive.config", b"00texlive.installation")):
            raise ValueError("malformed, duplicate or unordered expected package record")
        previous = m[1]
        count += 1
        manifest_hash.update(m[1] + b"\t" + m[2] + b"\n")
    elif line == gate:
        if phase != "selected":
            raise ValueError("missing selection or duplicate/out-of-order installation gate")
        phase = "gate"
    elif line.startswith(b"BIPP installation completion:"):
        if line == b"BIPP installation completion: PASS":
            if phase != "reconciled":
                raise ValueError("duplicate or premature completion marker")
            phase = "complete"
            return
        m = re.fullmatch(rb"BIPP installation completion: (selected|reconciled) ([1-9][0-9]*) packages; SHA-256 ([0-9a-f]{64})", line)
        if not m:
            raise ValueError("malformed installation completion record")
        record = (m[2], m[3])
        if m[1] == b"selected":
            if (phase != "manifest" or count == 0 or m[2] != str(count).encode()
                    or m[3] != manifest_hash.hexdigest().encode()):
                raise ValueError("selection count or digest mismatch, or selection out of order")
            selected = record
            phase = "selected"
        else:
            if phase != "gate" or record != selected:
                raise ValueError("reconciliation count or digest mismatch, or reconciliation out of order")
            phase = "reconciled"

with log.open("rb") as stream:
    for line in stream:
        sys.stdout.buffer.write(line)
        record = line.removesuffix(b"\n")
        if actual and problem is None:
            try:
                if (record.startswith((b"BIPP expected package:", b"BIPP installation completion:"))
                        or record in required) and not line.endswith(b"\n"):
                    raise ValueError("unterminated installation record")
                accept_record(record)
            except ValueError as exc:
                problem = str(exc)
        elif not actual and line.rstrip(b"\r\n") in required:
            observed.add(line.rstrip(b"\r\n"))
sys.stdout.buffer.flush()
if requested is not None:
    raise SystemExit(128 + requested)
if status != 0:
    raise SystemExit(status if status > 0 else 128 - status)
if actual:
    if problem is not None or phase != "complete":
        raise SystemExit("ERROR: installer completion evidence invalid: " +
                         (problem or "missing required records"))
    print("Verified installation completion evidence: " +
          str(count) + " packages; SHA-256 " + manifest_hash.hexdigest())
elif observed != required:
    raise SystemExit("ERROR: installer did not report completed installation observation")
PYCODE
runtime_pid=$!
runtime_launching=0
status=0
wait "$runtime_pid" || status=$?
runtime_pid=
(( status == 0 )) || exit "$status"
if [[ $mode == --install ]]; then
    [[ -d $prefix && ! -L $prefix && -d $prefix/$year && ! -L $prefix/$year ]] ||
        fail 'Completed installer did not leave the expected installation directories'
    installation_completed=1
else
    [[ ! -e $prefix && ! -L $prefix ]] || fail 'Production installation prefix appeared during preflight'
    printf 'PASS: authenticated installation preflight completed for release %s; no installation authorized or attempted\n' "$year"
fi
