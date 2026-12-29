"""Validate the firmware and offline manifests against the two build indexes."""
import json
import sys
from pathlib import Path


def index(filename):
    return {p["name"]: p["version"] for p in json.loads(Path(filename).read_text())}


official = index(sys.argv[1])
third = index(sys.argv[2])
overlap = official.keys() & third.keys()
if overlap:
    sys.exit(f"Third-party packages shadow official packages: {sorted(overlap)}")
available = {**official, **third}
for manifest in map(Path, sys.argv[3:]):
    packages = set()
    for line in manifest.read_text().splitlines():
        name, *_, version = line.split()
        if available.get(name) != version:
            sys.exit(f"{name} {version} does not match the index: {available.get(name)}")
        packages.add(name)
    if manifest.name == "r4s-slim-offline.manifest":
        expected = set(third)
    else:
        expected = {"luci-app-openclash", "luci-theme-argon", "dnsmasq-full",
                    "ddns-go", "luci-app-ddns-go", "luci-i18n-ddns-go-zh-cn"}
        unexpected = packages & {"dnsmasq", "luci-app-passwall", "luci-app-ssr-plus"}
        if unexpected:
            sys.exit(f"Unexpected pre-installed packages: {unexpected}")
    if expected - packages:
        sys.exit(f"Missing from {manifest.name}: {expected - packages}")
    print(f"{manifest.name}: verified {len(packages)} package versions")
