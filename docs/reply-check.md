# The reply check (`reply-check`)

The 0.9.0 `reply-check` compares a reply against the material notes. It
pulls the quotes (blockquotes and `「…」` brackets), the display-math
blocks and the wikilinks out of a reply file, then for each one reports
whether the material contains it and where. The quote and math strings
never leave the function — only their hashes (the first eight hex
characters of the sha256), their char counts, their line ranges and the
match paths. The link target strings are kept (the resolved path, or the
raw target when broken), because a reader needs them to judge the reply.

The public function is `reply_check`; `paths_from_receipt` is the
helper that turns a pack receipt into the material path list.

## The CLI

```
sieve_notes.py reply-check PATH REPLY_FILE (--path REL ... | --receipt FILE)
                       [--min-chars N] [--format text|json]
```

- `PATH` — the vault.
- `REPLY_FILE` — the reply (UTF-8, UTF-8 with BOM or CP932; the same
  decode policy the rest of the engine uses).
- `--path REL` (repeatable) — the material note paths the quotes and
  math are checked against.
- `--receipt FILE` — a pack receipt: its note paths become the material
  (read by `paths_from_receipt`). `--path` and `--receipt` are mutually
  exclusive; one of them is required.
- `--min-chars N` (default 8) — the minimum char count a quote must
  reach before a search runs. A shorter quote is `short` with no
  matches.
- `--format text|json` — the default text output prints only the three
  totals (`quotes`, `math`, `links`); `json` carries the full report.

A path that is neither on disk nor in `buffers` is skipped (the library
API accepts a `buffers` map of unsaved note bodies; the CLI does not).

## The quotes (two types)

| Type | Where | Built from |
|---|---|---|
| `blockquote` | a blockquote range of the reply (`>` lines) | the leading `>` and one optional space of each line are stripped, the lines are joined with `\n`; one range is one row |
| `bracket` | a `「…」` span on one reply line | the text between the brackets; each pair is its own row, and a line may carry several |

A bracket that sits inside a code block or inside another blockquote is
not read (the line numbers of those blocks mask it). A `「` whose closer
`」` is on a later line does not span lines: the rest of the line is
read as text.

Each quote row carries `type`, `start_line`, `end_line`, `chars`,
`sha256`, `level` and `matches`. The `level` is one of the four closed
`REPLY_QUOTE_LEVELS`:

| Level | When | `matches` |
|---|---|---|
| `exact` | the quote string appears verbatim in at least one material note | `{"path", "line"}` per hit (1-based, first occurrence) |
| `spacing` | no exact hit, but the whitespace-collapsed quote appears in the whitespace-collapsed body of at least one note | `{"path"}` per hit (no `line`) |
| `absent` | no hit by either rule | `[]` |
| `short` | the quote is shorter than `--min-chars` | `[]` |

The whitespace collapse turns every run of whitespace (spaces, tabs,
newlines) into one space and strips the ends, so a quote that merely
re-flows reads as `spacing`. The matches are sorted by `path`.

## The math blocks (three levels)

Each display-math block of the reply — `$$…$$` at the start of a line,
the same rule the engine's `math` block kind uses — becomes one math
row, unless the block sits inside a code fence. The comparison is
against the material note's own `math` blocks (the same parser, run on
each material body). Each row carries `start_line`, `end_line`,
`chars`, `sha256`, `level` and `matches`. The `level` is one of three
closed `REPLY_MATH_LEVELS` (no `short`):

| Level | When | `matches` |
|---|---|---|
| `exact` | the block string equals one of a note's math blocks | `{"path"}` per hit |
| `spacing` | no exact hit, but the whitespace-collapsed strings are equal | `{"path"}` per hit |
| `absent` | no hit by either rule | `[]` |

Inline math (`$…$`) is not compared; only display math is.

## The links

Every `[[…]]` wikilink of the reply that sits outside a code fence,
outside inline code and outside an inline math range becomes a link
row. Each row carries `start_line`, `end_line`, `target`, `state`,
`reason`, `in_scope` and `sha256`.

- `target` — the resolved note path, or the raw target string when the
  state is `broken`.
- `state` — one of the closed `LINK_STATES` vocabulary (`resolved`,
  `broken`, `ambiguous`, `fragment_missing`).
- `reason` — one of the closed `LINK_REASONS` vocabulary, or `null`
  when the link is `resolved`.
- `in_scope` — `true` when the resolved target is one of the material
  paths, `false` otherwise (a `broken` link is `false`).
- `sha256` — the first eight hex characters of the sha256 of the raw
  target string.

Embeds (`![[…]]`), markdown links and `((id))` block references are not
part of the link row.

## `paths_from_receipt`

`paths_from_receipt(receipt)` reads a pack receipt (the dict, or a JSON
string, that `pack_vault` writes under the `receipt` key) and returns
the `path` of every entry of its `notes` list, sorted in code point
order — the same order the vault walk produces. An entry without a
`path` is skipped, and an empty list returns `[]`.

## The result shape

The JSON form (`--format json`) carries `quotes`, `math`, `links` and
`totals`. The `totals` carry:

- `quotes` and `quotes_by_level` (every level of `REPLY_QUOTE_LEVELS`,
  even when the count is 0),
- `math` and `math_by_level` (every level of `REPLY_MATH_LEVELS`),
- `links` and `links_by_state` (every state of `LINK_STATES`),
- `links_in_scope`.

The same inputs in always produce the same bytes out (the receipt and
the buffers are read once, the reply is normalized to `\n`, and the
searches walk the material in code point order).

## Vocabulary (closed)

The 0.9.0 command adds these closed sets; no other word is emitted.

| Set | Words |
|---|---|
| `REPLY_QUOTE_LEVELS` (4) | `exact`, `spacing`, `absent`, `short` |
| `REPLY_MATH_LEVELS` (3) | `exact`, `spacing`, `absent` |

The quote type words `blockquote` and `bracket` are the only values of
the `type` field of a quote row. The link rows reuse the existing
`LINK_STATES` and `LINK_REASONS` vocabularies (see `docs/vocabulary.md`
and `docs/resolution.md`); no new link word is added.

## Exit codes

- `reply-check`: **0 = ran (an empty report is a result) / 2 = cannot
  run** (`input_not_found`, `not_a_directory`, `invalid_option`; 1 is
  not used).

## What this version does not do

No bracket nesting across lines (a `「` opens a span that closes on the
same line, or the rest of the line is read as text). No fuzzy match
beyond the whitespace collapse. No comparison of inline math. No
comparison of `((id))` block references. No reflowed quote matching
(the comparison is byte for byte, modulo whitespace runs). No reading
of unsaved buffers from the CLI (the library API keeps the `buffers`
escape hatch of `pack_vault`).
