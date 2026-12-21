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
    texlive-enforce-repository-policy.patch
)
patch_hashes=(
    ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f
    698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed
    aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252
    975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec
    7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd
    a2f318c82b6d2868e6c5f84339e73b4b088ecc7a76fffd54c723777c4095dcc7
    e0a0a984dc796aa38459553bdc592394456a3c1187f92310904db4a843dbd32d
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
def snapshot(parent, source, target, expected, limit=1048576):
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
            data = stream.read(limit + 1)
        if len(data) > limit or (expected is not None and hashlib.sha256(data).hexdigest() != expected):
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
        if len(patches) != 14:
            raise ValueError("invalid controlled patch inventory")
        entries.extend(("patches/" + name, "patches/" + name, digest)
                       for name, digest in zip(patches[:7], patches[7:]))
        for source, target, digest in entries:
            snapshot(parent, source, target, digest)
        snapshot(parent, "repository-authorization.json", "inputs/repository-authorization.json", "cb865bdc8b0ef969c742bb533708133773c0625d17116e50a5cacd8f9fcdc0db")
        snapshot(parent, "repository-runtime.py", "inputs/repository-runtime.py", "47d2692b285fd3479567590f950004593312219f36e82b7ca6253c1ea330cc22")
        snapshot(parent, "repository-policy.py", "inputs/repository-policy.py", "58981b4705c0ba944661795eef9006d6fd7d747c1bd92ac30eecc9c6173f669b")
        snapshot(parent, "inspect-repository-metadata.py", "inputs/inspect-repository-metadata.py", "9bb93625c7ff610143d8120ee83b8b6002900069ee2c9c48c842c619ed92a393")
        snapshot(parent, "repository-observation.json", "inputs/repository-observation.json", None, 65536)
        # RI-DD-53/54: immutable, authenticated installer source; no network fallback.
        snapshot(parent, "installer-source/install-tl-unx.tar.gz", "install-tl-unx.tar.gz",
                 "95be48c4f30ec0dc3e522f780c18aa75ce467ae5b49c9ff7cf29b9f83b11e9c4", 33554432)
        snapshot(parent, "installer-source/install-tl-unx.tar.gz.sha512", "install-tl-unx.tar.gz.sha512",
                 "f8d02eb615b6b8fc4ab4dd9b50facf81d24d85ae92c84ea14b10ebe5d09282a3", 65536)
        snapshot(parent, "installer-source/install-tl-unx.tar.gz.sha512.asc", "install-tl-unx.tar.gz.sha512.asc",
                 "164eae56b9129fa93b6d26382ae496833983243d1a408847e32472c805221fd8", 65536)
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
if (( runtime )); then
    printf '%s\n' "Using qualified frozen installer source"
else
for file in "$archive" "$archive.sha512" "$archive.sha512.asc"; do
    limit=65536
    [[ $file != "$archive" ]] || limit=33554432
    curl --disable --max-filesize "$limit" --proto '=https' --proto-redir '=https' --fail --location --silent --show-error --retry 3 --connect-timeout 30 --max-time 300 --output "$file" "$repository/$file"
    python3 -c 'import os,sys; sys.exit(0 if os.path.getsize(sys.argv[1]) <= int(sys.argv[2]) else "ERROR: download size limit exceeded")' "$file" "$limit"
done
fi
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
if (( runtime )); then
    printf '%s  %s\n' "536307abe6b1b858b466a563f44bfea72efa49aadd4e0a5d124f44bab55fdf30e61c782ac13ebdd772102b3240f7f3ada8b72e3ab83cab623955eb692b416a74" "$archive" | sha512sum --check --strict
fi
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
# RI-DD-35/36/37: exact reviewed Dec 19 file inventory, relative to the
# authenticated installer root (not its date-stamped name). Each record
# contains SHA-256, owner-executable bit and relative regular-file path.
# Directory inventory is derived from the file ancestry; no empty directories
# are qualified. Only the five patched-file digests vary between checkpoints.
# The manifest is embedded in this trusted script, not supplied by the archive.
IFS= read -r -d '' source_manifest <<'SOURCE_MANIFEST' || true
380d83c62ec2ae91617b42739699676f23446039f2f88fa092da47e0c49f1eae 0 LICENSE.CTAN
8147ff504e6d7d89a7c42d5c3dfbaa8705ad17f72c82a5c1bce5f4f0ee8b2fb7 0 LICENSE.TL
ef45eadc5938c17c9eb22793a10019fe5c9f83d02e7bdd41eaf1a41b4b1509f0 1 install-tl
050b3b4866a2e72b927cd7d749998a378956032e899687467e2e7a522455444f 0 release-texlive.txt
69ad33f540131258c479e2045ba875ca1bdf0f83932c6c5c3d0d99b262966ef3 1 texmf-dist/scripts/texlive/mktexlsr
1a0fdc2d943e070d8bef825f86e550c4417cd208da1bd86edb28e09d205a069a 0 texmf-dist/scripts/texlive/tl-errmess.ps1
c697bf9f001dd71d30133a2495bb97fcb7b09bfb0cf842d74669c004bdffa727 1 texmf-dist/scripts/texlive/tlmgr.pl
318c715466338b2cb3b1f97db5e7a50c783db030846c4f938e4da31940aceb43 1 texmf-dist/scripts/texlive/tlmgrgui.pl
320956b906aad43c3c01239481f2e372bfcf2fa8d3b50ab98b809104b3a05d0f 1 texmf-dist/scripts/texlive/uninstall-windows.pl
5c4a041679b5371c0419aa783f03f3e391b3c20177cb83abc044fd388719b66c 0 texmf-dist/scripts/texlive/uninstq.ps1
06e496be117e8e7ce6a3b5d06ec6b59428122f8081fde94bdd79bff8974ae115 0 texmf-dist/web2c/fmtutil-hdr.cnf
cf0b8ed0b1659831eb8855645797af7434fb667449b569b6faa2b17b5b75db91 0 texmf-dist/web2c/updmap-hdr.cfg
33af2b63741c654d815f256a73c24f5cd5d55c052c3852fb55c6e6eb123110f7 0 tlpkg/TeXLive/TLConfFile.pm
78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b 0 tlpkg/TeXLive/TLConfig.pm
70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c 0 tlpkg/TeXLive/TLCrypto.pm
f1db74b8bd6f2dceb8d2223a682bea02414ef7f806f337f4c92a69dc35efa530 0 tlpkg/TeXLive/TLDownload.pm
15f7327177356ee9c89e9f1969d6e5ad71dacf6c2f24602b5f95d8f578e9c1fd 0 tlpkg/TeXLive/TLPDB.pm
98848ce976be357eea09b6f5c4921de713e7da11b65de24ee7a76fa7e3955ade 0 tlpkg/TeXLive/TLPOBJ.pm
f38c04fe7e58db79e903e5189132b085b21053ac47c60c47645652338d8a58f3 0 tlpkg/TeXLive/TLPSRC.pm
93c0852780d1ccc5aa32efec993170a3efdda396a9934d15f82b04708e5009e5 0 tlpkg/TeXLive/TLPaper.pm
3f11218452489790f0a4be5362ef7b45460277e18844ceb5ce58d421e2803383 0 tlpkg/TeXLive/TLTREE.pm
d91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1 0 tlpkg/TeXLive/TLUtils.pm
e4055cc603927f4691d11765f3be3a56e7c77487aa33c7f8c96a62d26a1b5f2a 0 tlpkg/TeXLive/TLWinGoo.pm
94190c0fd81b87c0fc0d314135c2c02f1aaf8f2be0088dcb7a3c6130e548dc19 0 tlpkg/TeXLive/TeXCatalogue.pm
4859d83402c072d597194b5749a6d9f83753977f57b9069f1dd94fe28a9a5612 0 tlpkg/TeXLive/trans.pl
31ddebabbe5df20fa989b153f7cee3b0a6b003878836b6640b2dcfad96443f62 0 tlpkg/gpg/pubring.gpg
441e87f0f82078f7f5f2921f8ddb301e30c2e0b7214b8258bfd987b29369056b 0 tlpkg/gpg/random_seed
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 0 tlpkg/gpg/secring.gpg
1c1d5e3ac3f63246d78c9c3c1be27d3dd1b72f5f1a262bb6c6081a69be2870be 0 tlpkg/gpg/tl-key-extension.txt
0186d216b46647ee77b8c835d9cfcf9489662f98b5ee5e51ddf521c866ee8748 0 tlpkg/gpg/trustdb.gpg
e4c894a028db28c6ccfde8216d63344e97a5276d85233131f828d1595e04df37 0 tlpkg/installer/COPYING.MinGW-runtime.txt
ac18bbd7dc3769e1646af49ebba331a391829f4a73579b735dc8d439bd1c7f07 1 tlpkg/installer/config.guess
36bfb36a6c4ae416d7fa236398699edce9949b9076a51eec885f8124eec0d54a 0 tlpkg/installer/ctan-mirrors.pl
e356a5219f234da64b8589947e3a6f1ed9fc0906358c8d354d804bf3c0ff2f12 0 tlpkg/installer/curl/curl-ca-bundle.crt
a88e83c3544557bf4b5e520f0e52e7a87a735b90fd849964b90a0e3cc66a357c 1 tlpkg/installer/curl/curl.exe
726b7dfe60f9943fabd3258305392378eb5d0876b02b2010a40b4ffabdb67d26 0 tlpkg/installer/install-menu-extl.pl
7100874710bd934bde6d946d319cc55ff70ae8b629096bc84ff92f0ccf8d76c6 0 tlpkg/installer/install-menu-text.pl
4419eec5c7c6127192655da1c4f0f056a1cc06e3935b4e98741aeee1ecca8e37 1 tlpkg/installer/install-tl-gui.tcl
0e4f8760841215d31d5b95a82728e8782ca83b9d7440ede944f5966ec4293364 0 tlpkg/installer/installer-options.txt
e9bab86d2258fca2708100887e21b6dd7b7deb5db88f03a2ebabc579400d7ed7 0 tlpkg/installer/texlion.gif
fac9d14c0cf11c015dda7166744ebe779ab4d7efb38716283949cf153f2604eb 1 tlpkg/installer/tl-cmd.bat
4afe8a9b50793ec84301a06ccd3007c53718740c0d81409e2924ae36745502f2 0 tlpkg/installer/tl-tray-menu.ini
234686fe55bc664e5e6ed2bd5409ecf0bf35c305a0c9a0025e017ede2028a5c5 1 tlpkg/installer/wget/wget.amd64-freebsd
ebc8dce331fd64bc671d81324f9cea1dd9707f0ccc81ee3efead1ec31d227e66 1 tlpkg/installer/wget/wget.amd64-netbsd
d0b510d888301c8c19f499b9117d0a9febc9ea571f6b908a7a48ea2cc2a25d5f 1 tlpkg/installer/wget/wget.i386-freebsd
ee7e7d38504123bad4ecdf101c4ef6ee881c87b03af156b2a68492cabd31c6e8 1 tlpkg/installer/wget/wget.i386-netbsd
d16bf771311e9c366894ddf8942bc4c94cb86fe84f0ec868044e014d53b4cb79 1 tlpkg/installer/wget/wget.x86_64-darwinlegacy
bad1dd173eb669b64a96aee070d6778f919f7d105a4d62b29aebe4c2701ead46 1 tlpkg/installer/wget/wget.x86_64-linuxmusl
ebd7ec70c9251c2fd1a75aef44dba0763fb7404cf2d8ff3f913e0985f6bca40f 1 tlpkg/installer/wtestopenfiles.exe
64eee2589a2e58870ab4df0da36ec0a929bdd486005d2e211d144a5c9ec165ab 1 tlpkg/installer/xz/xz.aarch64-linux
b644da77b6036fd2a2359ceebd2feb83a7c5d792ef0740329fd378c0790f3c56 1 tlpkg/installer/xz/xz.amd64-freebsd
77447b1fd6e1d162c640c8b0abc65d2e6398fadef5757d1ac2e79310a65555e5 1 tlpkg/installer/xz/xz.amd64-netbsd
fca231127b293561a8938afea000945d8e18290200783671b04e83d4ecf3e93b 1 tlpkg/installer/xz/xz.armhf-linux
73652bd2f011a8472e82a1f0c7f8e2a7a22b894565e0a63e99cf28f60bc62784 1 tlpkg/installer/xz/xz.i386-freebsd
d4f48c552aec76c1fc7892249c47de6d96fd1a5f7cb07457435c2b5026389429 1 tlpkg/installer/xz/xz.i386-linux
a68b2802ea753f1b62ed5946620898af59fb71020a2614b79059c2c46e7904bb 1 tlpkg/installer/xz/xz.i386-netbsd
bbb77bc265c38bdca4adf2fd69ecefa1735e018b8bf455aa84dd9e5f62bf0fd0 1 tlpkg/installer/xz/xz.universal-darwin
b116c08c5c7d212697f9fe0b75bf86984aab8b2f9c7bf4719194914f81a18405 1 tlpkg/installer/xz/xz.x86_64-cygwin.exe
2ed7b9699e495ed61595219a1421fbfa6cb508a1cf851bdd6f80cb30c6f0cbe3 1 tlpkg/installer/xz/xz.x86_64-darwinlegacy
dd86e311015d3619b2a216d33a43dafaa195b54cbdcbef302afe330981c28d96 1 tlpkg/installer/xz/xz.x86_64-linux
2c14331d62f61c79ab35b9f790539d531a53cb2433e98d77e905f926d4caeb4c 1 tlpkg/installer/xz/xz.x86_64-linuxmusl
a4128023a52ced0228e52fc949685a2f512bef07c2fe967c931ba52daf6de6c1 0 tlpkg/tltcl/tlmgr.gif
ae3c10b9cb24938ce7d87d2fb4f8d3114db5937ba9627583994d8ac80dc35635 0 tlpkg/tltcl/tltcl.tcl
e0c6302cff44114ee8440a644edf4818590a12e1bead7bb4dc9fc947b8299496 0 tlpkg/translations/README
b4fe34fef3b1369403dcb4fa2d6db1f5ab67e9392ea587105e4117debdb712c6 0 tlpkg/translations/cs.po
54ce178cd028ffec0d5585a8f81ba3c3f94bcd64743bacdbff0e9e691113579b 0 tlpkg/translations/da.po
a3667a14432722c26287dcee94ad5fd65a00b5a88b739c451c2f8512dd0975f0 0 tlpkg/translations/de.po
bfc422c8f43c8120b70061dadcd3c62ae5be3d1e8aba4dddf4d58f5e33746cf9 0 tlpkg/translations/es.po
b82f151a548d2f83b61a0412b8b184e5156b0d027f74f6eeda83895fff6438da 0 tlpkg/translations/fr.po
beda9a9d84d38ed8377bb7d59a00871a27ef8be8709e92aea03933468480bd2a 0 tlpkg/translations/it.po
1632df0c70cbd1a2b4bd76d8848ce42ee6b3e509140051839884feaf99adfe42 0 tlpkg/translations/ja.po
890c138f30533d7c9ecc7fd9b4a59d48351a5f6acb1d1e9bac709e61dcf233de 0 tlpkg/translations/messages.pot
5ee5a44815c8f81c58bb5b01ccb7acc5c5b80459bcc61770dd68851f4763dd8a 0 tlpkg/translations/nl.po
005dbd4e8b1e7338598a0a4a4bdda66d4965a49e4a656591bb24a404a38b44b4 0 tlpkg/translations/pl.po
e857e67827c5b6809981e15f442234dbc5fc8fa25a4d2c7667a84f4aecf48d55 0 tlpkg/translations/pt_BR.po
21b71dc98ec12948dbee52a0cba95b9e0a1c1d5658f150420ff1fd111e8e8577 0 tlpkg/translations/ru.po
d412cf691df3cf41869e51cf2ff094fa147b103792d32874b3fabb7e664bb2e1 0 tlpkg/translations/sk.po
05218f86e4dcfff6face8f48c9587c1cab8b771f3142ea66c1e59d59787c9ed8 0 tlpkg/translations/sl.po
fb928b7a86ba59e3307c60324be0f0a85bc0241109967020ef612c0784761144 0 tlpkg/translations/sr.po
3a3370e4c9d813951a27766eab4db7c0d1c58305a881c0a9f7eee49824850503 0 tlpkg/translations/translators
fbd17881113be8ca8cd0fa19abcd4b9ebb742be308c598cd63b235bf6d5ae87c 0 tlpkg/translations/uk.po
40107233b828e3e1bf8bc7125b022c93a5c4ee651127afb1ac5e730261825845 0 tlpkg/translations/vi.po
5e7a69657114bf0c6798946b8fa1c847c4745357199cb79969ebf3cdd407279e 0 tlpkg/translations/zh_CN.po
3c74b1e007110b834dc81d6cfb5576db2ca6cbb5bcf11056203c797e32c08a25 0 tlpkg/translations/zh_TW.po
SOURCE_MANIFEST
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
    15f7327177356ee9c89e9f1969d6e5ad71dacf6c2f24602b5f95d8f578e9c1fd
    d91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1
)
verify_sources() {
    local stage=$1
    printf 'Source integrity checkpoint: %s\n' "$stage"
    python3 -I - "$stage" "$source_manifest" "$validator_hash" \
        "${source_files[@]}" "${source_hashes[@]}" <<'PYCODE'
import hashlib, os, pathlib, re, stat, sys

stage, manifest, validator, *state = sys.argv[1:]
def fail(message):
    raise SystemExit("ERROR: complete source integrity: " + message)

expected = {}
dirs = set()
for line in manifest.splitlines():
    match = re.fullmatch(r"([0-9a-f]{64}) ([01]) ([A-Za-z0-9._/-]+)", line)
    if not match:
        fail("malformed controlled source manifest")
    digest, execute, name = match.groups()
    path = pathlib.PurePosixPath(name)
    if (path.is_absolute() or str(path) != name or ".." in path.parts
            or name in expected):
        fail("invalid controlled source path")
    expected[name] = (digest, int(execute))
    dirs.update(str(parent) for parent in path.parents if str(parent) != ".")
if len(expected) != 84 or len(state) != 10 or len(set(state[:5])) != 5:
    fail("invalid controlled source inventory or patch state")
for name, digest in zip(state[:5], state[5:]):
    if name not in expected or not re.fullmatch(r"[0-9a-f]{64}", digest):
        fail("invalid controlled checkpoint state")
    expected[name] = (digest, expected[name][1])
# The one controlled, freshly provisioned helper is permitted only at the
# runtime-ready checkpoint, with its exact digest and nonexecutable mode.
if stage == "runtime-ready":
    dirs.add("bipp")
    expected["bipp/validate-texlive-destination.py"] = (validator, 0)
    expected["bipp/repository-runtime.py"] = ("47d2692b285fd3479567590f950004593312219f36e82b7ca6253c1ea330cc22", 0)
    expected["bipp/repository-policy.py"] = ("58981b4705c0ba944661795eef9006d6fd7d747c1bd92ac30eecc9c6173f669b", 0)
    expected["bipp/inspect-repository-metadata.py"] = ("9bb93625c7ff610143d8120ee83b8b6002900069ee2c9c48c842c619ed92a393", 0)
seen = set()
seen_dirs = set()
def inspect(directory, prefix=""):
    with os.scandir(directory) as entries:
        for entry in sorted(entries, key=lambda e: e.name):
            name = prefix + entry.name
            st = entry.stat(follow_symlinks=False)
            if stat.S_ISDIR(st.st_mode):
                if name not in dirs:
                    fail("unexpected directory: " + repr(name))
                if st.st_uid != os.geteuid() or st.st_mode & 0o7022:
                    fail(name + ": FAILED directory metadata")
                seen_dirs.add(name)
                inspect(entry.path, name + "/")
                continue
            if name not in expected:
                fail("unexpected path: " + repr(name))
            if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid()
                    or st.st_nlink != 1 or st.st_mode & 0o7022
                    or st.st_size > 16777216):
                fail(name + ": FAILED file metadata")
            digest, execute = expected[name]
            if bool(st.st_mode & 0o100) != bool(execute):
                fail(name + ": FAILED executable mode")
            # The ancestor is the private bootstrap workspace; do not
            # follow leaves or block on special files.
            with os.fdopen(os.open(entry.path, os.O_RDONLY | os.O_NOFOLLOW |
                                   os.O_NONBLOCK | os.O_CLOEXEC), "rb") as stream:
                opened = os.fstat(stream.fileno())
                if (opened.st_dev, opened.st_ino, opened.st_mode, opened.st_nlink,
                        opened.st_size) != (st.st_dev, st.st_ino, st.st_mode,
                                             st.st_nlink, st.st_size):
                    fail(name + ": FAILED file identity")
                actual = hashlib.sha256(stream.read(16777217)).hexdigest()
            if actual != digest:
                fail(name + ": FAILED SHA-256 mismatch")
            seen.add(name)
