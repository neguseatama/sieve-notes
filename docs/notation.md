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
| Code block | ```` ```<br>code です。<br>``` ```` |
| Code block with a language | ```` ```python<br>print(1)<br>``` ```` |
| Inline code | `` `code` です。 `` |
| Mermaid source block (kept) | ```` ```mermaid<br>graph TD;<br>A-->B;<br>``` ```` |
| Tag | `#タグ 付きの行です。` |
| Nested tag | `#a/b 入れ子のタグです。` |
| HTML escaping | `<div>生</div> と a & b < c です。` |
| Backslash escape | `\*強調ではない\* です。` |
| Emoji | `🙂 絵文字です。` |
| Hard line break (two trailing blanks) | `1行目  <br>2行目です。` |
| Hard line break (trailing backslash) | `1行目\<br>2行目です。` |
| Link to a note in a folder | `[[サブ/灰色]]` |
| Link to a note with the extension | `[[ノート.md]]` |
| Link to a note (a different letter case) | `[[alpha]] と [[ALPHA]]` |
| Link to an attachment | `[[doc.pdf]] と [[a.png]]` |
| Link to a nested heading | `[[構造#大見出し#小見出し]]` |
| Link alias with a highlight | `[[ノート\|==ハイライト==の表示名]]` |
| Link inside a heading | `## [[ノート]] を含む見出し<br><br>見出しの下の段落です。` |
| Note embed with an alias | `![[ノート\|別名です]]` |
| Image embed with an alt text | `![[a.png\|代替文です]]` |
| Image embed with an alt text and a size | `![[a.png\|代替文です\|300]]` |
| Note embed inside an embed | `![[入れ子1]]` |
| Bullet list with asterisks | `* 星の箇条書きです。<br>* 二つ目です。` |
| Bullet list with plus signs | `+ プラスの箇条書きです。<br>+ 二つ目です。` |
| Numbered list starting at 3 | `3. 三から始まる番号です。<br>4. 四です。` |
| Code block inside a list item | ```` - 項目です。<br><br>  ```<br>  項目の中のコードです。<br>  ``` ```` |
| Quote inside a list item | `- 項目です。<br><br>  > 項目の中の引用です。` |
| Loose list item (a paragraph continues) | `- 外側です。<br><br>  続きの段落です。` |
| Nested tasks | `- [ ] 外側のタスクです。<br>	- [x] 内側のタスクです。` |
| Link inside a task | `- [ ] [[ノート]] を読むタスクです。` |
| Callout without a title | `> [!note]<br>> タイトルのない本文です。` |
| Callout with a list | `> [!note] リストを含む<br>> - 一つ目<br>> - 二つ目` |
| Callout with a code block | ```` > [!note] コードを含む<br>> ```<br>> コードの行です。<br>> ``` ```` |
| Callout types | `> [!info] 情報<br>> 本文です。<br><br>> [!todo] 予定<br>> 本文です。<br><br>> [!success] 成功<br>> 本文です。<br><br>> [!question] 質問<br>> 本文です。<br><br>> [!warning] 警告<br>> 本文です。<br><br>> [!danger] 危険<br>> 本文です。<br><br>> [!example] 例<br>> 本文です。<br><br>> [!quote] 引用<br>> 本文です。` |
| Callout type aliases | `> [!summary] 要約<br>> 本文です。<br><br>> [!tldr] 要点<br>> 本文です。<br><br>> [!check] 確認<br>> 本文です。<br><br>> [!done] 完了<br>> 本文です。<br><br>> [!help] 助け<br>> 本文です。<br><br>> [!faq] よくある質問<br>> 本文です。` |
| Setext heading (equals) | `見出しの文章です。<br>===<br><br>本文です。` |
| Setext heading (dashes) | `見出しの文章です。<br>---<br><br>本文です。` |
| Formatting inside a heading | ``## **太字** と `コード` の見出しです。<br><br>本文です。`` |
| Heading level jump | `# 一番の見出しです。<br><br>### 三番の見出しです。` |
| Code block with tildes | `~~~<br>チルダのコードです。<br>~~~` |
| Indented code block | `前の段落です。<br><br>    インデントのコードです。<br>    二行目です。<br><br>後の段落です。` |
| Notation inside a code block | ```` ```<br>%%コメント%% と ==ハイライト== と [[ノート]] と #タグ。<br>```<br><br>本文に `%%コメント%%` のインラインコード。 ```` |
| HTML comment (renders away) | `<!-- この部分は出ません --><br><br>本文です。` |
| Escaped dollar sign | `\$100 は数式ではありません。` |
| Dollar amounts (not math) | `価格は $5 と $10 です。` |
| Display math with several lines | `$$<br>x = 1<br>y = 2<br>z = 3<br>$$` |
| Code inside a table cell | ``\| 名前 \| 値 \|<br>\| --- \| --- \|<br>\| コード \| `a\\|b` \|`` |
| Formatting inside a table cell | `\| 名前 \| 値 \|<br>\| --- \| --- \|<br>\| 太字 \| **太字** と *斜体* \|` |
| Image inside a table cell | `\| 画像 \|<br>\| --- \|<br>\| ![[a.png]] \|` |
| Line break inside a table cell | `\| 名前 \| 値 \|<br>\| --- \| --- \|<br>\| 改行 \| 一行目<br>二行目 \|` |
| Table with a header only | `\| 名前 \| 値 \|<br>\| --- \| --- \|` |
| Footnote with several paragraphs | `本文[^1]です。<br><br>[^1]: 一段目です。<br><br>    二段目です。` |
| Footnote referenced twice | `本文[^1]と再び[^1]です。<br><br>[^1]: 注釈です。` |
| Footnote definition without a reference | `[^1]: 定義だけの注釈です。<br><br>本文です。` |
| Footnote reference without a definition | `本文[^2]です。` |
| Front matter (stays out of the body) | `---<br>title: 資料<br>tags: [work, home]<br>aliases: [別名]<br>cssclasses: [wide]<br>date: 2026-12-19<br>---<br><br>本文です。` |
| Front matter with a nested value | `---<br>meta:<br>  depth:<br>    - one<br>    - two<br>---<br><br>本文です。` |
| Front matter with typed values | `---<br>published: true<br>count: 3<br>date: 2026-12-19<br>items:<br>  - 一<br>  - 二<br>---<br><br>本文です。` |
| Unclosed front matter (renders as a rule and text) | `---<br>title: 資料<br><br>本文です。` |
| Dashes later in the note | `本文です。<br><br>---<br><br>title: 偽のフロントマター<br>---<br><br>さらに本文です。` |
| Full-width space | `全角　スペースを含む行です。` |
| Zero-width characters | `ゼロ幅​文字​を含む行です。` |
| Bare URL (links) | `https://example.org にアクセスします。` |
| Blank line with spaces | `前の段落です。<br><br>   <br><br>後の段落です。` |
