# 安卓安装包与内容更新

[下载 Materials-Review-1.1.0.apk](https://github.com/Lagom233/XJTU-gongcai/releases/download/v1.1.0/Materials-Review-1.1.0.apk)

安装后可离线查看全八章资料。已有 1.0.0 的用户可覆盖安装 1.1.0，无需先卸载。

## 在应用内更新

1. 联网后点击右上角「更新」。
2. 点击「检查并下载」，从本仓库 main 分支读取复习内容。
3. 下载完成后点击「应用更新」，也可以下次打开时自动使用已下载内容。

应用启动后每隔至少六小时自动检查一次是否有新内容，下载由用户点击触发。更新失败时继续使用已有资料。资料保存到当前设备，断网后仍可阅读；清除应用数据或卸载会删除本地更新与学习进度。

更新范围包括 `index.html` 中的六组学习数据（course、terms、exam-bank、mistake-slides、kp-supplements、kb-data），以及 `figures/` 配图。保留这些数据块的结构即可发布新资料。正文和图片按同一 Git 提交读取，校验文件长度和 Git blob SHA-1 后统一保存，只下载变化的图片。

页面布局、交互程序和 Android 功能的改动需要发布新的 APK。内容更新不会替换这些程序。GitHub 无法连接时，可稍后重试。

## 本地构建与检查

在 Windows 上安装 Python、Node.js，然后从仓库根目录运行：

```powershell
python -m pip install cryptography
python android/build_apk.py
python android/verify_apk.py
node android/check_github_update.cjs
```

构建器从仓库的 `index.html`、`offline-assets.json`、`figures/` 和 `icons/` 生成离线安装包，无需 Android SDK。当前最低系统为 Android 8.0。

首次构建会生成本机 Windows DPAPI 加密的签名密钥。正式版本须继续使用原签名身份；其他电脑新生成的密钥无法覆盖官方 APK。本目录忽略签名文件和生成的 APK，签名密钥应单独妥善保管。

已验证 APK v2 签名、资源、DEX 结构、内容一致性、增量图片下载和校验失败拒绝逻辑。已在 Chromium 测试下载、应用、重载恢复和断网保留内容；尚未在安卓真机上实测安装和启动。
