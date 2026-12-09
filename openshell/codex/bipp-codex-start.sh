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


  set -euo pipefail

  readonly GATEWAY_STARTER="/home/gary/bin/openshell-gateway-up.sh"
  readonly PROJECT_DIR="/home/gary/Projects/Boomaga-IPP/git/boomaga-ipp"
  readonly SANDBOX_STARTER="$PROJECT_DIR/openshell/codex/create-bipp-sandbox.sh"

  readonly STARTUP_TIMEOUT=120
  readonly POLL_INTERVAL=2

  gateway_is_ready() {
      timeout 5s openshell sandbox list >/dev/null 2>&1
  }

  die() {
      printf 'Error: %s\n' "$*" >&2
      exit 1
  }

  command -v openshell >/dev/null 2>&1 ||
      die "'openshell' is not available in PATH."

  command -v konsole >/dev/null 2>&1 ||
      die "'konsole' is not available in PATH."

  command -v timeout >/dev/null 2>&1 ||
      die "'timeout' is not available in PATH."

  [[ -x "$GATEWAY_STARTER" ]] ||
      die "gateway starter is missing or not executable: $GATEWAY_STARTER"

  [[ -d "$PROJECT_DIR" ]] ||
      die "project directory does not exist: $PROJECT_DIR"

  [[ -x "$SANDBOX_STARTER" ]] ||
      die "sandbox starter is missing or not executable: $SANDBOX_STARTER"

  if gateway_is_ready; then
      printf 'OpenShell gateway is already available.\n'
  else
      printf 'OpenShell gateway is not available; starting it now.\n'

      "$GATEWAY_STARTER"

      printf 'Waiting for the OpenShell gateway'

      elapsed=0
      until gateway_is_ready; do
          if (( elapsed >= STARTUP_TIMEOUT )); then
              printf '\n' >&2
              die "gateway did not become available within ${STARTUP_TIMEOUT}
              seconds."
          fi

          printf '.'
          sleep "$POLL_INTERVAL"
          (( elapsed += POLL_INTERVAL ))
      done

      printf ' ready.\n'
  fi

  printf 'Opening the BIPP Codex sandbox in a new Konsole tab.\n'

  konsole \
      --new-tab \
      --workdir "$PROJECT_DIR" \
      -e bash -lc '
          sandbox_starter=$1

          # Temporarily disable errexit so the sandbox status can be captured.
          set +e
          "$sandbox_starter"
          status=$?
          set -e

          printf "\nSandbox process exited with status %d.\n" "$status"
          exit "$status"
      ' bash "$SANDBOX_STARTER"
