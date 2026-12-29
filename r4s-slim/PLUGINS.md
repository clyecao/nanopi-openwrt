# R4S Slim 插件迁移记录

对应 OpenWrt 25.12.7、rockchip/armv8、aarch64_generic。对照旧版 `r4s.config.seed`、`common.seed`、`extra_packages.seed` 以及 `scripts/merge_packages.sh` 整理。旧工作流还尝试编译动态发现的所有 LuCI 应用，没有固定的完整历史安装清单。

## 两个镜像共同预装

- OpenClash 0.48.002，附 OpenClash 官方 core 分支 master/meta 的 ARM64 内核 `alpha-gbc76c13`。插件默认关闭，没有预置订阅、节点或代理规则。导入自己的配置后再启用。
- Argon 3.2.3-r1，设为默认主题。该版本把设置页面并入主题包，另附简体中文翻译。
- DDNS-GO 6.18.5-r1，含 LuCI 界面和简体中文包。全新安装默认关闭，不监听管理端口。启用后使用独立的 `ddns-go` 账号运行。服务开关保存在 `/etc/config/ddns-go`，域名凭据保存在 `/etc/ddns-go/config.yaml`，请妥善保管备份。官方 DDNS 和腾讯 DDNS 仍可从离线源选装。
- 使用 dnsmasq-full、ip-full、TUN、nftables TProxy 与 socket 模块。避免同时开启多个接管 DNS 或透明代理的服务。

## 离线选装

| 来源 | 主要内容 |
| --- | --- |
| 上游发布的 APK | PassWall 26.12.26-r1、SSR Plus+ 198-r9、MosDNS 5.3.4-r15（LuCI 1.7.15-r1）、WeChat Push 3.6.13、OpenClash 和 Argon |
| 使用 OpenWrt 25.12.7 SDK 打包 | DDNSTO、易有云、阿里云盘 WebDAV、Socat、腾讯 DDNS、WOL Plus、MWAN3 Helper、Turbo ACC、InfinityFreedom NG、HomeStatus |
| ImmortalWrt 25.12.2 稳定源的用户空间包 | CPUFreq、ARP 绑定、定时重启、CIFS 挂载、DiskMan、Netdata、qBittorrent、Syncdial、USB 打印、VLMCSd、vsftpd、迅雷快鸟、ZeroTier 及部分依赖 |
| OpenWrt 25.12.7 官方源 | AdGuard Home、Docker 管理、Transmission、FRP 客户端和服务端、MWAN3、OpenVPN、UDPxY、WireGuard、OpenConnect、Xray、sing-box 等，以及全部内核模块 |

完整版本见 `r4s-slim-offline.manifest`。APK 的依赖解析与离线安装检查不覆盖网络服务、账号登录或硬件运行效果。第三方客户端是否仍能连接由服务提供商决定。Xray 与 sing-box 作为可选核心提供，例如：

```sh
apk --no-network add luci-i18n-passwall-zh-cn xray-core
apk --no-network add luci-i18n-mosdns-zh-cn
```

安装前可运行 `df -h /` 查看空间。Docker 的镜像和数据建议存放在外部存储。升级固件时不要沿用旧版的本地源索引或签名密钥。

## 更名、替代和限制

| 旧配置 | 迁移结果 |
| --- | --- |
| ServerChan、services-wolplus | 对应 WeChat Push、WOL Plus |
| Argon v3、InfinityFreedom | 分别改用 Argon 3 和 InfinityFreedom NG |
| FileTransfer、vnStat、WireGuard | 改用 File Manager、vnStat2 和 luci-proto-wireguard。旧 FileTransfer 的安装按钮依赖 opkg |
| Turbo ACC | 适配 firewall4 软件流量分载与 BBR，默认关闭。未引入旧的 Shortcut-FE、FullCone 和硬件加速补丁 |
| Adbyby Plus、GodProxy、iKoolProxy、VSSR | 未找到能确认兼容当前 firewall4、APK 及 ARM64 依赖的维护版本，未打包。可按需求选择 Adblock、AdGuard Home、PassWall 或 SSR Plus+ |
| Netgear、Rosy、luci-proto-bonding | 未确认有适用于该版本 LuCI 的维护版本，未打包 |

## 更新方法

第三方输入在 `third-party.lock` 中按 SHA-256、文件名、HTTPS 来源固定。更新时核对维护者发布的摘要或签名及架构，再同时修改文件名、链接和校验值。更换 SDK 或软件源时需一并检查版本和内核 ABI。构建不会把第三方远程源写入设备。每次构建为本地索引生成独立密钥，只将公钥放进固件。签名用于校验本地包的完整性，不代表 OpenWrt 官方审核第三方程序。
