# -*- coding: utf-8 -*-
"""自定义分组的保存（存在 App 自己的私有目录里，不需要权限）。"""

import io
import json
import os

DEFAULT_GROUPS = ["每天用", "偶尔用", "很少用"]


def _path():
    root = os.environ.get("ANDROID_PRIVATE") or os.environ.get("HOME") or os.path.expanduser("~")
    return os.path.join(root, "desktopkeeper_groups.json")


def load():
    try:
        with io.open(_path(), encoding="utf-8") as f:
            data = json.load(f)
        if "groups" in data and "app_groups" in data:
            return data
    except Exception:
        pass
    return {"groups": list(DEFAULT_GROUPS), "app_groups": {}}


def save(data):
    try:
        with io.open(_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def group_of(data, package):
    return data.get("app_groups", {}).get(package)


def set_group(data, package, group):
    groups = data.setdefault("app_groups", {})
    if group:
        groups[package] = group
    else:
        groups.pop(package, None)
    save(data)


def add_group(data, name):
    name = (name or "").strip()
    if name and name not in data["groups"]:
        data["groups"].append(name)
        save(data)
    return name


def remove_group(data, name):
    if name in data["groups"]:
        data["groups"].remove(name)
    for package, g in list(data.get("app_groups", {}).items()):
        if g == name:
            data["app_groups"].pop(package, None)
    save(data)
