#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
demo_dir="$(mktemp -d)"
trap 'rm -rf "$demo_dir"' EXIT
cp -R "$repo_dir/examples/plan-code-execution" "$demo_dir/work"
export DEMO_MARKER_FILE="$demo_dir/marker"

terraform -chdir="$demo_dir/work" init -backend=false -input=false -no-color >/dev/null
test ! -e "$DEMO_MARKER_FILE"
terraform -chdir="$demo_dir/work" plan -input=false -no-color > "$demo_dir/plan.txt"
test -f "$DEMO_MARKER_FILE"
rg -q 'script ran during plan' "$demo_dir/plan.txt"
echo 'External data source executed the local script during terraform plan.'
echo 'The temporary marker and plan output have been deleted.'
