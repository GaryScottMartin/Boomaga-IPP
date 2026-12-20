#!/usr/bin/env bash

# Use the qualified standalone CLI and its production client settings.
export PATH="$HOME/Applications/nvidia-openshell/gateway/v0.1.11/bin:$PATH"
export XDG_CONFIG_HOME="$HOME/Applications/nvidia-openshell/gateway/v0.1.11/client/config"
export XDG_DATA_HOME="$HOME/Applications/nvidia-openshell/gateway/v0.1.11/client/data"
export XDG_STATE_HOME="$HOME/Applications/nvidia-openshell/gateway/v0.1.11/client/state"
export XDG_CACHE_HOME="$HOME/Applications/nvidia-openshell/gateway/v0.1.11/client/cache"
export OPENSHELL_GATEWAY=openshell-docker
export OPENSHELL_WORKSPACE=default
unset OPENSHELL_GATEWAY_ENDPOINT OPENSHELL_GATEWAY_INSECURE

#
# Manage the persistent Boomaga-IPP Codex sandbox.
#
# Usage:
#   create-bipp-sandbox.sh
#   create-bipp-sandbox.sh --fresh
#   create-bipp-sandbox.sh --force-fresh
#   create-bipp-sandbox.sh [--fresh|--force-fresh] sandbox-name
#
# Verification mode:
#   BIPP_VERIFY=1 create-bipp-sandbox.sh
#
# --fresh:
#   Delete and recreate from the accepted image only after confirming that the sandbox repository is
#   clean and that its HEAD is contained in origin/main.
#
# --force-fresh:
#   Delete and recreate even when the existing sandbox cannot be inspected.
#   Use only after independently confirming that its work is recoverable.

set -euo pipefail

export OPENSHELL_GATEWAY=openshell-docker
export OPENSHELL_WORKSPACE=default
unset OPENSHELL_GATEWAY_ENDPOINT OPENSHELL_GATEWAY_INSECURE

readonly DEFAULT_SANDBOX_NAME="bipp-codex-011"
readonly VERIFY_SANDBOX_NAME="bipp-codex-verify"

SCRIPT_DIR="$(
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
        pwd -P
)"
readonly SCRIPT_DIR

readonly IMAGE_DIR="$SCRIPT_DIR/image"
readonly POLICY_FILE="$IMAGE_DIR/bipp-project-policy.yaml"
readonly APPROVED_IMAGE_LOCK="$IMAGE_DIR/production/approved-image.lock"
SANDBOX_IMAGE=
SANDBOX_IMAGE_ID=

readonly GITHUB_PROVIDER="github-BIPP"
readonly REPOSITORY_URL="https://github.com/GaryScottMartin/Boomaga-IPP.git"
readonly SANDBOX_PROJECT_DIR="/sandbox/BIPP"

readonly STARTUP_TIMEOUT=120
readonly POLL_INTERVAL=2

fresh=false
force_fresh=false
sandbox_name="$DEFAULT_SANDBOX_NAME"
name_was_set=false

die() {
    printf 'Error: %s\n' "$*" >&2
    exit 1
}

usage() {
    cat <<'USAGE'
Usage: create-bipp-sandbox.sh [--fresh|--force-fresh] [sandbox-name]
Create or reuse a sandbox using the locally accepted image lock.
--fresh checks repository preservation before explicit recreation.
--force-fresh bypasses that check; preserve the sandbox independently first.
BIPP_VERIFY=1 tests the accepted image in a reserved verification sandbox.
No mode builds or promotes an image. Verification resources are retained.
USAGE
}

while (( $# > 0 )); do
    case $1 in
        --fresh)
            fresh=true
            ;;
        --force-fresh)
            fresh=true
            force_fresh=true
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        -*)
            die "unknown option: $1"
            ;;
        *)
            if [[ $name_was_set == true ]]; then
                die "only one sandbox name may be supplied"
            fi

            sandbox_name=$1
            name_was_set=true
            ;;
    esac

    shift
done

if [[ -n ${BIPP_VERIFY:-} ]]; then
    sandbox_name="$VERIFY_SANDBOX_NAME"

    if [[ $fresh == true ]]; then
        die "--fresh and --force-fresh are not used with BIPP_VERIFY"
    fi
fi

[[ $sandbox_name =~ ^[a-z0-9]+([a-z0-9-]*[a-z0-9])?$ ]] ||
    die "sandbox name must contain only lowercase letters, numbers, and hyphens"

command -v openshell >/dev/null 2>&1 ||
    die "'openshell' is not available in PATH"

[[ $(openshell --version) == "openshell 0.1.11" ]] ||
    die "this script requires OpenShell 0.1.11"

