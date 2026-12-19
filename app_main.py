# -*- coding: utf-8 -*-
"""桌面管家 App 界面（Kivy）。

电脑上预览：在 output/app 目录里敲  python main.py（走启动器的本地模式）
手机上：由 buildozer 打成 APK，main.py 启动器会从 GitHub 拉最新代码运行
"""

import os
import sys
import time
import traceback

from kivy.config import Config

# 电脑预览时把窗口设成手机大小（手机上跳过）
if "ANDROID_ARGUMENT" not in os.environ:
    Config.set("graphics", "width", "420")
    Config.set("graphics", "height", "820")
    Config.set("graphics", "resizable", "0")


# ---------- 闪退时把错误留下来 ----------
def save_crash(text):
    paths = [
        "/storage/emulated/0/Android/data/com.desktopkeeper.app/files/desktopkeeper_crash.txt",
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
    from kivy.core.text import LabelBase
    candidates = [
        "/system/fonts/NotoSansCJK-Regular.ttc",
        "/system/fonts/NotoSansCJKsc-Regular.otf",
        "/system/fonts/DroidSansFallback.ttf",
        "C:/Windows/Fonts/msyh.ttc",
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

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle, RoundedRectangle, Line, Rotate, PushMatrix, PopMatrix
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from desktopkeeper import cleanup, groups, scanner

# ---------- 配色 ----------
BG = (0.957, 0.965, 0.980, 1)
CARD = (1, 1, 1, 1)
TEXT = (0.13, 0.16, 0.22, 1)
SUB = (0.47, 0.52, 0.58, 1)
ACCENT = (0.20, 0.47, 0.94, 1)
RED = (0.85, 0.15, 0.15, 1)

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


# ---------- 真机上的安卓操作 ----------
def _android_activity():
    from jnius import autoclass
    return autoclass("org.kivy.android.PythonActivity").mActivity


def open_app_on_android(package):
    activity = _android_activity()
    intent = activity.getPackageManager().getLaunchIntentForPackage(package)
    if intent is not None:
        activity.startActivity(intent)


def uninstall_on_android(package):
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    Uri = autoclass("android.net.Uri")
    intent = Intent(Intent.ACTION_DELETE, Uri.parse("package:" + package))
    _android_activity().startActivity(intent)


def app_settings_on_android(package):
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    Uri = autoclass("android.net.Uri")
    Settings = autoclass("android.provider.Settings")
    intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + package))
    _android_activity().startActivity(intent)


# ---------- 小零件 ----------
def left_label(text, size, color, bold=False):
    lbl = Label(text=text, color=color, font_size=dp(size), bold=bold,
                halign="left", valign="middle", size_hint_y=None, height=dp(size + 14))
    lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
    return lbl


def wrap_label(text, size, color):
    lbl = Label(text=text, color=color, font_size=dp(size),
                halign="left", valign="top", size_hint_y=None)
    lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
             texture_size=lambda w, v: setattr(w, "height", v[1]))
    return lbl


