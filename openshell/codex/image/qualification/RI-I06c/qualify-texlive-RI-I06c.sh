#!/bin/bash
# RI-I06c: actual authenticated read-only installation preflight in a disposable image.
set -euo pipefail
umask 077
export LC_ALL=C
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
[[ $# == 0 ]] || fail 'This qualification runner accepts no arguments'
(( EUID != 0 )) || fail 'Run as the ordinary Denali user, not sudo/root'
candidate=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
repo="$HOME/Projects/Boomaga-IPP/git/boomaga-ipp"
evidence="$HOME/Projects/Boomaga-IPP/Qualification/TeX-Live/2026/RI-I06/RI-I06c"
baseline=d02883da7b99f8ef8eca328859649f7157f777ce
base_repo=ghcr.io/nvidia/openshell-community/sandboxes/base
label=org.bipp.ri-i06c.run
prefix=/usr/local/texlive
mkdir -p -m 0700 "$evidence"
run=$(mktemp -d "$evidence/run.XXXXXXXX")
printf 'Qualification evidence: %s\n' "$run"
main() (
    set -euo pipefail
    work=$(mktemp -d /tmp/bipp-ri-i06c.XXXXXXXX)
    suffix=${run##*.}
    name=bipp-ri-i06c-$suffix
    net=$name
    tag=openshell/bipp-texlive-ri-i06c:$suffix
    mkdir -m 0700 "$work/cli-home" "$work/docker-config" "$work/context"
    docker_cmd=(/usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C
        "HOME=$work/cli-home" "DOCKER_CONFIG=$work/docker-config"
        /usr/bin/docker --host unix:///var/run/docker.sock)
    d() { "${docker_cmd[@]}" "$@"; }
    owned=0
    absent() { [[ ! -e $prefix && ! -L $prefix ]]; }
    # Cleanup never operates on unrelated resources, even after a partial failure.
    cleanup() {
        rc=$?
        trap - EXIT INT TERM
        set +e
        printf '\n--- IP-Q09: dedicated resource cleanup ---\n'
        if (( owned )); then
            for kind in container network image; do
                case "$kind" in
                    container) target=$name; format='{{index .Config.Labels "org.bipp.ri-i06c.run"}}';;
                    network) target=$net; format='{{index .Labels "org.bipp.ri-i06c.run"}}';;
                    image) target=$tag; format='{{index .Config.Labels "org.bipp.ri-i06c.run"}}';;
                esac
                if actual=$(d "$kind" inspect --format "$format" "$target" 2>/dev/null); then
                    if [[ $actual != "$suffix" ]]; then
                        printf 'ERROR: refusing to remove unexpected %s %s\n' "$kind" "$target" >&2
                        rc=1
                        continue
                    fi
                    case "$kind" in
                        container) d container rm -f -v "$target" || rc=1;;
                        network) d network rm "$target" || rc=1;;
                        image) d image rm "$target" || rc=1;;
                    esac
                fi
            done
            # List via a successful daemon call instead of treating an arbitrary
            # inspect failure as evidence of absence.
            containers=$(d container ls -a --filter "name=^/${name}$" --format '{{.Names}}') || rc=1
            networks=$(d network ls --filter "name=^${net}$" --format '{{.Name}}') || rc=1
            images=$(d image ls --filter "reference=$tag" --format '{{.Repository}}:{{.Tag}}') || rc=1
            if [[ -n $containers || -n $networks || -n $images ]]; then
                printf 'ERROR: a dedicated resource remains\n' >&2; rc=1
            else
                printf 'Dedicated resource names absent in Docker inventory\n'
            fi
        fi
        absent || { printf 'ERROR: host prefix exists; not removing it\n' >&2; rc=1; }
        final_head=$(git -C "$repo" rev-parse HEAD) || rc=1
        final_remote=$(git -C "$repo" rev-parse origin/main) || rc=1
        final_status=$(git -C "$repo" status --porcelain=v1 --untracked-files=all) || rc=1
        if [[ $final_head != "$baseline" || $final_remote != "$baseline" || -n $final_status ]]; then
            printf 'ERROR: Git baseline or working tree changed\n' >&2; rc=1
        else
            printf 'Git baseline and working tree unchanged\n'
        fi
        rm -rf -- "$work" || rc=1
        if (( rc == 0 )); then
            printf 'PASS: RI-I06c actual authenticated container installation preflight; no normal installation invoked; dedicated resources removed\n'
        else
            printf 'FAIL: RI-I06c incomplete (exit %s); inspect retained evidence\n' "$rc" >&2
        fi
        exit "$rc"
    }
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM

    printf '\n--- IP-Q01: accepted Git and candidate bytes ---\n'
    cd "$candidate"
    sha256sum --check --strict SHA256SUMS
    bash -n qualify-texlive-RI-I06c.sh
    bash -n observe-texlive-RI-I06c.sh
    python3 -I -c 'import ast,pathlib; ast.parse(pathlib.Path("verify-texlive-RI-I06c.py").read_text())'
    cp -- SHA256SUMS CONTROLLED.sha256 "$run/"
    cd "$repo"
    [[ $(git rev-parse HEAD) == "$baseline" && $(git rev-parse origin/main) == "$baseline" ]] ||
        fail 'Unexpected Git baseline'
    before=$(git status --porcelain=v1 --untracked-files=all)
    [[ -z $before ]] || fail 'Git tree not clean'
    git log -1 --format=fuller
    git status --short --branch
    absent || fail 'Host installation prefix already exists'
    printf 'PASS: host installation prefix initially absent\n'

    # Export immutable Git blobs rather than copying checkout files into the build.
    context=$work/context
    mkdir -p "$context/controlled/keys" "$context/controlled/patches"
    while read -r digest path; do
        [[ $digest =~ ^[0-9a-f]{64}$ && $path =~ ^[A-Za-z0-9._/-]+$ && $path != /* &&
           $path != *..* ]] || fail 'Invalid controlled manifest entry'
        git show "$baseline:openshell/codex/image/$path" > "$context/controlled/$path"
    done < "$candidate/CONTROLLED.sha256"
    (cd "$context/controlled"; sha256sum --check --strict "$candidate/CONTROLLED.sha256")
    for file in Dockerfile.RI-I06c CONTROLLED.sha256 observe-texlive-RI-I06c.sh; do
        cp -- "$candidate/$file" "$context/$file"
    done
    printf '\n--- IP-Q02: local daemon, exact base identity and platform ---\n'
    [[ -S /var/run/docker.sock ]] || fail 'Local Docker socket absent'
    d version
    d info --format 'Server: {{.ServerVersion}}; OS: {{.OperatingSystem}}; Arch: {{.Architecture}}; Storage: {{.Driver}}; Root: {{.DockerRootDir}}; Security: {{json .SecurityOptions}}'
    [[ $(d info --format '{{.OSType}}/{{.Architecture}}') == linux/x86_64 ]] ||
        fail 'Unexpected local Docker platform'
    d buildx version
    d buildx inspect default > "$run/builder.txt"
    cat "$run/builder.txt"
    grep -Eq '^Driver:[[:space:]]+docker[[:space:]]*$' "$run/builder.txt" ||
        fail 'Expected local Docker driver, not remote/container builder'
    # Require the reconnoitered local base ID and one exact registry digest.
    base_id=$(d image inspect --format '{{.Id}}' "$base_repo:latest")
    [[ $base_id =~ ^sha256:65fa5d3d598a[0-9a-f]{52}$ ]] ||
        fail 'Local base differs from reconnaissance; do not select another base silently'
    raw=$(d image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$base_repo:latest")
    mapfile -t digests < <(printf '%s\n' "$raw" | grep -E '^ghcr\.io/nvidia/openshell-community/sandboxes/base@sha256:[0-9a-f]{64}$' | sort -u || true)
    [[ ${#digests[@]} == 1 ]] || fail 'No unique exact local base repository digest; report inventory'
    base=${digests[0]}
    [[ $(d image inspect --format '{{.Id}}' "$base") == "$base_id" ]] ||
        fail 'Pinned base digest does not identify the reconnaissance image'
    d image inspect "$base" > "$work/base.json"
    python3 -I "$candidate/verify-texlive-RI-I06c.py" image "$work/base.json" "$base_id"
    printf 'Base reference: %s\nBase image ID: %s\n' "$base" "$base_id"
    printf '%s\n%s\n' "$base" "$base_id" > "$run/base-identity.txt"
    df -hT /var
    # Ensure generated names do not refer to anything existing.
    existing_containers=$(d container ls -a --filter "name=^/${name}$" --format '{{.Names}}')
    existing_networks=$(d network ls --filter "name=^${net}$" --format '{{.Name}}')
    existing_images=$(d image ls --filter "reference=$tag" --format '{{.Repository}}:{{.Tag}}')
    [[ -z $existing_containers && -z $existing_networks && -z $existing_images ]] ||
        fail 'Dedicated resource name collision'
    owned=1
    printf '\n--- Build only dedicated qualification image ---\n'
    d build --builder default --platform linux/amd64 --pull=false --no-cache \
        --progress plain --iidfile "$work/image.id" --label "$label=$suffix" \
        --build-arg "BASE_IMAGE=$base" --tag "$tag" \
        -f "$context/Dockerfile.RI-I06c" "$context" 2>&1 | tee "$run/build.log"
    iid=$(d image inspect --format '{{.Id}}' "$tag")
    [[ $iid =~ ^sha256:[0-9a-f]{64}$ && $(cat "$work/image.id") == "$iid" ]] ||
        fail 'Build result ID does not match dedicated image'
    d image inspect "$tag" > "$work/image.json"
    python3 -I "$candidate/verify-texlive-RI-I06c.py" image "$work/image.json" "$iid" "$suffix"
    printf 'Qualification image: %s\nImage ID: %s\n' "$tag" "$iid" | tee "$run/image-identity.txt"

    printf '\n--- IP-Q03: create and inspect before starting ---\n'
    d network create --driver bridge --label "$label=$suffix" "$net"
    d network inspect "$net" > "$work/network.json"
    python3 -I "$candidate/verify-texlive-RI-I06c.py" network "$work/network.json" "$net" "$suffix"
    cid=$(d create --name "$name" --label "$label=$suffix" --platform linux/amd64 \
        --user 0:0 --workdir / --network "$net" --ipc private --cgroupns private \
        --runtime runc --cap-drop ALL --security-opt no-new-privileges:true \
        --init --no-healthcheck \
        --env LD_PRELOAD= --env LD_AUDIT= --env LD_LIBRARY_PATH= --env BASH_ENV= --env ENV= \
        --entrypoint /usr/bin/env "$iid" -i PATH=/usr/bin:/bin LC_ALL=C \
        /bin/bash --noprofile --norc /opt/bipp-qualification/observe-texlive-RI-I06c.sh)
    [[ $cid =~ ^[0-9a-f]{64}$ ]] || fail 'Invalid container ID'
    d container inspect "$cid" > "$work/created.json"
    python3 -I "$candidate/verify-texlive-RI-I06c.py" container "$work/created.json" "$iid" "$name" "$suffix" "$net" created
    # Retain nonsecret executed configuration fields; not inherited image ENV.
    python3 -I - "$work/created.json" "$run/container-configuration.json" <<'PY'
import json, pathlib, sys
d = json.loads(pathlib.Path(sys.argv[1]).read_bytes())[0]
c = d["Config"]
data = {k: d[k] for k in ("Id", "Image", "Name", "HostConfig", "Mounts", "NetworkSettings", "State")}
data["Config"] = {k:c.get(k) for k in ("User","WorkingDir","Entrypoint","Cmd","Volumes","Tty","OpenStdin")}
pathlib.Path(sys.argv[2]).write_text(json.dumps(data, indent=2)+"\n")
PY
    printf '\n--- IP-Q04 through IP-Q08: actual live authenticated container preflight ---\n'
    attach_rc=0
    timeout --signal=TERM --kill-after=10s 1800s "${docker_cmd[@]}" start -a "$cid" || attach_rc=$?
    printf 'Docker attached start exit status: %s\n' "$attach_rc"
    d logs "$cid" > "$run/runtime.log" 2>&1
    d container inspect "$cid" > "$work/exited.json"
    python3 -I - "$work/exited.json" "$run/container-state.json" <<'PY'
import json, pathlib, sys
pathlib.Path(sys.argv[2]).write_text(json.dumps(json.loads(pathlib.Path(sys.argv[1]).read_bytes())[0]["State"], indent=2)+"\n")
PY
    cat "$run/container-state.json"
    d diff "$cid" | sort | tee "$run/container-diff.txt"
    (( attach_rc == 0 )) || fail 'Attached start did not succeed'
    python3 -I "$candidate/verify-texlive-RI-I06c.py" container "$work/exited.json" "$iid" "$name" "$suffix" "$net" exited
    python3 -I "$candidate/verify-texlive-RI-I06c.py" runtime "$run/runtime.log"
    python3 -I "$candidate/verify-texlive-RI-I06c.py" changes "$run/container-diff.txt"
    absent || fail 'Host prefix appeared'
    printf 'PASS: host installation prefix remains absent\n'
)
# Do not place main in an if/|| list: Bash would suppress errexit inside it.
set +e
main 2>&1 | tee "$run/qualification.log"
statuses=("${PIPESTATUS[@]}")
set -e
rc=${statuses[0]}
if (( statuses[1] != 0 )); then
    printf 'ERROR: qualification log capture failed\n' >&2
    rc=1
fi
# Hash the complete evidence only after tee has closed the log.
(
    cd "$run"
    find . -maxdepth 1 -type f ! -name EVIDENCE.sha256 -printf '%P\0' |
        sort -z | xargs -0 -r sha256sum > EVIDENCE.sha256
    sha256sum --check --strict EVIDENCE.sha256
)
printf 'Qualification evidence: %s\n' "$run"
exit "$rc"
