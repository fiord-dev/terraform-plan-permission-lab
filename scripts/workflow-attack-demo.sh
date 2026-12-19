#!/usr/bin/env bash
set -euo pipefail

demo_dir="$(mktemp -d)"
trap 'rm -rf "$demo_dir"' EXIT
export PROD_TOKEN="DEMO_CANARY_ONLY_$$"

# Simulates an attacker-controlled workflow step. It only writes to a local file.
printf '%s' "$PROD_TOKEN" | base64 > "$demo_dir/captured.txt"
captured="$(base64 --decode "$demo_dir/captured.txt")"
if [[ "$captured" != "$PROD_TOKEN" ]]; then
  echo 'Canary capture failed' >&2
  exit 1
fi
echo 'Attacker-controlled step captured the fake secret and encoded it.'
echo 'No network request was made; the temporary capture file has been deleted.'
