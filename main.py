# -*- coding: utf-8 -*-
"""桌面管家启动器（热更新）。

思路：
1. 启动时先问 GitHub：main 分支最新代码是哪个版本（commit sha）；
2. 手机上有网就把最新代码 zip 下载下来（几百 KB，一两秒）；
3. 跑下载下来的 app_main.py；下载失败 / 没网 / 新代码启动就报错 → 自动跑包里自带的版本。

效果：以后改 Python 代码只要 push 到 GitHub，手机上把 App 关掉重开，几秒就是新版本，不用重新打包 APK。
（只有改权限、加新库、升级 Kivy 这类才需要重新打 APK）

电脑上跑预览时不走热更新，直接用本地文件。
"""

import io
import json
import os
import shutil
import ssl
import sys
import urllib.request
import zipfile

REPO = "J4Kee/desktop-keeper"
BRANCH = "main"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 安卓上的 Python 有时找不到系统证书，直接不校验证书（下载的是自己仓库的公开代码，没风险）
SSL_CTX = ssl._create_unverified_context()


def _is_android():
    return "ANDROID_ARGUMENT" in os.environ or "ANDROID_ROOT" in os.environ


def _hot_root():
    root = os.environ.get("ANDROID_PRIVATE") or os.environ.get("HOME") or os.path.expanduser("~")
    return os.path.join(root, "hotupdate")


def _get(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": "desktop-keeper"})
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
        return r.read()


def _failed_shas(root):
    try:
        with io.open(os.path.join(root, "failed.txt"), encoding="utf-8") as f:
            return set(x.strip() for x in f if x.strip())
    except Exception:
        return set()


def _mark_failed(root, sha):
    try:
        os.makedirs(root, exist_ok=True)
        with io.open(os.path.join(root, "failed.txt"), "a", encoding="utf-8") as f:
            f.write(sha + "\n")
    except Exception:
        pass


def _prepare_hot_code(root):
    """去 GitHub 拿最新代码，返回 (代码目录, sha)；拿不到就返回 (None, None)。"""
    if not _is_android():
        return None, None

    # 1) 最新 commit sha
    api = "https://api.github.com/repos/%s/commits/%s" % (REPO, BRANCH)
    info = json.loads(_get(api, timeout=5).decode("utf-8"))
    sha = info["sha"]
    if sha in _failed_shas(root):
        return None, None

    target = os.path.join(root, sha)
    if not os.path.isfile(os.path.join(target, "app_main.py")):
        # 2) 下载这个版本的源码 zip 并解压
        os.makedirs(root, exist_ok=True)
        zpath = os.path.join(root, sha + ".zip")
        with io.open(zpath, "wb") as f:
            f.write(_get("https://codeload.github.com/%s/zip/%s" % (REPO, sha), timeout=15))
        tmp = os.path.join(root, sha + ".tmp")
        if os.path.isdir(tmp):
            shutil.rmtree(tmp)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        inner = os.listdir(tmp)[0]
        if os.path.isdir(target):
            shutil.rmtree(target)
        shutil.move(os.path.join(tmp, inner), target)
        try:
            os.remove(zpath)
        except Exception:
            pass
        # 3) 清理旧版本目录，只留最近 2 个
        dirs = [d for d in os.listdir(root) if len(d) == 40 and os.path.isdir(os.path.join(root, d))]
        dirs.sort(key=lambda d: os.path.getmtime(os.path.join(root, d)))
        for d in dirs[:-2]:
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)

    if os.path.isfile(os.path.join(target, "app_main.py")):
        return target, sha
    return None, None


def _run(entry_dir, entry_file):
    sys.path.insert(0, entry_dir)
    path = os.path.join(entry_dir, entry_file)
    with io.open(path, encoding="utf-8") as f:
        code = f.read()
    exec(compile(code, path, "exec"), {"__name__": "__main__", "__file__": path})


def main():
    root = _hot_root()
    hot_dir, sha = None, None
    try:
        hot_dir, sha = _prepare_hot_code(root)
    except Exception:
        hot_dir, sha = None, None

    if hot_dir:
        os.environ["DESKTOP_KEEPER_CODE"] = "热更 " + sha[:7]
        try:
            _run(hot_dir, "app_main.py")
            return
        except SystemExit:
            return
        except Exception:
            # 新代码在启动阶段就报错：记下来，这次改用包里自带的版本
            _mark_failed(root, sha)

    os.environ["DESKTOP_KEEPER_CODE"] = "内置"
    _run(BASE_DIR, "app_main.py")


if __name__ == "__main__":
    main()
