#!/usr/bin/env bash
set -euo pipefail
umask 022

version=25.12.7
sha256=880a78cc53147f924b6e271867bb883522c49f74492accd96dc6abc5e79cb0b8
profile=friendlyarm_nanopi-r4s
base=https://downloads.openwrt.org/releases/$version/targets/rockchip/armv8
archive=openwrt-imagebuilder-$version-rockchip-armv8.Linux-x86_64.tar.zst
src=$(cd "$(dirname "$0")" && pwd)
out="$src/../release"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

installed=(
    luci-ssl luci-i18n-base-zh-cn luci-i18n-firewall-zh-cn
    luci-i18n-package-manager-zh-cn resize2fs
    kmod-rtw88-8821cu iwinfo wpad-basic-mbedtls
)
optional=(
    luci-i18n-{ddns,sqm,upnp,ttyd,wol,statistics,aria2,ksmbd,smartdns}-zh-cn
    luci-i18n-{adblock,watchcat,banip,vnstat2,pbr,https-dns-proxy}-zh-cn
    luci-proto-wireguard
)

cd "$work"
curl -fsSL --retry 3 "$base/$archive" -o "$archive"
echo "$sha256  $archive" | sha256sum -c -
tar -xf "$archive"
cd "${archive%.tar.zst}"
cp -R "$src/files" files
chmod -R a+rX files
mkdir -p files/local_feed dl apk-root
make -s _check_keys
apk="$PWD/staging_dir/host/bin/apk"
repo=("$apk" --root "$PWD/apk-root" --arch aarch64_generic --keys-dir "$PWD/keys"
      --cache-dir "$PWD/dl" --repositories-file "$PWD/repositories")
"${repo[@]}" add --initdb --usermode
"${repo[@]}" fetch --recursive -o "$PWD/files/local_feed" "${optional[@]}"

# OpenWrt signs repository indexes, not individual APKs. Only index the
# packages fetched above, then verify the new index with the local public key.
"$apk" mkndx --allow-untrusted --sign "$PWD/keys/local-private-key.pem" \
    --output files/local_feed/packages.adb files/local_feed/*.apk
# Install into a disposable root to test offline resolution and integrity.
"$apk" --root "$PWD/apk-root" --arch aarch64_generic --keys-dir "$PWD/keys" \
    --no-network --repositories-file /dev/null -X "$PWD/files/local_feed/packages.adb" \
    add --usermode --no-scripts "${optional[@]}"

# make_ext4fs can leave the inode bitmap padding clear on a 640 MiB
# filesystem. Correct safe errors before the partition is packed. e2fsck
# returns 1 for corrected errors. Require a clean read-only pass as well.
# shellcheck disable=SC2016 # Keep the Make variables literal.
sed -i '/^define Image\/mkfs\/ext4$/,/^endef$/ {
    /^endef$/i\	$(STAGING_DIR_HOST)/bin/e2fsck -fp "$@" || test $$? -eq 1\n	$(STAGING_DIR_HOST)/bin/e2fsck -fn "$@"
}' include/image.mk
grep -Fq 'bin/e2fsck -fn "$@"' include/image.mk

# The rockchip ImageBuilder produces both ext4 and SquashFS in one pass.
make image PROFILE="$profile" ROOTFS_PARTSIZE=640 \
    FILES="$PWD/files" ADD_LOCAL_KEY=1 PACKAGES="${installed[*]}"

prefix="bin/targets/rockchip/armv8/openwrt-$version-rockchip-armv8-$profile"
mkdir artifacts
for fs in ext4 squashfs; do
    image="$prefix-$fs-sysupgrade.img.gz"
    name="artifacts/r4s-slim-$fs"
    # Strip the sysupgrade metadata only from the stream used to test gzip.
    staging_dir/host/bin/fwtool -i "$name.json" -T "$image" | gzip -t
    python3 - "$version" "$name.json" <<'PY'
import json
import sys

with open(sys.argv[2]) as f:
    meta = json.load(f)
if (meta["supported_devices"] != ["friendlyarm,nanopi-r4s"] or
        meta["version"]["version"] != sys.argv[1] or
        meta["version"]["target"] != "rockchip/armv8"):
    sys.exit("Unexpected firmware metadata")
PY
    cp "$image" "$name.img.gz"
done
cp "$prefix.manifest" artifacts/r4s-slim.manifest
"${repo[@]}" list --installed --manifest > artifacts/r4s-slim-offline.manifest
"${repo[@]}" query --available --fields name,version --format json '*' > available.json
python3 "$src/check-versions.py" available.json artifacts/*.manifest
cd artifacts
sha256sum -- *.img.gz > SHA256SUMS
mkdir -p "$out"
cp ./* "$out/"
