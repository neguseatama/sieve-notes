# Sieve Notes v0.4.0

[English](https://github.com/neguseatama/sieve-notes/blob/main/README.md) | 日本語

Markdown のノートを集めたフォルダ（ノート用アプリの保管庫。以下 vault）を
読み、次の 6 つを、決定論的に出すコマンドラインの道具です。

1. **ノートの関係の観測** — 一覧・リンク・被リンク・切れたリンク・孤立したノート。
2. **ブロックの木** — 見出し・段落・リスト・コード・表などを、閉じた語彙の木に落とします（本文は出しません）。
3. **ドキュメント ⇄ アウトラインの変換** — 構造木を介した純粋な変換。元のファイルは変えず、新しいファイルに書き出します。
4. **リンク関係の図** — ノートのつながりを、図（`svg`）や、既存の描画ツール向けの文章（`dot`・`mermaid`）、機械向けの形（`json`）で出します。
5. **置き場所と並び順の計画** — どのノートをどこに置けるか、各フォルダのノートがどんな順に並ぶかを、動かす前に出します。
6. **タグ** — 本文の `#タグ` と frontmatter の `tags` が、タグごと・ノートごとに何回使われているかを、観測として出します。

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
`--format json`（`notes_version: 1` の契約）です。

同梱の例の vault（`examples/vault_wikilink`）の graph が描いた図です:

![examples/vault_wikilink のリンクの図](examples/graph-links.svg)

```console
$ sieve-notes graph ./vault --view links --format json
{
  "command": "graph",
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
    "edges": 4,
    "links_outside_scope": 0,
    "nodes": 3
  },
  "view": "links"
}
```

`graph` は同じ関係を図や文章で出します。節点は決まった並び順の
`n1`・`n2`…で、形式をまたいで同じなので、図と JSON を突き合わせられます。
`--no-names` はノート名を見せずに構造だけを共有し、`--max-nodes`
（既定 200）は大きな図を描かずに誤りで止まります。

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

同梱の例の vault（`examples/vault_tags`）のタグ:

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
```

`tags` は、本文の `#タグ` と frontmatter の `tags` のリストを数えます。
タグごとに `inline` と `frontmatter` を分けて数え、`--notes` で
ノートごとの一覧も出します。`#` がタグになるのは行頭か空白の直後だけ
（`(#x)` や `a#b` は本文のまま）、名前が数字だけでもタグではなく、
出す名前は NFC・casefold の形です。規則 `tag:inbox => inbox` で、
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
出力先が既に存在するなら上書きしません（終了符号 2）。

## 使い方の例

- `sieve-notes index PATH` — vault の関係の観測。
  `--strict` は切れたリンク・あいまいな解決・見つからない断片があったとき
  終了符号 1 で終わります。`--no-names` はリンク先の名前を出さない形にします。
- `sieve-notes blocks FILE` — 1 つのノートのブロックの木。
  `--dialect auto|document|outline` で方言を指定できます。
- `sieve-notes convert FILE --to outline|document -o OUT` — 変換。
  `--indent tab|2|4` で項目の字下げの文字を選びます（既定は空白 2 個）。
- `sieve-notes graph PATH` — リンク関係の図
  （`--view links|folders|tree`、`--format svg|dot|mermaid|json`、
  `--scope DIR`、`--depth N`、`--max-nodes N`、`--no-names`、`-o FILE`）。
- `sieve-notes plan PATH` — 置き場所と並び順の計画
  （`--rules FILE`、`--order name|links|backlinks|heading|size`、
  `--order-file FILE`、`--reverse`、`--strict`）。
- `sieve-notes tags PATH` — タグの件数
  （`--notes`、`--no-names`、`--include-hidden-dirs`）。
- `sieve-notes --self-check` — 同梱の小さな試料で、観測と変換が
  期待どおりか確かめます（終了符号 0 / 1 / 2）。

Python からは `index_vault` / `block_tree` / `convert_text` /
`graph_vault` / `plan_vault` / `tags_vault` の 6 つの関数が同じ形
（`notes_version: 1`）を返します。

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
`docs/vocabulary.md`（閉じた語彙と出力の契約）・
`docs/resolution.md`（リンクの解決の規則）・
`docs/convert.md`（変換の規則と性質）・
`docs/graph.md`（リンク関係の図）・
`docs/plan.md`（置き場所と並び順の計画）・
`docs/tags.md`（タグと `tag:` 述語）。

## ライセンス

MIT License。[LICENSE](https://github.com/neguseatama/sieve-notes/blob/main/LICENSE) を参照してください。

Copyright (c) 2026 Kai IWASAKI
