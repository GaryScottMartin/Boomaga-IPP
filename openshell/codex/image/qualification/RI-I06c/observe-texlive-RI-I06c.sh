#!/bin/bash
# Actual root observational launch, in the restricted disposable container only.
set -euo pipefail
umask 077
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
prefix=/usr/local/texlive
controlled=/opt/bipp-texlive
manifest=/opt/bipp-qualification/CONTROLLED.sha256
repository=https://mirror.math.princeton.edu/pub/CTAN/systems/texlive/tlnet
[[ $EUID == 0 && $(uname -s) == Linux && $(uname -m) == x86_64 ]] ||
    fail 'Expected Linux x86-64 effective root'
printf '\n--- IP-Q03: actual process restrictions ---\n'
awk '/^(Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):/ {print}' /proc/self/status
python3 -I - <<'PY'
from pathlib import Path
status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
assert all(int(x) == 0 for x in status["Uid"].split())
assert all(int(status[k], 16) == 0 for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"))
assert status["NoNewPrivs"].strip() == "1"
assert status["Seccomp"].strip() == "2"
PY
printf 'PASS: effective root; zero capabilities; no-new-privileges; seccomp filtering\n'
printf '\n--- IP-Q02: actual runtime environment ---\n'
cat /etc/os-release
bash --version | sed -n '1p'
curl --version | sed -n '1p'
gpg --version | sed -n '1,2p'
gpgconf --version | sed -n '1p'
git --version
python3 --version
python3 -I -c 'import sys; assert sys.version_info >= (3,12)'
perl -e 'printf "Perl %vd\n", $^V'
perl -MDigest::SHA -e 1
xz --version
dpkg-query -W -f='${Package}\t${Version}\n' | sort
verify_inputs() {
    python3 -I - "$controlled" "$manifest" <<'PY'
import pathlib, stat, sys
root, manifest = map(pathlib.Path, sys.argv[1:])
def directory(p):
    s = p.lstat()
    assert stat.S_ISDIR(s.st_mode) and s.st_uid == 0 and not s.st_mode & 0o7022, str(p)
for p in (pathlib.Path("/"), pathlib.Path("/opt"), root, manifest.parent):
    directory(p)
for p in list(root.rglob("*")) + [manifest, manifest.parent / "observe-texlive-RI-I06c.sh"]:
    if p.is_symlink():
        raise SystemExit("Unexpected symlink: " + str(p))
    s = p.lstat()
    if stat.S_ISDIR(s.st_mode):
        directory(p)
    else:
        assert stat.S_ISREG(s.st_mode) and s.st_uid == 0 and s.st_nlink == 1 and not s.st_mode & 0o7022, str(p)
PY
    (cd "$controlled"; sha256sum --check --strict "$manifest")
}
absent() { [[ ! -e $prefix && ! -L $prefix ]]; }
workspaces() { find /tmp -maxdepth 1 -name 'bipp-texlive-bootstrap.*' -print | sort; }
agents() { ps -eo pid=,stat=,comm= | awk '$3=="gpg-agent" && $2 !~ /^Z/ {print $1}' | sort; }
printf '\n--- Initial destination and resource inventory ---\n'
verify_inputs
absent || fail 'Container installation prefix is not absent'
stat -c '%a %u:%g %F %n' / /usr /usr/local
df -B1 /usr/local
before=$(workspaces)
agents_before=$(agents)
[[ -z $before && -z $agents_before ]] || fail 'Container does not have a fresh bootstrap/agent state'
printf 'PASS: initial container prefix, bootstrap workspaces and GnuPG agents absent\n'
printf '\n--- Actual unmodified accepted bootstrap ---\n'
rc=0
/usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C \
    /bin/bash --noprofile --norc "$controlled/install-texlive.sh" \
    --installation-preflight-only 2026 "$repository" || rc=$?
printf 'Bootstrap exit status: %s\n' "$rc"
printf '\n--- IP-Q08/09: post-execution observations ---\n'
verify_inputs
absent || fail 'Container installation prefix appeared; not removing it'
[[ $(workspaces) == "$before" ]] || fail 'Bootstrap workspace inventory changed'
for (( attempt=0; attempt<10; attempt++ )); do
    [[ $(agents) != "$agents_before" ]] || break
    sleep 1
done
[[ $(agents) == "$agents_before" ]] || fail 'GnuPG agent inventory changed'
printf 'PASS: final container prefix, bootstrap workspaces and GnuPG agents absent\n'
(( rc == 0 )) || exit "$rc"
printf 'PASS: RI-I06c in-container observation and postconditions\n'
