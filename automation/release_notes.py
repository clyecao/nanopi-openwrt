"""Compare the actual R4S release manifests, including SDK-built packages."""
import functools
import json
import os
import re
import subprocess
from pathlib import Path

from updates import TAG, api, fetch

FIRMWARE = "r4s-slim-ext4.json"
PACKAGES = "r4s-slim-third-party.json"
CORE = "OpenClash Meta (ARM64)"
LABELS = {
    "luci-app-openclash": "OpenClash",
    "luci-theme-argon": "Argon",
    "ddns-go": "DDNS-GO",
    "luci-app-ddns-go": "DDNS-GO (LuCI)",
    "luci-i18n-ddns-go-zh-cn": "DDNS-GO 简体中文",
    "luci-app-passwall": "PassWall",
    "luci-app-ssr-plus": "SSR Plus+",
    "luci-app-mosdns": "MosDNS (LuCI)",
}


def previous_release(releases):
    # The original release predates automatic tags and lock attachments.
    candidates = (r for r in releases if not r["draft"] and not r["prerelease"]
                  and re.fullmatch(rf"{TAG}|v\d+\.\d+\.\d+-r4s-slim|r4s-slim-[\w.+-]+", r["tag_name"])
                  and {FIRMWARE, PACKAGES} <= {a["name"] for a in r["assets"]})
    return max(candidates, key=lambda r: r["published_at"], default=None)


@functools.cache
def core_version(lock):
    match = re.search(r"vernesong/OpenClash/([0-9a-f]{40})/master/meta/", lock)
    if not match:
        return None
    rev = match[1]
    # The first line is Meta, the second is the separate Smart build.
    url = f"https://raw.githubusercontent.com/vernesong/OpenClash/{rev}/master/core_version"
    try:
        lines = fetch(url).splitlines()
        if lines and re.fullmatch(r"[\w.+~-]+", lines[0]):
            return lines[0]
    except subprocess.CalledProcessError:
        pass
    return "git-" + rev[:12]


def versions(metadata, packages, lock):
    result = {"OpenWrt": json.loads(metadata)["version"]["version"]}
    for pkg in json.loads(packages):
        name, version = pkg["name"], pkg["version"]
        if name in result or not re.fullmatch(r"[\w.+~-]+", name):
            raise ValueError(f"Unexpected package name: {name!r}")
        result[name] = version
    core = core_version(lock)
    if core:
        result[CORE] = core
    if not all(re.fullmatch(r"[\w.+:~-]+", value) for value in result.values()):
        raise ValueError("Invalid package or firmware version")
    return result


def previous_versions(repo, release):
    tag = release["tag_name"]
    url = f"https://github.com/{repo}/releases/download/{tag}/"
    if any(a["name"] == "third-party.lock" for a in release["assets"]):
        lock = fetch(url + "third-party.lock")
    else:
        lock = fetch(f"https://raw.githubusercontent.com/{repo}/{tag}/r4s-slim/third-party.lock")
    return versions(fetch(url + FIRMWARE), fetch(url + PACKAGES), lock)


def render(repo, tag, old, new):
    lines = ["### 版本对比", ""]
    if tag:
        lines += [f"上一版为 [{tag}](https://github.com/{repo}/releases/tag/{tag})。", ""]
    else:
        lines += ["首次发布，暂无可对比的历史版本。", ""]

    header = ["| 组件 | 更新前 | 更新后 | 状态 |", "| --- | --- | --- | --- |"]
    lines.extend(header)
    unchanged = []
    names = old.keys() | new.keys()
    priority = ["OpenWrt", *LABELS, CORE]
    for name in [key for key in priority if key in names] + sorted(names.difference(priority)):
        before, after = old.get(name), new.get(name)
        if before is None:
            state = "新增" if tag else "首次发布"
        elif after is None:
            state = "移除"
        else:
            state = "变更" if before != after else "未变"
        label = LABELS.get(name, name)
        left = f"`{before}`" if before else "—"
        right = f"`{after}`" if after else "—"
        row = f"| {label} | {left} | {right} | {state} |"
        if before == after and name != "OpenWrt":
            unchanged.append(row)
        else:
            lines.append(row)
    if unchanged:
        lines += ["", "<details>", f"<summary>版本号未变的第三方组件（{len(unchanged)}）</summary>",
                  "", *header, *unchanged, "", "</details>"]
    return "\n".join(lines) + "\n"


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    prior = previous_release(api(repo + "/releases?per_page=100"))
    old = previous_versions(repo, prior) if prior else {}
    out = Path("release")
    new = versions((out / FIRMWARE).read_text(), (out / PACKAGES).read_text(),
                   Path("r4s-slim/third-party.lock").read_text())
    notes = render(repo, prior["tag_name"] if prior else None, old, new)
    (out / "versions.md").write_text(notes)
    print(notes)


if __name__ == "__main__":
    main()
