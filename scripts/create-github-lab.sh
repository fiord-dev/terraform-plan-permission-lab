#!/usr/bin/env bash
set -euo pipefail

org="fiord-dev"
repo="${LAB_REPO_NAME:-terraform-plan-permission-lab}"
if [[ ! "$repo" =~ ^[a-zA-Z0-9._-]+$ ]]; then
  echo 'LAB_REPO_NAME contains invalid characters' >&2
  exit 1
fi

if ! gh api "repos/$org/$repo" >/dev/null 2>&1; then
  gh api --method POST "orgs/$org/repos" \
    -f "name=$repo" -F private=false -F auto_init=true \
    -f description='Terraform plan permission verification lab' >/dev/null
  echo "Created private repository: $org/$repo"
else
  echo "Repository already exists: $org/$repo"
fi

default_branch="$(gh api "repos/$org/$repo" --jq '.default_branch')"
if [[ "$default_branch" != main ]]; then
  echo "Expected default branch main, found $default_branch. No ruleset was created." >&2
  exit 1
fi

ruleset_name='Protect main for Terraform permission lab'
if gh api "repos/$org/$repo/rulesets" --jq '.[].name' | rg -Fxq "$ruleset_name"; then
  echo "Ruleset already exists: $ruleset_name"
  exit 0
fi

body_file="$(mktemp)"
trap 'rm -f "$body_file"' EXIT
cat > "$body_file" <<'JSON'
{
  "name": "Protect main for Terraform permission lab",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": {
      "include": ["refs/heads/main"],
      "exclude": []
    }
  },
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {
      "type": "pull_request",
      "parameters": {
        "allowed_merge_methods": ["merge", "squash", "rebase"],
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": false,
        "require_last_push_approval": true,
        "required_approving_review_count": 1,
        "required_review_thread_resolution": true
      }
    }
  ]
}
JSON

ruleset_id="$(gh api --method POST "repos/$org/$repo/rulesets" --input "$body_file" --jq '.id')"
echo "Created repository ruleset $ruleset_id for $org/$repo: main only"
