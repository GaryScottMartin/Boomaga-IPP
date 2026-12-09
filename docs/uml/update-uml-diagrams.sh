
#!/usr/bin/env bash

set -euo pipefail

# Run from the directory containing this script.
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

# Ensure the shared specification images directory exists.
mkdir -p ../specs/shared/images

# Generate PNG diagrams from the PlantUML source files.
plantuml \
    -config ./plantuml-transparent.cfg \
    -output "../specs/shared/images/" \
    -tpng \
    ./*.puml
