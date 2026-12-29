import os
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import updates as u


class CheckUpdates(unittest.TestCase):
    @patch.object(u, "api", return_value=[])
    @patch.object(u, "baseline", return_value=("25.12.9 old\n", "previous plugins\n"))
    @patch.object(u, "resolve")
    def test_weekly_requires_newer_openwrt(self, resolve, *_):
        cases = [
            ("schedule", "25.12.9 old\n", ["ddns-go"], False),
            ("schedule", "25.12.9 replaced\n", ["OpenWrt 25.12.9"], False),
            ("schedule", "25.12.10 new\n", ["OpenWrt 25.12.10", "ddns-go"], True),
            ("workflow_dispatch", "25.12.9 old\n", ["ddns-go"], True),
        ]
        for event, base, changes, expected in cases:
            resolve.return_value = base, "updated plugins\n", changes
            env = {"GITHUB_REPOSITORY": "a/b", "GITHUB_EVENT_NAME": event,
                   "GITHUB_OUTPUT": "output", "GITHUB_STEP_SUMMARY": "summary"}
            with (self.subTest(event=event, base=base), tempfile.TemporaryDirectory() as tmp,
                  chdir(tmp), patch.dict(os.environ, env), redirect_stdout(None)):
                u.main()
                self.assertIn(f"changed={str(expected).lower()}", Path("output").read_text().splitlines())
                self.assertIn(changes[-1], Path("summary").read_text())
                if expected:
                    self.assertEqual(Path("candidate/openwrt.lock").read_text(), base)
                    self.assertEqual(Path("candidate/third-party.lock").read_text(), "updated plugins\n")
                else:
                    self.assertFalse(Path("candidate").exists())
                    self.assertIn("跳过构建和发布", Path("summary").read_text())

    @patch.object(u, "latest")
    def test_ddns_go_uses_exact_release_version_and_platform(self, latest):
        name = "ddns-go_6.18.6_linux_arm64.tar.gz"
        release = {"tag_name": "v6.18.6", "assets": [
            dict(name=f"ddns-go_{v}_{os_arch}.tar.gz", browser_download_url=os_arch, digest="sha256:abc")
            for v, os_arch in [("6.18.6", "linux_amd64"), ("6.18.6", "darwin_arm64"),
                               ("6.18.5", "linux_arm64"), ("6.18.6", "linux_arm64")]]}
        latest.return_value = release
        args = ("jeessy2/ddns-go", "ddns-go_6.18.5_linux_arm64.tar.gz", "25.12")
        self.assertIn(args[0], u.RELEASES)
        self.assertEqual(u.release_asset(*args), (name, "linux_arm64", "sha256:abc"))
        release["assets"].pop()
        with self.assertRaises(ValueError):
            u.release_asset(*args)

    @patch.object(u, "fetch")
    def test_skip_drafts_and_use_published_locks(self, fetch):
        published = ("25.12.8 abc\n", "verified files\n")
        tag = "v25.12.8-r4s-slim-123456-1-" + u.fingerprint(*published)
        release = dict(tag_name=tag, draft=False, prerelease=False)
        fetch.side_effect = published
        self.assertEqual(u.baseline("a/b", [dict(release, draft=True), release]), published)
        fetch.side_effect = ("bad", "files")
        with self.assertRaises(ValueError):
            u.baseline("a/b", [release])

    @patch.object(u, "stable", return_value="24.10.9")
    def test_reject_downgrade(self, _):
        with self.assertRaisesRegex(ValueError, "downgrade"):
            u.resolve("25.12.7 abc", "")

    @patch.object(u, "fetch")
    def test_sync_sdk_luci_and_builder(self, fetch):
        ib = "openwrt-imagebuilder-25.12.8-rockchip-armv8.Linux-x86_64.tar.zst"
        sdk = "openwrt-sdk-25.12.8-rockchip-armv8_gcc-15_musl.Linux-x86_64.tar.zst"
        fetch.side_effect = [f"abc *{ib}\ndef *{sdk}\n", "src-git luci https://example.invalid^" + "1"*40]
        base, (sha, url), ref = u.openwrt("25.12.8")
        self.assertEqual((base, sha, ref), ("25.12.8 abc\n", "def", "1"*40))
        self.assertTrue(url.endswith("/" + sdk))

    @patch.object(u, "api")
    def test_ignore_unrelated_commits(self, api):
        def tree(rev):
            return {"tree": [{"path": "luci-app-wolplus", "sha": rev}]}
        api.side_effect = [tree("a"), tree("a"), tree("a"), tree("b")]
        repo = "sundaqiang/openwrt-packages"
        self.assertFalse(u.source_changed(repo, "old", "new"))
        self.assertTrue(u.source_changed(repo, "old", "new"))

    @patch.object(u, "latest")
    def test_apk_architecture(self, latest):
        latest.return_value = {"assets": [
            dict(name=f"dns2tcp-1.2-r1_{arch}.apk", browser_download_url=arch)
            for arch in ("x86_64", "aarch64_generic")]}
        self.assertEqual(u.release_asset("fw876/helloworld", "dns2tcp-1.1-r1.apk", "25.12"),
                         ("dns2tcp-1.2-r1.apk", "aarch64_generic", None))
        with self.assertRaises(ValueError):
            u.release_asset("fw876/helloworld", "ipt2socks-1.1-r1.apk", "25.12")

    @patch.object(u, "immortal", return_value=[])
    @patch.object(u, "nas_binaries", return_value=[])
    @patch.object(u, "source_changed", return_value=False)
    @patch.object(u, "api", return_value={"sha": "ref"})
    @patch.object(u, "openwrt")
    @patch.object(u, "stable", return_value="25.12.7")
    def test_plugin_only_update_then_no_op(self, stable, openwrt, *_):
        base = "25.12.7 " + "0"*64 + "\n"
        sha = "a"*64
        prefix = "https://github.com/vernesong/OpenClash/releases/download/"
        old = (f"{sha}  luci-app-openclash-1.apk  {prefix}v1/luci-app-openclash-1.apk\n"
               f"{sha}  nas-packages.tar.gz  https://codeload.github.com/linkease/nas-packages/tar.gz/ref\n"
               f"{sha}  sdk.tar.zst  https://example.invalid/sdk.tar.zst\n")
        openwrt.return_value = base, (sha, "https://example.invalid/sdk.tar.zst"), "ref"
        new = "luci-app-openclash-2.apk"
        asset = dict(name=new, browser_download_url=prefix + "v2/" + new, digest="sha256:" + "b"*64)
        with patch.object(u, "latest", return_value={"assets": [asset]}):
            _, updated, changes = u.resolve(base, old)
            self.assertEqual(changes, [new])
            self.assertNotEqual(u.fingerprint(base, old), u.fingerprint(base, updated))
            self.assertEqual(u.resolve(base, updated), (base, updated, []))
