#!/usr/bin/env python3
"""Probe Azure Web/Service Bus read paths without printing returned secrets."""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request


def required(name):
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Set {name}")
    return urllib.parse.quote(value, safe="")


def access_token():
    result = subprocess.run(
        ["az", "account", "get-access-token", "--resource", "https://management.azure.com/", "-o", "json"],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("Azure CLI could not obtain a management token")
    return json.loads(result.stdout)["accessToken"]


def probe(label, method, path, token):
    request = urllib.request.Request(
        "https://management.azure.com" + path,
        data=b"" if method == "POST" else None,
        method=method,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response.read()
            print(f"{label}: HTTP {response.status}")
    except urllib.error.HTTPError as error:
        error.read()
        print(f"{label}: HTTP {error.code}")


def main():
    sub = required("AZURE_TEST_SUBSCRIPTION_ID")
    group = required("AZURE_TEST_RESOURCE_GROUP")
    namespace = required("AZURE_TEST_SERVICEBUS_NAMESPACE")
    queue = required("AZURE_TEST_SERVICEBUS_QUEUE")
    rule = required("AZURE_TEST_SERVICEBUS_RULE")
    app = required("AZURE_TEST_CONTAINER_APP")
    root = f"/subscriptions/{sub}/resourceGroups/{group}/providers"
    bus = f"{root}/Microsoft.ServiceBus/namespaces/{namespace}/queues/{queue}/authorizationRules/{rule}"
    web = f"{root}/Microsoft.App/containerApps/{app}"
    token = access_token()
    probe("Service Bus rule metadata", "GET", bus + "?api-version=2026-01-01", token)
    probe("Service Bus ListKeys", "POST", bus + "/listKeys?api-version=2026-01-01", token)
    probe("Container App metadata", "GET", web + "?api-version=2025-07-01", token)
    probe("Container App ListSecrets", "POST", web + "/listSecrets?api-version=2025-07-01", token)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, urllib.error.URLError) as error:
        print(f"Probe failed: {error}", file=sys.stderr)
        sys.exit(1)
