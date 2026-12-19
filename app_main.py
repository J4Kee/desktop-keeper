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

# ---------- 配色（全局统一，所有弹窗/按钮/文字都从这里取） ----------
# 两套主题：切换时重新绑定这些全局常量，并重建界面让所有 widget 按新色生成。
_THEMES = {
    "light": dict(
        BG=(0.957, 0.965, 0.980, 1), CARD=(0.93, 0.94, 0.96, 1),
        TEXT=(0.13, 0.16, 0.22, 1), SUB=(0.47, 0.52, 0.58, 1),
        ACCENT=(0.20, 0.47, 0.94, 1), ACCENT_DARK=(0.14, 0.36, 0.78, 1),
        RED=(0.85, 0.15, 0.15, 1), DIVIDER=(0.89, 0.91, 0.94, 1),
        BTN_LIGHT=(0.93, 0.95, 0.97, 1), FIELD_BG=(0.97, 0.98, 0.99, 1),
    ),
    "dark": dict(
        BG=(0.09, 0.10, 0.12, 1), CARD=(0.15, 0.17, 0.20, 1),
        TEXT=(0.92, 0.93, 0.95, 1), SUB=(0.62, 0.66, 0.72, 1),
        ACCENT=(0.36, 0.63, 1.00, 1), ACCENT_DARK=(0.26, 0.49, 0.88, 1),
        RED=(0.95, 0.32, 0.32, 1), DIVIDER=(0.27, 0.30, 0.35, 1),
        BTN_LIGHT=(0.22, 0.25, 0.29, 1), FIELD_BG=(0.20, 0.22, 0.26, 1),
    ),
}
THEME = "light"

# 默认浅色，先绑定一次（build 时按配置文件再绑定）
BG, CARD, TEXT, SUB = (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)
ACCENT, ACCENT_DARK, RED = (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)
DIVIDER, BTN_LIGHT, FIELD_BG = (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)
WHITE = (1, 1, 1, 1)


def apply_theme(name):
    """按主题名重新绑定全局配色常量（widget 创建时读这些值）。"""
    global THEME, BG, CARD, TEXT, SUB, ACCENT, ACCENT_DARK, RED, DIVIDER, BTN_LIGHT, FIELD_BG
    THEME = name if name in _THEMES else "light"
    p = _THEMES[THEME]
    BG, CARD, TEXT, SUB = p["BG"], p["CARD"], p["TEXT"], p["SUB"]
    ACCENT, ACCENT_DARK, RED = p["ACCENT"], p["ACCENT_DARK"], p["RED"]
    DIVIDER, BTN_LIGHT, FIELD_BG = p["DIVIDER"], p["BTN_LIGHT"], p["FIELD_BG"]


def _theme_file():
    """主题配置文件路径：用 App 的私有目录，不进项目、不进 Git。"""
    try:
        from kivy.app import App as _App
        app = _App.get_running_app()
        if app is not None and getattr(app, "user_data_dir", None):
            return os.path.join(app.user_data_dir, "theme.txt")
    except Exception:
        pass
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "_theme_local.txt")


def load_theme():
    try:
        with open(_theme_file(), encoding="utf-8") as f:
            apply_theme(f.read().strip())
    except Exception:
        apply_theme("light")


def save_theme(name):
    try:
        with open(_theme_file(), "w", encoding="utf-8") as f:
            f.write(name)
    except Exception:
        pass


apply_theme("light")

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
    """跳应用详情页，用户在那里面点「卸载」。
    荣耀/华为等国产 ROM 会拦第三方直接发起的卸载请求：
    即使 resolveActivity 说能接，页面也不弹。所以统一走详情页，最可靠。"""
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    Uri = autoclass("android.net.Uri")
    activity = _android_activity()
    uri = Uri.fromParts("package", package, None)
    detail = Intent("android.settings.APPLICATION_DETAILS_SETTINGS", uri)
    detail.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    activity.startActivity(detail)
    return "已跳应用详情页（系统限制直接卸载，请在页内点卸载）"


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


class DialogBox(BoxLayout):
    """弹窗内容统一白底，避免深色 Popup 底吞掉深色文字。"""
    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*CARD)
            self._bg = Rectangle()
        self.bind(pos=self._sync, size=self._sync)
        self._sync()

    def _sync(self, *args):
        self._bg.pos = self.pos
        self._bg.size = self.size


def ui_button(text, size_h, kind="primary", **kwargs):
    """统一按钮：primary=蓝底白字，light=浅灰底深字，danger=红底白字。
    全 App 的按钮都从这里生成，保证配色一致。"""
    palette = {
        "primary": (ACCENT, WHITE),
        "light": (BTN_LIGHT, TEXT),
        "danger": (RED, WHITE),
    }
    bg, fg = palette[kind]
    fsize = kwargs.pop("font_size", dp(14))
    opts = dict(text=text, font_size=fsize, color=fg,
                background_normal="", background_down="", background_color=bg,
                size_hint_y=None, height=dp(size_h))
    opts.update(kwargs)  # 允许 size_hint/size 等覆盖默认
    return Button(**opts)


def ui_input(**kwargs):
    """统一输入框：白底深字。"""
    kwargs.setdefault("font_size", dp(14))
    kwargs.setdefault("foreground_color", TEXT)
    kwargs.setdefault("background_color", FIELD_BG)
    return TextInput(**kwargs)


