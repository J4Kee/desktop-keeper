"""把打好的 APK 传到 GitHub Release 的 latest 标签下，得到一个公开下载链接。

为什么要这一步：
- Actions 的 Artifacts 下载必须登录 GitHub，手机上下载很麻烦；
- Release 的资源链接是公开的，手机浏览器 / 微信里直接点开就能下载 APK。

用法（workflow 里调用，环境变量 GITHUB_TOKEN、GITHUB_REPOSITORY 由 Actions 自动提供）：
    python3 upload_release.py bin/xxx.apk
"""
import json
import os
import sys
import urllib.error
import urllib.request

TAG = "latest"


def api(method, url, token, data=None, content_type=None):
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "desktop-keeper-ci",
    }
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = resp.read()
        return json.loads(body) if body else {}


def main():
    apk = sys.argv[1]
    token = os.environ["GITHUB_TOKEN"]
    repo = os.environ["GITHUB_REPOSITORY"]
    base = "https://api.github.com/repos/" + repo

    # 1) 找 latest 这个 release；没有就新建一个
    try:
        rel = api("GET", base + "/releases/tags/" + TAG, token)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        rel = api(
            "POST",
            base + "/releases",
            token,
            data=json.dumps({
                "tag_name": TAG,
                "name": "最新测试版 · 桌面管家",
                "body": "每次打包自动更新。手机点下面的 apk 下载安装即可。",
                "prerelease": True,
            }).encode("utf-8"),
            content_type="application/json",
        )

    # 2) 删掉旧的 apk 资源（只留最新一个）
    assets = api("GET", base + "/releases/" + str(rel["id"]) + "/assets", token)
    for a in assets:
        if a.get("name", "").endswith(".apk"):
            api("DELETE", base + "/releases/assets/" + str(a["id"]), token)

    # 3) 上传新 apk
    name = os.path.basename(apk)
    with open(apk, "rb") as f:
        data = f.read()
    upload_url = "https://uploads.github.com/repos/%s/releases/%s/assets?name=%s" % (
        repo, rel["id"], name)
    info = api("POST", upload_url, token, data=data, content_type="application/octet-stream")
    print("APK 下载地址：", info.get("browser_download_url"))


if __name__ == "__main__":
    main()
