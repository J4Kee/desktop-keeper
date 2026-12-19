# -*- coding: utf-8 -*-
"""桌面管家 App 入口（Kivy）。

电脑上预览：在 output/app 目录里敲  python main.py
手机上：由 buildozer 打成 APK
"""

import os
import sys
import traceback

from kivy.config import Config

# 电脑预览时把窗口设成手机大小（手机上跳过）
if "ANDROID_ARGUMENT" not in os.environ:
    Config.set("graphics", "width", "420")
    Config.set("graphics", "height", "820")
    Config.set("graphics", "resizable", "0")


# ---------- 闪退时把错误留下来（方便排查）----------
def save_crash(text):
    """把错误信息写进文件，返回写成功的路径（都失败返回 None）。"""
    paths = [
        # 手机自己的外部目录，不需要任何权限
        "/storage/emulated/0/Android/data/com.desktopkeeper.app/files/desktopkeeper_crash.txt",
        # 下载目录（部分安卓版本可能没权限写，失败就跳过）
        "/storage/emulated/0/Download/desktopkeeper_crash.txt",
    ]
    for path in paths:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return path
        except Exception:
            continue
    return None


def _excepthook(exc_type, exc_value, exc_tb):
    text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    save_crash(text)
    sys.__stderr__.write(text)


sys.excepthook = _excepthook


def register_chinese_font():
    """Kivy 默认字体不带中文，换成系统里的中文字体（电脑和手机各有一份候选）。"""
    from kivy.core.text import LabelBase

    candidates = [
        "/system/fonts/NotoSansCJK-Regular.ttc",   # 大多数安卓手机
        "/system/fonts/NotoSansCJKsc-Regular.otf",
        "/system/fonts/DroidSansFallback.ttf",
        "C:/Windows/Fonts/msyh.ttc",               # Windows 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                LabelBase.register(name="Roboto", fn_regular=path)
                return
            except Exception:
                save_crash("注册字体失败：%s\n%s" % (path, traceback.format_exc()))
                continue


register_chinese_font()

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView

from desktopkeeper import cleanup, scanner

# ---------- 清爽卡片风配色 ----------
BG = (0.957, 0.965, 0.980, 1)      # 页面底色：浅灰白
CARD = (1, 1, 1, 1)                # 卡片：白
TEXT = (0.13, 0.16, 0.22, 1)       # 主文字：深灰
SUB = (0.47, 0.52, 0.58, 1)        # 次要文字：中灰
ACCENT = (0.20, 0.47, 0.94, 1)     # 强调色：蓝

CATEGORY_COLORS = {
    "社交": (0.20, 0.62, 0.45, 1),
    "购物": (0.95, 0.45, 0.32, 1),
    "视频娱乐": (0.93, 0.33, 0.52, 1),
    "游戏": (0.55, 0.36, 0.85, 1),
    "学习办公": (0.20, 0.47, 0.94, 1),
    "金融": (0.90, 0.66, 0.12, 1),
    "出行": (0.15, 0.65, 0.72, 1),
    "工具": (0.45, 0.52, 0.60, 1),
    "其他": (0.60, 0.64, 0.70, 1),
}


# ---------- 真机上的安卓操作（电脑上不会走到这里）----------
def _android_activity():
    from jnius import autoclass
    return autoclass("org.kivy.android.PythonActivity").mActivity


def open_app_on_android(package):
    """真机上点图标：让系统打开这个 App。"""
    activity = _android_activity()
    intent = activity.getPackageManager().getLaunchIntentForPackage(package)
    if intent is not None:
        activity.startActivity(intent)


def uninstall_on_android(package):
    """真机上点「去卸载」：跳到系统的卸载确认页。"""
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    Uri = autoclass("android.net.Uri")
    intent = Intent(Intent.ACTION_DELETE, Uri.parse("package:" + package))
    _android_activity().startActivity(intent)


def app_settings_on_android(package):
    """真机上点「去设置」：跳到这个 App 的系统详情页（看存储、清缓存都在那）。"""
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    Uri = autoclass("android.net.Uri")
    Settings = autoclass("android.provider.Settings")
    intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + package))
    _android_activity().startActivity(intent)


