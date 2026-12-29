"""Resolve R4S build inputs. Only published release locks advance the baseline."""
import functools
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
OPEN = "https://downloads.openwrt.org"
IMM = "https://downloads.immortalwrt.org"
TAG = r"v[0-9]+\.[0-9]+\.[0-9]+-r4s-slim-(?:[0-9]+-[0-9]+-)?[0-9a-f]{16}"
# Only changes under these package paths affect this firmware.
PATHS = {
    "linkease/nas-packages": ["network/services/" + n for n in
                             ("ddnsto", "linkease", "linkease-common-bin")],
    "linkease/nas-packages-luci": ["luci/" + n for n in
                                  ("luci-app-ddnsto", "luci-app-linkease", "luci-lib-linkeasefile")],
    "kenzok8/small-package": ["luci-app-socat", "luci-app-tencentddns",
                              "other/lean/luci-app-mwan3helper", "other/lean/luci-app-turboacc"],
    "sundaqiang/openwrt-packages": ["luci-app-wolplus"],
    "xiaoqingfengATGH/luci-theme-infinityfreedom": ["luci-theme-infinityfreedom-ng"],
    "xiaoqingfengATGH/feeds-xiaoqingfeng": ["luci-app-homestatus"],
}
RELEASES = {
    "vernesong/OpenClash", "Openwrt-Passwall/openwrt-passwall",
    "jerrykuku/luci-theme-argon", "fw876/helloworld", "tty228/luci-app-wechatpush",
    "sbwml/luci-app-mosdns", "messense/aliyundrive-webdav", "jeessy2/ddns-go",
}


def run(*args):
    return subprocess.check_output(args, text=True).strip()


@functools.cache
def api(path):
    return json.loads(run("gh", "api", "repos/" + path))


def download(url, path):
    subprocess.run(["curl", "-fsSL", "--retry", "3", "--max-time", "420",
                    "--proto", "=https", "-o", path, url], check=True)


def fetch(url):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "data"
        download(url, path)
        return path.read_text()


def digest(url):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "data"
        download(url, path)
        return run("sha256sum", path).split()[0]


def numeric(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"Invalid stable version: {version}")
    return tuple(map(int, version.split(".")))


def stable(site):
    version = json.loads(fetch(site + "/.versions.json"))["stable_version"]
    numeric(version)
    return version


def fingerprint(base, lock):
    return hashlib.sha256((base + lock).encode()).hexdigest()[:16]


def baseline(repo, releases):
    for release in releases:
        tag = release["tag_name"]
        if release["draft"] or release["prerelease"] or not re.fullmatch(TAG, tag):
            continue
        url = f"https://github.com/{repo}/releases/download/{tag}/"
        base, lock = (fetch(url + f) for f in ("openwrt.lock", "third-party.lock"))
        if not tag.endswith("-" + fingerprint(base, lock)):
            raise ValueError("Published lock files do not match their tag")
        return base, lock
    return tuple((ROOT / "r4s-slim" / f).read_text() for f in ("openwrt.lock", "third-party.lock"))


def openwrt(version):
    target = f"{OPEN}/releases/{version}/targets/rockchip/armv8"
    sums = {name.lstrip("*"): sha for sha, name in
            (line.split() for line in fetch(target + "/sha256sums").splitlines() if line)}
    ib = f"openwrt-imagebuilder-{version}-rockchip-armv8.Linux-x86_64.tar.zst"
    sdk, = [n for n in sums if n.startswith(f"openwrt-sdk-{version}-rockchip-armv8_")
            and n.endswith(".Linux-x86_64.tar.zst")]
    feeds = fetch(target + "/feeds.buildinfo")
    luci = re.search(r"^src-git luci .*\^([a-f0-9]{40})$", feeds, re.M)[1]
    return f"{version} {sums[ib]}\n", (sums[sdk], f"{target}/{sdk}"), luci


def latest(repo):
    release = api(repo + "/releases/latest")
    if release["draft"] or release["prerelease"]:
        raise ValueError(f"Unexpected pre-release from {repo}")
    return release


def package(filename):
    return re.split(r"-(?=\d)", filename, maxsplit=1)[0]