class RoundCard(BoxLayout):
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
    """没有系统图标时的首字头像。"""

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
    """一个应用：优先显示系统原生图标；短按打开，长按弹菜单。

    图标懒加载：先用首字头像秒出占位，图标错峰延后浮现，切换页面不卡。
    """
    _icon_seq = 0  # 全局序号，用来错峰加载图标

    def __init__(self, app, on_open=None, on_long=None, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(74), dp(88)), **kwargs)
        self.app = app
        self._on_open = on_open
        self._on_long = on_long
        self._long_fired = False
        self._long_event = None
        color = CATEGORY_COLORS.get(app["category"], CATEGORY_COLORS["其他"])
        # 先放首字头像占位（画个圆+字，很快），界面先把位置占住
        self.avatar = Avatar(app["name"][:1], color, size=dp(46))
        self.name = Label(text=app["name"], color=TEXT, font_size=dp(11),
                          halign="center", valign="middle",
                          shorten=True, shorten_from="center", size_hint=(None, None))
        self.add_widget(self.avatar)
        self.add_widget(self.name)
        self.bind(pos=self._layout, size=self._layout)
        self.bind(on_press=self._press, on_release=self._release)
        self._layout()
        # 图标错峰延后加载：每批隔 0.02 秒，30 个一轮，避免 166 个图标同一帧解码卡顿
        icon = app.get("icon_path")
        if icon and os.path.isfile(icon):
            AppTile._icon_seq += 1
            delay = 0.05 + (AppTile._icon_seq % 30) * 0.02
            Clock.schedule_once(lambda dt: self._load_icon(icon), delay)

    def _load_icon(self, icon):
        """把首字头像换成系统原生图标（延后执行）。"""
        if not os.path.isfile(icon):
            return
        try:
            img = Image(source=icon, size_hint=(None, None), size=(dp(46), dp(46)),
                        allow_stretch=True, keep_ratio=True)
            self.remove_widget(self.avatar)
            self.avatar = img
            self.add_widget(img, index=0)
            self._layout()
        except Exception:
            pass  # 单个图标加载失败不影响其它

    def _layout(self, *args):
        cx = self.x + self.width / 2
        self.avatar.pos = (cx - dp(23), self.y + self.height - dp(52))
        self.name.size = (self.width, dp(18))
        self.name.pos = (self.x, self.y + dp(2))
        self.name.text_size = (self.width, dp(18))

    def _press(self, *args):
        self._long_fired = False
        self._long_event = Clock.schedule_once(lambda dt: self._long(), 0.65)

    def _release(self, *args):
        if self._long_event:
            self._long_event.cancel()
            self._long_event = None
        if not self._long_fired and self._on_open:
            self._on_open(self.app)

    def _long(self, *args):
        self._long_fired = True
        if self._on_long:
            self._on_long(self.app)


class TabButton(Button):
    def __init__(self, text, active=False, size=dp(12), **kwargs):
        super().__init__(text=text, font_size=size, bold=active,
                         background_normal="", background_down="", background_color=(1, 1, 1, 0),
                         color=ACCENT if active else SUB, **kwargs)


class CleanupRow(BoxLayout):
    """清理页一行：图标 + 名字/说明 + 去设置/去卸载两个按钮。"""

    def __init__(self, app, subtitle, on_settings, on_uninstall, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(62),
                         spacing=dp(8), padding=[0, dp(6), 0, dp(6)], **kwargs)
        color = CATEGORY_COLORS.get(app["category"], CATEGORY_COLORS["其他"])
        icon = app.get("icon_path")
        if icon and os.path.isfile(icon):
            self.add_widget(Image(source=icon, size_hint=(None, None), size=(dp(40), dp(40))))
        else:
            self.add_widget(Avatar(app["name"][:1], color, size=dp(40)))

        middle = BoxLayout(orientation="vertical")
        middle.add_widget(Label(text=app["name"], color=TEXT, font_size=dp(14), bold=True,
                                halign="left", valign="middle", size_hint_y=None, height=dp(22),
                                text_size=(dp(140), dp(22)), shorten=True))
        middle.add_widget(Label(text=subtitle, color=SUB, font_size=dp(11),
                                halign="left", valign="middle", size_hint_y=None, height=dp(18),
                                text_size=(dp(140), dp(18)), shorten=True))
        self.add_widget(middle)

        for text, cb in (("去设置", on_settings), ("去卸载", on_uninstall)):
            b = Button(text=text, font_size=dp(11), color=(1, 1, 1, 1),
                       background_normal="", background_down="", background_color=ACCENT,
                       size_hint=(None, None), size=(dp(56), dp(32)))
            b.bind(on_release=lambda *a, f=cb, p=app["package"]: f(p))
            self.add_widget(b)


class CrashScreen(ScrollView):
    def __init__(self, text, **kwargs):
        super().__init__(do_scroll_x=False, **kwargs)
        self.add_widget(wrap_label(text, 12, RED))


