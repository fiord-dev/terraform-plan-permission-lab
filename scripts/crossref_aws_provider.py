#!/usr/bin/env python3
"""Cross-reference AWS authorization candidates with a pinned provider source tree."""

import json
import pathlib
import re
import sys


def main(scan_path, provider_root, out_path):
    scan = json.load(open(scan_path, encoding="utf-8"))
    names = {row["operation"] for row in scan["candidates"]}
    pattern = re.compile(r"\.(" + "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True)) + r")\s*\(")
    calls = {name: [] for name in names}
    root = pathlib.Path(provider_root)
    files = list(root.rglob("*.go"))
    for path in files:
        if path.name.endswith("_test.go"):
            continue
        body = path.read_text(encoding="utf-8", errors="replace")
        for match in pattern.finditer(body):
            name = match.group(1)
            line = body.count("\n", 0, match.start()) + 1
            calls[name].append({"file": str(path.relative_to(root)), "line": line})
    rows = []
    for row in scan["candidates"]:
        item = dict(row)
        item["provider_call_sites"] = calls[row["operation"]]
        item["matching_service_call_sites"] = [
            site for site in item["provider_call_sites"]
            if site["file"].startswith(row["service"] + "/")
        ]
        rows.append(item)
    output = {
        "provider_source": str(root),
        "go_files_scanned": len(files),
        "candidate_count": len(rows),
        "candidates_with_matching_service_calls": sum(bool(row["matching_service_call_sites"]) for row in rows),
        "candidates": rows,
    }
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({key: val for key, val in output.items() if key != "candidates"}))


if __name__ == "__main__":
    main(*sys.argv[1:])
