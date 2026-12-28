"""Check both manifests against the versions in this release's signed indexes."""
import json
import sys
from collections import defaultdict
from pathlib import Path

available = defaultdict(set)
for package in json.loads(Path(sys.argv[1]).read_text()):
    available[package["name"]].add(package["version"])

for manifest in map(Path, sys.argv[2:]):
    packages = manifest.read_text().splitlines()
    if not packages:
        sys.exit(f"Empty manifest: {manifest}")
    for line in packages:
        name, *_, version = line.split()
        if available[name] != {version}:
            sys.exit(f"{name} {version} does not uniquely match the feed: {available[name]}")
    print(f"{manifest.name}: verified {len(packages)} package versions")
