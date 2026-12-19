# -*- coding: utf-8 -*-
"""桌面管家：扫描手机里装了哪些 App。

- 在安卓手机上：用 pyjnius 调安卓系统的 PackageManager，读真实 App 列表。
- 在电脑上：返回一份「演示数据」，方便预览界面。
"""

import os
from .classifier import classify


def _is_android():
    """判断现在是不是在安卓手机上跑。"""
    return "ANDROID_ARGUMENT" in os.environ or "ANDROID_ROOT" in os.environ


# 电脑预览用的演示数据（不是真机上的数据）
DEMO_APPS = [
    {"name": "微信", "package": "com.tencent.mm", "size_mb": 512, "days_unused": 0},
    {"name": "企业微信", "package": "com.tencent.wework", "size_mb": 286, "days_unused": 0},
    {"name": "钉钉", "package": "com.alibaba.android.rimet", "size_mb": 240, "days_unused": 45},
    {"name": "QQ", "package": "com.tencent.mobileqq", "size_mb": 388, "days_unused": 12},
    {"name": "微博", "package": "com.sina.weibo", "size_mb": 310, "days_unused": 30},
    {"name": "淘宝", "package": "com.taobao.taobao", "size_mb": 420, "days_unused": 2},
    {"name": "拼多多", "package": "com.xunmeng.pinduoduo", "size_mb": 256, "days_unused": 5},
    {"name": "京东", "package": "com.jingdong.app.mall", "size_mb": 302, "days_unused": 60},
    {"name": "小红书", "package": "com.xingin.xhs", "size_mb": 198, "days_unused": 1},
    {"name": "抖音", "package": "com.ss.android.ugc.aweme", "size_mb": 610, "days_unused": 0},
    {"name": "哔哩哔哩", "package": "tv.danmaku.bili", "size_mb": 445, "days_unused": 3},
    {"name": "QQ音乐", "package": "com.tencent.qqmusic", "size_mb": 290, "days_unused": 90},
    {"name": "网易云音乐", "package": "com.netease.cloudmusic", "size_mb": 268, "days_unused": 8},
    {"name": "王者荣耀", "package": "com.tencent.tmgp.sgame", "size_mb": 1850, "days_unused": 75},
    {"name": "原神", "package": "com.miHoYo.Yuanshen", "size_mb": 3200, "days_unused": 120},
    {"name": "支付宝", "package": "com.eg.android.AlipayGphone", "size_mb": 330, "days_unused": 0},
    {"name": "招商银行", "package": "cmb.pb", "size_mb": 156, "days_unused": 20},
    {"name": "高德地图", "package": "com.autonavi.minimap", "size_mb": 280, "days_unused": 4},
    {"name": "铁路12306", "package": "com.MobileTicket", "size_mb": 120, "days_unused": 35},
    {"name": "计算器", "package": "com.android.calculator2", "size_mb": 12, "days_unused": 1},
    {"name": "夸克", "package": "com.quark.browser", "size_mb": 180, "days_unused": 6},
    {"name": "学习强国", "package": "cn.xuexi.android", "size_mb": 210, "days_unused": 15},
]


def demo_apps():
    """把演示数据补上分类，返回完整列表。"""
    result = []
    for item in DEMO_APPS:
        app = dict(item)
        app["category"] = classify(app["name"], app["package"])
        result.append(app)
    return result


def _scan_android():
    """真机：用 pyjnius 调安卓的 PackageManager 读已装 App。"""
    from jnius import autoclass

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    pm = activity.getPackageManager()
    infos = pm.getInstalledApplications(0)

    # 用下标循环取（比直接 for 更稳，pyjnius 对 Java List 的支持因版本而异）
    count = infos.size()
    apps = []
    for i in range(count):
        try:
            info = infos.get(i)
            package = str(info.packageName)
            # 跳过没有启动图标的系统组件，只留普通应用
            if not pm.getLaunchIntentForPackage(package):
                continue
            label = pm.getApplicationLabel(info)
            name = str(label.toString()) if label is not None else package
            apps.append({
                "name": name,
                "package": package,
                "category": classify(name, package),
                "size_mb": None,      # 真机第一版先不取大小，后面再补
                "days_unused": None,  # 真机第一版先不取使用时间，后面再补
            })
        except Exception:
            # 单个 App 读失败就跳过，别让整个列表崩掉
            continue
    apps.sort(key=lambda a: a["name"])
    return apps


def get_installed_apps():
    """对外只暴露这一个函数：电脑上给演示数据，手机上给真实数据。"""
    if _is_android():
        return _scan_android()
    return demo_apps()
