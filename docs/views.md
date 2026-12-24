# The saved views (`views`)

A vault can carry named tables: the conditions of one table (a saved
search and/or the `find --where` predicates; neither means every note)
and the columns of the table, kept in `.sieve-notes/views.json` of the
vault root (the same folder and the same reading as `searches.json` of
`docs/searches.md`). The conditions are exactly the predicates `find`
interprets, and the columns come from a closed list; no new query
language. The reading commands write nothing, the write commands touch
the definition file only, and `view-export` writes its `--out` file —
nothing else ever changes.

```
{"schema": 1, "views": [
  {"name": "下書き一覧", "search": "下書き",
   "columns": ["name", "property:status"],
   "sort": {"column": "name", "order": "desc"}},
  {"name": "優先度", "columns": ["name", "property:priority"],
   "sort": {"column": "property:priority", "order": "desc"},
   "description": "数字の大きい順"}
]}
```

## The definition file

| Field | Rule |
|---|---|
| `name` | required; a string of 1..60 characters, no control character, no leading or trailing whitespace |
| `columns` | required; 1..12 column forms, no duplicates |
| `search` | optional; the name of one saved search of `searches.json` |
| `where` | optional; a non-empty array of predicate strings, 1..20 of them; AND with `search` |
| `sort` | optional; `{"column": C, "order": "asc"|"desc"}` with `C` inside `columns` |
| `description` | optional; a string of up to 200 characters |

The file carries `{"schema": 1, "views": [...]}` with up to 50 views in
file order. An unknown key at the top level or inside one view is
`bad_schema`; the reading allows the fields above only. Two views whose
names fold together (NFKC, case-insensitive — `Ａ` and `a`) are
`duplicate_name`, and the later one stays out of the list. A `search`
name the searches file does not carry is `unknown_search` at the
evaluation, not a read error: the view reads and lists, and only the
commands that build the table refuse. A missing `order` reads as `asc`.

The write commands write the canonical form: indent 2, the key order
`name`, `search`, `where`, `columns`, `sort`, `description` (a key rides
only when the view carries it, and the `sort` keys keep the `column`,
`order` order), one trailing newline, non-ASCII characters as written.
The write goes through a temporary file in the same folder, so a failure
leaves the old file in place. A file that already matches the canonical
form is left untouched, which is why saving the same name with the same
content restores the original bytes, and why removing a view and saving
it back brings the bytes back when the view was the last one.

`--views FILE` reads another file instead of the vault root one (the
same idea as `--searches FILE` of the searches commands), and
`diagnose --views-file FILE` is its diagnose form.

## The columns

| Form | Cell text |
|---|---|
| `name` | the note name without the extension |
| `path` | the vault-relative path |
| `tags` | the tags the `tag:` predicate sees (the folded tag names), joined with `, ` |
| `links_out` | the count of the resolved links of the note (the `links.resolved` count of `index`) |
| `links_in` | the backlink count of the note (the `backlinks` count of `index`) |
| `property:KEY` | the value of the frontmatter property `KEY` |

The `property:KEY` cell keeps the value as written for the string,
number and date types, answers `true` or `false` for a boolean, joins
the items of a list with `, `, and answers the empty text for an empty
value, a missing key and the `other` values (a nested mapping, a block
scalar, a duplicate key). The link counts are decimal integers. The key
matches under the same fold the `property:KEY=VALUE` predicate uses.

| Form | Japanese heading | English heading |
|---|---|---|
| `name` | 名前 | Name |
| `path` | パス | Path |
| `tags` | タグ | Tags |
| `links_out` | リンク（出） | Links out |
| `links_in` | リンク（入） | Links in |
| `property:KEY` | `KEY` | `KEY` |

## The sort rules

The `sort` column orders the rows. A cell whose property type is
`number` (and the `links_*` cells) compares by its value; every other
cell compares as a text, by the folded order (NFC, case-insensitive —
the same fold the `name:` and `path:` predicates match with), with the
written text breaking a fold tie. A row whose cell is empty sits last
for both orders. Rows that compare equal keep the path ascending, and a
view without `sort` is the path ascending. A column that carries both
numbers and texts puts the numbers first.

## The commands

### `views PATH [--counts] [--views FILE]`

The listing: one row per view with the position in the file, the name
and the column count. `--counts` builds every view against the current
vault (one vault index serves every view) and adds `rows=N`; a view
whose conditions refuse answers `invalid` with the word
(`unknown_search`, or `bad_predicate` with the predicate position) and
no count.

```console
$ sieve-notes views examples/vault_views --counts
views 2
1 下書き一覧 2 rows=2
2 優先度 2 rows=4
```

The JSON form carries `totals` (`views`) and, per row, `name`,
`columns`, `search`, `where`, `sort` and `description`, plus `rows`
with `--counts` and `invalid`/`reason` for a refused condition.

### `view-run PATH NAME [--views FILE] [--lang ja|en]`