def release_asset(repo, file, series):
    release = latest(repo)
    assets = release["assets"]
    if repo == "jeessy2/ddns-go":
        version = release["tag_name"].removeprefix("v")
        numeric(version)
        pattern = re.escape(f"ddns-go_{version}_linux_arm64.tar.gz")
    elif repo == "sbwml/luci-app-mosdns":
        pattern = re.escape(f"aarch64_generic-openwrt-{series}.tar.gz")
    elif repo == "messense/aliyundrive-webdav":
        pattern = r"aliyundrive-webdav-v[\d.]+\.aarch64-unknown-linux-musl\.tar\.gz"
        if file.endswith(".sha256"):
            pattern += r"\.sha256"
    else:
        prefix = r"25\.12\+_" if repo == "Openwrt-Passwall/openwrt-passwall" else ""
        arch = "_aarch64_generic" if package(file) in ("ipt2socks", "dns2tcp") else ""
        pattern = prefix + re.escape(package(file)) + r"-[0-9][\w.+~-]*" + arch + r"\.apk"
    matches = [a for a in assets if re.fullmatch(pattern, a["name"])]
    if len(matches) != 1:
        raise ValueError(f"{repo}: expected one compatible asset for {file}, got {len(matches)}")
    asset = matches[0]
    name = asset["name"].removeprefix("25.12+_").replace("_aarch64_generic.apk", ".apk")
    # OpenWrt's apk filenames encode the LuCI git suffix as ~<revision>.
    name = re.sub(r"\.(?=[a-f0-9]{7}\.apk$)", "~", name)
    return name, asset["browser_download_url"], asset.get("digest")


def source_changed(repo, old, new):
    if old == new:
        return False
    # Compare git tree IDs, so unrelated commits and README edits elsewhere
    # in large multi-plugin repositories never trigger a build.
    def trees(ref):
        tree = api(f"{repo}/git/trees/{ref}?recursive=1")
        if tree.get("truncated"):
            raise ValueError(f"Truncated tree: {repo}")
        entries = {x["path"]: x["sha"] for x in tree["tree"]}
        return [entries[p] for p in PATHS[repo]]
    return trees(old) != trees(new)


def nas_binaries(rev):
    for pkg in ("ddnsto", "linkease", "linkease-common-bin"):
        url = f"https://raw.githubusercontent.com/linkease/nas-packages/{rev}/network/services/{pkg}/Makefile"
        recipe = fetch(url)
        version = re.search(r"^PKG_SOURCE_DATE:=([\d.]+)$", recipe, re.M)[1]
        if pkg == "ddnsto":
            part = recipe.split("PKG_SOURCE:=$(PKG_NAME)-standard-")[1]
            name = f"ddnsto-standard-{version}.tar.gz"
            link = f"https://fw0.koolcenter.com/binary/ddnsto/linux-binary/{name}"
        else:
            part = recipe.split("ifeq ($(ARCH),aarch64)")[1].split("else")[0]
            name = f"{'linkease-bin' if pkg == 'linkease' else pkg}-{version}-linux-aarch64.tar.gz"
            link = f"https://github.com/istoreos/istoreos-app-hub/releases/download/linkease-runtime-v{version}/{name}"
        yield name, (re.search(r"PKG_HASH:=([0-9a-f]{64})", part)[1], link)


def immortal(entries, tmp, base):
    """Resolve only the selected userspace packages using signed APK indexes."""
    version, expected = base.split()
    release = stable(IMM)
    tmp = Path(tmp)
    filename = f"openwrt-imagebuilder-{version}-rockchip-armv8.Linux-x86_64.tar.zst"
    archive = tmp / filename
    download(f"{OPEN}/releases/{version}/targets/rockchip/armv8/{filename}", archive)
    if run("sha256sum", archive).split()[0] != expected:
        raise ValueError("ImageBuilder checksum mismatch")
    run("tar", "-xf", archive, "-C", tmp, "--strip-components=1",
        filename.removesuffix(".tar.zst") + "/staging_dir/host")
    prefix = f"{IMM}/releases/{release}/packages/aarch64_generic/"
    indexes = tmp / "repositories"
    indexes.write_text("".join(prefix + feed + "/packages.adb\n" for feed in ("base", "luci", "packages")))
    for directory in ("root", "cache", "packages"):
        (tmp / directory).mkdir()
    apk = [tmp / "staging_dir/host/bin/apk", "--root", tmp / "root",
           "--arch", "aarch64_generic", "--keys-dir", ROOT / "automation/keys",
           "--repositories-file", indexes, "--cache-dir", tmp / "cache"]
    run(*apk, "add", "--usermode", "--initdb")
    names = [package(f) for f in entries]
    urls = run(*apk, "fetch", "--simulate", "--url", *names).splitlines()
    if len(urls) != len(names) or not all(url.startswith(prefix) for url in urls):
        raise ValueError("Incomplete ImmortalWrt feed")
    run(*apk, "fetch", "-o", tmp / "packages", *names)
    for url in urls:
        file = unquote(url.rsplit("/", 1)[1])
        yield file, (run("sha256sum", tmp / "packages" / file).split()[0], url)


