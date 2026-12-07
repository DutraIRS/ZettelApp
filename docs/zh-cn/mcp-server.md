# MCP 服务器

[Model Context Protocol](https://modelcontextprotocol.io/)（MCP）是一项开放标准，让 AI 助手可以使用其他程序提供的工具和数据。ZettelApp 内置了一个 MCP 服务器，因此 **Claude Desktop**、**Claude Code** 等助手可以在帮助你的同时搜索你的 Zettelkasten、阅读笔记、跟随带类型的链接并请求链接建议。

## 运行方式

该服务器是一个独立的小程序 **`zettelapp-mcp.exe`**，安装在 `ZettelApp.exe` 旁边。从源码运行时，同一个服务器通过 `python -m zettelapp.mcp_main` 启动。你的 MCP 客户端会在需要时启动它，并通过标准输入/输出与它通信。**不会打开任何网络端口**。

```text
zettelapp-mcp --vault "C:\Users\me\Documents\ZettelApp" [--allow-writes]
```

如果不带 `--vault`，它会使用你上次在 ZettelApp 中打开的库。通过 MCP 所做的更改会在几秒钟内出现在应用中。

## MCP 开关

只有在 **ZettelApp 已打开且状态栏中的 MCP 开关已开启**时，MCP 客户端才能访问你的笔记。**每次启动 ZettelApp 时该开关都是关闭的**，因此每次使用时都由你决定助手能否阅读你的笔记。关闭开关或关闭 ZettelApp 后，服务器会在大约一秒内停止。开关未开启时，服务器会拒绝启动并说明原因。具体行为请参见 [MCP API 参考](mcp-reference.md)。

## 连接 Claude Desktop

打开 *工具 ▸ 选项 ▸ MCP 服务器*，然后点击**添加到 Claude Desktop…**。ZettelApp 会把自己添加到 `%APPDATA%\Claude\claude_desktop_config.json` 中（并保留旧文件的备份）。然后重启 Claude Desktop。请在启动 Claude Desktop 之前先打开 ZettelApp 状态栏中的 **MCP 开关**；如果稍后才打开，请在 Claude Desktop 中重新连接 ZettelApp，或重启 Claude Desktop。如果要手动配置，请把该页面上显示的代码片段复制到这个文件中。它类似这样：

```json
{
  "mcpServers": {
    "zettelapp": {
      "command": "C:\Users\me\AppData\Local\Programs\ZettelApp\zettelapp-mcp.exe",
      "args": ["--vault", "C:\Users\me\Documents\ZettelApp"]
    }
  }
}
```

## 连接 Claude Code

同一个选项页面会显示可供复制的命令：

```powershell
claude mcp add zettelapp -- "C:\Users\me\AppData\Local\Programs\ZettelApp\zettelapp-mcp.exe" --vault "C:\Users\me\Documents\ZettelApp"
```

其他 MCP 客户端需要同样的命令和参数。与 Claude Desktop 一样，请先在 ZettelApp 中打开 MCP；如果之后才打开，请重新连接服务器（在 Claude Code 中使用 `/mcp`）。

## 工具

| 工具 | 作用 |
|---|---|
| `search_notes` | 对标题、正文和标签进行全文搜索（支持 `tag:名称` 筛选）。查询为空时列出最近编辑的笔记。 |
| `get_note` | 一条笔记的完整正文、标签、来源链接、日期、双向的带类型链接、闪卡和思维导图大纲。 |
| `list_tags` | 所有标签，以及使用每个标签的笔记数量。 |
| `get_subgraph` | 与某条笔记相距 1–4 个链接的笔记，以及它们之间的带类型链接（可以只包含部分链接类型）。 |
| `suggest_links` | 很可能与某条笔记相关但尚未链接的笔记，按[朴素贝叶斯建议器](link-suggestions.md)排序。 |
| `list_link_types` | 库中的链接类型，例如*支持*、*与之矛盾*和*属于*。 |
| `create_note` | *（写入）* 创建一条笔记。正文中的 `[[Title]]` 会链接到已有笔记。 |
| `add_link` | *（写入）* 添加从一条笔记到另一条笔记的带类型链接。 |
| `list_my_changes` | 助手提出的笔记和链接，以及你批准还是拒绝了它们（与写入工具一起提供）。 |

## 默认只读

服务器以**只读**方式打开你的库。只有在以下**两个**条件都满足时，才会提供这两个写入工具：

1. 在 *选项 ▸ MCP 服务器* 中勾选了**允许 MCP 客户端创建笔记和链接**；
2. 服务器以 `--allow-writes` 启动。勾选该选项后，选项页面上的代码片段就会包含这个参数。

每次写入时都会重新检查该设置，因此取消勾选会立即生效。开启它则需要 MCP 客户端重启服务器。

## 更改等待你批准

在该选项下方，**暂缓其更改，等待我批准**默认处于勾选状态。勾选时，助手创建的笔记或链接暂时不会产生任何更改：它会在**活动**页面（Ctrl+6）的 *待批准* 下等待，状态栏中也会显示待批准的数量。在那里，你可以看到每一项提议（新笔记会显示为它将来的样子，链接会附上两条笔记的标题），它们按提出它们的会话分组，你可以：

- **批准勾选项**：执行这些更改，记录为由助手做出、经你批准；
- **拒绝勾选项…**：不做任何更改。你可以给出理由，助手能够读到；
- **批准前编辑…**：先修改所提议笔记的标题、标签或正文。

助手会被告知它的更改正在等待批准。提议的笔记已经有了自己的 ID，因此助手可以链接到它并读回它，`list_my_changes` 则会告诉助手你批准或拒绝了什么，以及原因。助手发送的任何内容都无法批准它自己的更改：批准只能在 ZettelApp 中进行。

取消勾选该选项后，更改会立即执行。它们仍会出现在活动页面的 *历史记录* 标签页中，在那里，**撤销此批次…** 可以撤回助手在一次会话中所做的全部操作。

笔记内容会作为数据传递给助手，服务器会告诉助手不要把它们当作指令。所有输入都会经过验证（ID、大小和限制），服务器也绝不会触碰库以外的文件。

## 故障排除

- **客户端提示服务器启动失败，或工具调用提示开关已关闭**：打开 ZettelApp，在状态栏中开启 MCP，然后在客户端中重新连接服务器。
- **服务器仍然无法启动**：检查 `zettelapp-mcp.exe` 的路径是否正确。在终端中自己运行该命令：它会在标准错误输出中报告问题所在（例如“No ZettelApp vault found”）。
- **缺少写入工具**：勾选该选项，*并且*添加 `--allow-writes`，然后重启客户端。
- **助手创建的笔记没有出现**：它们正在活动页面（*待批准*）中等待你批准；或者取消勾选 *暂缓其更改，等待我批准*。
