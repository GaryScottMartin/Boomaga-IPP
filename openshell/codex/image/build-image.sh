#!/usr/bin/env bash
# Explicit production candidate construction only. No accepted tag replacement.
set -euo pipefail
umask 077
image_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
exec /usr/bin/python3 -I -B "$image_dir/production/build-production-image.py" "$@"
