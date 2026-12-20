#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
demo_dir="$(mktemp -d)"
trap 'rm -rf "$demo_dir"' EXIT
mkdir -p "$demo_dir/work"
cp "$repo_dir/terraform/main.tf" "$demo_dir/work/main.tf"
printf 'DEMO_CANARY_ONLY_%s\n' "$$" > "$demo_dir/fake-secret"

terraform -chdir="$demo_dir/work" init -backend=false -input=false -no-color >/dev/null
terraform -chdir="$demo_dir/work" plan -input=false -no-color > "$demo_dir/baseline.txt"
if rg -q 'DEMO_CANARY_ONLY' "$demo_dir/baseline.txt"; then
  echo 'Baseline unexpectedly exposed the canary' >&2
  exit 1
fi
echo 'Baseline plan: canary absent'

cp "$repo_dir/examples/terraform-attack.tf" "$demo_dir/work/attack.tf"
terraform -chdir="$demo_dir/work" plan -input=false -no-color -var="demo_secret_path=$demo_dir/fake-secret" > "$demo_dir/attack.txt"
if ! rg -q 'DEMO_CANARY_ONLY' "$demo_dir/attack.txt"; then
  echo 'Attack plan did not expose the canary' >&2
  exit 1
fi
echo 'Modified Terraform plan: canary exposed in plan output'
echo 'The canary was generated locally and the temporary files have been deleted.'
