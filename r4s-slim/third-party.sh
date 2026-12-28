#!/usr/bin/env bash
# Populate custom/ from pinned release assets and SDK builds, outside ImageBuilder.
set -euo pipefail
umask 022
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p inputs custom
while read -r hash file url; do
    if [[ ! -f inputs/$file ]]; then
        curl -fsSL --retry 3 --proto '=https' "$url" -o "inputs/$file"
    fi
    echo "$hash  inputs/$file" | sha256sum -c -
done < "$src/third-party.lock"
cp inputs/*.apk custom/
# Use the official OpenWrt geodata packages rather than mixing feed versions.
tar -xzf inputs/aarch64_generic-openwrt-25.12.tar.gz --strip-components=1 -C custom \
    --wildcards 'packages_ci/luci-*.apk' 'packages_ci/mosdns-*.apk' 'packages_ci/geo2txt-*.apk'
"$src/sdk.sh"
