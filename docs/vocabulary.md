# Closed vocabulary and output contract

The words that appear in the output of Sieve Notes 0.4.0 are limited to the
closed lists below. No other word is emitted.

## Link kinds

- `wikilink` — `[[…]]`
- `embed` — `![[…]]`
- `markdown_link` — `[text](path)` (relative paths only; external URLs are not links here)
- `block_ref` — the `((id))` form

External URLs are not counted. Links inside code blocks and inline code are
not counted. Links inside math ranges are not counted either (see Math
below). The form `![alt](image.png)` is counted as `markdown_link`; the
word `embed` is reserved for `![[…]]`.

## Link states

- `resolved` — resolved to exactly one target
- `broken` — no target
- `ambiguous` — more than one target
- `fragment_missing` — the note exists, but the heading or block ID does not

## Block kinds

`heading`, `paragraph`, `list_item`, `code`, `math`, `quote`, `callout`,
`table`, `html`, `rule`, `frontmatter`, `comment`, `properties`.

Each block has a kind, a depth and a line range (1-based, both ends
inclusive). Note bodies are never emitted.

## Math

Math is observed as ranges and counts only. Formulas are never interpreted,
rendered or emitted.

- Display math `$$…$$` is the block kind `math` when the opening `$$` stands
  at the start of a line (up to three spaces of indentation), the same place
  a fenced code block can start. One line that opens and closes (`$$ x $$`,
  also the adjacent form `$$$$`) is one `math` block. A multi-line range
  runs to the next line that contains `$$`; blank lines may be inside and
  belong to the range. Like a fenced code block, an opening `$$` that
  actually closes splits the paragraph it would continue: the paragraph
  ends on the line before, and the `math` block starts on that line.
- A `$$…$$` pair in the middle of a line does not split anything; it counts
  as one inline math range.
- An unclosed `$$` is not math and does not split: the lines stay what they
  were (a paragraph).
- Display math inside a quote (`> $$…`) is not a `math` block. Inside
  outline items, a `$$` item holds its range in the item (like code); no
  `math` row is emitted for it, but it is counted in `math_blocks`.
- Inline math `$…$` lives inside one line: the character after the opening
  `$` is not a blank, the character before the closing `$` is not a blank,
  and the character after the closing `$` is not a digit. A `$` with `\`
  right before it is a character. A `$$…$$` pair on one line that is not at
  a block position (mid-paragraph, in a quote, table or heading) counts as
  one inline math range.
- `$` and `$$` inside code blocks and inline code never start math. In a
  table row the cells are split on `|`, so math never spans a cell boundary.
- Links (all kinds), comments and block references inside math are not
counted. Math outside code is protected as one range; its body is never
emitted.
- `index` reports `math_blocks` (display math ranges) and `math_inline`
(inline math ranges) for the whole vault and for each note, as counts.

## Dialects

- `document` — headings and paragraphs are the basic shape.
- `outline` — all top-level content is a `- ` bullet.

### Dialect detection

After removing a leading frontmatter block, the input is `outline` when every
non-blank top-level (indent 0) line is a `- ` item or a kept line (property,
`%%` / `<!--` comment, or rule). Otherwise it is `document`.
When `--dialect` is given explicitly and differs from the detected dialect,
the exit code is 2 (`dialect_mismatch`).

## Skip reasons

- `symlink_skipped` — symbolic links are not followed
- `too_large` — over the size limit (default 5,000,000 bytes; `--max-file-bytes`)
- `unreadable` — cannot be read (the rest of the run continues)
- `unsupported_encoding` — the encoding is not accepted (the rest of the run continues)
- `file_limit` — files beyond the file-count limit (`--max-files`, default 20,000)

By default only four folders are excluded: `.obsidian/`, `.trash/`,
`logseq/` and `.git/`. Other folders whose names start with a dot are
included. With `--include-hidden-dirs`, everything is included, including
those four. The number of excluded folders is reported as `excluded_dirs`
(an integer).

## Conversion words

- Kept (counts of structures preserved as literal text):
  `kept_as_text_fold_state` (`collapsed:: true`),
  `kept_as_text_block_id` (`^id` and `id:: <value>`),
  `kept_as_text_properties` (other `key:: value` lines),
  `kept_as_text_frontmatter`, and
  `kept_as_text_unsupported` (comments, rules, callouts and similar;
  comments are counted here).
- Structures whose shape changes (exactly three words):
  `list_became_paragraphs`, `ordered_list_became_bullets`, `lists_merged`.

## Graph words

- Views (exactly three): `links`, `folders`, `tree`.
- Formats (exactly four): `svg`, `dot`, `mermaid`, `json`.
- Node kinds (exactly two): `note`, `folder`.

The `graph` JSON carries `view`, `nodes` (`id`, `path`, `kind`, and
`internal_links` in the `folders` view), `edges` (`from`, `to`, `links`) and
`totals` (`nodes`, `edges`, `links_outside_scope`). The node identifiers are
`n1`, `n2`, ... in node order, shared by all formats; with `--no-names` the
`path` value is the identifier. See `docs/graph.md`.

## Tag words

- Tag kinds (exactly two): `inline` (a `#tag` in the body), `frontmatter`
  (an item of the `tags` list of the leading `---` block).
