# NanoPi R4S Slim · OpenWrt 25.12.7

**默认预装 OpenClash 0.48.002 和 Argon 3.2.3**。Argon 为默认主题。OpenClash 自带 ARM64 Meta 内核，导入自己的配置后再启用。详见[插件迁移、离线安装及兼容性说明](r4s-slim/PLUGINS.md)。

只为 **NanoPi R4S 4 GB LPDDR4 普通版** 构建，使用 OpenWrt 官方 [rockchip/armv8 ImageBuilder](https://downloads.openwrt.org/releases/25.12.7/targets/rockchip/armv8/) 和 `friendlyarm_nanopi-r4s` 配置。请勿用于 R4S Enterprise、R4SE 或 1 GB 机型。

## 选择镜像

两种镜像均使用 640 MiB 根分区，预装包与离线源相同。只需选择一个写入 TF 卡。

| 文件 | 适合场景 |
| --- | --- |
| `r4s-slim-squashfs.img.gz` | 日常路由。只读系统配合可写 overlay，可安装插件，也便于恢复出厂设置。 |
| `r4s-slim-ext4.img.gz` | 需要直接修改系统文件或手动扩容。恢复干净系统通常需要重刷。 |

1. 从本仓库 Actions 的 **R4S Slim** 构建产物或已发布的 Release 下载。解压 Actions 的 ZIP 后，在文件所在目录执行 `sha256sum -c SHA256SUMS` 校验两份镜像。
2. 备份原卡和配置。使用 [Etcher](https://etcher.balena.io/) 将选中的 `.img.gz` 写入 TF 卡，写入将清空该卡。旧 LEDE / ImmortalWrt 迁移或切换文件系统时建议全新刷卡，手动迁移设置。
3. 接 LAN 口，电脑使用 DHCP 获取地址，打开 <http://192.168.2.1/>。首次登录使用 `root`，默认无密码，请在接入外网前设置强密码。SSH 主机密钥由设备首次启动时生成。

## 软件与升级

- 预装 LuCI、HTTPS 支持、简体中文语言包、Firewall4、APK 软件包管理器和 RTL8821CU USB 无线网卡驱动。网口沿用官方配置，LAN 为 eth1，WAN 为 eth0。
- 保留官方在线源，在 `/local_feed` 内置带签名索引的离线源。共 471 个包（含依赖），可在 LuCI 中选装或运行 `apk --no-network add luci-i18n-sqm-zh-cn`。离线源约占 225 MiB，请按需安装。
- 预装包清单为 `r4s-slim.manifest`，离线包清单为 `r4s-slim-offline.manifest`，第三方包版本见 `r4s-slim-third-party.json`。三份清单有重叠。
- 后续同版本系列、同文件系统升级可在 LuCI 的「系统 → 备份与升级」上传对应镜像。先备份并确认兼容性检查通过，勿强制刷写。旧版在线升级和自动扩容脚本不适用。

## 构建

在 GitHub Actions 选择 **R4S Slim → Run workflow**。推送到 master 的构建相关改动也会触发构建。只有推送匹配 `r4s-slim-*` 的标签才会创建 Release。无需原作者的缓存、账号或额外令牌。

本地使用 x86_64 Linux 普通用户，在仓库根目录运行。以下依赖适用于 Ubuntu 24.04。

```bash
sudo apt-get update
sudo apt-get install -y build-essential bison curl file flex gawk gettext libncurses-dev \
  libssl-dev perl python3 python3-yaml rsync unzip wget zlib1g-dev zstd
./r4s-slim/build.sh
(cd release && sha256sum -c SHA256SUMS)
```

修改 [build.sh](r4s-slim/build.sh) 中的 `installed` 和 `optional` 分别调整预装包与离线包。第三方插件和内核的下载地址与校验值见 [third-party.lock](r4s-slim/third-party.lock)。升级 OpenWrt 时，从[官方稳定版信息](https://downloads.openwrt.org/.versions.json)确认版本，再根据对应目标目录的 `sha256sums` 一并更新 `version` 和 `sha256`。脚本仅使用 `r4s-slim/files/` 作为自定义文件，仓库根目录旧版 `files/`、`*.seed` 和 `scripts/` 不参与构建。
