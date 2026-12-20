#!/usr/bin/env python3
"""Inventory registered Read handlers in a checked-out terraform-provider-github."""

import csv
import pathlib
import re
import sys


def main(source, destination):
    root = pathlib.Path(source)
    provider = (root / "github/provider.go").read_text()
    files = list((root / "github").glob("*.go"))
    definitions = {}
    for path in files:
        data = path.read_text()
        for match in re.finditer(r"^func\s+(\w+)\s*\(", data, re.M):
            definitions[match.group(1)] = (path, data[match.start():])

    rows = []
    for kind in ("ResourcesMap", "DataSourcesMap"):
        section = re.search(
            rf"\b{kind}: map\[string\]\*schema.Resource\{{(.*?)\n\s*\}},",
            provider, re.S,
        ).group(1)
        for name, factory in re.findall(r'"(github_[^"]+)"\s*:\s*(\w+)\(', section):
            path, text = definitions[factory]
            body = text.split("\nfunc ", 1)[0]
            read = re.search(r"\bRead(?:Context)?:\s*([\w.]+)", body)
            read_fn = read.group(1) if read else ""
            read_path, read_text = definitions.get(read_fn, (None, ""))
            read_body = read_text.split("\nfunc ", 1)[0]
            calls = sorted(set(re.findall(r"\bclient\.(\w+)\.(\w+)\(", read_body)))
            rows.append({
                "kind": "resource" if kind == "ResourcesMap" else "data_source",
                "name": name,
                "factory": factory,
                "factory_file": str(path.relative_to(root)),
                "read_function": read_fn,
                "read_file": str(read_path.relative_to(root)) if read_path else "",
                "client_calls": ";".join(".".join(call) for call in calls),
            })
    with open(destination, "w", newline="") as handle:
        writer = csv.DictWriter(handle, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} registered types; {sum(bool(r['read_function']) for r in rows)} Read handlers")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
