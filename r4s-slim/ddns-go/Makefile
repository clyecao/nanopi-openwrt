# SPDX-License-Identifier: GPL-2.0-only
# The SDK wrapper supplies the verified upstream ARM64 binary and version.
include $(TOPDIR)/rules.mk

PKG_NAME:=ddns-go
PKG_VERSION:=@VERSION@
PKG_RELEASE:=1
PKG_LICENSE:=MIT

include $(INCLUDE_DIR)/package.mk

# Upstream ships a stripped executable. Keep its bytes intact.
RSTRIP:=:

define Package/ddns-go
  SECTION:=net
  CATEGORY:=Network
  TITLE:=DDNS-GO dynamic DNS client
  URL:=https://github.com/jeessy2/ddns-go
  DEPENDS:=@aarch64 +ca-bundle
  USERID:=ddns-go:ddns-go
endef

define Package/ddns-go/conffiles
/etc/config/ddns-go
/etc/ddns-go/config.yaml
endef

define Build/Compile
endef

define Package/ddns-go/install
	$(INSTALL_DIR) $(1)/usr/bin $(1)/etc/config $(1)/etc/init.d $(1)/usr/share/licenses/ddns-go
	$(INSTALL_BIN) $(CURDIR)/ddns-go $(1)/usr/bin/ddns-go
	$(INSTALL_DATA) $(CURDIR)/LICENSE $(1)/usr/share/licenses/ddns-go/LICENSE
	$(INSTALL_CONF) $(CURDIR)/files/ddns-go.conf $(1)/etc/config/ddns-go
	$(INSTALL_BIN) $(CURDIR)/files/ddns-go.init $(1)/etc/init.d/ddns-go
endef

$(eval $(call BuildPackage,ddns-go))
