# 桌面管家（Desktop Keeper）

给自己日常用的安卓手机桌面整理 App，用 **Python + Kivy** 写。

## 功能（第一版）

- 自动扫描手机里已装的 App（名称、图标、占用大小、上次使用时间）
- 按类型自动分类（社交 / 购物 / 视频 / 游戏 / 工具 / 学习办公 / 金融 / 出行 / 其他）
- App 内「清爽桌面」页面：按类分组，点图标直接打开对应 App
- 清理建议：列出很久没用的 App 和占空间排行，点一下跳到系统卸载 / 存储页

## 技术栈

- Python 3 + Kivy（用 pyjnius 调安卓接口读已装 App 列表）
- 纯本地规则分类，不联网、不接 AI
- GitHub Actions 云端打包 APK（buildozer）

## 目录

```
main.py            App 入口
buildozer.spec     安卓打包配置
desktopkeeper/     业务代码（扫描、分类、界面）
tests/             单元测试
.github/workflows/ 云端打包流程
```

## 运行

- 电脑上预览：`pip install kivy`，然后 `python main.py`
- 打 APK：推到 GitHub 后由 Actions 自动打包，产物在 Release 里