try:
    inspect(".")
    if set(expected) - seen:
        fail(sorted(set(expected) - seen)[0] + ": FAILED open or read")
    if dirs - seen_dirs:
        fail("missing directory: " + repr(sorted(dirs - seen_dirs)[0]))
except OSError as exc:
    fail(str(exc))
print(f"PASS: complete source inventory {stage}; {len(seen)} files; {len(seen_dirs)} directories")
PYCODE
}
apply_patch() {
    local i=$1 patch=$work/patches/${patch_names[$1]}
    printf 'Applying controlled patch %d/7: %s\n' "$((i+1))" "${patch_names[i]}"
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
source_hashes[3]=fe90766d3428f2f57f2c64e8aa8763aa43e5ef6a31501de60f58181ba87e48f9
verify_sources patch-2

apply_patch 2
source_hashes[3]=17e72e9f9b3d76775b7a1a58203213ca516d53a1e61f80ac829989cf44fdd278
source_hashes[4]=9036d0c9cf4ce66c3324cc151e30ae0c90c605b37c2948af0238a474da96fa23
verify_sources patch-3

apply_patch 3
source_hashes[0]=6509075f527c92b3b17d66e6e65021af2052b08c79fa5e98f51823f1def06403
source_hashes[3]=076a8999aa83f8ed0a04205951e5ec8474d9af6bef82ed3681fc01f4f3d415b0
verify_sources patch-4

apply_patch 4
source_hashes[0]=3949c9e4e174631a63a99c863a863da2a2578c1962afcb252834138444a5ea10
verify_sources patch-5

apply_patch 5
source_hashes[0]=f04cf1b4f123a0f78791291bbc9a46be10cd62e186728088e6662a49aafdcc74
source_hashes[4]=24a694d9b4256b2fdb7fa86e0d7134b9088325ce1708f4dfbdf68610a4cc019a
verify_sources patch-6

apply_patch 6
source_hashes[0]=691f0da78aa93430b09028795378ad7210ec51156916de0473aa8437fb151587
source_hashes[3]=b100232483c2954271b5cd7c93a3a36d11427c020e69f9e358a74d94e798a8d2
source_hashes[4]=524d3e8ab1080ef120d9715c5fa7bbdeaf6f86122d9176246a8e64f7d682b422
verify_sources patch-7

# RI-DD-08: syntax checking only. Perl may evaluate compile-time code;
# no normal installer invocation or repository/package processing is allowed.
for file in "${source_files[@]}" tlpkg/TeXLive/TLPOBJ.pm tlpkg/TeXLive/TLDownload.pm; do
    perl -I tlpkg -c "$file"
done
verify_sources final
if (( ! runtime )); then
    printf 'PASS: authenticated installer prepared for requested release %s; seven patches verified; repository year not yet verified; no normal installation invocation\n' "$year"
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
    for name, pin in {'repository-runtime.py': '47d2692b285fd3479567590f950004593312219f36e82b7ca6253c1ea330cc22', 'repository-policy.py': '58981b4705c0ba944661795eef9006d6fd7d747c1bd92ac30eecc9c6173f669b', 'inspect-repository-metadata.py': '9bb93625c7ff610143d8120ee83b8b6002900069ee2c9c48c842c619ed92a393'}.items():
        source = pathlib.Path(work) / "inputs" / name
        data = checked(source, pin, source.stat().st_size, 0o600)
        with (directory / name).open("xb") as stream:
            stream.write(data)
        checked(directory / name, pin, len(data), 0o600)
    print("Verified rendered profile and provisioned destination validator")
except (OSError, ValueError) as exc:
    raise SystemExit("ERROR: runtime profile or validator: " + str(exc))
PYCODE
verify_sources runtime-ready
[[ ! -e $prefix && ! -L $prefix ]] || fail 'Production installation prefix already exists'

# RI-DD-12/RI-I07b: invoke the explicit controlled mode only. Supervise the
# installer as a separate process group; never release the private workspace
# while the child is running. No generic passthrough arguments or environment.
/usr/bin/python3 -I - "$work/inputs/repository-observation.json" <<'PYCODE'
import json, pathlib, sys
raw = pathlib.Path(sys.argv[1]).read_bytes()
record = json.loads(raw)
canonical = (json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")
if raw != canonical or not isinstance(record, dict):
    raise SystemExit("ERROR: noncanonical repository observation")
print("BIPP host repository observation: " + canonical.decode("ascii").rstrip("\n"))
PYCODE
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
    "TEXLIVE_PREFETCH": "0",
    "BIPP_TEXLIVE_REPOSITORY_CONTEXT": work + "/inputs",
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
                                   stderr=subprocess.STDOUT, start_new_session=True,
                                   # Private bootstrap state retains umask 077.
                                   # A real installation needs readable, searchable
                                   # root-owned files and directories for normal users.
                                   umask=0o022 if actual else 0o077)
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
import json
identity = json.loads((pathlib.Path(work) / "inputs/repository-observation.json").read_bytes())["identity"]
repository_marker = ("BIPP repository policy: authorized authenticated 2026 database; revision "
                     + str(identity["revision"]) + "; SHA-512 " + identity["database_sha512"]
                     + "; signature epoch " + str(identity["signature_epoch"])).encode("ascii")
repository_records = 0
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
        if record.startswith(b"BIPP repository policy: authorized authenticated"):
            if record != repository_marker or not line.endswith(b"\n"):
                problem = "repository observation mismatch"
            repository_records += 1
        if record.startswith(b"BIPP expected package:") or record == gate:
            if repository_records != 1:
                problem = "missing or duplicate authenticated repository identity"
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
if repository_records != 1 or problem is not None and not actual:
    raise SystemExit("ERROR: installer repository evidence invalid: " + (problem or "missing or duplicate identity"))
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
