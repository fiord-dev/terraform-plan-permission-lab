#!/usr/bin/env python3
"""Triage AzureRM Read functions for direct write/secret API calls.

This is a static candidate scan, not proof that a call executes during plan.
"""

import csv
import pathlib
import re
import sys


FUNCTION = re.compile(r"\bfunc\s+(?:\([^)]*\)\s+)?(\w*Read)\s*\(")
CALL = re.compile(
    r"\.(Create(?:OrUpdate)?|Update(?:Put)?|Delete|Register|Unregister|Put|Patch|"
    r"ListKeys|ListSecrets|Regenerate|Start|Stop)\s*\("
)


def functions(source):
    """Extract Go function bodies by braces; comments/strings can add false positives."""
    for match in FUNCTION.finditer(source):
        brace = source.find("{", match.end())
        if brace < 0:
            continue
        depth = 0
        for end in range(brace, len(source)):
            if source[end] == "{":
                depth += 1
            elif source[end] == "}":
                depth -= 1
                if depth == 0:
                    yield match.group(1), brace, source[brace : end + 1]
                    break


def main():
    root = pathlib.Path(sys.argv[1])
    writer = csv.writer(sys.stdout)
    writer.writerow(("file", "function", "line", "call"))
    for path in root.rglob("*.go"):
        if path.name.endswith("_test.go"):
            continue
        source = path.read_text(errors="replace")
        for function, offset, body in functions(source):
            for match in CALL.finditer(body):
                line = source.count("\n", 0, offset + match.start()) + 1
                writer.writerow((str(path.relative_to(root)), function, line, match.group(1)))


if __name__ == "__main__":
    main()