- The `tags` JSON carries `tags` (`name`, `notes`, `occurrences`,
  `inline`, `frontmatter`) and, with `--notes`, `note_tags`; the totals
  carry `notes_with_tags`, `tags_distinct`, `tag_occurrences` and
  `frontmatter_ignored`. The predicate of `plan` is `tag`.
- A tag name is emitted NFC, then casefold; nesting is not summed up. A
  tag is a mark: its content is never interpreted. See `docs/tags.md`.

## Plan words

- Predicates of the rules file (exactly eight): `name`, `path`,
  `property`, `links-to`, `linked-from`, `tag`, `orphan`, `any`.
- Order keys (exactly five): `name`, `links`, `backlinks`, `heading`, `size`.
- State words (exactly four): `move`, `stay`, `unmatched`,
  `blocked_collision`.
- Reasons of a rule defect (exactly five): `bad_syntax`,
  `unknown_predicate`, `bad_glob`, `bad_destination`, `too_many_rules`.

The `plan` JSON carries `mode` (`rules` or `order`), and for `rules` the
`totals`, `plans`, `links_before`, `links_after`, `transitions` (pairs of
link-state words joined by `→`) and `changed_links` (`note`, `line`,
`link_type`, `from`, `to`). For `order` it carries `key`, `folders` and
`unresolved_lines`. See `docs/plan.md`.

## Exit codes

- `index`: 0 = ran / 1 = with `--strict`, at least one of `broken`,
  `ambiguous` or `fragment_missing` is present / 2 = cannot run.
- `blocks`: **0 = ran / 2 = cannot run** (1 is not used).
- `convert`: 0 = converted / 1 = with `--strict`, something was kept or
  changed shape / 2 = cannot run.
- `graph`: **0 = emitted / 2 = cannot run** (1 is not used).
- `plan`: 0 = printed / 1 = with `--strict` and `--rules`, at least one
  `move` or `blocked_collision` / 2 = cannot run.
- `tags`: **0 = printed / 2 = cannot run** (1 is not used).

## Output contract (`notes_version: 1`)

- Output with `--format json` always contains `"notes_version": 1`.
- The public functions `index_vault(path, ...)`,
  `block_tree(text=None, *, path=None, dialect="auto")` and
  `convert_text(text, to, *, indent="2", strict=False)` return a dict in the
  same shape as the CLI (`convert_text` additionally returns `output_text`).
- No absolute path appears in the output. Paths are relative to the given
  folder (POSIX form, `/` separated).
- Per-note fields of `index`: relative path, link counts (by state), counts by
  kind, backlink count, number of folded blocks, number of comments, number
  of display math ranges (`math_blocks`) and of inline math ranges
  (`math_inline`).
  Contents are never emitted, only counts.
- List of broken links: the note's relative path, line number, link kind and
  state word. Link target names are shown by default (intended for local
  use); `--no-names` omits the name field.
- The public functions `graph_vault(path, ...)`, `plan_vault(path, ...)`
  and `tags_vault(path, ...)` return a dict in the same shape as the CLI
  (`graph_vault` additionally returns `output_text`, the rendered
  figure).
- `graph` never writes a file without `-o`; with `-o` it writes exactly the
  one named new file. `plan` never writes a file and never moves one.
  `tags` never writes a file.
- Error words added in 0.3.0: `too_many_nodes` (the node count exceeds
  `--max-nodes`) and `invalid_rules` (a defective rules line; the error
  carries `line` and `reason`). The existing `input_not_found`,
  `not_a_directory`, `invalid_option` and `output_exists` are reused.
