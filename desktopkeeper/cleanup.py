# -*- coding: utf-8 -*-
"""桌面管家：清理 / 卸载建议（纯 Python，不依赖 Kivy）。

只给建议，不替用户卸载 —— 安卓不允许第三方 App 静默卸载。
"""

UNUSED_DAYS = 30  # 超过这么多天没用，就算「很久没用」


def group_by_category(apps):
    """把 App 按分类分组，返回 [(分类名, [app, ...]), ...]，按 CATEGORY_ORDER 的顺序。"""
    from .classifier import CATEGORY_ORDER

    groups = {}
    for app in apps:
        groups.setdefault(app["category"], []).append(app)

    ordered = []
    for category in CATEGORY_ORDER:
        if category in groups:
            # 分类内按名字排一下，看起来整齐
            ordered.append((category, sorted(groups[category], key=lambda a: a["name"])))
    return ordered


def unused_apps(apps, threshold=UNUSED_DAYS):
    """很久没用的 App，最久没用的排前面。没有使用时间的数据会被跳过。"""
    picked = [
        app for app in apps
        if app.get("days_unused") is not None and app["days_unused"] >= threshold
    ]
    return sorted(picked, key=lambda a: a["days_unused"], reverse=True)


def space_ranking(apps):
    """占空间排行，最大的排前面。没有大小数据的会被跳过。"""
    picked = [app for app in apps if app.get("size_mb") is not None]
    return sorted(picked, key=lambda a: a["size_mb"], reverse=True)


def total_size_mb(apps):
    """所有 App 一共占多少 MB。"""
    return sum(app.get("size_mb") or 0 for app in apps)
