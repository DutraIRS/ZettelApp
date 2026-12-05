# 入门

## 安装

ZettelApp 可在 **Windows 10(21H2 或更高版本)、Windows 11(64 位)以及较新的 64 位 Linux 桌面**上运行。请从[最新版本](https://github.com/DutraIRS/ZettelApp/releases/latest)下载:

### Windows

| 下载 | 适用情况 |
|---|---|
| [Microsoft Store](https://apps.microsoft.com/detail/9PB0HCDXF63D) | 最简单的方式：从应用商店安装，自动更新，不会出现 SmartScreen 警告。 |
| `ZettelApp-Setup.exe` | 你想要常规安装:带有开始菜单条目、位于 *设置 ▸ 应用* 中的卸载程序,以及可从 Anki 打开笔记的 `zettelapp://` 链接。无需管理员权限:仅为你的账户安装。 |
| `ZettelApp-Portable.zip` | 你无法安装软件,或者想从 U 盘运行。解压到任意位置并运行 `ZettelApp.exe`。 |

安装程序会询问使用哪种语言,并建议你的 Windows 显示语言。安装程序和应用均已翻译成 11 种语言;可在*选项*中更改应用的语言。

每个版本都附有 SHA-256 校验和(`SHA256SUMS.txt`)。要在 PowerShell 中校验下载的文件:

```powershell
Get-FileHash .\ZettelApp-Setup.exe -Algorithm SHA256
```

### Linux

| 下载 | 适用场景 |
|---|---|
| `ZettelApp-Linux-amd64.deb` | Debian、Ubuntu、Mint 或其他基于 `.deb` 的发行版。使用 `sudo apt install ./ZettelApp-Linux-amd64.deb` 安装,或在软件中心中打开。 |
| `ZettelApp-Linux-x86_64.tar.gz` | 其他发行版,或无需安装:解压到任意位置并运行 `ZettelApp/zettelapp`。 |
| `ZettelApp-Linux-x86_64.flatpak` | 如果你使用 Flatpak:`flatpak install --user ./ZettelApp-Linux-x86_64.flatpak`(运行时从 Flathub 获取)。 |
| `zettelapp` (Snap) | 从 Snap Store 安装:`sudo snap install zettelapp`。 |

两者都内置 Python 和 Qt;需要 64 位桌面环境(X11 或 Wayland — GNOME、KDE 等)及其标准图形库。要在终端中校验下载:

```bash
sha256sum ZettelApp-Linux-amd64.deb
```

API 密钥存储在 Secret Service(GNOME Keyring 或 KWallet)中;没有密钥环时仅保存在内存中。Anki 卡片中的 `zettelapp://` 链接在使用 `.deb` 时开箱即可打开笔记;其他安装方式请在*选项 ▸ 桌面集成*中设置处理程序。

### “Windows 已保护你的电脑”

构建版本目前尚未进行代码签名,因此 Microsoft Defender SmartScreen 可能会在你第一次运行安装程序时发出警告。如果你是从官方发布页面下载的,并且校验和一致,请选择**更多信息 ▸ 仍要运行**。代码签名已列入[路线图](https://github.com/DutraIRS/ZettelApp/blob/main/ROADMAP.md)。

## 你的第一个库

**库**是存放你笔记的文件夹:一个数据库文件(`zettel.db`)和一个存放图片的 `assets` 文件夹。首次启动时,ZettelApp 会在 **Documents\ZettelApp** 中创建一个库,其中有十一条相互链接的入门笔记。*欢迎使用 ZettelApp* 这条笔记会带你了解链接、标签、图片、思维导图、闪卡以及应用的其余部分。一个可选的十分钟探险,则通过真实操作提供同样的导览。通过*文件 ▸ 新建库…*或*文件 ▸ 打开库…*创建的新库会得到同样的入门材料,因此你可以在其他位置工作,例如 OneDrive 文件夹。*文件 ▸ 最近打开*会列出你最近使用的库。

笔记会在你输入时自动保存。这里没有“保存”按钮。

## 窗口导览

![“笔记”页面](../website/assets/screenshots/notes-light.png)

左侧的**导航栏**用于在各页面之间切换(Ctrl+1 到 Ctrl+6):

- **笔记**:笔记列表、编辑器和侧边栏。
  - *列表*提供搜索(也支持 `tag:name` 筛选)、标签筛选、排序和回收站。
  - *编辑器*包含标题、标签、可选的来源链接,以及用于**笔记**(Markdown,有编辑、分屏和预览模式)、其**思维导图**和其**闪卡**的标签页。
  - *侧边栏*显示**链接建议**、该笔记的**链接**及其**反向链接**。
- **图谱**:以 2D 或 3D 网络呈现你的笔记,可按标签或主题聚类着色。
- **Insights**:关于你的库的统计和图表。
- **复习**:间隔重复复习、测验和 Anki。
- **提问**:使用你选择的 AI 服务商询问关于你笔记的问题(可选)。
- **活动**:你的库中发生了哪些更改、由谁更改(你、AI 助手、另一台设备、一次导入),并提供*撤销此批次…*。助手提议的更改会在这里等待你的批准,被同步替换的编辑也是如此(参见 [MCP 服务器](mcp-server.md))。

**选项**(导航栏底部,或*工具 ▸ 选项…*,Ctrl+,)包含各项偏好设置:主题、编辑器文字大小、链接建议、链接类型、AI、MCP 服务器、Anki、Zotero、桌面集成和备份。

应用会跟随系统的**浅色/深色**设置和**强调色**。你可以在*视图 ▸ 主题*中强制指定主题。

在应用打开时更改强调色,应用会立即跟随。

*纯黑 (OLED)* 是以纯黑为背景的深色主题,适合 OLED 屏幕。在*选项 ▸ 常规*中,你可以自选**主色**(按钮和其他强调元素)、**辅助色**(链接)、**高亮色**(选中的文字和查找结果)和**文字颜色**;*使用主题颜色*可恢复原来的颜色。

## 更新

启动约四秒后,ZettelApp 会向 `https://dutrairs.github.io/ZettelApp/version.json` 发出一次 HTTPS 请求,以获知最新版本。它不会发送其他任何内容(只有一个 `ZettelApp/<version>` 用户代理),如果请求失败,你也不会看到任何提示。当存在更新的版本时,右下角会出现一个小通知,每个版本最多出现一次。它从不抢占焦点。**下载**会在浏览器中打开发布页面,**✕** 关闭通知,**不检查更新**则关闭检查功能。你可以在*工具 ▸ 选项 ▸ 常规 ▸ ZettelApp 启动时检查更新*中重新开启。ZettelApp 绝不会自行安装任何内容。

## 卸载

在 Windows 上,使用 *Windows 设置 ▸ 应用 ▸ 已安装的应用 ▸ ZettelApp ▸ 卸载*。在 Linux 上,使用 `sudo apt remove zettelapp` 移除软件包,或在软件中心中卸载;除非你自行删除,否则你的笔记和 `~/.config/ZettelApp` 中的设置会保留。确认后,会出现一个对话框,其中有一个未勾选的**同时删除我的 ZettelApp 设置和数据**选项。它会删除你的设置、已保存的 API 密钥、日志、缓存和自动备份(`%LOCALAPPDATA%\ZettelApp`),**以及你的所有笔记**(你各个库的数据库和附件)。保持未勾选即可保留你的笔记。对于便携版,删除它的文件夹即可。

## 下一步

- 在[笔记与链接](notes-and-links.md)中学习笔记语法。
- 了解[链接建议](link-suggestions.md)的工作原理。
- 随时按 **F1** 打开本文档,或参见[键盘快捷键](keyboard-shortcuts.md)。
