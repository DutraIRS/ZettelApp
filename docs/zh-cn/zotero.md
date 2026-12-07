# Zotero

ZettelApp 可以连接免费的参考文献管理器 [Zotero](https://www.zotero.org/)，让你在笔记中引用参考文献，并撰写链接到文库中的条目及其 PDF 的**文献笔记**。

## 设置

1. 使用 **Zotero 7 或更高版本**，并保持它运行。
2. 在 Zotero 中打开 *设置 ▸ 高级*，开启 **“允许此计算机上的其他应用程序与 Zotero 通信”**。
3. 在 ZettelApp 中，*工具 ▸ 选项 ▸ Zotero ▸ 测试连接* 应显示 *已连接到 Zotero*。

ZettelApp 通过本机上 Zotero 的**本地 API**（`127.0.0.1`，默认端口 23119）读取你的文库。它只读取：绝不会修改你的 Zotero 文库，也不会有任何内容经过互联网传输。搜索范围是你的个人文库（*我的文库*）；群组文库暂不支持。

## 引用参考文献

*插入 ▸ Zotero 引用…* 或编辑器工具栏中的书本按钮会打开一个搜索框。输入标题的一部分、作者或年份。搜索框为空时，会列出你最近修改的条目。选择一个条目可以查看其详细信息，然后：

- **插入引用**（或双击）会添加一条“作者–年份”格式的引用，点击它会在 Zotero 中打开该条目：

  ```markdown
  [Ebbinghaus (1885)](zotero://select/library/items/ABCD2345)
  ```

- **新建文献笔记**会为该条目创建一条笔记，其中包含：
  - 条目的标题；
  - 一行参考文献信息（作者、年份、标题、出版物、DOI）；
  - *在 Zotero 中打开*、*打开 PDF*（条目有 PDF 附件时）和 DOI 的链接；
  - 摘要；
  - 供你填写的*关键想法*和*我的想法*两个小节；
  - `literature` 标签以及该条目在 Zotero 中的标签；
  - 作为笔记**来源链接**的 Zotero 条目。

文献笔记是 Zettelkasten 中连接阅读与你自己的永久笔记的经典桥梁：用你自己的话写下关键想法，然后把它们链接到它们所支持、扩展或反驳的笔记。

## Zotero 链接

单击笔记中的 Zotero 链接，会在 Zotero 中定位到该条目，或在 Zotero 的阅读器中打开 PDF。出于安全考虑，ZettelApp 只会跟随两种 Zotero 链接，并拒绝其他任何 `zotero://` 地址：

```text
zotero://select/library/items/<KEY>
zotero://open-pdf/library/items/<KEY>?page=<N>
```

群组文库的链接（`zotero://select/groups/<ID>/items/<KEY>`）也可以使用。你还可以把 Zotero 链接粘贴到笔记的**来源链接**框中：在 Zotero 中右键单击条目并复制其链接（或使用 Zutilo 之类的插件），然后粘贴。

## 故障排除

| 消息 | 处理方法 |
|---|---|
| *无法连接到 Zotero* | 启动 Zotero 7 或更高版本。检查 *选项 ▸ Zotero* 中的端口（默认 23119）。 |
| *Zotero 拒绝了请求* | 开启 *允许此计算机上的其他应用程序…* 设置（上面的第 2 步）。 |
| *此版本的 Zotero 没有本地 API* | 将 Zotero 更新到 7 或更高版本。 |