class AppPopup(Popup):
    """统一弹窗：彻底不用 Popup 默认深色皮肤（安卓上是深灰底深字，看不清）。
    自己画一个白底圆角卡片当内容，标题栏也做成白底深字 + 蓝色小圆点。"""
    def __init__(self, title="", center_title=False, no_head=False, **kwargs):
        sep = kwargs.pop("separator_color", ACCENT)
        kwargs.pop("separator_height", None)
        kwargs.setdefault("size_hint", (0.8, 0.5))
        original = kwargs.pop("content", None)  # 先取出，最后一次性传给 Popup
        # 去掉 Popup 默认深色背景九宫格
        kwargs["background"] = ""
        kwargs["background_color"] = (0, 0, 0, 0)
        kwargs["title"] = ""
        kwargs["separator_height"] = 0

        # 纵向容器：先加标题、再加分隔线、最后加内容。
        # Kivy BoxLayout 里后加的排在上面，所以这个顺序正好是「标题→线→内容」从上到下。
        outer = DialogBox(orientation="vertical", spacing=dp(8),
                          padding=[dp(14), dp(14), dp(14), dp(14)], size_hint=(1, 1))

        if no_head:
            # 内容自带标题/分隔线时，跳过 AppPopup 的标题栏（长按菜单用）
            if original is not None:
                outer.add_widget(original)
            kwargs["content"] = outer
            super().__init__(**kwargs)
            return

        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(30), spacing=dp(8))
        if not center_title:
            dot = Widget(size_hint=(None, None), size=(dp(10), dp(10)))
            with dot.canvas:
                Color(*ACCENT)
                self._dot = Ellipse(size=(dp(10), dp(10)))
            dot.bind(pos=lambda w, v: setattr(self._dot, "pos", v))
            head.add_widget(dot)
        title_lbl = Label(text=title, color=TEXT, font_size=dp(16), bold=True,
                          halign="center" if center_title else "left", valign="middle",
                          size_hint=(1, 1), shorten=True, shorten_from="right")
        title_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        title_lbl.text_size = title_lbl.size
        self._title_lbl = title_lbl
        head.add_widget(title_lbl)
        outer.add_widget(head)

        line = Widget(size_hint_y=None, height=dp(2))
        with line.canvas:
            Color(*sep)
            self._line = Rectangle(size=(dp(300), dp(2)))
        line.bind(size=lambda w, v: setattr(self._line, "size", v),
                  pos=lambda w, v: setattr(self._line, "pos", v))
        outer.add_widget(line)

        if original is not None:
            outer.add_widget(original)

        kwargs["content"] = outer
        super().__init__(**kwargs)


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


class SelectBadge(Widget):
    """多选时图标右上角的勾选圈，按荣耀桌面多选复刻：
    未选中=淡灰半透明圆 + 一圈极细白边（轻，不抢眼）；
    选中=纯蓝色实心圆 + 白色勾，白边消失（更干净）。
    白底上靠灰色填充本身显边界，不再叠深色外圈（之前那圈太粗太生硬）。"""
    _UNSELECTED_FILL = (0.35, 0.35, 0.35, 0.35)
    _WHITE_BORDER = (1, 1, 1, 1)

    def __init__(self, selected=False, **kwargs):
        super().__init__(**kwargs)
        with self.canvas:
            self._fill = Color(*self._UNSELECTED_FILL)
            self._ellipse = Ellipse()
            self._white_color = Color(*self._WHITE_BORDER)
            self._line = Line(width=dp(0.5))  # 未选中时的极细白边
            # 勾用两段线画在圈内，不用 Label（字符基线会让勾飘到圈外）
            # 注意：必须在 with self.canvas 里创建，否则对象不会画到屏幕上
            self._check_color = Color(1, 1, 1, 0)
            self._check_line = Line(width=dp(1.0), cap="round", joint="round")
        self.bind(pos=self._redraw, size=self._redraw)
        self.set_selected(selected)

    def set_selected(self, value):
        self.selected = bool(value)
        self._fill.rgba = (*ACCENT[:3], 1) if self.selected else self._UNSELECTED_FILL
        # 选中时白边消失，只剩纯蓝圈 + 白勾；未选中时白边显现
        self._white_color.a = 0 if self.selected else 1
        self._check_color.a = 1 if self.selected else 0

    def _redraw(self, *args):
        self._ellipse.pos = self.pos
        self._ellipse.size = self.size
        r = self.width / 2
        cx, cy = self.center_x, self.center_y
        self._line.circle = (cx, cy, r)
        # 勾居中在圈内：左短臂 → 低谷 → 右长臂，整体缩在半径 0.5r 内
        self._check_line.points = [
            cx - r * 0.42, cy + r * 0.02,
            cx - r * 0.10, cy - r * 0.32,
            cx + r * 0.48, cy + r * 0.38,
        ]


