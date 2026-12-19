[app]

# App 显示名（手机上图标下面那行字）
title = 桌面管家

# 包名 = package.domain + "." + package.name = com.desktopkeeper.app
package.name = app
package.domain = com.desktopkeeper

# 源码就在当前目录（output/app）
source.dir = .
source.include_exts = py,png,jpg,kv,atlas

version = 0.3.0

# 需要装进包里的 Python 库：python3 + kivy + pyjnius（调安卓接口用的桥）
requirements = python3,kivy,pyjnius

orientation = portrait
fullscreen = 0

# 安卓权限：
# - QUERY_ALL_PACKAGES：Android 11 以上要列出手机上所有 App 必须声明
# - INTERNET：热更新用（启动时去 GitHub 拉最新代码）
android.permissions = android.permission.QUERY_ALL_PACKAGES, android.permission.INTERNET, android.permission.PACKAGE_USAGE_STATS

# 目标安卓版本 / 最低支持版本
android.api = 34
android.minapi = 24

# 只打 64 位（荣耀手机都是 64 位），打包更快、包更小
android.archs = arm64-v8a

android.allow_backup = False
p4a.bootstrap = sdl2

# 自动同意 Android SDK 许可协议
# 云端打包时没人能敲 y，sdkmanager 下载 build-tools 时会卡在许可协议上导致失败
android.accept_sdk_license = True

# 跳过 buildozer 的自动更新 SDK 步骤
# 原因：buildozer 会挑 sdkmanager 列表里最新的 build-tools，而 38.0.8rc2 是预览版装不上，
# 结果报 Aidl not found。workflow 里已经预先装好稳定版（android-34 + build-tools 34.0.0），
# 这里让它别再动 SDK。
android.skip_update = True

[buildozer]
# 云端打包时是 root 身份运行，buildozer 会弹 [y/n] 确认导致失败；这里关掉这个提醒
warn_on_root = 0
log_level = 2
