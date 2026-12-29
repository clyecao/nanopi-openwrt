#!/usr/bin/env bash
set -euo pipefail
umask 022

src=$(cd "$(dirname "$0")" && pwd)
read -r version sha256 < "$src/openwrt.lock"
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && $sha256 =~ ^[0-9a-f]{64}$ ]]
profile=friendlyarm_nanopi-r4s
base=https://downloads.openwrt.org/releases/$version/targets/rockchip/armv8
archive=openwrt-imagebuilder-$version-rockchip-armv8.Linux-x86_64.tar.zst
out="$src/../release"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

installed=(
    luci-ssl luci-i18n-base-zh-cn luci-i18n-firewall-zh-cn
    luci-i18n-package-manager-zh-cn resize2fs
    -dnsmasq dnsmasq-full luci-app-openclash luci-theme-argon
    ddns-go luci-app-ddns-go luci-i18n-ddns-go-zh-cn
    luci-i18n-argon-config-zh-cn kmod-nft-tproxy kmod-nft-socket kmod-inet-diag
    kmod-rtw88-8821cu iwinfo wpad-basic-mbedtls
)
optional=(
    luci-i18n-{ddns,sqm,upnp,ttyd,wol,statistics,aria2,ksmbd,smartdns}-zh-cn
    luci-i18n-{adblock,watchcat,banip,vnstat2,pbr,https-dns-proxy}-zh-cn
    luci-proto-wireguard luci-proto-openconnect luci-mod-rpc luci-lib-json
    luci-theme-{openwrt,openwrt-2020,material}
    luci-i18n-{dockerman,transmission,frpc,frps,mwan3,openvpn,udpxy,filemanager}-zh-cn
    luci-app-adguardhome openvpn-openssl sing-box xray-core
    kmod-nft-tproxy kmod-nft-socket kmod-inet-diag luci-compat
)

cd "$work"
curl -fsSL --retry 3 "$base/$archive" -o "$archive"
echo "$sha256  $archive" | sha256sum -c -
"$src/third-party.sh"
tar -xf "$archive"
cd "${archive%.tar.zst}"
cp -R "$src/files" files
chmod -R a+rX files
mkdir -p files/local_feed files/etc/openclash/core dl apk-root
tar -xOzf "$work/inputs/core.tar.gz" clash > files/etc/openclash/core/clash_meta
chmod 755 files/etc/openclash/core/clash_meta
# Only these third-party packages may enter the default firmware.
cp "$work"/custom/{luci-app-openclash,luci-theme-argon,luci-i18n-argon-config-zh-cn}-*.apk packages/
cp "$work"/custom/{ddns-go,luci-app-ddns-go,luci-i18n-ddns-go-zh-cn}-*.apk packages/
make -s _check_keys
apk="$PWD/staging_dir/host/bin/apk"
repo=("$apk" --root "$PWD/apk-root" --arch aarch64_generic --keys-dir "$PWD/keys"
      --cache-dir "$PWD/dl" --repositories-file "$PWD/repositories")
"${repo[@]}" add --initdb --usermode
# Sign a separate, temporary index so the solver can combine the pinned
# packages with official dependencies, without disabling signature checks.
third="$work/custom"
"$apk" mkndx --allow-untrusted --sign "$PWD/keys/local-private-key.pem" \
    --output "$third/packages.adb" "$third"/*.apk
local_repo=("$apk" --root "$PWD/apk-root" --arch aarch64_generic --keys-dir "$PWD/keys"
            --no-network --repositories-file /dev/null)
"${local_repo[@]}" -X "$third/packages.adb" query --fields name,version --format json '*' > third.json
python3 -c 'import json; print(*sorted(p["name"] for p in json.load(open("third.json"))), sep="\n")' > third.list
mapfile -t plugins < third.list
for required in luci-app-{openclash,passwall,ssr-plus,mosdns,ddnsto,linkease,aliyundrive-webdav,turboacc} luci-theme-argon; do
    grep -Fxq "$required" third.list || { echo "Missing $required" >&2; exit 1; }
done
"${repo[@]}" -X "$third/packages.adb" fetch --recursive -o "$PWD/files/local_feed" \
    "${optional[@]}" "${plugins[@]}"

# OpenWrt signs repository indexes, not individual APKs. Only index the
# packages fetched above, then verify the new index with the local public key.
"$apk" mkndx --allow-untrusted --sign "$PWD/keys/local-private-key.pem" \
    --output files/local_feed/packages.adb files/local_feed/*.apk
# Install into a disposable root to test offline resolution and integrity.
"${local_repo[@]}" -X "$PWD/files/local_feed/packages.adb" \
    add --usermode --no-scripts "${optional[@]}" "${plugins[@]}"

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

# Both filesystems are packed from this same root.
roots=(build_dir/target-*/root-rockchip)
root=${roots[0]}
test -x "$root/usr/bin/ddns-go"
test -x "$root/etc/init.d/ddns-go"
grep -q '^ddns-go:' "$root/etc/passwd"
grep -Eq "^[[:space:]]*option enabled '0'$" "$root/etc/config/ddns-go"
tar -xOzf "$work"/inputs/ddns-go_*_linux_arm64.tar.gz ddns-go | cmp - "$root/usr/bin/ddns-go"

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
python3 "$src/check-versions.py" available.json third.json artifacts/*.manifest
cp third.json artifacts/r4s-slim-third-party.json
cd artifacts
sha256sum -- *.img.gz > SHA256SUMS
mkdir -p "$out"
cp ./* "$out/"