class AppTile(ButtonBehavior, FloatLayout):
    """一个应用：优先显示系统原生图标；短按打开，长按弹菜单。

    图标懒加载：先用首字头像秒出占位，图标错峰延后浮现，切换页面不卡。
    """
    _icon_seq = 0  # 全局序号，用来错峰加载图标

    def __init__(self, app, on_open=None, on_long=None, multi=False, selected=False, on_toggle=None, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(74), dp(88)), **kwargs)
        self.app = app
        self._on_open = on_open
        self._on_long = on_long
        self._long_fired = False
        self._long_event = None
        self.multi = multi
        self.selected = selected
        self._on_toggle = on_toggle
        self._badge = None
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
        # 勾选圈统一由 set_multi 挂载；进出多选只切这个圈，不重建格子
        self.set_multi(multi, selected)

    def _load_icon(self, icon):
        """把首字头像换成系统原生图标（延后执行）。"""
        if not os.path.isfile(icon):
            return
        try:
            img = Image(source=icon, size_hint=(None, None), size=(dp(46), dp(46)),
                        allow_stretch=True, keep_ratio=True)
            self.remove_widget(self.avatar)
            self.avatar = img
            # 图标放最底层，绝不能盖住右上角的勾选圈（圈是后加的最上层）
            self.add_widget(img, index=len(self.children))
            self._layout()
        except Exception:
            pass  # 单个图标加载失败不影响其它

    def _layout(self, *args):
        cx = self.x + self.width / 2
        self.avatar.pos = (cx - dp(23), self.y + self.height - dp(52))
        self.name.size = (self.width, dp(18))
        self.name.pos = (self.x, self.y + dp(2))
        self.name.text_size = (self.width, dp(18))
        if self._badge is not None:
            # 勾选圈缩小到 13dp，轻贴图标右上角、一半压在图标上（图标右缘 cx+23，顶边 y+h-6）
            self._badge.pos = (cx + dp(11), self.y + self.height - dp(20))

    def set_multi(self, multi, selected=False):
        """进出多选只挂/摘勾选圈，不重建格子——图标不会闪回字母版。"""
        multi = bool(multi)
        changed = multi != self.multi
        self.multi = multi
        if multi and self._badge is None:
            self._badge = SelectBadge(selected=selected, size_hint=(None, None),
                                      size=(dp(13), dp(13)))
            self.add_widget(self._badge)   # 最后加 = 最上层，图标盖不住它
        elif not multi and self._badge is not None:
            self.remove_widget(self._badge)
            self._badge = None
        if changed:
            self._layout()
        self.set_selected(selected)

    def set_selected(self, value):
        """多选时只切换右上角勾选圈，图标本身不变（跟系统桌面一致）。"""
        self.selected = bool(value)
        if self._badge is not None:
            self._badge.set_selected(self.selected)

    def _press(self, *args):
        self._long_fired = False
        self._long_event = Clock.schedule_once(lambda dt: self._long(), 0.65)

    def _release(self, *args):
        if self._long_event:
            self._long_event.cancel()
            self._long_event = None
        if self._long_fired:
            return
        if self.multi and self._on_toggle:
            self._on_toggle(self.app)      # 多选模式：点一下 = 选中/取消
        elif self._on_open:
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
    """清理页一行：图标 + 名字/说明 + 去卸载按钮。"""

    def __init__(self, app, subtitle, on_uninstall, **kwargs):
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

        b = ui_button("去卸载", 32, kind="danger", font_size=dp(12),
                      size_hint=(None, None), size=(dp(72), dp(34)))
        b.bind(on_release=lambda *a, p=app["package"]: on_uninstall(p))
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
        self.group_subtab = "ungrouped"  # ungrouped / grouped（自定义分组内只有这两个）
        self.multi_select = False
        self.selected_packages = set()
        self._visible_tiles = []
        self.diag_log = []
        self.search_text = ""
        self.current_tab = "desktop"
        self._pages = {}
        self._search_event = None

        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(78),
                           padding=[dp(20), dp(16), dp(20), 0], spacing=dp(2))
        title_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(34))
        title_row.add_widget(left_label("桌面管家", 24, TEXT, bold=True))
        theme_btn = ui_button("夜间" if THEME == "light" else "日间", 34, kind="light",
                              font_size=dp(12), size_hint=(None, None), size=(dp(52), dp(34)))
        theme_btn.bind(on_release=lambda *a: self._toggle_theme())
        title_row.add_widget(theme_btn)
        header.add_widget(title_row)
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

        # 多选时内容区顶部固定提示条：已选 N 项（不随列表滚动，平时不挂到界面上）
        self.multi_top = BoxLayout(size_hint_y=None, height=dp(36),
                                   padding=[dp(16), 0, dp(16), 0])
        with self.multi_top.canvas.before:
            Color(*BG)
            self._multi_top_bg = Rectangle()
        self.multi_top.bind(pos=self._sync_multi_top_bg, size=self._sync_multi_top_bg)
        self.multi_top_label = Label(text="", color=TEXT, font_size=dp(14), bold=True,
                                     halign="center", valign="middle")
        # Kivy 的 Label 不绑 text_size 时 valign 不生效，文字会沉到底部
        self.multi_top_label.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.multi_top.add_widget(self.multi_top_label)

        # 多选时底部固定操作栏：两个按钮居中对齐，中间留空隙，不再显示「已选 N 个」
        self.multi_bar = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(58),
                                   padding=[dp(16), dp(8), dp(16), dp(8)])
        with self.multi_bar.canvas.before:
            Color(*CARD)
            self._multi_bg = Rectangle()
        self.multi_bar.bind(pos=self._sync_multi_bg, size=self._sync_multi_bg)
        join_btn = ui_button("加入文件夹", 42, kind="primary", font_size=dp(13),
                             size_hint=(None, None), size=(dp(140), dp(42)), valign="middle")
        join_btn.bind(on_release=lambda *a: self._batch_join())
        cancel_btn = ui_button("取消", 42, kind="light", font_size=dp(13),
                               size_hint=(None, None), size=(dp(100), dp(42)), valign="middle")
        cancel_btn.bind(on_release=lambda *a: self._exit_multi())
        # 两侧弹性占位把按钮推到中间，中间 16dp 间隔，整体均衡不挤
        self.multi_bar.add_widget(Widget(size_hint=(1, 1)))
        self.multi_bar.add_widget(join_btn)
        self.multi_bar.add_widget(Widget(size_hint=(None, None), size=(dp(16), dp(1))))
        self.multi_bar.add_widget(cancel_btn)
        self.multi_bar.add_widget(Widget(size_hint=(1, 1)))
        # 顶部条和底部栏都不常驻：进入多选才挂上，退出就 remove，绝不残留

        self.switch("desktop")

    def _sync_multi_bg(self, *args):
        self._multi_bg.pos = self.multi_bar.pos
        self._multi_bg.size = self.multi_bar.size

    def _sync_multi_top_bg(self, *args):
        self._multi_top_bg.pos = self.multi_top.pos
        self._multi_top_bg.size = self.multi_top.size

    # 切换只显示已建好的页面，不再每次重建（解决卡顿）
    def _page_key(self, tab):
        """每个 tab+模式 一个缓存 key，切换时命中缓存直接显示，不重建。
        自定义分组还要再分子标签，所以 key 里带上未分组/已分组。"""
        if tab == "desktop":
            if self.desktop_mode == "group":
                return "desktop:group:%s" % self.group_subtab
            return "desktop:%s" % self.desktop_mode
        return "cleanup:%s" % self.clean_mode

    def switch(self, tab):
        # 离开清爽桌面时收起多选栏（避免底部栏残留挡住清理页）
        if tab != "desktop" and self.multi_select:
            self._exit_multi()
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
        self._refresh_page_refs()

    def _refresh_page_refs(self):
        """切到缓存页后，重新收集该页真实显示的格子和多选按钮。
        否则 _visible_tiles 指向上次构建的页，勾选圈会切错对象。"""
        page = self.content.children[0] if self.content.children else None
        self._visible_tiles = []
        self._multi_btn = None
        if page is None:
            return

        def walk(w):
            if isinstance(w, AppTile):
                self._visible_tiles.append(w)
            elif getattr(w, "_is_multi_btn", False):
                self._multi_btn = w
            for c in w.children:
                walk(c)

        walk(page)
        # 让缓存页里每个格子跟上当前多选/选中状态
        for tile in self._visible_tiles:
            tile.set_multi(self.multi_select, tile.app["package"] in self.selected_packages)
        if self._multi_btn is not None:
            self._multi_btn.text = "退出多选" if self.multi_select else "多选"
            self._multi_btn.background_color = RED if self.multi_select else ACCENT

    def _invalidate(self):
        """数据真的变了（刷新/分组改动）才清缓存重建。"""
        self._pages.clear()
        self.switch(self.current_tab)

    def _toggle_theme(self):
        """切换深色/浅色：保存当前状态 → 换配色 → 重建根界面，所有 widget 按新色生成。"""
        new = "dark" if THEME == "light" else "light"
        save_theme(new)
        apply_theme(new)
        # 保存会丢的状态
        state = dict(
            desktop_mode=self.desktop_mode,
            clean_mode=self.clean_mode,
            group_subtab=self.group_subtab,
            search_text=self.search_text,
            current_tab=self.current_tab,
            multi_select=self.multi_select,
            selected=set(self.selected_packages),
        )
        app = App.get_running_app()
        if app is None:
            return
        Window.clearcolor = BG
        holder = getattr(app, "root_holder", None)
        if holder is None:
            return
        holder.clear_widgets()
        fresh = HomeScreen()
        fresh.desktop_mode = state["desktop_mode"]
        fresh.clean_mode = state["clean_mode"]
        fresh.group_subtab = state["group_subtab"]
        fresh.search_text = state["search_text"]
        fresh.selected_packages = state["selected"]
        fresh.multi_select = state["multi_select"]
        fresh._pages.clear()
        fresh.switch(state["current_tab"])
        fresh._update_multi_bar()
        holder.add_widget(fresh)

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
            self._refresh_page_refs()   # 同步当前页的多选状态，避免残留圈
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
                self._refresh_page_refs()   # 同步当前页的多选状态
            except Exception:
                save_crash(traceback.format_exc())
        Clock.schedule_once(build, 0.016)

    # ----- 清爽桌面 -----
    def _desktop_page(self):
        self._visible_tiles = []
        # 外层：标签栏固定在上，只有下面的 App 列表滚动（下滑不隐藏标签）
        outer = BoxLayout(orientation="vertical")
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

        # 一行小标签：三种整理方式。一键整理先停用，代码保留在文件末尾注释
        bar = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(4),
                        padding=[dp(16), 0, dp(16), 0])
        self._mode_buttons = {}
        for name, mode in (("按类型", "type"), ("按频率", "usage"), ("自定义分组", "group")):
            b = TabButton(name, active=(self.desktop_mode == mode), size=dp(12))
            b.bind(on_release=lambda *a, m=mode: self._set_desktop_mode(m))
            self._mode_buttons[mode] = b
            bar.add_widget(b)
        # 【一键整理先停用】原按钮代码：
        # organize = Button(text="一键整理", font_size=dp(12), color=(1, 1, 1, 1),
        #                   background_normal="", background_down="", background_color=ACCENT,
        #                   size_hint=(None, None), size=(dp(76), dp(32)))
        # organize.bind(on_release=lambda *a: self._one_key_organize())
        # bar.add_widget(organize)
        if self.desktop_mode == "group":
            multi_btn = ui_button("退出多选" if self.multi_select else "多选", 32,
                                  kind="danger" if self.multi_select else "primary",
                                  font_size=dp(12),
                                  size_hint=(None, None), size=(dp(64), dp(32)))
            multi_btn.bind(on_release=lambda *a: self._toggle_multi())
            multi_btn._is_multi_btn = True
            self._multi_btn = multi_btn
            bar.add_widget(multi_btn)
        outer.add_widget(bar)  # 固定栏，不随列表滚动

        if len(self.apps) > 3 and scanner.LAST_SCAN_DEBUG.get("icon_count", 0) == 0:
            box.add_widget(wrap_label(
                "系统图标读取失败（截图发 AI）：%s" % scanner.LAST_SCAN_DEBUG.get("icon_errors", []),
                12, RED))

        if self.desktop_mode == "usage" and not scanner.USAGE_STATS:
            tip = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(90), spacing=dp(4))
            tip.add_widget(wrap_label("还没读到使用记录：需要在系统设置里开启「使用情况访问」权限，才能按频率排。", 12, SUB))
            btn = ui_button("去开启使用记录权限", 34, kind="primary", font_size=dp(12),
                            size_hint=(None, None), size=(dp(180), dp(34)))
            btn.bind(on_release=lambda *a: scanner.open_usage_access_settings())
            tip.add_widget(btn)
            box.add_widget(tip)

        sections = []
        if self.desktop_mode == "group":
            # 自定义分组里只有两个子标签：未分组 / 已分组。文件夹不是标签，是已分组页里的标题。
            subbar = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(4),
                               padding=[dp(16), 0, dp(16), 0])
            self._group_sub_buttons = {}
            for name, view in (("未分组", "ungrouped"), ("已分组", "grouped")):
                b = TabButton(name, active=(self.group_subtab == view), size=dp(12))
                b.bind(on_release=lambda *a, v=view: self._set_group_subtab(v))
                self._group_sub_buttons[view] = b
                subbar.add_widget(b)
            if self.group_subtab == "grouped":
                manage = ui_button("文件夹管理", 30, kind="primary", font_size=dp(12),
                                   size_hint=(None, None), size=(dp(84), dp(30)))
                manage.bind(on_release=lambda *a: self._manage_folders())
                subbar.add_widget(manage)
            outer.add_widget(subbar)  # 固定栏，不随列表滚动

            if self.group_subtab == "ungrouped":
                items = [a for a in self.apps if not groups.group_of(self.groups_data, a["package"])]
                sections = [("未分组", items)]
            else:
                for gname in self.groups_data["groups"]:
                    items = [a for a in self.apps
                             if groups.group_of(self.groups_data, a["package"]) == gname]
                    if items:
                        sections.append((gname, items))
        elif self.desktop_mode == "type":
            sections = cleanup.group_by_category(self.apps)
        else:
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

        for title, items in sections:
            box.add_widget(left_label(f"{title}  ·  {len(items)} 个", 13, SUB, bold=True))
            card = RoundCard(orientation="vertical", padding=[dp(10), dp(12), dp(10), dp(12)],
                             size_hint_y=None)
            if not items:
                hint = ("所有 App 都已分组，这里空了" if title == "未分组"
                        else "这个文件夹还是空的：去「文件夹管理」建文件夹，或选 App 加入")
                card.add_widget(wrap_label(hint, 12, SUB))
            grid = GridLayout(cols=4, spacing=[dp(4), dp(10)], size_hint_y=None)
            grid.bind(minimum_height=grid.setter("height"))
            for app in items:
                tile = AppTile(app,
                               on_open=self._open_app,
                               on_long=self._long_menu,
                               multi=self.multi_select,
                               selected=(app["package"] in self.selected_packages),
                               on_toggle=self._toggle_app_selected)
                self._visible_tiles.append(tile)
                grid.add_widget(tile)
            card.add_widget(grid)
            card.bind(minimum_height=card.setter("height"))
            box.add_widget(card)

        scroll.add_widget(box)
        outer.add_widget(scroll)
        return outer

    def _set_desktop_mode(self, mode):
        if mode == self.desktop_mode:
            return
        # 离开自定义分组时自动收起多选，避免顶部/底部操作栏留在别的模式里
        if self.multi_select and mode != "group":
            self._exit_multi()
        self.desktop_mode = mode
        self._show_mode("desktop", "_mode_buttons")

    # ----- 自定义分组：子标签 / 文件夹管理 / 多选 -----
    def _set_group_subtab(self, view):
        if view == self.group_subtab:
            return
        # 切换标签就退出多选：改掉旧规则「已选跨子标签保留」，切走即清空
        if self.multi_select:
            self._exit_multi()
        self.group_subtab = view
        self._show_mode("desktop", "_group_sub_buttons")

    def _update_multi_bar(self):
        # 顶部计数 + 底部操作栏只在「自定义分组」的多选模式下出现
        show = self.multi_select and self.desktop_mode == "group"
        self.multi_top_label.text = "已选 %d 项" % len(self.selected_packages)
        # 必须先挂顶部条：children 是倒序，index=1 插在 content 之前，视觉上位于 tabs 和内容之间
        top_in_tree = self.multi_top in self.children
        if show and not top_in_tree:
            self.add_widget(self.multi_top, index=1)
        elif not show and top_in_tree:
            self.remove_widget(self.multi_top)
        # 再挂底部栏：默认插到 children 开头，视觉上排最后
        in_tree = self.multi_bar in self.children
        if show and not in_tree:
            self.add_widget(self.multi_bar)
        elif not show and in_tree:
            self.remove_widget(self.multi_bar)

    def _toggle_multi(self):
        if self.multi_select:
            self._exit_multi()
        else:
            self._enter_multi()

    def _sync_multi_tiles(self):
        """进出多选：切所有缓存页格子的勾选圈和按钮文字，不重建页面（图标不闪回字母）。
        必须遍历所有 _pages，不只是当前可见页——否则切到别的缓存页时圈还残留。"""
        seen = set()
        for page in self._pages.values():
            def walk(w):
                if isinstance(w, AppTile) and id(w) not in seen:
                    seen.add(id(w))
                    w.set_multi(self.multi_select, w.app["package"] in self.selected_packages)
                for c in w.children:
                    walk(c)
            walk(page)
        # 当前正在显示、但还没进缓存的页（首次构建延迟中）也要同步
        for tile in self._visible_tiles:
            if id(tile) not in seen:
                seen.add(id(tile))
                tile.set_multi(self.multi_select, tile.app["package"] in self.selected_packages)
        btn = getattr(self, "_multi_btn", None)
        if btn is not None:
            btn.text = "退出多选" if self.multi_select else "多选"
            btn.background_color = RED if self.multi_select else ACCENT

    def _enter_multi(self):
        if self.desktop_mode != "group":
            return
        self.multi_select = True
        self._update_multi_bar()
        self._sync_multi_tiles()

    def _exit_multi(self):
        self.multi_select = False
        self.selected_packages.clear()
        self._update_multi_bar()
        self._sync_multi_tiles()

    def _toggle_app_selected(self, app):
        pkg = app["package"]
        if pkg in self.selected_packages:
            self.selected_packages.discard(pkg)
        else:
            self.selected_packages.add(pkg)
        selected = pkg in self.selected_packages
        self._update_multi_bar()
        # 只改看得见的格子，不重建整页；切换子标签的已选状态由 selected_packages 记住
        for tile in self._visible_tiles:
            if tile.app["package"] == pkg:
                tile.set_selected(selected)

    def _batch_join(self):
        if not self.selected_packages:
            self._popup("先点几个 App 选中，再点「加入文件夹」")
            return
        self._move_apps_dialog(list(self.selected_packages), after=self._exit_multi)

    def _move_apps_dialog(self, packages, after=None):
        """把一批 App 移到一个文件夹；直接覆盖旧归属（一个 App 只在一个文件夹）。"""
        folders = list(self.groups_data["groups"])
        content = DialogBox(spacing=dp(6), padding=dp(10))
        popup = AppPopup(title="加入哪个文件夹", content=content, size_hint=(0.78, 0.62))

        def choose(gname):
            groups.move_apps(self.groups_data, packages, gname)
            popup.dismiss()
            if after:
                after()
            else:
                self._invalidate()
                self._popup("已把 %d 个 App 移到「%s」" % (len(packages), gname))

        if not folders:
            content.add_widget(wrap_label("还没有文件夹，先去「文件夹管理」新建一个吧。", 13, SUB))
        for gname in folders:
            b = ui_button(gname, 40, kind="light")
            b.bind(on_release=lambda *a, g=gname: choose(g))
            content.add_widget(b)
        b = ui_button("新建文件夹…", 40, kind="primary")
        b.bind(on_release=lambda *a: (popup.dismiss(), self._new_folder_for(packages, after)))
        content.add_widget(b)
        b = ui_button("取消", 38, kind="light")
        b.bind(on_release=lambda *a: popup.dismiss())
        content.add_widget(b)
        popup.open()

    def _new_folder_for(self, packages, after=None):
        ti = ui_input(hint_text="输入文件夹名称，比如「出差用」", size_hint_y=None, height=dp(44))
        content = DialogBox(spacing=dp(6), padding=dp(10))
        content.add_widget(ti)
        popup = AppPopup(title="新建文件夹", content=content, size_hint=(0.8, 0.34))

        def confirm(*a):
            name = groups.add_group(self.groups_data, ti.text)
            popup.dismiss()
            if name:
                groups.move_apps(self.groups_data, packages, name)
                if after:
                    after()
                else:
                    self._invalidate()
                    self._popup("已新建「%s」并放入 %d 个 App" % (name, len(packages)))

        b = ui_button("创建并放入", 42, kind="primary")
        b.bind(on_release=confirm)
        content.add_widget(b)
        popup.open()

    def _manage_folders(self):
        content = DialogBox(spacing=dp(6), padding=dp(10))
        popup = AppPopup(title="文件夹管理", content=content, size_hint=(0.82, 0.72))

        for gname in list(self.groups_data["groups"]):
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(40), spacing=dp(6))
            row.add_widget(Label(text=gname, color=TEXT, font_size=dp(13), halign="left",
                                 valign="middle", text_size=(dp(120), None)))
            rb = ui_button("重命名", 34, kind="light", font_size=dp(11),
                           size_hint=(None, None), size=(dp(64), dp(34)))
            rb.bind(on_release=lambda *a, g=gname: (popup.dismiss(), self._rename_folder(g)))
            db = ui_button("删除", 34, kind="danger", font_size=dp(11),
                           size_hint=(None, None), size=(dp(52), dp(34)))
            db.bind(on_release=lambda *a, g=gname: (popup.dismiss(), self._delete_folder(g)))
            row.add_widget(rb)
            row.add_widget(db)
            content.add_widget(row)

        ti = ui_input(hint_text="新文件夹名称", size_hint_y=None, height=dp(42))
        content.add_widget(ti)

        def add_folder(*a):
            name = groups.add_group(self.groups_data, ti.text)
            popup.dismiss()
            self._invalidate()
            if name:
                self._manage_folders()

        add = ui_button("新建文件夹", 42, kind="primary")
        add.bind(on_release=add_folder)
        content.add_widget(add)
        close = ui_button("关闭", 40, kind="light")
        close.bind(on_release=lambda *a: popup.dismiss())
        content.add_widget(close)
        popup.open()

    def _rename_folder(self, old):
        ti = ui_input(text=old, size_hint_y=None, height=dp(44))
        content = DialogBox(spacing=dp(6), padding=dp(10))
        content.add_widget(ti)
        popup = AppPopup(title="重命名文件夹", content=content, size_hint=(0.8, 0.34))

        def confirm(*a):
            new = groups.rename_group(self.groups_data, old, ti.text)
            popup.dismiss()
            self._invalidate()
            if not new:
                self._popup("改名失败：名字空了，或者已经有同名文件夹")
            self._manage_folders()

        b = ui_button("确定", 42, kind="primary")
        b.bind(on_release=confirm)
        content.add_widget(b)
        popup.open()

    def _delete_folder(self, name):
        content = DialogBox(spacing=dp(6), padding=dp(10))
        content.add_widget(wrap_label(
            "确定删除「%s」吗？里面的 App 会回到「未分组」，不会卸载。" % name, 13, TEXT))
        popup = AppPopup(title="删除文件夹", content=content, size_hint=(0.8, 0.32))

        def confirm(*a):
            groups.remove_group(self.groups_data, name)
            popup.dismiss()
            self._invalidate()
            self._manage_folders()

        yes = ui_button("确定删除", 42, kind="danger")
        yes.bind(on_release=confirm)
        content.add_widget(yes)
        no = ui_button("取消", 40, kind="light")
        no.bind(on_release=lambda *a: popup.dismiss())
        content.add_widget(no)
        popup.open()

    # ----- 清理建议 -----
    def _cleanup_page(self):
        scroll = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation="vertical", padding=[dp(16), dp(8), dp(16), dp(24)],
                        spacing=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        search = ui_input(text=self.search_text, hint_text="搜索应用名 / 包名，直接找到要清理的应用",
                          font_size=dp(13), size_hint_y=None, height=dp(44),
                          padding=[dp(10), dp(10), dp(10), dp(10)])
        search.bind(text=self._on_search)
        box.add_widget(search)

        bar = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(4))
        self._clean_buttons = {}
        for name, mode in (("名称", "name"), ("容量", "size"), ("多久没用", "usage")):
            b = TabButton(name, active=(self.clean_mode == mode), size=dp(12))
            b.bind(on_release=lambda *a, m=mode: self._set_clean_mode(m))
            self._clean_buttons[mode] = b
            bar.add_widget(b)
        refresh = ui_button("刷新数据", 32, kind="primary", font_size=dp(12),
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
            card.add_widget(CleanupRow(app, subtitle, self._uninstall_pkg))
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
        AppPopup(title="电脑预览", content=Label(text=text, color=TEXT),
                 size_hint=(0.82, 0.28)).open()

    def _jump(self, fn, package, text, preview_text, diag=False):
        rec = None
        if diag:
            rec = {"time": time.strftime("%H:%M:%S"), "pkg": package,
                   "called": False, "error": "", "overlay_removed": False}
            self.diag_log.append(rec)
            self.diag_log[:] = self.diag_log[-10:]   # 只留最近 10 条
        if not self._is_android():
            if diag:
                rec["error"] = "电脑预览：未调用系统卸载"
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
                if rec is not None:
                    rec["called"] = True
                result = fn(package)
                if rec is not None and result:
                    rec["detail"] = result
            except Exception as e:
                if rec is not None:
                    rec["error"] = repr(e)
                save_crash(traceback.format_exc())

            def remove(dt2):
                if overlay in Window.children:
                    Window.remove_widget(overlay)
                if overlay is self._jump_overlay:
                    self._jump_overlay = None
                self._jump_remove_evt = None
                if rec is not None:
                    rec["overlay_removed"] = True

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
                   "正在打开应用详情…", "手机上会跳到应用详情页，在里面点「卸载」", diag=True)

    def _go_settings(self, app):
        self._settings_pkg(app["package"])

    def _go_uninstall(self, app):
        self._uninstall_pkg(app["package"])

    # ----- 去卸载诊断 -----
    def _show_diag(self):
        if not self.diag_log:
            text = "还没有「去卸载」记录。点几次去卸载后，这里会显示诊断。"
        else:
            lines = ["最近 %d 条去卸载诊断：" % len(self.diag_log), ""]
            for r in self.diag_log:
                lines.append("%s  %s" % (r["time"], r["pkg"]))
                lines.append("  调用系统卸载=%s  报错=%s" %
                             ("是" if r["called"] else "否", r["error"] or "无"))
                lines.append("  加载提示已清=%s" % ("是" if r["overlay_removed"] else "否"))
                if r.get("detail"):
                    lines.append("  系统响应：%s" % r["detail"])
            text = "\n".join(lines)

        content = DialogBox(spacing=dp(6), padding=dp(10))
        sv = ScrollView()
        sv.add_widget(wrap_label(text, 12, TEXT))
        content.add_widget(sv)
        popup = AppPopup(title="诊断", content=content, size_hint=(0.88, 0.72))
        b = ui_button("关闭", 42, kind="primary")
        b.bind(on_release=lambda *a: popup.dismiss())
        content.add_widget(b)
        popup.open()

    def _show_diag_card(self, rec):
        """点去卸载 2 秒后浮出的小卡，方便手机当场截图。"""
        layer = FloatLayout()
        card = RoundCard(orientation="vertical", spacing=dp(4),
                         padding=[dp(12), dp(10), dp(12), dp(10)],
                         size_hint=(None, None), size=(dp(268), dp(140)))
        card.pos_hint = {"center_x": 0.5, "top": 0.92}
        summary = ("去卸载诊断 %s\n%s\n"
                   "调用=%s  报错=%s\n加载提示已清=%s\n%s" %
                   (rec["time"], rec["pkg"],
                    "是" if rec["called"] else "否", rec["error"] or "无",
                    "是" if rec["overlay_removed"] else "否",
                    ("系统响应：" + rec["detail"]) if rec.get("detail") else ""))
        label = Label(text=summary, color=TEXT, font_size=dp(11),
                      halign="left", valign="top")
        label.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
        card.add_widget(label)
        layer.add_widget(card)
        Window.add_widget(layer)

        def remove(dt):
            if layer in Window.children:
                Window.remove_widget(layer)
        Clock.schedule_once(remove, 4.0)

    # ----- 长按菜单 -----
    def _long_menu(self, app):
        items = [("打开应用", lambda: self._open_app(app))]

        if self.desktop_mode == "group":
            if self.multi_select:
                items.append(("退出多选", lambda: self._exit_multi()))
            else:
                items.append(("进入多选", lambda: self._enter_multi()))
            if self.group_subtab == "grouped":
                items.append(("移到其他文件夹", lambda: self._move_apps_dialog([app["package"]])))
                items.append(("移出分组（回未分组）", lambda: self._remove_one_from_group(app)))
            else:
                items.append(("加入文件夹", lambda: self._move_apps_dialog([app["package"]])))
        else:
            items.append(("选分组", lambda: self._move_apps_dialog([app["package"]])))

        items.append(("去卸载", lambda: self._uninstall_pkg(app["package"])))

        # 标题和按钮都放进同一个内容容器（不用 AppPopup 的 head，避免层级遮挡）。
        # 高度按内容自适应，底部不留大片空白。
        btn_h = 44
        gap = 8
        title_h = 30
        line_h = 2
        content_h = dp(28 + title_h + line_h + gap * 2 + len(items) * btn_h + (len(items) - 1) * gap)
        content = BoxLayout(orientation="vertical", spacing=dp(gap))

        popup = AppPopup(title="", no_head=True, content=content,
                         size_hint=(0.78, None), height=content_h)

        # 标题用 ui_button（light 样式）做，和普通按钮同样的绘制方式，保证能显示。
        # 第一个 add → 排最上面；不绑定回调 → 点了没反应。
        title_btn = ui_button(app["name"], title_h, kind="light", font_size=dp(16))
        content.add_widget(title_btn)
        # 蓝色分隔线
        underline = Widget(size_hint_y=None, height=dp(line_h))
        with underline.canvas:
            Color(*ACCENT)
            self._menu_line = Rectangle()
        underline.bind(size=lambda w, v: setattr(self._menu_line, "size", v),
                       pos=lambda w, v: setattr(self._menu_line, "pos", v))
        content.add_widget(underline)

        for label, action in items:
            kind = "danger" if label == "去卸载" else "light"
            b = ui_button(label, btn_h, kind=kind)
            b.bind(on_release=lambda *a, f=action: (popup.dismiss(), f()))
            content.add_widget(b)
        popup.open()

    def _remove_one_from_group(self, app):
        groups.move_apps(self.groups_data, [app["package"]], None)
        self._invalidate()
        self._popup("已把「%s」移回未分组" % app["name"])

    def _choose_group(self, app):
        content = DialogBox(spacing=dp(6), padding=dp(10))
        popup = AppPopup(title="放进哪个分组", content=content, size_hint=(0.78, 0.62))
        for gname in self.groups_data["groups"] + ["取消分组", "新建分组…"]:
            b = ui_button(gname, 40, kind="light")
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
        ti = ui_input(hint_text="输入新分组名，比如「出差用」", size_hint_y=None, height=dp(44))
        content = DialogBox(spacing=dp(6), padding=dp(10))
        content.add_widget(ti)
        popup = AppPopup(title="新建分组", content=content, size_hint=(0.8, 0.34))

        def confirm(*a):
            name = groups.add_group(self.groups_data, ti.text)
            popup.dismiss()
            if name:
                groups.set_group(self.groups_data, app["package"], name)
                self._invalidate()

        b = ui_button("创建并放入", 42, kind="primary")
        b.bind(on_release=confirm)
        content.add_widget(b)
        popup.open()

    # ----- 一键整理（先停用，代码保留注释，确认要恢复时去掉注释） -----
    # def _one_key_organize(self):
    #     lines = ["桌面管家 · 整理清单", "（照着这份清单，在手机桌面上手动把应用拖进对应文件夹）", ""]
    #     for title, items in cleanup.group_by_category(self.apps):
    #         lines.append("【%s】%s" % (title, "、".join(a["name"] for a in items)))
    #     for gname in self.groups_data["groups"]:
    #         picked = [a for a in self.apps if groups.group_of(self.groups_data, a["package"]) == gname]
    #         if picked:
    #             lines.append("【自定义：%s】%s" % (gname, "、".join(a["name"] for a in picked)))
    #     text = "\n".join(lines)
    #
    #     content = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10))
    #     with content.canvas.before:
    #         Color(*CARD)
    #         self._organize_bg = Rectangle(pos=content.pos, size=content.size)
    #     content.bind(pos=lambda w, v: setattr(self._organize_bg, "pos", v),
    #                  size=lambda w, v: setattr(self._organize_bg, "size", v))
    #     popup = Popup(title="一键整理清单", content=content, size_hint=(0.9, 0.82))
    #     intro = ("这是给你照着整理手机桌面的清单，不会自动改动系统桌面。\n"
    #              "安卓不允许第三方 App 直接移动桌面图标：请在桌面上建文件夹，把下面同一行的应用拖进去。")
    #     content.add_widget(wrap_label(intro, 13, SUB))
    #     sv = ScrollView()
    #     sv.add_widget(wrap_label(text, 14, TEXT))
    #     content.add_widget(sv)
    #     b = Button(text="复制清单到剪贴板", font_size=dp(14), size_hint_y=None, height=dp(44))
    #
    #     def do_copy(*a):
    #         try:
    #             Clipboard.copy(text)
    #             b.text = "已复制，去微信/备忘录粘贴吧"
    #         except Exception:
    #             b.text = "复制失败，可直接截图清单"
    #
    #     b.bind(on_release=do_copy)
    #     content.add_widget(b)
    #     popup.open()