Builds the table of one view. The name matches exactly (no pattern, no
folding). The text report is the heading line and one line per row, the
cells joined with tabs; `--lang` picks the heading words. The rows cap
at 5000: the table answers the first 5000 rows of the sorted order, and
`totals.notes` keeps the uncapped count with `truncated: true` in the
JSON form. The JSON row carries `path` (the vault-relative path) and
`cells` (one text per column), and `columns` pairs every column form
with its label.

```console
$ sieve-notes view-run examples/vault_views 下書き一覧
名前      status
b       draft
a       draft
```

### `view-export PATH NAME --format csv|md|html --out FILE [--views FILE] [--lang ja|en]`

Writes the same table as one new file. The `--out` path must not exist
(`output_exists`) and must not sit inside the vault
(`output_inside_vault`); the write goes through a temporary file that
replaces nothing on failure, so the run is all or nothing. The cells
ride one rule per format:

- `csv`: UTF-8 with BOM, LF line endings, one heading line, and the
  quoting rule of the `csv` module (a cell that carries `,`, `"` or a
  line break rides inside `"` pairs, a `"` is doubled).
- `md`: one `| a | b |` line per row with the `| --- |` separator line
  second; a `|` inside a cell is written as `\|`.
- `html`: one self-contained `<table>` (the heading row inside
  `<thead>`, the body rows inside `<tbody>`), the charset meta, the
  view name as the title, every text escaped, no script and no outside
  reference.

```console
$ sieve-notes view-export examples/vault_views 優先度 --format csv --out out.csv
view-export csv
rows 4
out out.csv
```

### `view-save PATH NAME --columns COL[,COL...] [--search NAME] [--where PRED ...] [--sort COL[:asc|desc]] [--description TEXT]`

Saves one view. A name that folds to an existing view replaces it in
place; otherwise the view appends at the end of the file. The default
is a dry run: the action word, the resulting view count and the names
of the views the run adds, changes or removes (the change words ride
`--lang ja|en`). A trailing `:asc` or `:desc` of the `--sort` value
picks the order (the default is `asc`); the rest is the column, so a
`property:` column carries its own colons.

```console
$ sieve-notes view-save examples/vault_views 下書き一覧 --columns name,tags
view-save dry_run
views 2
変わる 1
  変わる 下書き一覧
```

`--execute` writes the definition file (the folder `.sieve-notes/` is
created when missing) and nothing else. No undo record is made; the
inverse operation brings the bytes back.

### `view-remove PATH NAME` and `view-rename PATH NAME NEW_NAME`

Remove or rename one saved view (the name matches under the same fold
as the replace of `view-save`). The rename keeps the conditions, the
columns and the description, and the view keeps its place; the new name
must not fold to another view (`duplicate_name`). The dry run is the
default; `--execute` writes the definition file only.

### `diagnose --views [--views-file FILE]`

The saved view findings, the same construction as
`diagnose --searches`: one `view_invalid` per view whose conditions
refuse (the word rides the finding — `unknown_search`, or the reason
word of the `find` grammar for a broken predicate) and one
`view_empty` per well-formed view the current vault builds no row for.
The finding row carries the view name and the number of the view in the
file. A malformed definition file refuses the run with the word of the
defect.

## Error words

The words are closed; the whole-file defects and the write failures
exit 2, and the refused-condition marking exits 1 on the listing.

| Word | Fires when |
|---|---|
| `bad_json` | the file is not readable JSON text |
| `bad_schema` | the shape differs, a key is unknown or `schema` is not 1 |
| `bad_name` | the name is missing, not a string, empty, longer than 60 characters, carries a control character or has leading/trailing whitespace |
| `duplicate_name` | two names fold together (NFKC, case-insensitive) |
| `bad_columns` | `columns` is missing, is empty, carries more than 12 forms or duplicates one |
| `bad_column` | one column is not one of the closed forms, or its `property:` key is empty, padded, carries a control character or the `=` the property predicate reserves |
| `bad_sort` | the sort column is not inside `columns`, or the order is not `asc` or `desc` |
| `bad_where` | `where` is not an array, is empty or carries a non-string |
| `bad_predicate` | a command that builds the table hits a predicate the grammar does not accept; the JSON error carries `view`, `predicate` and the reason word `bad_syntax`, `unknown_predicate` or `bad_glob` |
| `unknown_search` | the `search` name is not in `searches.json` (the view lists as `invalid`, the commands that build its table refuse) |
| `too_many` | the file carries more than 50 views or one `where` carries more than 20 predicates |
| `name_not_found` | `view-run`, `view-export`, `view-remove` or `view-rename` names a view the file does not carry |
| `output_exists` | `view-export` names an existing `--out` file |
| `output_inside_vault` | `view-export` names an `--out` file inside the vault |

## Exit codes

0 = ran / 1 = the listing marks a view whose conditions refuse, or the
findings of `diagnose --views` are present / 2 = cannot run (a broken
definition file, a missing name, a failed write, a refused `--out`,
`input_not_found`, `not_a_directory`, `invalid_option`).
