import unittest
from unittest.mock import patch

import release_notes as notes


class ReleaseNotes(unittest.TestCase):
    def test_pick_latest_published_r4s_with_manifests(self):
        initial = dict(tag_name="v25.12.7-r4s-slim", draft=False, prerelease=False,
                       published_at="2026-12-28", assets=[{"name": n} for n in
                                                         (notes.FIRMWARE, notes.PACKAGES)])
        updated = dict(initial, tag_name="v25.12.8-r4s-slim-123-1-0123456789abcdef",
                       published_at="2027-01-01")
        skip = [dict(updated, draft=True), dict(updated, prerelease=True),
                dict(updated, tag_name="unrelated"), dict(updated, assets=[])]
        self.assertEqual(notes.previous_release(skip + [initial]), initial)
        self.assertEqual(notes.previous_release([initial, updated]), updated)
        self.assertIsNone(notes.previous_release(skip))

    @patch.object(notes, "fetch")
    def test_initial_tag_and_automatic_lock(self, fetch):
        lock = "hash  core.tar.gz  https://raw.githubusercontent.com/vernesong/OpenClash/" + "a"*40 + "/master/meta/core.tar.gz"
        prior = dict(tag_name="v25.12.7-r4s-slim", assets=[])
        data = [lock, '{"version":{"version":"25.12.7"}}',
                '[{"name":"luci-app-openclash","version":"0.48.002"}]']
        fetch.side_effect = data + ["alpha-gabc1234\nsmart-123\n"] + data
        result = notes.previous_versions("a/b", prior)
        self.assertEqual(result, {"OpenWrt": "25.12.7", "luci-app-openclash": "0.48.002",
                                  notes.CORE: "alpha-gabc1234"})
        self.assertIn("/v25.12.7-r4s-slim/r4s-slim/third-party.lock", fetch.call_args_list[0].args[0])
        prior["assets"].append({"name": "third-party.lock"})
        self.assertEqual(notes.previous_versions("a/b", prior), result)
        self.assertIn("/releases/download/", fetch.call_args_list[4].args[0])

    def test_changed_added_removed_unchanged(self):
        old = {"OpenWrt": "25.12.7", "luci-app-openclash": "1", "gone": "3", "lib": "4"}
        new = {"OpenWrt": "25.12.8", "luci-app-openclash": "2", "extra": "1", "lib": "4"}
        main, hidden = notes.render("a/b", "previous", old, new).split("<details>")
        self.assertIn("[previous](https://github.com/a/b/releases/tag/previous)", main)
        self.assertIn("| OpenWrt | `25.12.7` | `25.12.8` | 变更 |", main)
        self.assertIn("| OpenClash | `1` | `2` | 变更 |", main)
        self.assertIn("| extra | — | `1` | 新增 |", main)
        self.assertIn("| gone | `3` | — | 移除 |", main)
        self.assertNotIn("| lib |", main)
        self.assertIn("| lib | `4` | `4` | 未变 |", hidden)

    def test_plugin_only_and_initial_release(self):
        old = {"OpenWrt": "25.12.7", "luci-theme-argon": "3.2.3-r1"}
        new = {**old, "luci-theme-argon": "3.2.3-r2"}
        result = notes.render("a/b", "previous", old, new)
        self.assertIn("| OpenWrt | `25.12.7` | `25.12.7` | 未变 |", result)
        self.assertIn("| Argon | `3.2.3-r1` | `3.2.3-r2` | 变更 |", result)
        self.assertIn("| Argon | — | `3.2.3-r2` | 首次发布 |", notes.render("a/b", None, {}, new))