class DesktopKeeperApp(App):
    title = "桌面管家"

    def build(self):
        load_theme()  # 读上次的主题（默认浅色）
        Window.clearcolor = BG
        # 用一个容器包住主页，切主题时替换里面的 HomeScreen（保留状态）
        self.root_holder = BoxLayout(orientation="vertical")
        try:
            self.root_holder.add_widget(HomeScreen())
        except Exception:
            tb = traceback.format_exc()
            save_crash(tb)
            self.root_holder.add_widget(CrashScreen(tb))
        return self.root_holder

    def on_start(self):
        if os.environ.get("DESKTOP_KEEPER_SNAP") == "1":
            self._snap_ready = False
            Clock.schedule_once(self._snap, 2.0)

    def _snap(self, dt):
        # 开发截图用：先按环境变量摆好界面，再截图退出。
        # 不设 DESKTOP_KEEPER_SNAP_SETUP 时就是普通截图，不影响正常使用。
        if not getattr(self, "_snap_ready", False):
            self._snap_ready = True
            self._snap_setup()
            Clock.schedule_once(self._snap, 0.6)
            return
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview.png")
        Window.screenshot(name=out)
        self.stop()

    def _snap_setup(self):
        """摆截图场景：dark（深色）/ multi（多选）/ scroll（滚到底），可组合。"""
        setup = os.environ.get("DESKTOP_KEEPER_SNAP_SETUP", "")
        if not setup:
            return
        root = getattr(self, "root_holder", None)
        if root is None:
            return

        def find_home():
            return next((w for w in root.children if isinstance(w, HomeScreen)), None)

        home = find_home()
        if home is None:
            return
        if "dark" in setup and THEME != "dark":
            home._toggle_theme()          # 切主题会重建根界面，旧 home 作废
            home = find_home()
        elif "light" in setup and THEME != "light":
            home._toggle_theme()
            home = find_home()
        if home is None:
            return
        if "multi" in setup:
            home.desktop_mode = "group"
            home.multi_select = True
            home.selected_packages = {a["package"] for a in home.apps[:3]}
            home._pages.clear()
            home.switch("desktop")
            home._update_multi_bar()
        if "switchtab" in setup:
            # 复现 bug：进多选选几个 → 切到按频率 → 再切回自定义分组，检查圈是否残留
            home.desktop_mode = "group"
            home._pages.clear()
            home.switch("desktop")
            home._enter_multi()
            for a in home.apps[:3]:
                home._toggle_app_selected(a)
            home._set_desktop_mode("usage")      # 切走：应自动退出多选
            home._set_group_subtab("ungrouped")
            home._set_desktop_mode("group")      # 切回
            # 统计所有缓存页里还挂着的勾选圈
            leftover = 0
            for page in home._pages.values():
                def walk(w):
                    nonlocal leftover
                    if getattr(w, "_badge", None) is not None:
                        leftover += 1
                    for c in w.children:
                        walk(c)
                walk(page)
            sys.stderr.write("SNAP_CHECK leftover_badges=%d multi_select=%s\n"
                             % (leftover, home.multi_select))
            # 再单独验证：重进多选 → 点退出按钮，所有页圈都应清空
            home._set_desktop_mode("type")
            home._set_desktop_mode("group")
            home._enter_multi()
            for a in home.apps[:5]:
                home._toggle_app_selected(a)
            home._exit_multi()
            leftover2 = 0
            for page in home._pages.values():
                def walk2(w):
                    nonlocal leftover2
                    if getattr(w, "_badge", None) is not None:
                        leftover2 += 1
                    for c in w.children:
                        walk2(c)
                walk2(page)
            sys.stderr.write("SNAP_CHECK exit_button_leftover=%d multi_select=%s\n"
                             % (leftover2, home.multi_select))
        if "scroll" in setup:
            def find_scroll(w):
                if isinstance(w, ScrollView):
                    return w
                for c in getattr(w, "children", []):
                    got = find_scroll(c)
                    if got is not None:
                        return got
                return None
            sv = find_scroll(home.content)
            if sv is not None:
                sv.scroll_y = 0


if __name__ == "__main__":
    try:
        DesktopKeeperApp().run()
    except Exception:
        tb = traceback.format_exc()
        save_crash(tb)
        sys.stderr.write(tb)
