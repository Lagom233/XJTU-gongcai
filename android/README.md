# 材料研习册 Android

离线 WebView 应用，最低 Android 8.0。

应用启动时会从 `https://lagom233.github.io/XJTU-gongcai/app-update.json` 检查内容版本。每六小时检查一次；发现更新后自动下载网页数据和变化的配图、保存到本机并刷新页面。检查或下载失败时继续使用已保存内容。应用界面中的「更新」按钮仍可手动检查。

更新请求使用与复习网站相同的 GitHub Pages 域名，不再依赖 GitHub API 和 raw 内容域名。内容文件按 Git blob SHA-1 与长度校验。`android/make_update_manifest.py` 根据当前首页、`offline-assets.json` 和 `figures/` 生成发布用 `app-update.json`；同步网页内容后运行此脚本并一并发布。更改程序布局或 Android 功能时，需要构建并发布新 APK。

## 构建

需要 Windows、Python 3 和 `cryptography`：

```powershell
python -m pip install cryptography
python android/build_apk.py
```

构建器从仓库网页、离线图片和图标生成 APK，无需 Android SDK。首次构建会生成本机 DPAPI 加密的签名密钥。升级 APK 必须保留同一签名身份，签名文件应安全备份且不要提交。
