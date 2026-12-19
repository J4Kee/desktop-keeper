# -*- coding: utf-8 -*-
"""UI 冒烟测试：不启动 Kivy 窗口，只检查关键代码结构。

为什么不做真实界面自动化测试：
    这台电脑没有可用的显示驱动，Kivy 无窗口模式起不来；真机效果靠预览窗口截图确认。
这里防的是「改着改着把某段代码挪丢了」这类低级回归，比如：
    - 勾的对象创建了却没放进画布（代码不报错，但屏幕上看不见）
    - 深色模式缺了某个函数，切换时闪退
    - 标签栏被塞回 ScrollView，下滑就跟着滚走

运行（在 output/app 目录下）：
    python -m unittest discover -s tests -v
"""

import ast
import os
import sys
import unittest

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP_DIR)

with open(os.path.join(APP_DIR, "app_main.py"), encoding="utf-8") as _f:
    SRC = _f.read()
TREE = ast.parse(SRC)


def _class(name):
    return next(n for n in TREE.body
                if isinstance(n, ast.ClassDef) and n.name == name)


def _self_attrs(node):
    """收集一个代码块里所有 self.xxx = ... 的属性名。"""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                        and t.value.id == "self"):
                    out.add(t.attr)
    return out


class TestUISmoke(unittest.TestCase):

    def test_check_mark_drawn_on_canvas(self):
        """对勾必须画在 canvas 里，否则代码不报错但屏幕上看不见。"""
        init = next(n for n in _class("SelectBadge").body
                    if isinstance(n, ast.FunctionDef) and n.name == "__init__")
        in_canvas = set()
        for w in (n for n in ast.walk(init) if isinstance(n, ast.With)):
            in_canvas |= _self_attrs(w)
        self.assertIn("_check_line", in_canvas, "对勾 Line 没放进 canvas")
        self.assertIn("_check_color", in_canvas, "对勾颜色没放进 canvas")

    def test_check_mark_uses_line_not_label(self):
        """勾要用两段线画，不用字符（字符基线会让勾飘出圈）。"""
        self.assertIn("self._check_line = Line(", SRC)
        self.assertIn("self._check_line.points", SRC)
        self.assertNotIn('text="✓"', SRC)

    def test_theme_system_complete(self):
        for token in ("_THEMES = {", "def apply_theme(", "def load_theme(",
                      "def save_theme(", "def _toggle_theme(", "root_holder"):
            self.assertIn(token, SRC)

    def test_theme_button_present(self):
        self.assertIn('"夜间" if THEME == "light" else "日间"', SRC)

    def test_theme_contrast(self):
        """深色/浅色的文字和背景亮度差要够大，否则字会看不清。"""
        themes = {}
        for node in TREE.body:
            if isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "_THEMES" for t in node.targets):
                for key, val in zip(node.value.keys, node.value.values):
                    colors = {kw.arg: ast.literal_eval(kw.value) for kw in val.keywords}
                    themes[ast.literal_eval(key)] = colors
        self.assertIn("light", themes)
        self.assertIn("dark", themes)

        def lum(rgba):
            return sum(rgba[:3]) / 3

        light, dark = themes["light"], themes["dark"]
        self.assertGreater(lum(light["BG"]) - lum(light["TEXT"]), 0.5,
                           "浅色主题文字和背景太接近")
        self.assertGreater(lum(dark["TEXT"]) - lum(dark["BG"]), 0.5,
                           "深色主题文字和背景太接近")
        self.assertGreater(lum(dark["CARD"]) - lum(dark["BG"]), 0.03,
                           "深色主题卡片和背景没区分")

    def test_tab_bar_fixed_outside_scroll(self):
        """下滑 App 列表时标签栏不能跟着滚：bar/subbar 要加在 outer 上。"""
        for token in ('outer = BoxLayout(orientation="vertical")',
                      "outer.add_widget(bar)",
                      "outer.add_widget(subbar)",
                      "scroll.add_widget(box)",
                      "outer.add_widget(scroll)"):
            self.assertIn(token, SRC)

    def test_switching_any_tab_exits_multi(self):
        """切换任何标签都要退出多选：主标签、整理方式、子标签三处都得有退出逻辑。"""
        home = _class("HomeScreen")

        def body(name):
            return next(n for n in home.body
                        if isinstance(n, ast.FunctionDef) and n.name == name)

        # 主标签切到清理页 / 整理方式切离自定义分组：直接清状态
        for fn in ("switch", "_set_desktop_mode"):
            self.assertIn("self.multi_select = False", ast.unparse(body(fn)))
            self.assertIn("self.selected_packages.clear()", ast.unparse(body(fn)))
        # 子标签（未分组/已分组）：调用统一的退出方法
        self.assertIn("self._exit_multi()", ast.unparse(body("_set_group_subtab")))


if __name__ == "__main__":
    unittest.main()
