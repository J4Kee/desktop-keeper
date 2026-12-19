# -*- coding: utf-8 -*-
"""桌面管家：分类规则（纯 Python，不依赖 Kivy，电脑上就能跑）

作用：给一个 App 的名字和包名，判断它属于哪个分类。

规则很简单：
1. 每个分类下面有一串关键词，App 的名字或包名里出现关键词，就算命中这个分类。
2. 一个 App 可能命中多个关键词（比如「企业微信」既命中「企业微信」又命中「微信」），
   这时候**最长的那一个关键词说了算** —— 「企业微信」4 个字比「微信」2 个字长，
   所以归到「学习办公」，而不是「社交」。
3. 一个关键词都没命中，就归到「其他」。
"""

# 分类顺序 = App 里文件夹的显示顺序
CATEGORY_ORDER = ["社交", "购物", "视频娱乐", "游戏", "学习办公", "金融", "出行", "工具", "其他"]

# 每个分类的关键词。英文不区分大小写（代码里会统一转小写再比）。
# 包名（比如 com.tencent.mm）也放进来，因为有些 App 名字是英文或缩写，靠包名更准。
KEYWORDS = {
    "社交": [
        "微信", "wechat", "com.tencent.mm",
        "qq", "mobileqq",
        "微博", "weibo", "telegram", "whatsapp", "instagram",
        "陌陌", "momo", "soul", "探探", "tantan",
        "知乎", "zhihu", "贴吧", "tieba", "豆瓣", "douban", "脉脉",
        "linkedin", "领英", "discord", "twitter",
    ],
    "购物": [
        "淘宝", "taobao", "天猫", "tmall",
        "京东", "jingdong", "jd.com",
        "拼多多", "pinduoduo", "xunmeng",
        "唯品会", "vipshop", "闲鱼", "goofish", "得物", "dewu",
        "小红书", "xingin", "亚马逊", "amazon", "1688", "阿里巴巴",
        "shopee", "美团", "饿了么", "ele.me", "盒马", "freshippo", "叮咚买菜",
    ],
    "视频娱乐": [
        "抖音", "douyin", "aweme", "快手", "kuaishou", "gifmaker",
        "哔哩哔哩", "bilibili", "bili", "爱奇艺", "iqiyi",
        "腾讯视频", "qqlive", "优酷", "youku", "芒果", "mgtv", "西瓜视频",
        "网易云音乐", "cloudmusic", "qq音乐", "qqmusic", "酷狗", "kugou", "酷我", "kuwo",
        "喜马拉雅", "ximalaya", "虎牙", "huya", "斗鱼", "douyu",
        "youtube", "netflix", "腾讯动漫",
    ],
    "游戏": [
        "王者荣耀", "sgame", "和平精英", "原神", "yuanshen", "genshin",
        "崩坏", "蛋仔", "金铲铲", "英雄联盟", "穿越火线",
        "光遇", "第五人格", "迷你世界", "开心消消乐",
        "游戏", "game", "4399", "mihoyo", "tmgp",
    ],
    "学习办公": [
        "钉钉", "dingtalk", "企业微信", "wework", "飞书", "feishu", "lark",
        "wps", "腾讯文档", "docs.qq", "金山文档", "kdocs",
        "百度网盘", "baidunetdisk", "学习通", "xuexitong", "百词斩",
        "有道", "youdao", "网易公开课", "中国大学", "mooc", "作业帮", "猿辅导",
        "notion", "obsidian", "微信读书", "weread", "得到", "dedao",
        "印象笔记", "evernote", "石墨", "shimo", "腾讯会议", "wemeet", "zoom",
        "学习强国", "雨课堂", "邮箱", "outlook",
    ],
    "金融": [
        "支付宝", "alipay", "云闪付", "unionpay",
        "工商银行", "icbc", "建设银行", "农业银行", "中国银行", "交通银行", "bankcomm",
        "招商银行", "邮储银行", "psbc", "数字人民币", "ecny",
        "东方财富", "eastmoney", "同花顺", "10jqka", "雪球", "xueqiu", "大智慧",
        "平安", "pingan", "掌上生活", "买单吧", "京东金融", "jdjr", "度小满",
    ],
    "出行": [
        "高德地图", "amap", "autonavi", "百度地图", "baidumap", "腾讯地图",
        "滴滴", "didi", "哈啰", "铁路12306", "12306", "携程", "ctrip",
        "去哪儿", "qunar", "飞猪", "fliggy", "同程", "航旅纵横", "umetrip",
        "嘀嗒", "曹操出行", "t3出行", "美团打车", "花小猪", "青桔",
    ],
    "工具": [
        "设置", "settings", "计算器", "calculator", "日历", "calendar",
        "时钟", "clock", "天气", "weather", "相机", "camera", "相册", "gallery",
        "文件管理", "filemanager", "手机管家", "管家", "录音", "recorder",
        "指南针", "compass", "翻译", "translate", "扫描", "scanner",
        "输入法", "inputmethod", "浏览器", "browser", "chrome", "edge", "firefox",
        "夸克", "quark", "uc浏览器", "便签", "备忘录", "notes", "笔记",
        "应用市场", "appmarket", "主题", "安全中心",
    ],
    "其他": [],
}


def classify(app_name, package_name=""):
    """返回这个 App 属于哪个分类（字符串）。

    app_name     App 的名字，比如 "微信"
    package_name  App 的包名，比如 "com.tencent.mm"（没有就传空字符串）
    """
    # 把名字和包名拼在一起，统一转成小写，这样英文关键词不区分大小写
    text = (app_name + " " + package_name).lower()

    best_category = "其他"   # 目前最匹配的分类
    best_length = 0          # 目前命中的最长关键词有多长

    for category, words in KEYWORDS.items():
        for word in words:
            if word.lower() in text and len(word) > best_length:
                best_category = category
                best_length = len(word)

    return best_category
