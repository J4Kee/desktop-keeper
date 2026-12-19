# -*- coding: utf-8 -*-
"""桌面管家：扫描手机里装了哪些 App。

- 在安卓手机上：用 pyjnius 调安卓系统的 PackageManager，读真实 App 列表。
- 在电脑上：返回一份「演示数据」，方便预览界面。
"""

import os
import time
from .classifier import classify

# 真机上最近一次读到的使用情况：{包名: {"last_used": 毫秒时间戳, "total_ms": 前台总毫秒}}
USAGE_STATS = {}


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


# 真机扫描时的调试信息（界面上扫到 0 个应用时显示出来，方便排查）
LAST_SCAN_DEBUG = {}


def _scan_android():
    """真机：用 pyjnius 调安卓的 PackageManager 读已装 App。"""
    from jnius import autoclass

    d = LAST_SCAN_DEBUG
    d.clear()
    d.update({"stage": "start", "total": None, "resolved": None,
              "skipped_no_launch": 0, "errors": []})

    def note_err(tag, e):
        if len(d["errors"]) < 6:
            d["errors"].append("%s: %s: %s" % (tag, type(e).__name__, e))

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    d["stage"] = "got_activity"
    pm = activity.getPackageManager()
    infos = pm.getInstalledApplications(0)
    d["stage"] = "got_infos"
    count = infos.size()
    d["total"] = count

    apps = []
    seen = set()

    def add_from_info(info, from_launcher=False):
        package = str(info.packageName)
        if package in seen:
            return
        if not from_launcher:
            # 跳过没有启动图标的系统组件，只留普通应用；查失败就当它有（不跳过）
            try:
                has_launch = pm.getLaunchIntentForPackage(package) is not None
            except Exception as e:
                note_err("launch", e)
                has_launch = True
            if not has_launch:
                d["skipped_no_launch"] += 1
                return
        seen.add(package)
        try:
            label = pm.getApplicationLabel(info)
            name = str(label) if label is not None else package
        except Exception as e:
            note_err("label", e)
            name = package
        if not name or name == "None":
            name = package
        size_mb = _apk_size_mb(pm, package)
        days_unused = None
        usage = USAGE_STATS.get(package)
        if usage and usage.get("last_used"):
            days_unused = int((int(time.time() * 1000) - usage["last_used"]) / 86400000)
        apps.append({
            "name": name,
            "package": package,
            "category": classify(name, package),
            "size_mb": size_mb,
            "days_unused": days_unused,
            "icon_path": _app_icon(pm, info, package),
        })

    for i in range(count):
        try:
            add_from_info(infos.get(i))
        except Exception as e:
            note_err("get(%d)" % i, e)

    # 如果只读到极少数包（被系统过滤了），再用“查桌面启动器图标”的方式补一遍
    if len(apps) <= 3:
        try:
            Intent = autoclass("android.content.Intent")
            intent = Intent(Intent.ACTION_MAIN)
            intent.addCategory(Intent.CATEGORY_LAUNCHER)
            resolved = pm.queryIntentActivities(intent, 0)
            d["resolved"] = resolved.size()
            for i in range(resolved.size()):
                try:
                    ri = resolved.get(i)
                    add_from_info(ri.activityInfo.applicationInfo, from_launcher=True)
                except Exception as e:
                    note_err("resolved(%d)" % i, e)
        except Exception as e:
            note_err("queryIntentActivities", e)

    apps.sort(key=lambda a: a["name"])
    d["icon_count"] = sum(1 for a in apps if a.get("icon_path"))
    d["stage"] = "done"
    return apps


def get_installed_apps():
    """对外只暴露这一个函数：电脑上给演示数据，手机上给真实数据。"""
    if _is_android():
        USAGE_STATS.clear()
        USAGE_STATS.update(get_usage_stats())
        return _scan_android()
    return demo_apps()


# ---------- 真机上的附加数据：安装包大小 / 系统图标 / 使用情况 ----------
def _apk_size_mb(pm, package):
    """取安装包大小（近似占用空间，不含数据和缓存）。"""
    try:
        info = pm.getApplicationInfo(package, 0)
        path = str(info.sourceDir)
        return round(os.stat(path).st_size / 1024.0 / 1024.0, 1)
    except Exception:
        return None


def _app_icon(pm, info, package):
    """把系统原生图标画到内存位图再存成 PNG，返回路径；失败返回 None。"""
    try:
        from jnius import autoclass

        root = os.environ.get("ANDROID_PRIVATE") or os.environ.get("HOME") or os.path.expanduser("~")
        folder = os.path.join(root, "icons")
        if not os.path.isdir(folder):
            os.makedirs(folder)
        path = os.path.join(folder, package.replace("/", "_") + ".png")
        if os.path.isfile(path):
            return path

        Bitmap = autoclass("android.graphics.Bitmap")
        Canvas = autoclass("android.graphics.Canvas")
        CompressFormat = autoclass("android.graphics.Bitmap$CompressFormat")
        Config = autoclass("android.graphics.Bitmap$Config")
        FileOutputStream = autoclass("java.io.FileOutputStream")

        drawable = pm.getApplicationIcon(info)
        bitmap = Bitmap.createBitmap(96, 96, Config.ARGB_8888)
        canvas = Canvas(bitmap)
        drawable.setBounds(0, 0, 96, 96)
        drawable.draw(canvas)
        out = FileOutputStream(path)
        try:
            bitmap.compress(CompressFormat.PNG, 80, out)
        finally:
            out.close()
        return path if os.path.isfile(path) else None
    except Exception as e:
        errs = LAST_SCAN_DEBUG.setdefault("icon_errors", [])
        if len(errs) < 3:
            errs.append("%s: %s: %s" % (package, type(e).__name__, e))
        return None


def get_usage_stats():
    """读系统使用记录；没开「使用情况访问」权限时返回空字典。"""
    if not _is_android():
        return {}
    try:
        from jnius import autoclass

        Context = autoclass("android.content.Context")
        UsageStatsManager = autoclass("android.app.usage.UsageStatsManager")
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        usm = activity.getSystemService(Context.USAGE_STATS_SERVICE)
        now = int(time.time() * 1000)
        stats = usm.queryUsageStats(
            UsageStatsManager.INTERVAL_BEST, now - 366 * 24 * 3600 * 1000, now)
        result = {}
        for i in range(stats.size()):
            s = stats.get(i)
            result[str(s.getPackageName())] = {
                "last_used": int(s.getLastTimeUsed()),
                "total_ms": int(s.getTotalTimeInForeground()),
            }
        return result
    except Exception:
        return {}


def open_usage_access_settings():
    """跳到系统的「使用情况访问」设置页，让用户手动开启权限。"""
    try:
        from jnius import autoclass

        Intent = autoclass("android.content.Intent")
        Settings = autoclass("android.provider.Settings")
        intent = Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)
        autoclass("org.kivy.android.PythonActivity").mActivity.startActivity(intent)
        return True
    except Exception:
        return False
