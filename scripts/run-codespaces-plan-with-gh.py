#!/usr/bin/env python3
"""Run the pinned Codespaces plan using the existing gh login without printing its token."""

import os
import subprocess
import sys

token = subprocess.check_output(["gh", "auth", "token"], text=True).strip()
environment = os.environ.copy()
environment["GITHUB_TOKEN"] = token
run = subprocess.run(
    ["terraform", "-chdir=verification/codespaces", "plan", "-input=false", "-no-color"],
    env=environment,
    text=True,
    capture_output=True,
    check=False,
)
output = (run.stdout + run.stderr).replace(token, "[REDACTED_TOKEN]")
print(output)
sys.exit(run.returncode)
