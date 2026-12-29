#!/usr/bin/env bash
# Run from a temporary directory with verified inputs in ./inputs.
set -euo pipefail
umask 022
here=$(cd "$(dirname "$0")" && pwd)
mkdir sdk src
tar xf inputs/sdk.tar.zst -C sdk --strip-components=1
for name in luci nas-packages nas-packages-luci sun aliyun inf home small; do
    mkdir "src/$name"
    members=()
    if [[ $name == small ]]; then
        members=(--wildcards '*/luci-app-socat/*' '*/luci-app-tencentddns/*'
                 '*/other/lean/luci-app-mwan3helper/*' '*/other/lean/luci-app-turboacc/*')
    fi
    tar xf "inputs/$name.tar.gz" -C "src/$name" --strip-components=1 "${members[@]}"
done
cd sdk
# Track the official Go release separately from the LuCI APKs.
ddns=(../inputs/ddns-go_*_linux_arm64.tar.gz)
[[ ${#ddns[@]} == 1 && ${ddns[0]} =~ /ddns-go_([0-9]+\.[0-9]+\.[0-9]+)_linux_arm64\.tar\.gz$ ]]
cp -a "$here/ddns-go" package/
sed -i "s/@VERSION@/${BASH_REMATCH[1]}/" package/ddns-go/Makefile
tar -xzf "${ddns[0]}" -C package/ddns-go ddns-go LICENSE
file package/ddns-go/ddns-go | grep -E 'ELF 64-bit.*ARM aarch64.*statically linked'

mkdir -p feeds
ln -s ../../src/luci feeds/luci
make -C feeds/luci/modules/luci-base/src po2lmo
cp feeds/luci/modules/luci-base/src/po2lmo staging_dir/host/bin/
cp ../inputs/{ddnsto-standard-*,linkease-*,aliyundrive-webdav-*} dl/
cp -a ../src/nas-packages/network/services/{ddnsto,linkease,linkease-common-bin} \
    ../src/nas-packages-luci/luci/{luci-app-ddnsto,luci-app-linkease,luci-lib-linkeasefile} \
    ../src/sun/luci-app-wolplus ../src/aliyun/openwrt/{aliyundrive-webdav,luci-app-aliyundrive-webdav} \
    ../src/small/{luci-app-socat,luci-app-tencentddns,other/lean/luci-app-mwan3helper,other/lean/luci-app-turboacc} \
    ../src/inf/luci-theme-infinityfreedom-ng ../src/home/luci-app-homestatus package/

# Normalize upstream versions for apk-tools.
sed -i 's/PKG_VERSION:=2.0-ucode/PKG_VERSION:=2.0/' package/luci-theme-infinityfreedom-ng/Makefile
sed -i 's/PKG_PO_VERSION:=.*/PKG_PO_VERSION:=2.3.3-r1/' package/luci-app-aliyundrive-webdav/Makefile
export HOMESTATUS_OVERVIEW_CSS="$PWD/package/luci-app-homestatus/htdocs/luci-static/resources/view/homestatus/overview.css"

# R4S uses firewall4. Retain software flow offload and BBR only.
turbo=package/luci-app-turboacc
sed -i '/^LUCI_DEPENDS:=/,/^LUCI_PKGARCH:=/c LUCI_DEPENDS:=+kmod-nft-offload +kmod-tcp-bbr\nLUCI_PKGARCH:=all' "$turbo/Makefile"
sed -i 's/xt_FLOWOFFLOAD/nft_flow_offload/g; /sw_flow:depends/d; /^fullcone_nat/d' "$turbo/luasrc/model/cbi/turboacc.lua"
sed -i 's/xt_FLOWOFFLOAD/nft_flow_offload/g; /uci set .*fullcone=/d; /"fullconenat")/,/;;/c "fullconenat") exit 1 ;;' "$turbo/root/etc/init.d/turboacc"
sed -i "s/'1'/'0'/g" "$turbo/root/etc/config/turboacc"

# Official kernel packages come from the release feed. Skip SDK kernel repackaging.
mv package/kernel ../kernel-recipes
sed -i '/^package-y += kernel\/linux$/d' package/Makefile
sed -i '/^config LUCI_LANG_zh_Hans$/,/^$/s/default n/default y/' Config-build.in
targets=(package/{luci-*,ddns-go,ddnsto,linkease*,aliyundrive-webdav})
{
    printf 'CONFIG_%s=n\n' ALL ALL_KMODS ALL_NONSHARED AUTOREMOVE
    for dir in "${targets[@]}"; do
        echo "CONFIG_PACKAGE_${dir##*/}=m"
    done
} > .config
make defconfig
make -j4 package/compile
cp bin/packages/aarch64_generic/base/*.apk ../custom/
