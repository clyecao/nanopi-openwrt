# NanoPi R4S Slim · OpenWrt

**预装 OpenClash、Argon 和 DDNS-GO**。Argon 为默认主题。OpenClash 自带 ARM64 Meta 内核，导入自己的配置后再启用。DDNS-GO 默认关闭。详见[插件迁移、离线安装及兼容性说明](r4s-slim/PLUGINS.md)。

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

- 需要动态域名时，在 LuCI「服务 → DDNS-Go」勾选启用并保存应用。通过可信内网访问 `http://192.168.2.1:9876`（修改过 LAN 地址时使用新地址），立即设置管理密码并配置 DNS 服务商。请勿将管理端口开放到公网。保留配置升级时，已有的启用状态和设置可能会沿用。
- 预装 LuCI、HTTPS 支持、简体中文语言包、Firewall4、APK 软件包管理器和 RTL8821CU USB 无线网卡驱动。网口沿用官方配置，LAN 为 eth1，WAN 为 eth0。
- 保留官方在线源，在 `/local_feed` 内置带签名索引的离线源。初始版本共 471 个包（含依赖），可在 LuCI 中选装或运行 `apk --no-network add luci-i18n-sqm-zh-cn`。离线源约占 225 MiB，请按需安装。
- 预装包清单为 `r4s-slim.manifest`，离线包清单为 `r4s-slim-offline.manifest`，第三方包版本见 `r4s-slim-third-party.json`。三份清单有重叠。
- 后续同版本系列、同文件系统升级可在 LuCI 的「系统 → 备份与升级」上传对应镜像。先备份并确认兼容性检查通过，勿强制刷写。旧版在线升级和自动扩容脚本不适用。

## 每周自动更新

每周一北京时间 **04:17**，GitHub Actions 检查 OpenWrt 和第三方插件。**仅当 OpenWrt 稳定版号高于当前基准时，定时任务才会构建固件**。插件、内核、软件源或同版本校验值单独变化时，任务只在 Actions 摘要中列出变更。下次 OpenWrt 升级时会一并更新插件，校验 ext4 和 SquashFS 两种镜像后发布到 [Releases](https://github.com/clyecao/nanopi-openwrt/releases/latest)。

检查范围包括第三方插件的正式发行版、OpenClash ARM64 内核、已选插件源码目录及 ImmortalWrt 签名软件源。DDNS-GO 主程序跟踪 [jeessy2/ddns-go](https://github.com/jeessy2/ddns-go/releases/latest) 的 Linux ARM64 正式版，LuCI 界面和简体中文包跟踪 ImmortalWrt 签名源。

每次发布的「版本对比」以最近一个附带固件元数据和第三方清单的 R4S Slim 正式版为基准。表格始终列出 OpenWrt，并列出变更、新增和移除的第三方组件。展开表格下方的列表可查看版本号未变的组件。插件版本取自实际构建的软件包清单，部分包的版本号含构建时间。OpenClash Meta 内核单独列出，无法读取上游版本号时显示锁定的 Git 提交号。构建完成后也可在 Actions 摘要中预览对比结果。

初次检查以仓库中两份锁定文件为基准，之后使用最近一次自动发布所附的 `openwrt.lock` 和 `third-party.lock`。自动任务不写入 master。每个自动发布标签包含 OpenWrt 版本、任务编号、尝试次数及输入摘要。复用某版输入时，将这两个附件放到该标签源码的 `r4s-slim/` 目录再运行构建脚本。

若上游变更导致签名无法验证、缺少匹配架构的软件包或不再支持当前构建方式，工作流会失败，上一版固件继续可用。请查看 [Actions 日志](https://github.com/clyecao/nanopi-openwrt/actions/workflows/r4s-slim.yml)。公开仓库若连续 60 天没有活动，GitHub 可能暂停定时任务，可在 Actions 页面重新启用。

## 手动构建


在 Actions 选择 **R4S Slim → Run workflow**，选择 master 和运行方式。

| 方式 | 行为 |
| --- | --- |
| `check` | 只检查更新，不编译或发布 |
| `update` | 手动检查并发布更新。即使只有插件变化，也会构建和发布 |
| `build` | 按仓库锁定版本构建，只上传到 Actions |

推送至 master 的构建相关改动仍会触发普通构建。手动推送 `r4s-slim-*` 标签会按该标签的锁定版本构建并发布。

本地使用 x86_64 Linux 普通用户，在仓库根目录运行。以下依赖适用于 Ubuntu 24.04。

```bash
sudo apt-get update
sudo apt-get install -y build-essential bison curl file flex gawk gettext libncurses-dev \
  libssl-dev perl python3 python3-yaml rsync unzip wget zlib1g-dev zstd
./r4s-slim/build.sh
(cd release && sha256sum -c SHA256SUMS)
```

修改 [build.sh](r4s-slim/build.sh) 中的 `installed` 和 `optional` 分别调整预装包与离线包。第三方插件和内核的下载地址与校验值见 [third-party.lock](r4s-slim/third-party.lock)。仓库默认 OpenWrt 版本和 ImageBuilder 校验值位于 [openwrt.lock](r4s-slim/openwrt.lock)。只使用 `r4s-slim/files/` 自定义系统文件，根目录旧版 `files/`、`*.seed` 和 `scripts/` 不参与构建。