class SpinCircle(Widget):
    """标准 spinner：一段 270° 圆弧 + 图形级旋转，丝滑转圈。
    用 Line(circle=) 画弧 + Rotate 指令 + Animation 驱动，兼容精简版 Kivy。"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._rot = None
        with self.canvas:
            # PushMatrix/PopMatrix 把旋转关在盒子里，避免带动文字/背景一起转
            PushMatrix()
            Color(*SUB)                                   # 淡灰完整底圈
            self._track = Line(circle=(0, 0, dp(15)), width=dp(2.5))
            Color(*ACCENT)                                # 高亮圆弧（270°）
            self._rot = Rotate(angle=0, origin=(0, 0))
            self._arc = Line(circle=(0, 0, dp(15), 0, 270), width=dp(3))
            PopMatrix()
        self.bind(pos=self._redraw, size=self._redraw)
        self._redraw()
        anim = Animation(angle=360, duration=0.8)
        anim.repeat = True
        anim.start(self._rot)

    def _redraw(self, *args):
        cx = self.x + self.width / 2
        cy = self.y + self.height / 2
        self._track.circle = (cx, cy, dp(15))
        self._arc.circle = (cx, cy, dp(15), 0, 270)
        self._rot.origin = (cx, cy)


class BusyOverlay(FloatLayout):
    """跳转提示：只在中间显示一个小卡片转圈，不压暗整个屏幕。"""

    def __init__(self, text="正在跳转…", **kwargs):
        super().__init__(**kwargs)
        # 不画全屏黑遮罩；用一个圆角白底小卡片承载转圈，背景保持可见
        card = RoundCard(orientation="vertical", spacing=dp(8),
                         padding=[dp(16), dp(14), dp(16), dp(14)],
                         size_hint=(None, None), size=(dp(170), dp(104)))
        card.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        spin = SpinCircle(size_hint=(None, None), size=(dp(44), dp(44)))
        spin.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        card.add_widget(spin)
        card.add_widget(Label(text=text, color=TEXT, font_size=dp(13),
                              halign="center", valign="middle"))
        self.add_widget(card)

# ---------- 主页 ----------
class HomeScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.apps = scanner.get_installed_apps()
        self.groups_data = groups.load()
        self.desktop_mode = "type"     # type / usage / group
        self.clean_mode = "name"       # name / size / usage
        self.search_text = ""
        self.current_tab = "desktop"
        self._pages = {}
        self._search_event = None

        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(78),
                           padding=[dp(20), dp(16), dp(20), 0], spacing=dp(2))
        header.add_widget(left_label("桌面管家", 24, TEXT, bold=True))
        code_ver = os.environ.get("DESKTOP_KEEPER_CODE", "本地")
        icon_count = scanner.LAST_SCAN_DEBUG.get("icon_count", "?")
        header.add_widget(left_label(f"已扫描 {len(self.apps)} 个应用 · 图标 {icon_count} · 代码 {code_ver}", 12, SUB))
        self.add_widget(header)

        tabs = BoxLayout(size_hint_y=None, height=dp(42), padding=[dp(20), 0, dp(20), 0], spacing=dp(6))
        self.tab_desktop = TabButton("清爽桌面", True, size=dp(15), on_release=lambda *a: self.switch("desktop"))
        self.tab_cleanup = TabButton("清理建议", False, size=dp(15), on_release=lambda *a: self.switch("cleanup"))
        tabs.add_widget(self.tab_desktop)
        tabs.add_widget(self.tab_cleanup)
        self.add_widget(tabs)

        self.content = BoxLayout()
        self.add_widget(self.content)
        self.switch("desktop")

    # 切换只显示已建好的页面，不再每次重建（解决卡顿）
    def _page_key(self, tab):
        """每个 tab+模式 一个缓存 key，切换时命中缓存直接显示，不重建。"""
        mode = self.desktop_mode if tab == "desktop" else self.clean_mode
        return "%s:%s" % (tab, mode)

    def switch(self, tab):
        self.current_tab = tab
        self.tab_desktop.bold = tab == "desktop"
        self.tab_desktop.color = ACCENT if tab == "desktop" else SUB
        self.tab_cleanup.bold = tab == "cleanup"
        self.tab_cleanup.color = ACCENT if tab == "cleanup" else SUB
        key = self._page_key(tab)
        self.content.clear_widgets()
        if key not in self._pages:
            # 首次进入这个模式才构建，其余都走缓存
            self._pages[key] = self._desktop_page() if tab == "desktop" else self._cleanup_page()
        self.content.add_widget(self._pages[key])

    def _invalidate(self):
        """数据真的变了（刷新/分组改动）才清缓存重建。"""
        self._pages.clear()
        self.switch(self.current_tab)

    def _show_mode(self, tab, buttons):
        """切换模式：命中缓存瞬间显示（不卡），未命中才在展示区转圈后构建。
        快速连点只会构建一次目标模式，不会堆积重建任务。"""
        key = self._page_key(tab)
        # 页面构建时已按各自 mode 设好按钮高亮（active= 参数），这里不再事后改，
        # 避免缓存多页后 self._mode_buttons 指向错误页面导致高亮错位。
        if key in self._pages:
            # 缓存命中：直接切换，无转圈、无重建
            self.content.clear_widgets()
            self.content.add_widget(self._pages[key])
            return
        # 缓存未命中：在展示区显示内联转圈（不暗背景），延后构建
        spinner = FloatLayout()
        ring = SpinCircle(size_hint=(None, None), size=(dp(42), dp(42)))
        ring.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        spinner.add_widget(ring)
        self.content.clear_widgets()
        self.content.add_widget(spinner)

        def build(dt):
            try:
                if key not in self._pages:
                    self._pages[key] = self._desktop_page() if tab == "desktop" else self._cleanup_page()
                self.content.clear_widgets()
                self.content.add_widget(self._pages[key])
            except Exception:
                save_crash(traceback.format_exc())
        Clock.schedule_once(build, 0.016)

    # ----- 清爽桌面 -----
    def _desktop_page(self):
        scroll = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation="vertical", padding=[dp(16), dp(8), dp(16), dp(24)],
                        spacing=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        if len(self.apps) <= 3:
            info = (
                "只扫到 %d 个应用，多半是手机没给「读取应用列表」权限。\n"
                "开启方法（荣耀/华为）：设置 → 应用 → 权限管理 → 右上角三个点 → 设置 → 关闭「权限精简显示」"
                "→ 返回，找到「读取应用列表」→ 允许「桌面管家」→ 关掉 App 重开。\n"
                "调试信息：%s" % (len(self.apps), scanner.LAST_SCAN_DEBUG)
            )
            box.add_widget(wrap_label(info, 12, RED))

        # 一行小标签：三种整理方式 + 一键整理
        bar = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(4))
        self._mode_buttons = {}
        for name, mode in (("按类型", "type"), ("按频率", "usage"), ("自定义分组", "group")):
            b = TabButton(name, active=(self.desktop_mode == mode), size=dp(12))
            b.bind(on_release=lambda *a, m=mode: self._set_desktop_mode(m))
            self._mode_buttons[mode] = b
            bar.add_widget(b)
        organize = Button(text="一键整理", font_size=dp(12), color=(1, 1, 1, 1),
                          background_normal="", background_down="", background_color=ACCENT,
                          size_hint=(None, None), size=(dp(76), dp(32)))
        organize.bind(on_release=lambda *a: self._one_key_organize())
        bar.add_widget(organize)
        box.add_widget(bar)

        if len(self.apps) > 3 and scanner.LAST_SCAN_DEBUG.get("icon_count", 0) == 0:
            box.add_widget(wrap_label(
                "系统图标读取失败（截图发 AI）：%s" % scanner.LAST_SCAN_DEBUG.get("icon_errors", []),
                12, RED))

        if self.desktop_mode == "usage" and not scanner.USAGE_STATS:
            tip = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(90), spacing=dp(4))
            tip.add_widget(wrap_label("还没读到使用记录：需要在系统设置里开启「使用情况访问」权限，才能按频率排。", 12, SUB))
            btn = Button(text="去开启使用记录权限", font_size=dp(12), size_hint=(None, None),
                         size=(dp(180), dp(34)), background_color=ACCENT)
            btn.bind(on_release=lambda *a: scanner.open_usage_access_settings())
            tip.add_widget(btn)
            box.add_widget(tip)

        sections = []
        if self.desktop_mode == "type":
            sections = cleanup.group_by_category(self.apps)
        elif self.desktop_mode == "usage":
            # 按“多久没用”分档，名字取得口语一点
            def days_of(app):
                u = scanner.USAGE_STATS.get(app["package"])
                if not u or not u.get("last_used"):
                    return None
                return int((time.time() * 1000 - u["last_used"]) / 86400000)

            unknown_label = "长期闲置 / 未统计" if not scanner.USAGE_STATS else "长期闲置"
            buckets = [("天天在用", 0, 1), ("三天内用过", 1, 3),
                       ("一周内用过", 3, 7), ("一月内用过", 7, 30),
                       (unknown_label, 30, None)]
            for label, lo, hi in buckets:
                picked = []
                for a in self.apps:
                    d = days_of(a)
                    if d is None:
                        if hi is None:
                            picked.append(a)
                    elif d >= lo and (hi is None or d < hi):
                        picked.append(a)
                picked.sort(key=lambda a: a["name"])
                if picked:
                    sections.append((label, picked))
        else:
            names = list(self.groups_data["groups"]) + ["未分组"]
            for gname in names:
                items = [a for a in self.apps if groups.group_of(self.groups_data, a["package"]) == gname]
                if gname == "未分组":
                    items = [a for a in self.apps if not groups.group_of(self.groups_data, a["package"])]
                if items:
                    sections.append((gname, items))

        for title, items in sections:
            box.add_widget(left_label(f"{title}  ·  {len(items)} 个", 13, SUB, bold=True))
            card = RoundCard(orientation="vertical", padding=[dp(10), dp(12), dp(10), dp(12)],
                             size_hint_y=None)
            grid = GridLayout(cols=4, spacing=[dp(4), dp(10)], size_hint_y=None)
            grid.bind(minimum_height=grid.setter("height"))
            for app in items:
                grid.add_widget(AppTile(app, on_open=self._open_app, on_long=self._long_menu))
            card.add_widget(grid)
            card.bind(minimum_height=card.setter("height"))
            box.add_widget(card)

        scroll.add_widget(box)
        return scroll

    def _set_desktop_mode(self, mode):
        if mode == self.desktop_mode:
            return
        self.desktop_mode = mode
        self._show_mode("desktop", "_mode_buttons")

    # ----- 清理建议 -----
    def _cleanup_page(self):
        scroll = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation="vertical", padding=[dp(16), dp(8), dp(16), dp(24)],
                        spacing=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        search = TextInput(text=self.search_text, hint_text="搜索应用名 / 包名，直接找到要清理的应用",
                           font_size=dp(13), size_hint_y=None, height=dp(44),
                           padding=[dp(10), dp(10), dp(10), dp(10)],
                           background_color=(1, 1, 1, 1), foreground_color=TEXT)
        search.bind(text=self._on_search)
        box.add_widget(search)

        bar = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(4))
        self._clean_buttons = {}
        for name, mode in (("名称", "name"), ("容量", "size"), ("多久没用", "usage")):
            b = TabButton(name, active=(self.clean_mode == mode), size=dp(12))
            b.bind(on_release=lambda *a, m=mode: self._set_clean_mode(m))
            self._clean_buttons[mode] = b
            bar.add_widget(b)
        refresh = Button(text="刷新数据", font_size=dp(12), color=(1, 1, 1, 1),
                         background_normal="", background_down="", background_color=ACCENT,
                         size_hint=(None, None), size=(dp(76), dp(32)))
        refresh.bind(on_release=lambda *a: self._refresh())
        bar.add_widget(refresh)
        box.add_widget(bar)

        self._clean_list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        self._clean_list_box.bind(minimum_height=self._clean_list_box.setter("height"))
        box.add_widget(self._clean_list_box)
        self._fill_clean_list()

        scroll.add_widget(box)
        return scroll

    def _fill_clean_list(self):
        lst = self._clean_list_box
        lst.clear_widgets()
        kw = self.search_text.strip().lower()
        items = [a for a in self.apps
                 if not kw or kw in a["name"].lower() or kw in a["package"].lower()]
        if self.clean_mode == "size":
            items.sort(key=lambda a: (a.get("size_mb") is None, -(a.get("size_mb") or 0)))
        elif self.clean_mode == "usage":
            items.sort(key=lambda a: (a.get("days_unused") is None, -(a.get("days_unused") or 0)))
        else:
            items.sort(key=lambda a: a["name"])

        card = RoundCard(orientation="vertical", padding=[dp(14), dp(8), dp(14), dp(8)],
                         size_hint_y=None, spacing=dp(2))
        if not items:
            card.add_widget(left_label("没有找到匹配的应用", 13, SUB))
        for app in items:
            if self.clean_mode == "size":
                subtitle = ("%s MB · %s" % (app.get("size_mb"), app["category"])) if app.get("size_mb") is not None else "大小未知"
            elif self.clean_mode == "usage":
                subtitle = ("%s 天没用" % app["days_unused"]) if app.get("days_unused") is not None else "使用时长未知"
            else:
                subtitle = app["category"] + ((" · %s MB" % app["size_mb"]) if app.get("size_mb") is not None else "")
            card.add_widget(CleanupRow(app, subtitle, self._settings_pkg, self._uninstall_pkg))
        card.bind(minimum_height=card.setter("height"))
        lst.add_widget(card)

    def _on_search(self, widget, text):
        self.search_text = text
        if self._search_event:
            self._search_event.cancel()
        self._search_event = Clock.schedule_once(lambda dt: self._fill_clean_list(), 0.15)

    def _set_clean_mode(self, mode):
        if mode == self.clean_mode:
            return
        self.clean_mode = mode
        self._show_mode("cleanup", "_clean_buttons")

    def _refresh(self):
        self.apps = scanner.get_installed_apps()
        self._invalidate()

    # ----- 点击动作 -----
    def _is_android(self):
        return scanner._is_android()

    def _popup(self, text):
        Popup(title="电脑预览", content=Label(text=text, color=TEXT),
              size_hint=(0.82, 0.28)).open()

    def _jump(self, fn, package, text, preview_text):
        if not self._is_android():
            self._popup(preview_text)
            return
        # 防重复：先把上一次没消失的转圈清掉，避免快速多点堆一堆
        if getattr(self, "_jump_overlay", None) is not None:
            if self._jump_overlay in Window.children:
                Window.remove_widget(self._jump_overlay)
            self._jump_overlay = None
        if getattr(self, "_jump_remove_evt", None) is not None:
            self._jump_remove_evt.cancel()
            self._jump_remove_evt = None
        overlay = BusyOverlay(text)
        self._jump_overlay = overlay
        Window.add_widget(overlay)

        def do(dt):
            try:
                fn(package)
            except Exception:
                save_crash(traceback.format_exc())

            def remove(dt2):
                if overlay in Window.children:
                    Window.remove_widget(overlay)
                if overlay is self._jump_overlay:
                    self._jump_overlay = None
                self._jump_remove_evt = None

            self._jump_remove_evt = Clock.schedule_once(remove, 0.5)

        Clock.schedule_once(do, 0.05)

    def _open_app(self, app):
        self._jump(open_app_on_android, app["package"],
                   "正在打开「%s」…" % app["name"],
                   "手机上点「%s」会直接打开这个 App" % app["name"])

    def _settings_pkg(self, package):
        self._jump(app_settings_on_android, package,
                   "正在打开系统设置…", "手机上会跳到这个应用在系统里的详情页")

    def _uninstall_pkg(self, package):
        self._jump(uninstall_on_android, package,
                   "正在打开卸载确认…", "手机上会跳到系统的卸载确认页")

    def _go_settings(self, app):
        self._settings_pkg(app["package"])

    def _go_uninstall(self, app):
        self._uninstall_pkg(app["package"])

    # ----- 长按菜单 -----
    def _long_menu(self, app):
        content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10))
        popup = Popup(title=app["name"], content=content, size_hint=(0.78, 0.56))
        for label, action in (
            ("打开应用", lambda: self._open_app(app)),
            ("选分组", lambda: self._choose_group(app)),
            ("去系统设置", lambda: self._settings_pkg(app["package"])),
            ("去卸载", lambda: self._uninstall_pkg(app["package"])),
        ):
            b = Button(text=label, font_size=dp(14), size_hint_y=None, height=dp(42))
            b.bind(on_release=lambda *a, f=action: (popup.dismiss(), f()))
            content.add_widget(b)
        popup.open()

    def _choose_group(self, app):
        content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10))
        popup = Popup(title="放进哪个分组", content=content, size_hint=(0.78, 0.62))
        for gname in self.groups_data["groups"] + ["取消分组", "新建分组…"]:
            b = Button(text=gname, font_size=dp(14), size_hint_y=None, height=dp(40))
            b.bind(on_release=lambda *a, g=gname: (popup.dismiss(), self._set_group(app, g)))
            content.add_widget(b)
        popup.open()

    def _set_group(self, app, gname):
        if gname == "新建分组…":
            self._new_group(app)
            return
        if gname == "取消分组":
            groups.set_group(self.groups_data, app["package"], None)
        else:
            groups.set_group(self.groups_data, app["package"], gname)
        self._invalidate()

    def _new_group(self, app):
        ti = TextInput(hint_text="输入新分组名，比如「出差用」", font_size=dp(14),
                       size_hint_y=None, height=dp(44))
        content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10))
        content.add_widget(ti)
        popup = Popup(title="新建分组", content=content, size_hint=(0.8, 0.34))

        def confirm(*a):
            name = groups.add_group(self.groups_data, ti.text)
            popup.dismiss()
            if name:
                groups.set_group(self.groups_data, app["package"], name)
                self._invalidate()

        b = Button(text="创建并放入", font_size=dp(14), size_hint_y=None, height=dp(42))
        b.bind(on_release=confirm)
        content.add_widget(b)
        popup.open()

    # ----- 一键整理 -----
    def _one_key_organize(self):
        lines = ["桌面管家 · 整理清单", "（照着这份清单，在手机桌面上手动把应用拖进对应文件夹）", ""]
        for title, items in cleanup.group_by_category(self.apps):
            lines.append("【%s】%s" % (title, "、".join(a["name"] for a in items)))
        for gname in self.groups_data["groups"]:
            picked = [a for a in self.apps if groups.group_of(self.groups_data, a["package"]) == gname]
            if picked:
                lines.append("【自定义：%s】%s" % (gname, "、".join(a["name"] for a in picked)))
        text = "\n".join(lines)

        content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10))
        with content.canvas.before:
            Color(*CARD)
            self._organize_bg = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=lambda w, v: setattr(self._organize_bg, "pos", v),
                     size=lambda w, v: setattr(self._organize_bg, "size", v))
        popup = Popup(title="一键整理清单", content=content, size_hint=(0.9, 0.82))
        intro = ("这是给你照着整理手机桌面的清单，不会自动改动系统桌面。\n"
                 "安卓不允许第三方 App 直接移动桌面图标：请在桌面上建文件夹，把下面同一行的应用拖进去。")
        content.add_widget(wrap_label(intro, 13, SUB))
        sv = ScrollView()
        sv.add_widget(wrap_label(text, 14, TEXT))
        content.add_widget(sv)
        b = Button(text="复制清单到剪贴板", font_size=dp(14), size_hint_y=None, height=dp(44))

        def do_copy(*a):
            try:
                Clipboard.copy(text)
                b.text = "已复制，去微信/备忘录粘贴吧"
            except Exception:
                b.text = "复制失败，可直接截图清单"

        b.bind(on_release=do_copy)
        content.add_widget(b)
        popup.open()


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
