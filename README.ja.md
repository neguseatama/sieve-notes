# Sieve Notes v0.54.0

[English](https://github.com/neguseatama/sieve-notes/blob/main/README.md) | 日本語

Markdown のノートを集めたフォルダ（ノート用アプリの保管庫。以下 vault）を
読み、観測・計画・変換・計画の安全な実行・エディタのためのエンジン、
そして選んだノートから AI に渡す素材までを、決定論的に出すコマンドラインの
道具です。

1. **ノートの関係の観測** — 一覧・リンク・被リンク・切れたリンク・孤立したノート。
2. **ブロックの木** — 見出し・段落・リスト・コード・表などを、閉じた語彙の木に落とします（本文は出しません）。
3. **ドキュメント ⇄ アウトラインの変換** — 構造木を介した純粋な変換。元のファイルは変えず、新しいファイルに書き出します。
4. **リンク関係の図** — ノートのつながりを、図（`svg`）や、既存の描画ツール向けの文章（`dot`・`mermaid`）、機械向けの形（`json`）で出します。1 つのノートの近傍や保存した検索の選択で絞り、タグやフォルダで色分けできます。
5. **置き場所と並び順の計画** — どのノートをどこに置けるか、各フォルダのノートがどんな順に並ぶかを、動かす前に出します。
6. **タグの観測** — 本文の `#タグ` と frontmatter の `tags` が、タグごと・ノートごとに何回使われているかを、観測として出します。
7. **vault の所見と比較** — 手を入れる前に直すべき所見の一覧（`diagnose`）、述語に合うノートの一覧（`find`）、2 つの vault の観察の比較（`diff`）。
8. **計画の安全な実行** — `apply` は `plan --rules` の置き場所を実行し、切れるリンクを書き直します（既定は予行、`undo` 用のログ付き）。すべてのリンクは同じノートを指し続けます。
9. **エディタのためのエンジン** — エディタとなるプログラムが使うライブラリの核：本文以外のバイトを 1 つも変えずにノートを開き・保存し・作成し、vault の外に復旧用ファイルを置き、全体の観測と同じ値で 1 ノートずつのリンクの状態を出し、表示用のトークンの目安を出せます。
10. **AI に渡す素材の梱包** — `pack` は vault からノートを選び、決まった区切りで包んで 1 つの素材ファイルを vault の外に書き出し、出力をバイト単位で再現できる receipt を残します。`templates` は同梱のテンプレートを一覧し、`diet` は 1 つのノートの無駄を省いた複製を書き出し、`chunks` は 1 つのノートをトークン数で割った chunk ファイル群に分けます。
11. **返答の裏取り** — `reply-check` が返答の引用・数式・リンクを材料のノートと照らします: 引用ブロックと `「…」` の引用は `exact`・`spacing`・`absent`・`short` の 4 段階、表示数式は `exact`・`spacing`・`absent` の 3 段階で、`[[…]]` のリンクは `in_scope` を付けて解決します。引用と数式の文字列は関数から出ません。ハッシュと文字数・行の範囲・一致したパスだけが出ます。
12. **名前の変更** — `rename` がノートや添付の名前を変え、指すリンクを書き換えます。すべてのリンクは同じ対象を指し続けます。計画は書き直すリンクを行番号付きで出し、`--execute` が原子的に書き、`undo` でバイト単位で戻せます。コードブロックと `%%…%%` コメントは飛ばし、あいまいな名前だけのリンクは `ambiguous_kept` として残します。
13. **Markdown の点検・タスク項目・HTML 書き出し** — `diagnose --checks markdown` が `heading_jump` と `fence_no_language` の所見を足し、`diagnose --require-key NAME` が `missing_front_key` の所見を足します。`tasks` が vault のタスク項目を数えます（タスクの本文は出しません）。`export-html` がノート 1 つにつき自己完結した HTML ファイルを 1 つ書きます（固定の最小限のスタイル、スクリプトなし、外部参照なし、時刻なし。元の `.md` ファイルは変わりません）。`export-site` が vault 全体（または選択範囲）をリンクで繋がった静的 HTML として書き出します（サイトマップと添付の複製付き）。`--backlinks`・`--local-graph`・`--graph-page` を付けるとサイトをたどれるようになり、各ページの末尾にそのページを指しているノートの一覧と自身の近傍の図が付き、サイト全体の `graph.html` がそれらを繋ぎます（`--graph-color` で両方の図が色の割り当てと凡例を受けます）。書き出しは `--math mathml`（LaTeX を MathML に変換し、結果に `math` の集計を付けます）・`--toc`・`--embeds expand`・`--aliases` を受けます。対応する数式の記法は `docs/math.md` にあります。`export-epub` は選択範囲を電子書籍（EPUB 3）として書き出し（章・目次・パッケージ・画像。バイト単位で同じ出力）、`export-site` は `--tag-pages` でタグごとのページを足せます。書き出しは `--theme dark|print` で固定の暗い・印刷向けの見た目を選べ、`export-slides` は `--speaker-notes split` で `[!speaker]` のコールアウトを別のノートのファイルに書き出し、`export-site` は `--date-pages` で日付のあるノートの月ごとのページを足せます。`calendar` コマンドは日付のあるノートの 1 か月を七列の格子で描き（日のマスに件数が付き、ノートの名前は出ません。`docs/calendar.md`）、`--year` は 1 年を週の列の件数の丸の格子で描き、`export-site --date-pages --calendar` は月のページの先頭に同じ格子を置き、日付の索引には年の格子を載せます。`tasks` は `--due-month YYYY-MM` で月の期限の件数を足し（タスクの行の最初の `📅 YYYY-MM-DD` か `due:: YYYY-MM-DD` を期限として読み、タスクの文字は出ません）、`calendar --tasks` は格子に期限のタスクを重ね（日の左下に小さな四角と件数）、`export-site --calendar-tasks` は月のページにも同じ印と期限のノートへのリンクを載せます。すべての書き出しは行内の `%%…%%` コメントを隠し、`--footnotes render` で `[^id]` の脚注を描き（`docs/footnotes.md`）、`export-html` は `export_vault` と同じ `embeds` の集計を返し、数式の記法には論理・集合の記号が加わります。書き出しは `--highlight syntax` で、一覧の 10 言語（`python`・`json`・`javascript`・`shell`・`yaml`・`css`・`typescript`・`sql`・`html`・`toml`）のフェンスつきコードの字句を色つきの `<span>` で包み（`docs/highlight.md`）、`<` で始まる段落も、他の段落と同じく `<p>` で包んで行内の記法を処理します。HTML の書き出しは `--paper`／`--orientation` で印刷の用紙と向きを選べ（スタイルの最後に 1 つの `@page` 規則が付きます）、`export-epub` は `--author`・`--description`・`--cover`（著者・説明・表紙）を受け、色分けの言語に `typescript`・`sql`・`html`・`toml` が加わります。HTML の書き出しは `--margin` で印刷の余白を選べ（用紙の `@page` 規則の後ろに 1 つの `@page{margin}` 規則が付きます）、`export-epub` は `--cover` 指定時に表紙の画像だけのページを本の先頭に載せ、`--publisher`・`--rights` を受け、色分けの言語に `rust`・`go`・`java`・`c` が加わります。
14. **別名リンクと整理の観測** — `--aliases` を付けると、ファイル名で見つからない `[[名前]]` のリンクを、フロントマターの `aliases` の値で解決します（持ち主が 1 つのノートならそのノートに解決し、2 つ以上なら `ambiguous` になります）。`diagnose --checks attachments,duplicates` が、どのノートからも参照されていない添付（`unreferenced_attachment`）と、中身が同じノートのグループ（`duplicate_note_content`）の所見を足します（観測だけで、何も変更しません）。

標準ライブラリだけで動きます（実行時の依存は 1 つもありません）。
Python 3.10 以上。オフラインで動き、利用の記録を送りません。

## 何ができるか

```console
$ sieve-notes index ./vault
notes 3
links wikilink=4 embed=1 markdown_link=1 block_ref=1
link_states resolved=5 broken=1 ambiguous=0 fragment_missing=1
orphan_notes 1
excluded_dirs 2
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
math_blocks 2
math_inline 3
note a.md resolved=2 broken=1 ambiguous=0 fragment_missing=0 backlinks=1 collapsed=1 comments=2 math_blocks=1 math_inline=2
broken a.md:7 wikilink broken ghost
```

`index` は vault 全体の関係を観測します。機械で読む形は
`--format json`（`notes_version: 1` の契約）です。`--scope FOLDER` は
vault 全体での解決のうち 1 つのフォルダだけを報告し（範囲外からの
被リンクは保たれます）、`--explain` は切れたリンク 1 件 1 件に`reason` を
付けます。名前が複数のノートに一致するときは `candidates` も付きます:

```console
$ sieve-notes index examples/vault_wikilink --scope ideas
notes 1
links wikilink=1 embed=0 markdown_link=0 block_ref=0
link_states resolved=1 broken=0 ambiguous=0 fragment_missing=0
orphan_notes 0
excluded_dirs 0
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
math_blocks 0
math_inline 0
note ideas/plan.md resolved=1 broken=0 ambiguous=0 fragment_missing=0 backlinks=3 collapsed=0 comments=0 math_blocks=0 math_inline=0
```

```console
$ sieve-notes index examples/vault_health --explain
notes 9
links wikilink=9 embed=0 markdown_link=0 block_ref=0
link_states resolved=6 broken=1 ambiguous=1 fragment_missing=1
orphan_notes 4
excluded_dirs 0
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
math_blocks 0
math_inline 0
note d.md resolved=1 broken=1 ambiguous=1 fragment_missing=1 backlinks=0 collapsed=0 comments=0 math_blocks=0 math_inline=0
broken d.md:2 wikilink ambiguous x reason=several_notes candidates=a/x.md,b/x.md
broken d.md:3 wikilink broken nope reason=no_such_note
broken d.md:4 wikilink fragment_missing a#無い見出し reason=heading_missing
```

（一覧には他のノートの行も並びます。ここで見るべき行は `d.md` の
切れたリンク 3 件です）

同梱の例の vault（`examples/vault_wikilink`）の graph が描いた図です:

![examples/vault_wikilink のリンクの図](examples/graph-links.svg)

```console
$ sieve-notes graph ./vault --view links --format json
{
  "command": "graph",
  "components": [
    {
      "id": "c1",
      "paths": [
        "daily/2026-11-28.md",
        "ideas/plan.md",
        "index.md"
      ],
      "size": 3
    }
  ],
  "cycles": [
    {
      "id": "s1",
      "paths": [
        "daily/2026-11-28.md",
        "ideas/plan.md",
        "index.md"
      ],
      "size": 3
    }
  ],
  "edges": [
    {
      "from": "n1",
      "links": 1,
      "to": "n3"
    },
    {
      "from": "n2",
      "links": 1,
      "to": "n3"
    },
    {
      "from": "n3",
      "links": 1,
      "to": "n1"
    },
    {
      "from": "n3",
      "links": 3,
      "to": "n2"
    }
  ],
  "exit_code": 0,
  "isolated": [],
  "nodes": [
    {
      "id": "n1",
      "kind": "note",
      "path": "daily/2026-11-28.md"
    },
    {
      "id": "n2",
      "kind": "note",
      "path": "ideas/plan.md"
    },
    {
      "id": "n3",
      "kind": "note",
      "path": "index.md"
    }
  ],
  "notes_version": 1,
  "totals": {
    "components": 1,
    "cycles": 1,
    "edges": 4,
    "isolated": 0,
    "links_outside_scope": 0,
    "nodes": 3
  },
  "view": "links"
}
```

`graph` は同じ関係を図や文章で出します。節点は決まった並び順の
`n1`・`n2`…で、形式をまたいで同じなので、図と JSON を突き合わせられます。
`links` の JSON には `components`（弱連結成分、`c1`…）・`cycles`
（互いにたどり着けるグループ、`s1`…）・`isolated`（辺を 1 本も持たない
ノート）も入ります。`--no-names` はノート名を見せずに構造だけを共有し、
`--max-nodes`（既定 200）は大きな図を描かずに誤りで止まります。

大きな vault は絞ると読めます。`--focus NOTE` は 1 つのノートから
`--depth N` 歩以内のノートだけを描き（リンクは向きを問わず数え）、
`--search NAME` と `--where PRED` は保存した検索や `find` の条件に合う
ノートだけを残し（辺は両端が残るときだけ）、`--color-by tag`（または
`folder`）はノートを値で色分けして図の下に凡例を描き、
`--theme currentcolor` は図を載せる画面の文字色に従い、
`--mark-orphans` は辺を 1 本も持たないノートの枠を破線にします。同梱の
タグの例 vault（`examples/vault_tags`）の、`index.md` を中心に絞って
色分けした近傍です:

![examples/vault_tags の index.md を中心にした色分けの近傍](examples/graph-focus.svg)

```console
$ sieve-notes graph ./vault --focus index.md --color-by tag --format json
{
  "command": "graph",
  "groups": [
    {
      "color": "#0072B2",
      "count": 1,
      "key": "daily"
    },
    {
      "color": "#E69F00",
      "count": 1,
      "key": "planning"
    },
    {
      "color": "#009E73",
      "count": 1,
      "key": "work"
    }
  ],
  "view": "links"
}
```

（JSON 全体にはこのほか `nodes`・`edges`・`totals` が入ります。例の
vault の `--focus index.md` の近傍は index・journal・notes/meeting の
3 ノートです）

書き出したサイトを、たどって読めるサイトにします。`export-site` に
`--backlinks --local-graph --graph-page` を付けると、各ページの末尾に
そのページを指しているノートの一覧（埋め込みの元も含め、サイトマップの
並び）と、そのページの近傍の図が付きます。図の各ノードはそのノートの
ページへのリンクで、中心は太い枠です。1 回のクリックでページから周りの
ノートへ歩いていけます。サイト全体の `graph.html` も書かれ、サイトマップ
の先頭に載ります。`--graph-color tag` を付けると、両方の図が
`--color-by` と同じ割り当てで色分けされ、凡例が付きます:

```console
$ sieve-notes export-site ./vault site --backlinks --local-graph \
    --graph-page --graph-color tag
pages 4 attachments 0 links resolved=2 outside=0 broken=0 ambiguous=0
fragment_missing=0 embeds attached=0 unresolved=0 files 6
```

（例の vault のサイトです。`graph.html` は 4 つのノートと辺、タグの凡例を
描き、`journal.html` の末尾には 索引 を名指しする被リンクの節と自身の近傍
の図が付き、サイトマップの先頭は `graph.html` へのリンクになります）

月のカレンダーは、日付のあるノートの 1 か月を七列の格子で描きます。日の
マスには件数が付き（1 件は枠を太く、2 件以上は青い点を件数分並べる）、
ノートの名前は出ません。`--format svg` は同じ格子をインライン SVG で、
`--format html` は各日のノートへのリンク付きで書きます:

```console
$ sieve-notes calendar ./vault --month 2026-12 --tasks --format md
| 月 | 火 | 水 | 木 | 金 | 土 | 日 |
| --- | --- | --- | --- | --- | --- | --- |
|  | 1 | 2 | 3 (2) [T:1] | 4 | 5 | 6 |
| 7 | 8 | 9 | 10 | 11 | 12 | 13 |
| 14 | 15 | 16 | 17 | 18 | 19 | 20 |
| 21 | 22 | 23 | 24 | 25 | 26 | 27 |
| 28 | 29 | 30 | 31 |  |  |  |
```

（`2026-12-03` に日付のついたノートが 2 つと、同じ日に期限のある開いた
タスクが 1 つある vault です。`[T:1]` がその日の期限の件数で、ノートの
件数とは別に数えます。`--week-start sun` で日曜始まりに回り、
`export-site --date-pages --calendar --calendar-tasks` は月のページの
先頭に同じ格子を置きます）

年のカレンダーは、1 年を一枚の格子に描きます。列が週、行が曜日で、
各日の丸の大きさが件数を運びます（何もない日は小さな点、ノートのある
日は青い丸 — 1 件が最小、7 件以上が最大）。書いた日の流れがひと目で
分かり、`export-site --date-pages --calendar` は同じ格子を年ごとに
日付の索引の月の一覧の上に置き、件数のある日の丸はその月のページの
その日の見出しへリンクします:

```console
$ sieve-notes calendar ./vault --year 2026 --format md
| 月 | ノート数 | 日付のある日の数 |
| --- | --- | --- |
| 2026-01 | 0 | 0 |
| 2026-02 | 0 | 0 |
...
| 2026-11 | 1 | 1 |
| 2026-12 | 2 | 1 |
| 合計 | 3 | 2 |
```

（同じ vault です。svg は 2026 年の 53 週の列を運び、`2026-11-30` に
半径 3、`2026-12-03` に半径 4 の青い丸が付きます。`--week-start sun`
で日曜が先頭の行に回ります）

```console
$ sieve-notes plan ./vault --rules rules.txt
notes 3
move 2
stay 0
unmatched 1
blocked_collision 0
links_before resolved=8 broken=1 ambiguous=0 fragment_missing=0
links_after resolved=4 broken=5 ambiguous=0 fragment_missing=0
transitions resolved→broken=4
move daily/2026-11-28.md -> journal rule=1
move ideas/plan.md -> projects rule=2
changed index.md:3 wikilink from=daily/2026-11-28.md to=-
changed index.md:4 wikilink from=ideas/plan.md to=-
changed index.md:5 wikilink from=ideas/plan.md to=-
changed index.md:8 markdown_link from=ideas/plan.md to=-
```

`rules.txt` の中身:

```
path:daily/*            => journal
name:plan               => projects
```

`plan` は計画を出すだけで、ファイルを動かしませんし名前も変えませんし書き込みもしません。
報告は、計画どおりに動かしたならリンクがどう変わるかを示します —
この例では `index.md` のパス付きのリンク 4 件が切れ、動く側のノートの
名前だけの `[[index]]` は切れません。`unmatched` は、どの規則にも
合わなかったノートの件数です。

`apply` は計画を安全に実行します: 切れるリンクを書き直すので、すべてのリンクは
同じノートを指し続けます。既定は予行で、`--execute` が書き込みます（vault の外の
`--undo-log FILE` が必須）。`undo` はそのログから実行を取り消します（実行後に
vault が変わっていないことが条件です）:

```console
$ sieve-notes apply examples/vault_wikilink --rules rules.txt
apply dry_run
moves 3
rewritten_links 4
rewritten_notes 1
move daily/2026-11-28.md -> tagged/2026-11-28.md
move ideas/plan.md -> hub/plan.md
move index.md -> tagged/index.md
rewrite tagged/index.md:3 wikilink rewritten from=daily/2026-11-28|きょうの記録 to=tagged/2026-11-28|きょうの記録
rewrite tagged/index.md:4 wikilink rewritten from=ideas/plan#進め方 to=hub/plan#進め方
rewrite tagged/index.md:5 wikilink rewritten from=ideas/plan#^step-1 to=hub/plan#^step-1
rewrite tagged/index.md:8 markdown_link rewritten from=ideas/plan.md to=../hub/plan.md
```

`rules.txt` の中身:

```
tag:plan => tagged
links-to:index => hub
orphan => lonely
```

名前だけの `[[index]]` と埋め込みは書き直す必要がなく、`index.md` の
パス付きのリンク 4 件が新しい場所へ書き直ります。実行のあとには vault を
検証し、undo ログで `undo` が元のバイト列を正確に戻せます:

```console
$ sieve-notes undo ../sieve-undo.json
undo undone
moves 3
rewritten_links 4
rewritten_notes 1
move tagged/2026-11-28.md -> daily/2026-11-28.md
move hub/plan.md -> ideas/plan.md
move tagged/index.md -> index.md
rewrite tagged/index.md:3 wikilink rewritten from=tagged/2026-11-28|きょうの記録 to=daily/2026-11-28|きょうの記録
rewrite tagged/index.md:4 wikilink rewritten from=hub/plan#進め方 to=ideas/plan#進め方
rewrite tagged/index.md:5 wikilink rewritten from=hub/plan#^step-1 to=ideas/plan#^step-1
rewrite tagged/index.md:8 markdown_link rewritten from=../hub/plan.md to=ideas/plan.md
```

同梱の例の vault（`examples/vault_tags`）のタグ:

ノートの先頭のメタデータ（プロパティ領域）を読むコマンドがあります。
`props` は領域の形式と、キーごとの型と書き換えの可否を報告します。
`--values` を付けると値の本文が出ます。例のノートは YAML の領域です:

```console
$ sieve-notes props examples/vault_props/note.md --values
format yaml
title string editable Trip plan
status string editable draft
tags list editable [japan, 2027]
draft boolean editable true
due date editable 2027-04-02
```

`props-inventory` は Vault 全体のキーを集計し（ノート数・型・値の上位・
表記ゆれ。行と値のそれぞれに該当ノートのパスが付き、テキスト出力では
`--notes` でパスを出します）、`props-apply` はキーを安全に書き換えます。触るのは対象の
キーの行だけで、コメントと本文はそのまま、実行は `undo` で元に戻せます。
既定は予定の表示で、`--execute` は書き込みを行い `--undo-log FILE`
（Vault の外）が必須です:

```console
$ sieve-notes props-apply examples/vault_props --ops ops.json --note note.md
props-apply dry_run
notes 1
changed 1
rejected 0
note.md
  - status: draft
  + status: published
```

`diagnose --properties` は定義ファイル（`.sieve-notes/properties.json`）
に対する所見を報告します（required のキーの欠落・型の不一致・許す値の
外の値・キーの表記ゆれ）。型の一覧・操作・バイトの規則は
`docs/properties.md` にあります。

名前をつけた検索条件は `.sieve-notes/searches.json` に保存されます:
1 つの名前・1 つの説明・その下の `find --where` の述語です。
`searches` で一覧を出し（`--counts` で現在の vault で何件当たるかを
各検索に添えます）、`search-run` で `find` と同じ形の出力で 1 つを
実行します。`search-save`・`search-remove`・`search-rename` が
ファイルを編集します（既定は予行。`--execute` は定義ファイルだけを
書き、同じ名前に折れる名前は置き換えます）。`find` と `props-apply`
は `--search NAME` で保存した検索を条件に乗せ（`--where` とは AND）、
`diagnose --searches` は壊れた述語と現在の vault で 0 件の検索を
報告します。ファイルの形・コマンド・誤りの語は `docs/searches.md` に
あります。

```console
$ sieve-notes searches examples/vault_searches --counts
searches 2
1 下書き 1 matches=2
2 下書きの x タグ 2 matches=1
```

名前をつけた表（ビュー）は `.sieve-notes/views.json` に保存されます:
1 つの名前・閉じた一覧から選ぶ列（`name`・`path`・`tags`・`links_out`・
`links_in`・`property:KEY`）・条件（保存した検索と `--where` の述語、
AND）・任意の並び順です。`views` で一覧を出し（`--counts` で現在の
vault で何行になるかを各ビューに添えます）、`view-run` で表を出します。
行は並び順の列で整列し（数は数の大小、ほかは畳み込みの文字の順、空の
セルは両方の向きで最後、同じ値はパスの昇順）、`view-save`・
`view-remove`・`view-rename` がファイルを編集します（既定は予行。
`--execute` は定義ファイルだけを書きます）、`view-export` は表を vault
の外の新しいファイルに csv・md・html で書きます。ファイルの形・列の
一覧・並び順の規則・誤りの語は `docs/views.md` にあります。

```console
$ sieve-notes views examples/vault_views --counts
views 2
1 下書き一覧 2 rows=2
2 優先度 2 rows=4
```

ノートの ` ```mermaid ` と ` ```mermaid
classDiagram
  class Animal {
    +name
    +speak()
  }
  class Dog
  Animal <|-- Dog
```

```chart ` の囲みは、決定的なインライン
SVG として描けます。閉じたフローチャートの記法は 5 つのノードの形・
ラベルつきの 6 つの線・連鎖・`&` の束ね・5 つの向きを担い、閉じた状態
遷移図の記法は同じ配置で状態と開始と終了とラベルつきの遷移を描き、
mermaid の円グラフは chart 側の描き方に乗ります。閉じたガントの記法は
計画のタスクの棒を描き（1 日の幅は全体の期間で決まり、セクションの色は
固定の巡回に乗り、タグがクラスを担います）、閉じた ER 図の記法は同じ
層の配置で実体の箱と関係の線をカラスの足つきで描きます。閉じた
シーケンス図の記法は参加者の箱と生存線と 4 形のメッセージを描き、
閉じたマインドマップの記法は字下げの木を根を左に描き、閉じた年表の
記法は期ごとの列と出来事の箱を描き、閉じたクラス図の記法は 3 段の
クラスの箱と関係の線を白抜きの三角・菱形・開いた矢じりの矢じりで描
きます（継承・実現・合成・集約の印のある側は 1 層上に置かれます）。
閉じたユーザージャーニーの記法は帯ごとの課題を点数の表情の円で描き
（点数の色は固定の 8 色の赤系から緑系に乗り、人は登場順の色の小円と
図の下の凡例に乗ります）、閉じた 4 象限図の記法は固定の辺の正方形の
枠と枠の外の軸の端の名前と 4 象限の隅の名前と 1 色の青の点を描きます
（y は上向き）、閉じた履歴図の記法はブランチごとのレーンとブランチの色の
札つきの名前と命令の順の列のコミットを描きます（円・×つきの円・四角・
統合の二重の円が種類を担い、コミットの下に id の文字、上にタグの小さな
札が乗ります）。閉じたかんばんの記法は板の列とカードを描き（2 段の
字下げが列とカードを担い、カードの `@{ … }` の後ろに担当・チケット・
優先度が乗り、優先度は固定の色の帯を左端に受けて、その語はメタの行の
文字にも乗ります）、`tasks --format kanban` は vault のタスクを同じ
板のコードの文字に並べ直します（列はタスクの記号に乗り、カードの
`ticket` にノートのパスと行が乗り、板はノートの囲みに乗って戻ります）。
閉じたサンキーの記法は流れを帯の太さで描きます（`元,先,量` の CSV の
3 欄の行が流れを運び、ノードの色は出現順の固定の 8 色に乗り、帯は元の
ノードの色と値の `<title>` を受けます）、`tasks --format sankey` は
vault のタスクを同じ流れのコードの文字に並べ直します（ノートと状態ごとに
`ノート,状態,件数` の 1 行、0 件の状態は出ません。流れはノートの囲みに
乗って戻ります）。`tasks --format gantt` は vault の期限つきタスクを
ガントのコードの文字として書き（ノートごとの節に、日付の順の 1 日分の
バー。タスクの状態は `active` と `done` の語に乗ります）、`tasks
--format timeline` は同じ期限つきタスクを年表のコードの文字として
書きます（日付ごとの節に、状態の印を運ぶイベント。予定はノートの囲みに
乗って戻ります）。
閉じた XY グラフの記法は 1 つの軸の上に棒と折れ線の系列を描きます
（`title` の行と `x-axis` のラベルの列と `y-axis` の名前と範囲は
Mermaid の文書でよく書かれる形に乗り、範囲を固定しない図は chart の
囲み自身の描き方に乗るので同じデータは同じバイトに描かれ、範囲を固定した
図は縦軸を固定し、棒と折れ線は固定の 8 色と 6 つの点の形を系列を通して
数えて 1 つの軸に重なって描かれます）。
閉じたパケット図の記法は 1 つのパケットの配置のビット欄を描きます
（1 行は 32 ビットを運び、行をまたぐ欄は行ごとの断片に分かれ、ラベルは
最初の断片にだけ乗り、行の頭のビット番号は左の列に乗ります）。閉じた
ブロック図の記法は 1 つの格子にブロックを並べます（ブロックは
`columns` の数を左から右に走り、残りの列に入らないブロックは次の行の
先頭へ送られ、`space` は幅のぶんの空きを置いて何も描かず、ラベルの
`<br/>` は改行に乗ります）。閉じたレーダー図の記法は、複数の軸に沿った
値を多角形で見比べる図を描きます（軸は 3〜12 個、曲線は 1〜6 本、値は
閉じた範囲に乗り、外の値は端に丸めて通知が乗り、固定の 8 色と 6 つの点の
形が曲線を通して数え、輪は `ticks` 段の半径に多角形か円で乗ります）。 閉じたベン図の記法は、2 つか 3 つの集合の重なりを円で描きます（集合は任意の表示名を持ち、重なりの領域は任意のラベルを持ち、固定の 8 色が 4 分の 1 の濃さで乗ります）。閉じた構成図の記法は、1 つのシステムの構成を固定の格子の上のサービスの箱で描きます（`group` の行は構成員を包む枠を運び、接続の行は箱の 4 辺を結び、5 つの固定のアイコンの語が各箱の小さな図形を描きます）。
chart の囲みは
自分の記法で棒・折れ線・円を描き（1-2-5 の目盛り・固定の 8 色・凡例）、
同じ入力は常に同じバイトに描かれ、囲みのコード自身は変わりません。
`diagram note.md` が 1 つのブロックを標準出力に描き、`--diagrams` が
3 つの書き出しの囲みを `<figure class="diagram">` に置き換え（描けない
囲みは従来どおりのコードのまま）、`diagnose --checks mermaid` と
`--checks chart` が飛ばした行の閉じた語を報告します。
`docs/diagrams.md` の例の図:

`treemap-beta` の囲みは、全体に占める割合を入れ子の長方形の面積で見せます。節は字下げで入れ子になり、葉が正の数を持ち、長方形は値の比で領域を分けます。どの長方形にも `<title>` が付き、色だけに頼りません。

`ishikawa-beta` の囲み（`ishikawa` の語も同じ記法）は、問題の原因を骨の形に整理します。最初の行が結果を名乗り、同じ字下げの行が大分類を、字下げの深い行がその原因を運び、背骨と骨の上に並びます。頭の箱が結果を名乗ります。

`treeView-beta` の囲み（`treeView` の語も同じ記法）は、フォルダとファイルの構成を字下げの木で見せます。1 行に 1 ノード、名前の隣に印（フォルダは長方形・ファイルは丸）、親から子へ線が結ばれます。

```mermaid
flowchart LR
A[Start] --> B{Ok?}
B -->|yes| C(Done)
B -->|no| D[Retry]
D --> A
```

```mermaid
stateDiagram-v2
[*] --> Idle
Idle --> Running : start
Running --> Idle : stop
Running --> [*]
```

```mermaid
gantt
title Plan
dateFormat YYYY-MM-DD
section A
Design :a1, 2026-01-05, 5d
Build :after a1, 7d
section B
Test :crit, 2026-01-20, 3d
```

```mermaid
erDiagram
CUSTOMER ||--o{ ORDER : places
ORDER ||--|{ ITEM : contains
CUSTOMER {
string name
int id PK
}
```

```mermaid
sequenceDiagram
participant U as 利用者
participant S as サーバー
U->>S: 要求
S-->>U: 応答
```

```mermaid
mindmap
  root((計画))
    設計
      画面
      API
    実装
```

```mermaid
timeline
  title 沿革
  2026 : 設計
  2027 : 実装 : 公開
```

```mermaid
journey
title 一日
section 朝
起きる: 3: 私
食べる: 5: 私, 猫
section 昼
働く: 2: 私
```

```mermaid
quadrantChart
title 配置
x-axis 低 --> 高
y-axis 下 --> 上
quadrant-1 拡大
quadrant-2 宣伝
quadrant-3 見直し
quadrant-4 改善
案A: [0.3, 0.6]
案B: [0.8, 0.2]
```

```mermaid
gitGraph
  commit id: "初期"
  branch develop
  checkout develop
  commit
  commit tag: "v0.1"
  checkout main
  merge develop
  commit
```

```mermaid
kanban
  todo[未着手]
    a1[設計を書く]@{ priority: 'High' }
    a2[Write the README]
  doing[作業中]
    b1[実装]@{ assigned: '岩崎', ticket: 'T-1' }
  done[完了]
```

```mermaid
sankey-beta
A,B,10
A,C,5
B,D,10
C,D,5
```

```mermaid
xychart-beta
  title "売上"
  x-axis [1月, 2月, 3月]
  y-axis "件" 0 --> 10
  bar [3, 5, 2]
  line [1, 2, 4]
```

```chart
type: bar
labels: [1月, 2月, 3月]
values: [12, 18, 9]
```

vault の `.canvas` ファイル（JSON Canvas 1.0 の形式。ノード・矢印・
グループを座標つきで置いた図）は、決定的なインライン SVG として、
置かれたとおりにそのまま描きます（配置の計算はなく、同じ入力は同じ
バイトになります）。`canvas c.canvas` が 1 つのファイルを標準出力に
描き、`canvases vault` が vault のキャンバスを件数と状態つきで一覧し、
`--diagrams` が 3 つの書き出しの `![[x.canvas]]` の埋め込み（段落の
内容が埋め込みだけのとき）を `<figure class="diagram">` に置き換え、
`diagnose --checks canvas` が読めないキャンバスと、vault のどの
ファイルにも当たらない `file` ノードを報告します。読み込む形と
閉じた語の一覧は `docs/canvas.md` にあります。`docs/canvas.md` の例:

```json
{"nodes":[
 {"id":"n1","type":"text","text":"# 計画\n設計から始める","x":0,"y":0,"width":240,"height":100},
 {"id":"n2","type":"file","file":"a.md","x":320,"y":0,"width":240,"height":100},
 {"id":"n3","type":"file","file":"zz.md","x":320,"y":160,"width":240,"height":100,"color":"4"}],
 "edges":[{"id":"e1","fromNode":"n1","toNode":"n2","fromSide":"right","toSide":"left","label":"参照"}]}
```

数式の変換（`--math mathml`）は、対応する記法を広げました。記号と括弧、
書体のコマンド（`\mathcal`・`\mathfrak`・`\boldsymbol` など。固定の
Unicode の表で置き換えます）、アクセントと線、構造（`\binom`・
`\dfrac`・`\underbrace`・`\xrightarrow`・`\overset`、`{n \choose k}` の
中置の分数）、`array`・`split`・`gather` の環境、式番号（`\tag`）、同じ
数式の中の `\newcommand` の置き換えです。描けなかった式は従来どおり
コードのままで残り、`diagnose --checks math` がノート・行・理由・
コマンドの名前を報告します。MathML を使えない画面のために、
`latex_to_unicode` が簡単な式を Unicode の文字列にします。
`docs/math.md` にコマンドの表があります。

```console
$ sieve-notes tags examples/vault_tags
notes 4
notes_with_tags 4
tags_distinct 7
tag_occurrences 12
frontmatter_ignored 0
excluded_dirs 0
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
inbox notes=3 occurrences=4
planning notes=1 occurrences=2
work/deep notes=1 occurrences=2
daily notes=1 occurrences=1
inbox/read-later notes=1 occurrences=1
work notes=1 occurrences=1
整理 notes=1 occurrences=1
tag_variants 0
```

`tags` は、本文の `#タグ` と frontmatter の `tags` のリストを数えます。
タグごとに `inline` と `frontmatter` を分けて数え、`--notes` で
ノートごとの一覧も出します。`#` がタグになるのは行頭か空白の直後だけ
（`(#x)` や `a#b` は本文のまま）、名前が数字だけでもタグではなく、
出す名前は NFC・casefold の形です。大文字小文字や `-`・`_`・空白の違い
で同じになるつづりの組は、`tag_variants` に（件数と該当ノートつきで）
出ます。規則 `tag:inbox => inbox` で、
`plan` はタグのノートの置き場所を出せます:

```console
$ sieve-notes plan examples/vault_tags --rules rules.txt
notes 4
move 3
stay 0
unmatched 1
blocked_collision 0
links_before resolved=2 broken=0 ambiguous=0 fragment_missing=0
links_after resolved=2 broken=0 ambiguous=0 fragment_missing=0
move index.md -> inbox rule=1
move journal.md -> inbox rule=1
move notes/ideas.md -> inbox rule=1
```

`rules.txt` の中身:

```
tag:inbox => inbox
```

```console
$ sieve-notes blocks ./vault/notes/plan.md
dialect document
block frontmatter depth=0 lines=1-3
block heading depth=0 lines=4-4
block paragraph depth=1 lines=6-7
block math depth=1 lines=9-12
block list_item depth=2 lines=14-14
...
```

`blocks` は 1 つのノートの構造を、種類・深さ・行の範囲で出します。
本文は出しません。

```console
$ sieve-notes convert ./vault/notes/plan.md --to outline -o plan-outline.md
kept_as_text_fold_state 0
kept_as_text_block_id 0
kept_as_text_properties 0
kept_as_text_frontmatter 0
kept_as_text_unsupported 0
list_became_paragraphs 0
ordered_list_became_bullets 0
lists_merged 0
output plan-outline.md
```

`convert` はドキュメント形式とアウトライナー形式を相互に変換します。
出力先が既に存在するなら上書きしません（終了符号 2）。`--check` は
もう一方の方言へ変換して戻し、ブロックの構造が往復で保たれるかを、
何も書かずに報告します:

```console
$ sieve-notes convert examples/vault_mixed/overview.md --to outline --check
round_trip same
blocks_shifted 0
```

ブロックがずれる往復（たとえばアウトラインの `collapsed::`・`id::` の
プロパティの行）は `round_trip differs` と、ずれたブロックの数を、
終了符号 1 で報告します。

同梱の健康診断用の vault（`examples/vault_health`。循環・あいまいな名前・
存在しないノート・存在しない見出しを含む 9 ノート）:

```console
$ sieve-notes diagnose examples/vault_health
broken_link 1
ambiguous_link 1
fragment_missing 1
orphan_note 4
duplicate_name 1
empty_note 0
skipped_file 0
a/x.md:0 orphan_note
a/x.md:0 duplicate_name x a/x.md,b/x.md
b/x.md:0 orphan_note
d.md:0 orphan_note
d.md:2 ambiguous_link x
d.md:3 broken_link nope
d.md:4 fragment_missing a#無い見出し
e.md:0 orphan_note
```

`diagnose` は種類ごとの件数を先頭に出し、続いて所見を 1 行ずつ出します
（行番号 0 はノート全体の所見。`x` という名前の 2 つのノートが
`duplicate_name` の 1 グループです）。`--strict` は所見が 1 件でも
あれば終了符号 1 で終わります。

`find` は述語に合うノートを一覧します — `plan` と同じ 8 述語を、
`--where` 1 件に 1 つ、AND で結びます。`--property KEY` はそのプロパティを
持つノートを、`--property KEY=VALUE` はスカラーの値が一致するか、リストが
その値の要素を持つノートを残します。`--property` を繰り返すと、
`--where` と合わせて AND で結ばれます:

```console
$ sieve-notes find examples/vault_wikilink --where tag:plan
notes 2
daily/2026-11-28.md
index.md
```

`diff` は 2 つの vault の観察を比べます — 追加・削除・変更
（`index` の記録かタグの集合）のノートと、リンク状態・孤立ノート数の
全体の差です。本文の行差分ではありません:

```console
$ sieve-notes diff examples/vault_health examples/vault_health
added 0
removed 0
changed 0
same 9
link_states resolved 6->6
link_states broken 1->1
link_states ambiguous 1->1
link_states fragment_missing 1->1
orphan_notes 4->4
```

`plan --rules --explain` は、規則ごとの一致件数（1 件も合わない規則も
出ます）と、どの規則にも決められなかったノートの行を足します:

```console
$ sieve-notes plan examples/vault_health --rules rules.txt --explain
rule 1 matched=0
rule 2 matched=0
rule 3 matched=4
move a/x.md -> lonely rule=3
...
unmatched a.md
unmatched b.md
```

`rules.txt` の中身:

```
tag:plan => tagged
links-to:index => hub
orphan => lonely
```

## 使い方の例

- `sieve-notes index PATH` — vault の関係の観測。
  `--strict` は切れたリンク・あいまいな解決・見つからない断片があったとき
  終了符号 1 で終わります。`--no-names` はリンク先の名前を出さない形、
  `--scope FOLDER` は vault 全体の解決から 1 フォルダだけを報告する形、
  `--explain` は切れたリンクに理由を付ける形、`--aliases` はファイル名で
  見つからない名前だけのリンクを frontmatter の `aliases` の値で解決する
  形にします。
- `sieve-notes diagnose PATH` — vault の所見。種類ごとの件数が先頭です。
  `--strict` は所見が 1 件でもあれば終了符号 1 で終わります。
  `--no-names` は名前を出しません。`--checks markdown|attachments|duplicates`
  が追加の種類を足し、`--aliases` が frontmatter の `aliases` の値に従います。
- `sieve-notes find PATH --where PRED [--where PRED ...]` — `plan` と同じ
  述語に合うノートの一覧（AND 結合）。`--property KEY` と
  `--property KEY=VALUE` がプロパティの条件を足します（AND）。
- `sieve-notes diff PATH_A PATH_B` — 2 つの vault の観察の差
  （本文の行差分ではありません）。
- `sieve-notes blocks FILE` — 1 つのノートのブロックの木。
  `--dialect auto|document|outline` で方言を指定できます。
- `sieve-notes convert FILE --to outline|document -o OUT` — 変換。
  `--indent tab|2|4` で項目の字下げの文字を選び（既定は空白 2 個）、
  `--check` は往復の構造を何も書かずに確かめます。
- `sieve-notes graph PATH` — リンク関係の図
  （`--view links|folders|tree`、`--format svg|dot|mermaid|json`、
  `--scope DIR`、`--depth N`、`--max-nodes N`、`--no-names`、
  `--aliases`、`-o FILE`）。
- `sieve-notes plan PATH` — 置き場所と並び順の計画
  （`--rules FILE`、`--order name|links|backlinks|heading|size`、
  `--order-file FILE`、`--reverse`、`--strict`、`--rules` と併せて `--explain`）。
- `sieve-notes tags PATH` — タグの件数
  （`--notes`、`--no-names`、`--include-hidden-dirs`）。
- `sieve-notes pack PATH --root REL [--root REL ...] [--hops N]
  [--direction out|in|both] [--component] [--template NAME] [--goal TEXT]
  [--constraints TEXT] [--ask LABEL=VALUE ...] [--budget N] [--diet]
  [--aliases] -o OUT [--receipt FILE]` — 選んだノートを 1 つの素材ファイルに梱包
  します（素材の本文と入力値はファイルに書かれ、標準出力には出ません。
  件数と所見の件数だけを出します）。`pack --verify RECEIPT PATH` は
  receipt を vault に再実行し、出力が再現されれば 0、変わっていれば 1
  で終わります。
- `sieve-notes templates` — 梱包用テンプレートの一覧（名前と説明を 1 行
  ずつ）。
- `sieve-notes diet FILE -o OUT` — 1 つのノートの無駄を省いた複製を書き
  出します（リンクの集合は変わりません。省いたトークン数を出します）。
- `sieve-notes chunks FILE --max-tokens N -o DIR` — 1 つのノートを
  トークン数で割った chunk ファイル群（`chunk-001.md`、`chunk-002.md`、…）
  を新しいフォルダに書き出します。
- `sieve-notes reply-check PATH REPLY_FILE (--path REL ... | --receipt
  FILE) [--min-chars N] [--format text|json]` — 返答の引用・数式・ウィキリンクを材料のノートと照らします（引用と数式の文字列は関数から出ません。ハッシュと文字数・行の範囲・一致したパスだけが出ます）。`--path REL` で材料のノートを指定し、`--receipt FILE` で pack の receipt から読みます。
- `sieve-notes rename PATH REL NEW_NAME [--execute] [--undo-log FILE]
  [--format text|json]` — ノートや添付 1 つの名前を変え、他のノートのリンクを同じ対象を指すように書き換えます。既定は予行で、`--execute` が書き込みます（vault の外の `--undo-log FILE` が必須。`undo` がバイト単位で戻します）。
- `sieve-notes diagnose PATH [--checks markdown|attachments|duplicates]
  [--require-key NAME ...] [--strict] [--no-names] [--aliases]
  [--format text|json]` — vault の所見（7 つの基本の語に、`--checks markdown` で `heading_jump` と `fence_no_language`、`--require-key` で `missing_front_key`、`--checks attachments` で `unreferenced_attachment`、`--checks duplicates` で `duplicate_note_content` を足します。チェックの値はカンマで連ねられます）。
- `sieve-notes tasks PATH [--due-month YYYY-MM] [--format text|json|kanban|sankey|gantt|timeline] [--lang ja|en]` — vault のタスク項目（既定は件数のみ。タスクの本文は出ません。`--due-month` は月の期限の件数を足します。期限はタスクの行の最初の `📅 YYYY-MM-DD` か `due:: YYYY-MM-DD` です）。`--format kanban` はタスクを板のコードの文字として書きます（列はタスクの記号に乗り、空の列は出ません。カードの `ticket` にノートのパスと行が乗り、板は先頭の 200 枚まで乗ります）。`--format sankey` はタスクを流れのコードの文字として書きます（ノートと状態ごとに `ノート,状態,件数` の 1 行。状態は `未着手`・`完了`・`その他` の順で、0 件の状態は出ません。走査は先頭の 60 ノートまで乗ります。`docs/diagrams.md`）。この 4 つの文字はモジュール自身の `tasks_kanban_text`・`tasks_sankey_text`・`tasks_gantt_text`・`tasks_timeline_text` の関数を通るので、呼び出す側は標準出力と同じ文字をそのまま受け取れます。`--format gantt` と `--format timeline` は期限つきのタスク（`📅` か `due::` の暦にある日付。状態は `[ ]`・`[/]`・`[x]`）を描き、上限（100 タスク・20 節・最初の日付から 2000 日・1 日 10 件・日付 50 個）を超えたぶんは出さず、そのことを `truncated` と標準エラーの通知で伝えます。
- `sieve-notes export-html PATH NOTE --out DIR [--on-exists error|overwrite|alias]
  [--lang CODE] [--include-frontmatter] [--aliases] [--format text|json]` — ノート 1 つにつき自己完結した HTML ファイルを 1 つ書きます（スクリプトなし、外部参照なし、時刻なし。元の `.md` ファイルは変わりません）。
- `sieve-notes export-site VAULT OUT_DIR [--root REL ...] [--hops N]
  [--direction out|in|both] [--component] [--where PRED ...]
  [--exclude REL ...] [--on-exists error|overwrite] [--lang CODE]
  [--include-frontmatter] [--no-attachments] [--aliases] [--json]` — vault 全体（または選択範囲）をリンクで繋がった静的 HTML として書き出します（`X.md` につき `X.html`、`sitemap.html`、参照された添付の複製。元の `.md` ファイルは変わりません）。
- `sieve-notes calendar PATH --month YYYY-MM [--week-start mon|sun]
  [--format svg|md|html|json] [-o FILE] [--lang ja|en|auto] [--tasks]
  [--aliases] [--include-hidden-dirs]` — 日付のあるノートの 1 か月を七列の格子で描きます（フロントマターの `date`、なければ `YYYY-MM-DD` のファイル名。各日のマスに件数が付き、ノートの名前は出ません。`--tasks` で月の期限のタスクを重ねます。`-o` は新しいファイル 1 つに書き、無指定は標準出力。`docs/calendar.md`）。
- `sieve-notes calendar PATH --year YYYY [--week-start mon|sun]
  [--format svg|md|json] [-o FILE] [--lang ja|en|auto] [--aliases]
  [--include-hidden-dirs]` — 日付のあるノートの 1 年を一枚の格子で描きます（列が週、行が曜日、各日の丸の大きさが件数を運びます。1900〜2999 年。`docs/calendar.md`）。
- `sieve-notes --self-check` — 同梱の小さな試料で、観測と変換が
  期待どおりか確かめます（終了符号 0 / 1 / 2）。

Python からは `index_vault` / `diagnose_vault` / `find_vault` /
`diff_vaults` / `block_tree` / `convert_text` / `convert_check` /
`graph_vault` / `plan_vault` / `tags_vault` の 10 個の関数が同じ形
（`notes_version: 1`）を返します。エディタのためのエンジンもライブラリ
として使えます: `open_note` / `save_note` / `save_note_as` / `create_note`
は本文以外のバイトを 1 つも変えずにノートを読み書きし、`write_recovery` /
`list_recovery` / `discard_recovery` は vault の外に復旧用ファイルを置き、
`build_vault_index`（`resolve_note` / `update_note` / `backlinks` /
`rebuild`）は全体の観測と同じ値を 1 ノートずつで出し、`estimate_tokens`
は表示用の目安を出します。`text_metrics` は本文を 4 つの整数（文字数・
行数・保存時のバイト数・トークン）で測り、`note_paths` /
`attachment_paths` の一覧はフォルダの木にファイルを渡します。
0.8.0 の梱包の補助関数もライブラリ関数です: `pack_vault` / `pack_verify` /
`pack_diff` / `list_templates` / `load_template` / `diet_text` / `chunks`
が同じ契約を返します。0.9.0 の `reply_check` / `paths_from_receipt` /
`rename_vault` もライブラリ関数です: `reply_check` は引用・数式・リンクと合計を返し（引用と数式の文字列は出ません。ハッシュと文字数・行の範囲・一致したパスだけが出ます）、`rename_vault` は計画を返すか、`execute=True` で名前を変えたファイルと書き直したノートのバイトと、`undo_apply_log` と互換の undo ログを書きます。0.10.0 の `tasks_vault` / `render_html_body` / `export_html` もライブラリ関数です: `tasks_vault` は合計とノートごとの件数・行番号を返し（タスクの本文は出ません）、`render_html_body` は HTML の断片を返し、`export_html` は相対出力パスか誤りの語を返します。0.11.0 の `export_vault` もライブラリ関数です: ページ数・添付数・リンクと埋め込みの状態の件数・並べたファイル一覧・安定した `manifest_sha256` を返します。
契約の詳細は `docs/editor.md`・`docs/pack.md`・`docs/reply-check.md`・
`docs/rename.md`・`docs/markdown-checks.md`・`docs/export-html.md`・`docs/export-site.md` に、トークンの見積もりと本文の測定と diet は `docs/tokens.md` にあります。
書き出しが描く記法の一覧は `docs/notation.md` にあります（1 記法 1 つの最小の入力です）。

## 対応する書式

- 内部リンク（別名・見出し・ブロック ID・埋め込み）
- Markdown 形式の相対パスのリンク
- ブロックの参照（`((id))` の形）
- コメント（`%%…%%` と HTML コメント）
- 数式（インライン `$…$`、表示 `$$…$$`）— 範囲と件数を観測します（本文は出しません）
- タグ（本文の `#タグ` と frontmatter の `tags`）— 名前と件数を観測します（タグは印で、中身は解釈しません）
- プロパティ（frontmatter と `key:: value` の行）
- コールアウト（折りたたみ `> [!x]-` を含む）
- ファイルの置き場所とフォルダの構成（既定の除外:
  `.obsidian/`・`.trash/`・`logseq/`・`.git/`）
- 字下げの文字（タブまたは空白 2 個を 1 段として扱います）

書式ごとの出所と、この版の扱いは docs の下にあります:
`docs/formats.md`（対応する書式と公式の文書の出所）・
`docs/properties.md`（ノートのプロパティ）、`docs/vocabulary.md`（閉じた語彙と出力の契約）・
`docs/resolution.md`（リンクの解決の規則とリンクの理由）・
`docs/convert.md`（変換の規則と性質と往復の点検）・
`docs/graph.md`（リンク関係の図と連結成分）・
`docs/plan.md`（置き場所と並び順の計画）・
`docs/tags.md`（タグと `tag:` 述語）・
`docs/diagrams.md`（mermaid と chart の囲みから SVG へ: 記法の表と語と
書き出し）・`docs/canvas.md`（`.canvas` ファイルから SVG へ: 読み込む
形と語）・
`docs/diagnose.md`（vault の所見）・`docs/markdown-checks.md`（`diagnose --checks markdown` と `--require-key` の所見）・`docs/diagnose-checks.md`（添付と重複の所見）・`docs/aliases.md`（別名でのリンク解決）・`docs/find.md`（述語での一覧）・
`docs/diff.md`（vault の比較）・`docs/editor.md`（エディタのための
エンジン: 安全な読み書きと復旧と増分観測）・`docs/tokens.md`
（トークンの見積もりと本文の測定と diet）・`docs/pack.md`（素材の梱包・
receipt・テンプレート・所見）・`docs/reply-check.md`（返答の裏取り）・
`docs/rename.md`（ノートや添付の名前の変更）・`docs/export-html.md`（HTML の書き出し）・`docs/footnotes.md`（脚注の描き方）・`docs/highlight.md`（コードの色分け）・`docs/export-site.md`（vault の書き出し）。

## ライセンス

MIT License。[LICENSE](https://github.com/neguseatama/sieve-notes/blob/main/LICENSE) を参照してください。

Copyright (c) 2026 Kai IWASAKI
