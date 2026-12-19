# The notation forms the exports render

The default exports turn the notation forms the Obsidian help
documents document into their HTML appearance. One fixture note
carries one minimal input per form (`tests/fixtures/notation/`),
and the table (this page, `docs/notation.md`) is generated from
them by `tools/notation_table.py`.

| Notation | Written form |
| --- | --- |
| Link to a note | `[[ノート]]` |
| Link with a display name | `[[ノート\|表示名]]` |
| Link to a heading | `[[ノート#見出し]]` |
| Link to a block | `[[ノート#^abc]]` |
| Link to a heading in the same note | `前置きです。<br><br>## 同じ文書の見出し<br><br>[[#同じ文書の見出し]]` |
| Link to a block in the same note | `前置きです。<br><br>末尾の段落です。 ^def<br><br>[[#^def]]` |
| Block identifier on a paragraph | `行末にブロックidを付けた段落です。 ^ghi` |
| Markdown link | `[テキスト](https://example.org)` |
| Bare URL in angle brackets | `<https://example.org>` |
| Note embed | `![[ノート]]` |
| Embed of a heading section | `![[ノート#見出し]]` |
| Embed of a block | `![[ノート#^abc]]` |
| Image embed with a width | `![[a.png\|300]]` |
| Image embed with width and height | `![[a.png\|300x200]]` |
| PDF embed with a page | `![[doc.pdf#page=3]]` |
| Audio embed | `![[snd.mp3]]` |
| Video embed | `![[vid.mp4]]` |
| Highlight | `==ハイライト==` |
| Strikethrough | `~~取り消し~~` |
| Bold, italic, and both | `**太字** と *斜体* と ***両方***` |
| Inline comment (renders away) | `前%%コメント%%後` |
| Multi-line comment (renders away) | `前%%1行目<br>2行目%%後` |
| Callout | `> [!note] 見出し<br>> 本文です。` |
| Foldable callout (collapsed) | `> [!note]- 折りたたみ<br>> 本文です。` |
| Foldable callout (open) | `> [!note]+ 展開<br>> 本文です。` |
| Nested callouts | `> [!note] 外側<br>> > [!tip] 内側<br>> > 内側の本文<br>> 外側の本文` |
| Callout of an unlisted type (renders as note) | `> [!foo] 独自<br>> 本文です。` |
| Tasks (open and complete) | `- [ ] 未着手<br>- [x] 完了` |
| Custom task marks (any mark completes) | `- [/] 進行中<br>- [-] 中止<br>- [>] 転送` |
| Nested bullet list | `- 外側<br>	- 内側` |
| Nested numbered list | `1. 一<br>   1. 子` |
| Nested blockquote | `> 外側<br>> > 内側` |
| Horizontal rule | `前の段落です。<br><br>---<br><br>後の段落です。` |
| Table with aligned columns | `\| 左 \| 中 \| 右 \|<br>\|:--\|:-:\|--:\|<br>\| a \| b \| c \|` |
| Pipe inside a table cell | `\| 名前 \| 値 \|<br>\| --- \| --- \|<br>\| a\\|b \| c \|` |
| Links inside a table cell | `\| リンク \|<br>\| --- \|<br>\| [[ノート]] と [外](https://example.org) \|` |
| Footnote with a definition | `本文[^1]です。<br><br>[^1]: 注釈です。` |
| Inline footnote | `本文^[注釈]です。` |
| Inline math (the source stays) | `$E = mc^2$` |
| Display math block (the source stays) | `$$<br>a^2 + b^2 = c^2<br>$$` |
| Inline display math (the source stays) | `$$a^2 + b^2$$` |
| Code block | ````<br>code です。<br>```` |
| Code block with a language | ````python<br>print(1)<br>```` |
| Inline code | ``code` です。` |
| Mermaid source block (kept) | ````mermaid<br>graph TD;<br>A-->B;<br>```` |
| Tag | `#タグ 付きの行です。` |
| Nested tag | `#a/b 入れ子のタグです。` |
| HTML escaping | `<div>生</div> と a & b < c です。` |
| Backslash escape | `\*強調ではない\* です。` |
| Emoji | `🙂 絵文字です。` |
| Hard line break (two trailing blanks) | `1行目  <br>2行目です。` |
| Hard line break (trailing backslash) | `1行目\<br>2行目です。` |
