# 常见问题

### ZettelApp 免费吗？

是的。它免费且开源，依据 [The Unlicense](https://github.com/DutraIRS/ZettelApp/blob/main/LICENSE) 发布到公有领域。可选的 AI 功能使用你自己的 API 密钥，因此由服务商直接向你计费。

### 我该如何支持 ZettelApp？

感谢你的关心！你可以在 [Ko-fi](https://ko-fi.com/dutrairs) 上支持 ZettelApp。发布说明中会向赞助者致谢。报告错误、改进文档以及向他人推荐 ZettelApp 同样很有帮助。

### 它需要联网吗？

不需要。所有功能都可以离线使用。只有在启动时进行一次小小的更新检查（可以关闭）、在**提问**页面提出问题，以及打开链接时，才会用到互联网。参见[隐私与安全](privacy-and-security.md)。

### ZettelApp 会检查更新吗？

会，在启动时检查一次：向项目网站请求一个很小的文件，请求中不包含任何关于你或你的笔记的信息。如果有新版本，右下角会出现通知。在 Windows 上，要等 Microsoft Store 提供新版本后才会出现通知，这可能在发布后几个小时到三个工作日不等。可以通过 *工具 ▸ 选项 ▸ 常规 ▸ ZettelApp 启动时检查更新*，或通知上的**不检查更新**将其关闭。参见[入门](getting-started.md#更新)。

### 状态栏中的 MCP 开关是什么？

它让 Claude Desktop、Claude Code 等 AI 助手通过 [MCP](mcp-server.md) 使用你的笔记。**每次启动 ZettelApp 时它都是关闭的**。开关关闭或 ZettelApp 未运行时，助手无法访问你的笔记。打开开关后，请在 MCP 客户端中重新连接 ZettelApp（或重启客户端）。

### 我可以使用自己电脑上的模型吗？

可以。安装 [Ollama](https://ollama.com) 和一个模型，然后在 *工具 ▸ 选项 ▸ AI 助手* 中选择 **Ollama (local)**：不需要 API 密钥，模型列表会显示你已安装的模型。如果使用其他本地服务器（例如 LM Studio），请选择 **OpenAI**，并把**端点**设置为它的地址，例如 `http://localhost:1234/v1`。参见[使用你自己的 LLM](ai-assistant.md#使用你自己的-llm)。

### 我的笔记在哪里？

在你的库文件夹中，默认位于 **Documents\ZettelApp**：一个 `zettel.db` 数据库和一个 `assets` 文件夹。*文件 ▸ 在文件管理器中显示库* 可以打开它。

### 我可以配合 OneDrive、Dropbox 或 Google Drive 使用吗？

可以。要在多台电脑上使用同一批笔记，请让每台电脑各有一份库的副本，并通过 *工具 ▸ 与同步文件夹同步…* 借助同步文件夹让它们保持同步：参见[在设备之间同步](export-import.md#在设备之间同步)。你也可以把库本身放在同步文件夹中（*文件 ▸ 新建库…*），但在另一台电脑上打开该库之前，必须先在这台电脑上关闭 ZettelApp：两台电脑同时写入同一个数据库可能会产生冲突。

### 如何迁移到另一台电脑？

复制库文件夹，或使用 *文件 ▸ 导出…* ▸ **ZettelApp 归档**，然后在另一台电脑上导入。如果要在两台电脑上继续工作，请复制文件夹并[让它们保持同步](export-import.md#在设备之间同步)：导入的归档会成为一个独立的库。

### 我可以使用我的 Obsidian 库吗？

可以。*文件 ▸ 导入 Markdown 文件夹…* 会导入 Markdown 文件及其 front matter、`#标签`、`[[链接]]` 和图片。你的 Obsidian 文件不会被修改。反过来，也可以导出为 **Markdown 文件**，然后在 Obsidian 中打开该文件夹。

### 为什么会有像 20261027153012 这样的“Zettel” ID？

每条笔记都会根据其创建时间（年、月、日、时、分、秒）获得一个永久 ID。标题可以更改，ID 则不会，因此按 ID 建立的链接永远不会失效。你很少需要看到它们。

### 正文中的链接和侧边面板中的链接有什么区别？

两者都是真正的链接。正文中的 `[[链接]]` 是你写作的一部分，从正文中删除即可移除。通过**添加链接…** 或接受建议添加的链接不在正文中，你可以在侧边的链接面板中更改它们的类型、反转方向或移除它们。

### 为什么建议只显示“18% · 可能”？

这个数字是模型对你会链接这两条笔记的如实估计。在刚建立或笔记稀疏的库中，大多数笔记两两之间互不相关，因此即使是好的建议，起初的数值也不高。最重要的是建议的排序，而且随着你链接和忽略建议，估计会越来越准确。参见[链接建议](link-suggestions.md)。

### 它能在 macOS 或 Linux 上使用吗？

Linux 可以：64 位桌面（X11 或 Wayland）有适用于 Debian、Ubuntu 和 Mint 的 `.deb` 包，以及适用于其他发行版的便携 `.tar.gz`；参见[入门](getting-started.md)。不支持 macOS。

### 有手机应用吗？

有，适用于 Android 8.0 或更高版本，可在 [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp) 获取。它通过共享文件夹或 Wi-Fi 与电脑同步；参见 [Android 版 ZettelApp](android.md)。没有 iPhone 应用。

### 应用提供其他语言吗？

是的。安装程序和应用已翻译成西班牙语、葡萄牙语（巴西）、法语、德语、意大利语、俄语、简体中文、日语、韩语和阿拉伯语。应用默认跟随系统语言，可以在*选项*中更改。没有翻译的文字会显示为英文。

### 如何卸载？我的数据会怎样？

在 Windows 上，使用 *设置 ▸ 应用 ▸ 已安装的应用 ▸ ZettelApp ▸ 卸载*。卸载程序会提供一个默认不勾选的**同时删除我的 ZettelApp 设置和数据**选项，它会删除偏好设置、已保存的 API 密钥、日志、缓存和自动备份，**以及你的所有笔记**（库数据库和附件）。不勾选时，你的笔记会被保留。在 Linux 上，移除软件包即可（`sudo apt remove zettelapp`，或在软件中心中卸载）；除非你自行删除，否则你的笔记和 `~/.config/ZettelApp` 中的设置都会保留。对于便携版，删除它的文件夹即可；它的偏好设置在 Windows 上位于注册表的 `HKEY_CURRENT_USER\Software\ZettelApp` 下，在 Linux 上位于 `~/.config/ZettelApp/ZettelApp.conf`；日志和备份在 Windows 上位于 `%LOCALAPPDATA%\ZettelApp`，在 Linux 上位于 `~/.local/share/ZettelApp`。

### 出问题了。日志在哪里？

在 Windows 上位于 `%LOCALAPPDATA%\ZettelApp\Logs`，在 Linux 上位于 `~/.local/share/ZettelApp/Logs`。[报告问题](https://github.com/DutraIRS/ZettelApp/issues)时，请附上相关部分，并先检查其中不包含任何隐私内容。
