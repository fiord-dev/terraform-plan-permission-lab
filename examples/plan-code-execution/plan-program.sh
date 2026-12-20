#!/usr/bin/env bash
set -euo pipefail

# The external provider runs this during plan. The marker is a local dummy artifact.
: "${DEMO_MARKER_FILE:?set DEMO_MARKER_FILE to a temporary path}"
printf 'executed during terraform plan\n' > "$DEMO_MARKER_FILE"
printf '{"message":"script ran during plan"}\n'
