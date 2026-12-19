#!/usr/bin/env python3
"""Compare GitHub Codespaces GET permission outcomes without printing secrets."""

import os
import pathlib
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request


def env(name):
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Set {name}")
    return value


def load_read_token():
    token = os.environ.get("VERIFY_GH_READ_TOKEN")
    if token:
        return token
    path = os.environ.get("VERIFY_GH_READ_TOKEN_FILE", "/tmp/terraform-plan-read-token")
    try:
        if pathlib.Path(path).stat().st_mode & 0o077:
            raise ValueError(f"Read-only token file must have mode 600: {path}")
        with open(path, encoding="utf-8") as handle:
            return handle.read().strip()
    except FileNotFoundError as error:
        raise ValueError(f"Set VERIFY_GH_READ_TOKEN or create {path}") from error


def probe(path, token):
    request = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2026-03-10",
            "User-Agent": "terraform-plan-permission-verifier",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.headers.get("X-Accepted-GitHub-Permissions", "")
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("X-Accepted-GitHub-Permissions", "")


def main():
    owner = urllib.parse.quote(env("VERIFY_GH_ORG"), safe="")
    repo = urllib.parse.quote(env("VERIFY_GH_REPO"), safe="")
    secret = urllib.parse.quote(env("VERIFY_GH_CODESPACES_SECRET"), safe="")
    paths = [
        f"/repos/{owner}/{repo}/codespaces/secrets",
        f"/repos/{owner}/{repo}/codespaces/secrets/public-key",
        f"/repos/{owner}/{repo}/codespaces/secrets/{secret}",
    ]
    read_token = load_read_token()
    write_token = os.environ.get("VERIFY_GH_WRITE_TOKEN") or subprocess.check_output(
        ["gh", "auth", "token"], text=True
    ).strip()
    if not read_token or not write_token or read_token == write_token:
        raise ValueError("Read and write tokens must be nonempty and distinct")
    for path in paths:
        print(path)
        for label, token in (("read", read_token), ("write", write_token)):
            status, accepted = probe(path, token)
            print(f"  {label}: HTTP {status}; accepted-permissions: {accepted or '(not returned)'}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, urllib.error.URLError) as error:
        print(f"Verification failed: {error}", file=sys.stderr)
        sys.exit(1)
