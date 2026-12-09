#!/usr/bin/env bash
# Start the already-provisioned local gateway; never generate or rotate keys.
set -euo pipefail
readonly GATEWAY_DIR="$HOME/Applications/nvidia-openshell/gateway/v0.1.11"
readonly PROJECT_NAME="openshell-gateway"
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
for tool in docker curl; do
    command -v "$tool" >/dev/null || die "$tool is not available"
done
[[ -f $GATEWAY_DIR/docker-compose.yml && -f $GATEWAY_DIR/gateway.toml ]] ||
    die "missing gateway configuration in $GATEWAY_DIR"
compose=(docker compose --project-name "$PROJECT_NAME"
    --project-directory "$GATEWAY_DIR" -f "$GATEWAY_DIR/docker-compose.yml")
"${compose[@]}" config --quiet
# Select only this version's file; never invoke the PKI generator.
"${compose[@]}" up -d --no-deps gateway
deadline=$((SECONDS + 120))
until curl --connect-timeout 2 --max-time 3 -fsS \
    http://127.0.0.1:8081/readyz >/dev/null 2>&1; do
    if (( SECONDS >= deadline )); then
        "${compose[@]}" logs --tail=80 gateway
        die "gateway did not become ready within approximately 120 seconds"
    fi
    sleep 2
done
printf 'OpenShell gateway readiness:\n'
curl --connect-timeout 2 --max-time 5 -fsS http://127.0.0.1:8081/readyz
printf '\n'
"${compose[@]}" ps
