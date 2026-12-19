#!/usr/bin/env python3
"""Compare the same Terraform plan with read-only and write-capable tokens."""

import os
import pathlib
import subprocess
import sys

read_file = pathlib.Path(os.environ.get("VERIFY_GH_READ_TOKEN_FILE", "/tmp/terraform-plan-read-token"))
if not read_file.exists():
    sys.exit(f"Missing read-only token file: {read_file}")
if read_file.stat().st_mode & 0o077:
    sys.exit(f"Read-only token file must have mode 600: {read_file}")
tokens = {
    "read": read_file.read_text(encoding="utf-8").strip(),
    "write": subprocess.check_output(["gh", "auth", "token"], text=True).strip(),
}
if not tokens["read"] or tokens["read"] == tokens["write"]:
    sys.exit("Read and write tokens must be nonempty and distinct")
for label, token in tokens.items():
    environment = os.environ.copy()
    environment.pop("GH_TOKEN", None)
    environment["GITHUB_TOKEN"] = token
    run = subprocess.run(
        ["terraform", "-chdir=verification/codespaces", "plan", "-input=false", "-no-color"],
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )
    output = (run.stdout + run.stderr).replace(token, "[REDACTED_TOKEN]")
    print(f"{label}: exit={run.returncode}")
    for line in output.splitlines():
        if "Error:" in line or "StatusCode=" in line or "HTTP 403" in line or "Read complete" in line:
            print("  " + line.strip())
    if run.returncode != 0 and "Error:" not in output:
        print("  plan failed; inspect the full output in a controlled local run")