(( ${#sandbox_name} <= 19 )) || die "sandbox name exceeds the 19-character limit"
command -v docker >/dev/null 2>&1 || die "docker is not available"
openshell sandbox list >/dev/null || die "cannot query the selected gateway"

[[ -d $IMAGE_DIR ]] ||
    die "image directory does not exist: $IMAGE_DIR"

[[ -f $IMAGE_DIR/Dockerfile ]] ||
    die "Dockerfile does not exist: $IMAGE_DIR/Dockerfile"

[[ -f $POLICY_FILE ]] ||
    die "policy file does not exist: $POLICY_FILE"

sandbox_exists() {
    local result
    if result=$(openshell sandbox get "$sandbox_name" 2>&1); then
        return 0
    fi
    if [[ $result == *"sandbox not found"* ]]; then
        return 1
    fi
    die "sandbox lookup failed: $result"
}

sandbox_responds() {
    openshell sandbox exec \
        --name "$sandbox_name" \
        --no-tty \
        -- true >/dev/null 2>&1
}

wait_for_sandbox() {
    local elapsed=0

    printf 'Waiting for sandbox %s' "$sandbox_name"

    until sandbox_responds; do
        if (( elapsed >= STARTUP_TIMEOUT )); then
            printf '\n' >&2
            die "sandbox did not become responsive within ${STARTUP_TIMEOUT} seconds"
        fi

        printf '.'
        sleep "$POLL_INTERVAL"
        (( elapsed += POLL_INTERVAL ))
    done

    printf ' ready.\n'
}

ensure_sandbox_running() {
    if sandbox_responds; then
        printf 'Sandbox %s is already running.\n' "$sandbox_name"
        return
    fi

    printf 'Starting sandbox %s.\n' "$sandbox_name"
    openshell sandbox start "$sandbox_name"
    wait_for_sandbox
}

read_approved_image() {
    local -a lines
    local actual

    [[ -f "$APPROVED_IMAGE_LOCK" && ! -L "$APPROVED_IMAGE_LOCK" ]] ||
        die "approved-image lock missing or not a regular file"

    mapfile -t lines < "$APPROVED_IMAGE_LOCK"

    (( ${#lines[@]} == 2 )) || die "invalid approved-image lock"
    [[ ${lines[0]} =~ ^openshell/bipp-codex:qualified-[a-z0-9][a-z0-9.-]{0,75}$ ]] ||
        die "invalid approved image tag"
    [[ ${lines[1]} =~ ^sha256:[0-9a-f]{64}$ ]] ||
        die "invalid approved image identity"

    cmp -s "$APPROVED_IMAGE_LOCK" <(printf '%s\n' "${lines[@]}") ||
        die "invalid approved-image lock byte representation"

    actual=$(docker --host unix:///var/run/docker.sock image inspect "${lines[0]}" --format '{{.Id}}') ||
        die "accepted local image unavailable"

    [[ $actual == "${lines[1]}" ]] ||
        die "accepted image tag no longer identifies the approved image"

    if [[ -n $SANDBOX_IMAGE_ID ]]; then
        [[ $SANDBOX_IMAGE == "${lines[0]}" && $SANDBOX_IMAGE_ID == "${lines[1]}" ]] ||
            die "accepted image lock changed during this invocation"
    fi

    SANDBOX_IMAGE=${lines[0]}
    SANDBOX_IMAGE_ID=${lines[1]}
}

create_sandbox() {
    read_approved_image

    printf 'Creating sandbox %s from %s.\n' \
        "$sandbox_name" \
        "$SANDBOX_IMAGE"

    openshell sandbox create \
        --detach \
        --name "$sandbox_name" \
        --from "$SANDBOX_IMAGE" \
        --policy "$POLICY_FILE" \
        --provider "$GITHUB_PROVIDER" \
        --no-auto-providers \
        --no-tty \
        -- sleep infinity

    read_approved_image
    wait_for_sandbox
}

ensure_checkout_and_update() {
    local repository_script

    # Variables in this single-quoted template must expand inside the sandbox.
    # shellcheck disable=SC2016
    repository_script=$(printf '
        set -e

        repository_url=%q
        project_dir=%q

        if [[ ! -d $project_dir/.git ]]; then
            printf "Cloning %%s into %%s.\\n" \
                "$repository_url" \
                "$project_dir"

            git clone "$repository_url" "$project_dir"
            exit
        fi

        cd "$project_dir"

        if [[ -n $(git status --porcelain) ]]; then
            printf "WARNING: repository has uncommitted or untracked changes.\\n" >&2
            printf "Skipping fetch and update; sandbox contents are preserved.\\n" >&2
            git status --short --branch >&2
            exit
        fi

        git fetch --prune origin

        if git merge-base --is-ancestor HEAD origin/main; then
            git merge --ff-only origin/main
            printf "Repository is synchronized with origin/main.\\n"
        elif git merge-base --is-ancestor origin/main HEAD; then
            printf "WARNING: sandbox repository contains commits not in origin/main.\\n" >&2
            printf "Skipping update; push or otherwise preserve those commits.\\n" >&2
        else
            printf "WARNING: sandbox and origin/main have diverged.\\n" >&2
            printf "Skipping update; manual reconciliation is required.\\n" >&2
        fi
    ' "$REPOSITORY_URL" "$SANDBOX_PROJECT_DIR")

    openshell sandbox exec \
        --name "$sandbox_name" \
        --no-tty \
        -- bash -lc "$repository_script"
}

sandbox_is_safe_to_delete() {
    local safety_script

    # Variables in this single-quoted template must expand inside the sandbox.
    # shellcheck disable=SC2016
    safety_script=$(printf '
        set -e

        project_dir=%q

        if [[ ! -d $project_dir/.git ]]; then
            printf "No Git checkout exists in %%s; refusing automatic deletion.\\n" \
                "$project_dir" >&2
            exit 22
        fi

        cd "$project_dir"

        if [[ -n $(git status --porcelain) ]]; then
            printf "Sandbox repository has uncommitted or untracked changes.\\n" >&2
            git status --short --branch >&2
            exit 20
        fi

        git fetch --prune origin

        if ! git merge-base --is-ancestor HEAD origin/main; then
            printf "Sandbox HEAD is not contained in origin/main.\\n" >&2
            git log -1 --oneline --decorate >&2
            exit 21
        fi

        printf "Sandbox work is contained in origin/main; rebuild is safe.\\n"
    ' "$SANDBOX_PROJECT_DIR")

    openshell sandbox exec \
        --name "$sandbox_name" \
        --no-tty \
        -- bash -lc "$safety_script"
}

run_verification() {
    local verification_script
    local status

    # Variables in this single-quoted template must expand inside the sandbox.
    # shellcheck disable=SC2016
    verification_script=$(printf '
        set -e

        repository_url=%q
        project_dir=%q

        git clone "$repository_url" "$project_dir"
        cd "$project_dir"

        printf "PWD=%%s\\n" "$PWD"
        printf "GIT_OK\\n"

        command -v codex
        codex --version
        printf "CODEX_OK\\n"

        command -v rustc
        command -v cargo
        command -v rustfmt
        command -v cargo-clippy

        rustc --version
        cargo --version
        rustfmt --version
        cargo-clippy --version
        printf "RUST_OK\\n"

        printf "LIBCLANG_PATH=%%s\\n" "${LIBCLANG_PATH:-unset}"

        pkg-config --modversion glib-2.0
        pkg-config --modversion cairo
        pkg-config --modversion poppler-glib
        pkg-config --modversion libqpdf

        cargo check
        printf "CARGO_CHECK_OK\\n"
    ' "$REPOSITORY_URL" "$SANDBOX_PROJECT_DIR")

    if sandbox_exists; then
        die "verification sandbox already exists; preserve or explicitly remove it first"
    fi

    create_sandbox

    set +e
    openshell sandbox exec \
        --name "$sandbox_name" \
        --no-tty \
        -- bash -lc "$verification_script"
    status=$?
    set -e

    printf 'Verification sandbox %s retained for explicit review; status %d.\n' \
        "$sandbox_name" "$status"

    return "$status"
}

launch_codex() {
    exec openshell sandbox exec \
        --name "$sandbox_name" \
        --workdir "$SANDBOX_PROJECT_DIR" \
        --tty \
        -- bash -lc '
            set -e

            if ! codex login status >/dev/null 2>&1; then
                printf "%s\n" \
                    "Codex authentication is required." \
                    "Complete the device-code login in your browser."

                codex login --device-auth
            fi

            exec codex
        '
}

if [[ -n ${BIPP_VERIFY:-} ]]; then
    run_verification
    exit
fi

if sandbox_exists; then
    if [[ $fresh == true ]]; then
        read_approved_image
        if [[ $force_fresh == false ]]; then
            ensure_sandbox_running

            sandbox_is_safe_to_delete ||
                die "refusing fresh rebuild; use --force-fresh only after preserving the sandbox"
        else
            printf 'WARNING: forcing deletion without repository-safety verification.\n' >&2
        fi

        read_approved_image
        printf 'Deleting sandbox %s for explicit recreation.\n' "$sandbox_name"
        openshell sandbox delete "$sandbox_name"
        create_sandbox
    else
        ensure_sandbox_running
    fi
else
    printf 'No sandbox named %s exists.\n' "$sandbox_name"
    create_sandbox
fi

ensure_checkout_and_update
launch_codex
