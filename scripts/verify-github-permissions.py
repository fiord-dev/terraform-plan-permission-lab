#!/usr/bin/env python3
"""Compare read/write GitHub App tokens using GET requests only."""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


API = "https://api.github.com"
VERSION = "2026-03-10"


def required(name):
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Set {name}")
    return value


def get(path, token):
    request = urllib.request.Request(
        API + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": VERSION,
            "User-Agent": "terraform-plan-permission-verifier",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, None


def report(path, fields, read_token, write_token):
    print(path)
    for label, token in (("read", read_token), ("write", write_token)):
        status, data = get(path, token)
        present = [field for field in fields if isinstance(data, dict) and field in data]
        print(f"  {label}: HTTP {status}; fields present: {', '.join(present) or '(none)'}")
    print()


def main():
    org = urllib.parse.quote(required("VERIFY_GH_ORG"), safe="")
    repo = urllib.parse.quote(required("VERIFY_GH_REPO"), safe="")
    ruleset_id = required("VERIFY_GH_RULESET_ID")
    if not ruleset_id.isdecimal():
        raise ValueError("VERIFY_GH_RULESET_ID must be numeric")
    read_token = required("VERIFY_GH_READ_TOKEN")
    write_token = required("VERIFY_GH_WRITE_TOKEN")
    scope = os.environ.get("VERIFY_GH_RULESET_SCOPE", "repository")
    if scope == "organization":
        ruleset_path = f"/orgs/{org}/rulesets/{ruleset_id}"
    elif scope == "repository":
        ruleset_path = f"/repos/{org}/{repo}/rulesets/{ruleset_id}"
    else:
        raise ValueError("VERIFY_GH_RULESET_SCOPE must be repository or organization")

    report(
        ruleset_path,
        ["bypass_actors", "name", "rules"],
        read_token,
        write_token,
    )
    report(
        f"/repos/{org}/{repo}",
        [
            "allow_merge_commit", "allow_squash_merge", "allow_rebase_merge",
            "merge_commit_title", "merge_commit_message",
            "squash_merge_commit_title", "squash_merge_commit_message",
        ],
        read_token,
        write_token,
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, urllib.error.URLError) as error:
        print(f"Verification failed: {error}", file=sys.stderr)
        sys.exit(1)