def resolve(base, lock):
    current, _ = base.split()
    version = stable(OPEN)
    if numeric(version) < numeric(current):
        raise ValueError(f"Refusing downgrade {current} -> {version}")
    newbase, sdk, luci = openwrt(version)
    series = version.rsplit(".", 1)[0]
    old = {name: (sha, url) for sha, name, url in map(str.split, lock.splitlines())}
    new = {"sdk.tar.zst": sdk}
    imm = []
    for file, (sha, url) in old.items():
        if file == "sdk.tar.zst" or file.startswith(("linkease-", "ddnsto-")):
            continue
        if url.startswith(IMM + "/"):
            imm.append(file)
            continue
        repo = "/".join(url.split("/")[3:5])
        if file == "core.tar.gz":
            ref = api("vernesong/OpenClash/commits/core")["sha"]
            link = f"https://raw.githubusercontent.com/vernesong/OpenClash/{ref}/master/meta/clash-linux-arm64.tar.gz"
            checksum = sha if url == link else digest(link)
            new[file] = (sha, url) if checksum == sha else (checksum, link)
        elif url.startswith("https://codeload.github.com/"):
            oldref = url.rsplit("/", 1)[1]
            if repo == "openwrt/luci":
                ref = luci
            elif repo == "messense/aliyundrive-webdav":
                ref = latest(repo)["tag_name"]
            else:
                head = api(repo + "/commits/HEAD")["sha"]
                ref = head if source_changed(repo, oldref, head) else oldref
            link = url.rsplit("/", 1)[0] + "/" + ref
            new[file] = (sha if url == link else digest(link), link)
        elif repo in RELEASES:
            name, link, checksum = release_asset(repo, file, series)
            if not link.startswith(f"https://github.com/{repo}/releases/download/"):
                raise ValueError(f"Invalid download location for {file}")
            if checksum:
                checksum = checksum.removeprefix("sha256:")
            else:
                checksum = sha if url == link else digest(link)
            new[name] = (checksum, link)
        else:
            raise ValueError(f"Unknown source: {file}")

    rev = new["nas-packages.tar.gz"][1].rsplit("/", 1)[1]
    new.update(nas_binaries(rev))
    with tempfile.TemporaryDirectory() as tmp:
        new.update(immortal(imm, tmp, newbase))
    if len(new) != len(old):
        raise ValueError("Unexpected package count change")
    for name, (sha, url) in new.items():
        if not (re.fullmatch(r"[a-zA-Z0-9][\w.+~-]*", name) and
                re.fullmatch(r"[0-9a-f]{64}", sha) and
                re.fullmatch(r"https://[^\s]+", url)):
            raise ValueError(f"Invalid input for {name!r}")
    newlock = "".join(f"{sha}  {name}  {url}\n" for name, (sha, url) in sorted(new.items()))
    changes = [k for k in sorted(new) if old.get(k) != new[k]]
    if base != newbase:
        changes.insert(0, "OpenWrt " + version)
    return newbase, newlock, changes


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    releases = api(repo + "/releases?per_page=100")
    old = baseline(repo, releases)
    base, lock, changes = resolve(*old)
    current = old[0].split()[0]
    version = base.split()[0]
    tag = f"v{version}-r4s-slim-{fingerprint(base, lock)}"
    published = any(re.fullmatch(TAG, r["tag_name"]) and r["tag_name"].endswith("-" + fingerprint(base, lock))
                    and not r["draft"] and not r["prerelease"] for r in releases)
    # Only an OpenWrt version increase can trigger the weekly build. A manual
    # update can still publish plugin changes against the same stable version.
    newer = numeric(version) > numeric(current)
    scheduled = os.environ.get("GITHUB_EVENT_NAME") == "schedule"
    changed = bool(changes) and not published and (newer or not scheduled)
    if published or not changes:
        status = "当前没有需要发布的更新"
    elif newer:
        status = f"OpenWrt 稳定版升级：{current} → {version}，将包含最新插件。"
    else:
        status = "OpenWrt 稳定版未升级，每周任务跳过构建和发布。可通过手动 update 发布以下变更。"
    print(f"OpenWrt {version} · {tag}", status, *changes)
    if changed:
        dest = Path("candidate")
        dest.mkdir(exist_ok=True)
        (dest / "openwrt.lock").write_text(base)
        (dest / "third-party.lock").write_text(lock)
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print(f"changed={str(changed).lower()}\nversion={version}\ntag={tag}", file=output)
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            print(f"### OpenWrt {version} · R4S Slim", file=summary)
            print(status, file=summary)
            for item in changes:
                print(f"- `{item}`", file=summary)


if __name__ == "__main__":
    main()
