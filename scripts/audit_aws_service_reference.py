#!/usr/bin/env python3
"""Inventory read-named AWS operations authorized by write-capable IAM actions."""

import concurrent.futures
import json
import re
import sys
import urllib.request


ROOT = "https://servicereference.us-east-1.amazonaws.com/v1/service-list.json"
READ_NAME = re.compile(r"^(Get|List|Describe|BatchGet|Lookup|Read|Head|Search|Query|Scan)")


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def main(out_path):
    services = fetch(ROOT)
    results = {}
    failures = {}

    def one(item):
        try:
            return item["service"], fetch(item["url"]), None
        except Exception as error:
            return item["service"], None, str(error)

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        for key, body, error in pool.map(one, services):
            if error:
                failures[key] = error
            else:
                results[key] = body

    actions = {
        (service, action["Name"]): action
        for service, body in results.items()
        for action in body.get("Actions", [])
    }
    rows = []
    for service, body in results.items():
        for operation in body.get("Operations", []):
            name = operation["Name"]
            if not READ_NAME.match(name):
                continue
            authorized = operation.get("AuthorizedActions", [])
            write_actions = []
            for ref in authorized:
                action = actions.get((ref["Service"], ref["Name"]))
                if action and action.get("Annotations", {}).get("Properties", {}).get("IsWrite"):
                    write_actions.append(f'{ref["Service"]}:{ref["Name"]}')
            if write_actions:
                rows.append({
                    "service": service,
                    "operation": name,
                    "authorized_actions": [f'{ref["Service"]}:{ref["Name"]}' for ref in authorized],
                    "write_actions": write_actions,
                })
    rows.sort(key=lambda row: (row["service"], row["operation"]))
    report = {
        "source": ROOT,
        "services_listed": len(services),
        "services_fetched": len(results),
        "services_failed": failures,
        "read_named_operations_checked": sum(
            bool(READ_NAME.match(operation["Name"]))
            for body in results.values()
            for operation in body.get("Operations", [])
        ),
        "candidate_count": len(rows),
        "candidates": rows,
    }
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key not in ("candidates", "services_failed")}))
    print("failed_services:", len(failures))


if __name__ == "__main__":
    main(sys.argv[1])
