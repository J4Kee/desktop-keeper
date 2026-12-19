# -*- coding: utf-8 -*-
"""分类规则的单元测试：跑一遍就知道规则有没有写错。

运行方法（在 output/app 目录下）：
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

# 让测试能找到上一级目录里的 desktopkeeper 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from desktopkeeper.classifier import classify


class TestClassify(unittest.TestCase):
    def test_known_apps(self):
        # 每条是：(App 名字, 包名, 期望的分类)
        cases = [
            ("微信", "com.tencent.mm", "社交"),
            ("企业微信", "com.tencent.wework", "学习办公"),
            ("QQ音乐", "com.tencent.qqmusic", "视频娱乐"),
            ("淘宝", "com.taobao.taobao", "购物"),
            ("拼多多", "com.xunmeng.pinduoduo", "购物"),
            ("小红书", "com.xingin.xhs", "购物"),
            ("抖音", "com.ss.android.ugc.aweme", "视频娱乐"),
            ("哔哩哔哩", "tv.danmaku.bili", "视频娱乐"),
            ("王者荣耀", "com.tencent.tmgp.sgame", "游戏"),
            ("支付宝", "com.eg.android.AlipayGphone", "金融"),
            ("招商银行", "cmb.pb", "金融"),
            ("高德地图", "com.autonavi.minimap", "出行"),
            ("铁路12306", "com.MobileTicket", "出行"),
            ("钉钉", "com.alibaba.android.rimet", "学习办公"),
            ("计算器", "com.android.calculator2", "工具"),
            ("夸克", "com.quark.browser", "工具"),
            ("某个不认识的应用", "com.abc.xyz", "其他"),
            # D27 新补的关键词：荣耀/华为自带 + 常见漏网
            ("华为视频", "com.huawei.hwvideo", "视频娱乐"),
            ("荣耀音乐", "com.hihonor.music", "视频娱乐"),
            ("今日头条", "com.ss.android.article.news", "视频娱乐"),
            ("番茄小说", "com.dragon.read", "视频娱乐"),
            ("荣耀亲选", "com.hihonor.shop", "购物"),
            ("应用锁", "com.huawei.applock", "工具"),
            ("运动健康", "com.huawei.health", "工具"),
            ("浙商银行", "com.czbank", "金融"),
            ("花瓣地图", "com.huawei.maps", "出行"),
            ("搜狗搜索", "com.sogou.search", "工具"),
            ("多邻国", "com.duolingo", "学习办公"),
            ("香肠派对", "com.join.sausage", "游戏"),
        ]
        for name, package, expected in cases:
            with self.subTest(app=name):
                self.assertEqual(classify(name, package), expected)


if __name__ == "__main__":
    unittest.main()
