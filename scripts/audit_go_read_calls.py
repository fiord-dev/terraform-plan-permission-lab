#!/usr/bin/env python3
"""Find direct write-shaped calls in pinned Go provider Read methods.

This is a candidate generator. It cannot resolve helper calls or decide IAM
permissions; review every hit against provider code and official API docs.
"""

import json
import pathlib
import re
import sys
from tree_sitter_language_pack import get_parser

RISKY = re.compile(r"^(Create|Update|Delete|Patch|Insert|Enable|Disable|Register|Put|Attach|Detach|Assign|Activate|Deactivate|Start|Stop|Restore|Import|Replicate|Upsert|Replace|Apply|Write|Move|Copy)(?:[A-Z_]|$)")


def descendants(node):
    yield node
    for index in range(node.named_child_count()):
        yield from descendants(node.named_child(index))


def fragment(source, node):
    span = node.byte_range()
    return source[span.start:span.end].decode("utf-8", "replace")


def audit(provider, root):
    parser = get_parser("go")
    result = {"provider": provider, "files": 0, "read_functions": 0, "hits": []}
    for path in pathlib.Path(root).rglob("*.go"):
        if path.name.endswith("_test.go"):
            continue
        result["files"] += 1
        source = path.read_bytes()
        tree = parser.parse(source.decode("utf-8", "replace"))
        for node in descendants(tree.root_node()):
            if node.kind() not in {"function_declaration", "method_declaration"}:
                continue
            name_node = node.child_by_field_name("name")
            if name_node is None:
                continue
            name = fragment(source, name_node)
            relevant = (provider == "google" and name.endswith("Read")) or (provider == "oci" and (name in {"Get", "GetWithContext"} or name.endswith("Read")))
            if not relevant:
                continue
            result["read_functions"] += 1
            body = node.child_by_field_name("body")
            if body is None:
                continue
            for child in descendants(body):
                if child.kind() != "call_expression":
                    continue
                callee = child.child_by_field_name("function")
                if callee is None or callee.kind() != "selector_expression":
                    continue
                field = callee.child_by_field_name("field")
                if field is None:
                    continue
                call = fragment(source, field)
                if not RISKY.match(call):
                    continue
                receiver = fragment(source, callee.child_by_field_name("operand"))
                if receiver in {"d", "log"}:
                    continue
                result["hits"].append({"file": str(path), "function": name, "receiver": receiver[:120], "call": call})
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"google", "oci"}:
        sys.exit("usage: python3 scripts/audit_go_read_calls.py google|oci SOURCE_ROOT")
    print(json.dumps(audit(sys.argv[1], sys.argv[2]), indent=2))