# ---------- 界面小零件 ----------
def left_label(text, size, color, bold=False):
    """左对齐的文字标签（宽度变化时自动跟着变）。"""
    lbl = Label(text=text, color=color, font_size=dp(size), bold=bold,
                halign="left", valign="middle", size_hint_y=None, height=dp(size + 14))
    lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
    return lbl


class RoundCard(BoxLayout):
    """白色圆角卡片。"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*CARD)
            self._rect = RoundedRectangle(radius=[dp(16)])
        self.bind(pos=self._redraw, size=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size


class Avatar(FloatLayout):
    """圆形头像：彩色圆 + 名字第一个字。"""

    def __init__(self, letter, color, size=dp(46), **kwargs):
        super().__init__(size_hint=(None, None), size=(size, size), **kwargs)
        with self.canvas.before:
            Color(*color)
            self._circle = Ellipse()
        self.label = Label(text=letter, color=(1, 1, 1, 1), bold=True,
                           font_size=dp(size / 2.6), halign="center", valign="middle")
        self.add_widget(self.label)
        self.bind(pos=self._layout, size=self._layout)
        self._layout()

    def _layout(self, *args):
        self._circle.pos = self.pos
        self._circle.size = self.size
        self.label.pos = self.pos
        self.label.size = self.size
        self.label.text_size = self.size


class AppTile(ButtonBehavior, FloatLayout):
    """清爽桌面上的一个 App：圆形图标（首字）+ 名字，点一下打开。"""

    def __init__(self, app, on_open=None, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(74), dp(88)), **kwargs)
        self.app = app
        self._on_open = on_open
        color = CATEGORY_COLORS.get(app["category"], CATEGORY_COLORS["其他"])
        self.avatar = Avatar(app["name"][:1], color, size=dp(46))
        self.name = Label(text=app["name"], color=TEXT, font_size=dp(11),
                          halign="center", valign="middle",
                          shorten=True, shorten_from="center", size_hint=(None, None))
        self.add_widget(self.avatar)
        self.add_widget(self.name)
        self.bind(pos=self._layout, size=self._layout)
        self._layout()

    def _layout(self, *args):
        cx = self.x + self.width / 2
        self.avatar.pos = (cx - dp(23), self.y + self.height - dp(52))
        self.name.size = (self.width, dp(18))
        self.name.pos = (self.x, self.y + dp(2))
        self.name.text_size = (self.width, dp(18))

    def on_release(self):
        if self._on_open:
            self._on_open(self.app)


class TabButton(Button):
    """顶部两个切换按钮：清爽桌面 / 清理建议。"""

    def __init__(self, text, active=False, **kwargs):
        super().__init__(text=text, font_size=dp(15), bold=active,
                         background_normal="", background_down="", background_color=(1, 1, 1, 0),
                         color=ACCENT if active else SUB, **kwargs)


class CleanupRow(BoxLayout):
    """清理页的一行：头像 + 名字/说明 + 右边一个按钮。"""

    def __init__(self, app, subtitle, action_text, on_action, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(62),
                         spacing=dp(10), padding=[0, dp(6), 0, dp(6)], **kwargs)
        color = CATEGORY_COLORS.get(app["category"], CATEGORY_COLORS["其他"])
        self.add_widget(Avatar(app["name"][:1], color, size=dp(40)))

        middle = BoxLayout(orientation="vertical")
        middle.add_widget(Label(text=app["name"], color=TEXT, font_size=dp(14), bold=True,
                                halign="left", valign="middle", size_hint_y=None, height=dp(22),
                                text_size=(dp(150), dp(22)), shorten=True))
        middle.add_widget(Label(text=subtitle, color=SUB, font_size=dp(12),
                                halign="left", valign="middle", size_hint_y=None, height=dp(18),
                                text_size=(dp(150), dp(18)), shorten=True))
        self.add_widget(middle)

        button = Button(text=action_text, font_size=dp(12), color=(1, 1, 1, 1),
                        background_normal="", background_down="", background_color=ACCENT,
                        size_hint=(None, None), size=(dp(66), dp(34)))
        button.bind(on_release=lambda *a: on_action(app))
        self.add_widget(button)


# ---------- 主页 ----------
class HomeScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.apps = scanner.get_installed_apps()

        # 顶部标题
        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(78),
                           padding=[dp(20), dp(16), dp(20), 0], spacing=dp(2))
        header.add_widget(left_label("桌面管家", 24, TEXT, bold=True))
        code_ver = os.environ.get("DESKTOP_KEEPER_CODE", "本地")
        header.add_widget(left_label(f"已扫描 {len(self.apps)} 个应用 · 代码 {code_ver}", 12, SUB))
        self.add_widget(header)

        # 两个切换按钮
        tabs = BoxLayout(size_hint_y=None, height=dp(42), padding=[dp(20), 0, dp(20), 0], spacing=dp(6))
        self.tab_desktop = TabButton("清爽桌面", True, on_release=lambda *a: self.switch("desktop"))
        self.tab_cleanup = TabButton("清理建议", False, on_release=lambda *a: self.switch("cleanup"))
        tabs.add_widget(self.tab_desktop)
        tabs.add_widget(self.tab_cleanup)
        self.add_widget(tabs)

        self.content = BoxLayout()
        self.add_widget(self.content)
        self.switch("desktop")

    # ----- 切换页面 -----
    def switch(self, tab):
        self.tab_desktop.bold = tab == "desktop"
        self.tab_desktop.color = ACCENT if tab == "desktop" else SUB
        self.tab_cleanup.bold = tab == "cleanup"
        self.tab_cleanup.color = ACCENT if tab == "cleanup" else SUB
        self.content.clear_widgets()
        if tab == "desktop":
            self.content.add_widget(self._desktop_page())
        else:
            self.content.add_widget(self._cleanup_page())

    # ----- 清爽桌面页 -----
    def _desktop_page(self):
        scroll = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation="vertical", padding=[dp(16), dp(8), dp(16), dp(24)],
                        spacing=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        if len(self.apps) <= 3:
            # 扫到的应用特别少：多半是手机没给「读取应用列表」权限，把提示和调试信息显示出来
            info = (
                "只扫到 %d 个应用，多半是手机没给「读取应用列表」权限。\n"
                "开启方法（荣耀/华为）：设置 → 应用 → 权限管理 → 右上角三个点 → 设置 → 关闭「权限精简显示」"
                "→ 返回，找到「读取应用列表」→ 允许「桌面管家」→ 关掉 App 重开。\n"
                "调试信息：%s" % (len(self.apps), scanner.LAST_SCAN_DEBUG)
            )
            hint = Label(text=info, color=(0.85, 0.15, 0.15, 1), font_size=dp(12),
                         halign="left", valign="top", size_hint_y=None)
            hint.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                      texture_size=lambda w, v: setattr(w, "height", v[1]))
            box.add_widget(hint)

        for category, items in cleanup.group_by_category(self.apps):
            box.add_widget(left_label(f"{category}  ·  {len(items)} 个", 13, SUB, bold=True))

            card = RoundCard(orientation="vertical", padding=[dp(10), dp(12), dp(10), dp(12)],
                             size_hint_y=None)
            grid = GridLayout(cols=4, spacing=[dp(4), dp(10)], size_hint_y=None)
            grid.bind(minimum_height=grid.setter("height"))
            for app in items:
                grid.add_widget(AppTile(app, on_open=self._open_app))
            card.add_widget(grid)
            card.bind(minimum_height=card.setter("height"))
            box.add_widget(card)

        scroll.add_widget(box)
        return scroll

    # ----- 清理建议页 -----
    def _cleanup_page(self):
        scroll = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation="vertical", padding=[dp(16), dp(8), dp(16), dp(24)],
                        spacing=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        unused = cleanup.unused_apps(self.apps)
        ranked = cleanup.space_ranking(self.apps)[:8]

        # 真机上暂时没有大小 / 使用时长数据：列出所有应用，点「去设置」照样能看存储、清缓存、卸载
        if not unused and not ranked:
            box.add_widget(left_label("真机第一版还没有大小/使用时长数据，这里列出所有应用；点「去设置」可看存储、清缓存或卸载", 12, SUB))
            card_all = RoundCard(orientation="vertical", padding=[dp(14), dp(8), dp(14), dp(8)],
                                 size_hint_y=None, spacing=dp(2))
            for app in self.apps:
                card_all.add_widget(CleanupRow(app, app["category"], "去设置", self._go_settings))
            card_all.bind(minimum_height=card_all.setter("height"))
            box.add_widget(card_all)
            scroll.add_widget(box)
            return scroll

        # 很久没用的
        box.add_widget(left_label(f"很久没用的应用（超过 {cleanup.UNUSED_DAYS} 天） · {len(unused)} 个", 13, SUB, bold=True))
        card = RoundCard(orientation="vertical", padding=[dp(14), dp(8), dp(14), dp(8)],
                         size_hint_y=None, spacing=dp(2))
        if not unused:
            card.add_widget(left_label("这一版真机还没接入「多久没用」的数据，下一版补上；电脑预览里有演示数据", 12, SUB))
        for app in unused:
            subtitle = f"{app['days_unused']} 天没用 · {app['size_mb']} MB"
            card.add_widget(CleanupRow(app, subtitle, "去卸载", self._go_uninstall))
        card.bind(minimum_height=card.setter("height"))
        box.add_widget(card)

        # 占空间排行
        box.add_widget(left_label(f"占空间排行 · 共 {cleanup.total_size_mb(self.apps)} MB", 13, SUB, bold=True))
        card2 = RoundCard(orientation="vertical", padding=[dp(14), dp(8), dp(14), dp(8)],
                          size_hint_y=None, spacing=dp(2))
        if not ranked:
            card2.add_widget(left_label("这一版真机还没接入「占用空间」的数据，下一版补上", 12, SUB))
        for app in ranked:
            subtitle = f"{app['size_mb']} MB · {app['category']}"
            card2.add_widget(CleanupRow(app, subtitle, "去设置", self._go_settings))
        card2.bind(minimum_height=card2.setter("height"))
        box.add_widget(card2)

        scroll.add_widget(box)
        return scroll

    # ----- 点击动作 -----
    def _is_android(self):
        return scanner._is_android()

    def _popup(self, text):
        Popup(title="电脑预览", content=Label(text=text, color=TEXT),
              size_hint=(0.82, 0.28)).open()

    def _open_app(self, app):
        if self._is_android():
            open_app_on_android(app["package"])
        else:
            self._popup(f"手机上点「{app['name']}」会直接打开这个 App")

    def _go_uninstall(self, app):
        if self._is_android():
            uninstall_on_android(app["package"])
        else:
            self._popup(f"手机上会跳到「{app['name']}」的系统卸载确认页")

    def _go_settings(self, app):
        if self._is_android():
            app_settings_on_android(app["package"])
        else:
            self._popup(f"手机上会跳到「{app['name']}」的系统设置页（存储 / 清缓存）")


class CrashScreen(ScrollView):
    """出错时把错误信息显示在屏幕上（方便截图发给 AI 看），不再直接闪退。"""

    def __init__(self, text, **kwargs):
        super().__init__(do_scroll_x=False, **kwargs)
        lbl = Label(text=text, color=(0.85, 0.15, 0.15, 1), font_size=dp(12),
                    halign="left", valign="top", size_hint_y=None)
        lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                 texture_size=lambda w, v: setattr(w, "height", v[1]))
        self.add_widget(lbl)


class DesktopKeeperApp(App):
    title = "桌面管家"

    def build(self):
        Window.clearcolor = BG
        try:
            return HomeScreen()
        except Exception:
            tb = traceback.format_exc()
            save_crash(tb)
            return CrashScreen(tb)

    def on_start(self):
        # 测试用：DESKTOP_KEEPER_SNAP=1 时自动截一张图然后退出
        if os.environ.get("DESKTOP_KEEPER_SNAP") == "1":
            Clock.schedule_once(self._snap, 2.5)

    def _snap(self, dt):
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview.png")
        Window.screenshot(name=out)
        self.stop()


if __name__ == "__main__":
    try:
        DesktopKeeperApp().run()
    except Exception:
        tb = traceback.format_exc()
        save_crash(tb)
        sys.stderr.write(tb)
