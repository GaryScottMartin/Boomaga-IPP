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

SANDBOX="${CODEX_SANDBOX:-codex-dev}"
PROJECT_DIR="${1:-/sandbox/workspace}"

openshell sandbox exec \
  -n "$SANDBOX" \
  --tty \
  -- \
  bash -lc "
    set -e
    /sandbox/tools/bootstrap.sh
    mkdir -p '$PROJECT_DIR'
    cd '$PROJECT_DIR'
    exec codex
  "
