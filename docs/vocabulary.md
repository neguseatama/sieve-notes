# Closed vocabulary and output contract

The words that appear in the output of Sieve Notes 0.53.0 are limited to the
closed lists below. No other word is emitted.

## Link kinds

- `wikilink` — `[[…]]`
- `embed` — `![[…]]`
- `markdown_link` — `[text](path)` (external URLs are counted too, with a
  `broken` state)
- `block_ref` — the `((id))` form

Links inside code blocks, inline code and math ranges are not counted (see
Math below). External URLs, `[text](#section)` (a self reference) and empty
targets (`[[]]`) are counted — see the "Counted, with special states" list
in `docs/resolution.md`. The form `![alt](image.png)` is counted as
`markdown_link`; the word `embed` is reserved for `![[…]]`.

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
- Error words of the narrowing (exactly two, `GRAPH_ERROR_WORDS`):
  `focus_not_found`, `graph_empty` — both answer the exit code 2.
- Color keys (exactly three, `GRAPH_COLOR_KEYS`): `tag`, `folder`, `none`.
- Themes (exactly two, `GRAPH_THEMES`): `fixed`, `currentcolor`.

The `graph` JSON carries `view`, `nodes` (`id`, `path`, `kind`, and
`internal_links` in the `folders` view), `edges` (`from`, `to`, `links`) and
`totals` (`nodes`, `edges`, `links_outside_scope`). In the `links` view it
also carries `components` (`id` `c1`..., `size`, `paths`), `cycles` (`id`
`s1`..., size 2 or more), `isolated`, the three counts in `totals` and,
with `--color-by tag` or `folder`, `groups` (`key`, `color`, `count`). The
node identifiers are `n1`, `n2`, ... in node order, shared by all formats;
with `--no-names` the `path` value is the identifier. See `docs/graph.md`.

## Tag words

- Tag kinds (exactly two): `inline` (a `#tag` in the body), `frontmatter`
  (an item of the `tags` list of the leading `---` block).
- The `tags` JSON carries `tags` (`name`, `notes`, `occurrences`,
  `inline`, `frontmatter`), the `tag_variants` groups (`names`, `notes`,
  `occurrences`, `paths`) and, with `--notes`, `note_tags`; the totals
  carry `notes_with_tags`, `tags_distinct`, `tag_occurrences`,
  `tag_variants` and `frontmatter_ignored`. The predicate of `plan` is
  `tag`.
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
`link_type`, `from`, `to`). With `--explain` it also carries `rule_matches`
(`rule`, `matched`) and `unmatched_notes` (`path`). For `order` it carries
`key`, `folders` and `unresolved_lines`. See `docs/plan.md`.

## Apply and undo words (exactly five, two results)

The action word is the second word of the first output line of `apply` and
`undo`:

- `dry_run` — the default run of `apply`: nothing is written
- `executed` — the run of `apply --execute`: the vault was written
- `undone` — the vault was restored by `undo`
- `already_undone` — the log was already undone (exit code 0, nothing happens)
- `blocked` — the run stopped before anything was written (exit code 1)

The result word of every `rewrite` row:

- `rewritten` — the link string changed
- `kept` — the link was re-expressed without changing its string

The stop reasons (exit code 1, the `blocked` rows; exactly seven):

- `verification_failed` — the pre-verification or the post-execution check
  found a link whose state or target cannot stay the same, or a destination
  that cannot be created
- `source_changed` — a vault file changed (or appeared or vanished) between
  the plan and the execution
- `unsupported_link` — a move would change the state of a link that no
  rewrite can keep pointing at the same note (a repaired broken link, a
  resolved ambiguity)
- `unsupported_encoding` — a rewritten string cannot be written in the
  file's own encoding (a CP932 quirk included)
- `target_outside_vault` — a destination path contains a symlink
- `undo_state_changed` — the vault differs from the state right after the
  execution (compared file by file with the logged hashes)
- `write_failed` — an operating-system write or move failed; the executed
  steps were rolled back, `leftover` rows name what could not be restored

The row words `move`, `rewrite`, `blocked_collision`, `blocked` and
`leftover` open the report rows; `blocked_collision` is the plan word (a
blocked note does not move).

## Editor words (0.7.0, closed sets)

The library core an editor program uses (`docs/editor.md`) adds these
words; every set is closed and no other word is emitted.

The values of `mode` (exactly two):

- `editable` — the note can be opened and saved back
- `read_only` — the note cannot be saved; `reason` carries why

The values of `newline` (exactly four):

- `lf` — LF line breaks only
- `crlf` — CRLF line breaks only
- `none` — no line break at all
- `mixed` — LF and CRLF together, or a lone CR

The reasons of a `read_only` note and save (exactly six):

- `symlink` — the note or a folder on its path is a symbolic link
- `outside_vault` — the path escapes the vault
- `too_large` — the file is over the engine's file size limit
- `unsupported_encoding` — the bytes are not UTF-8 and not CP932
- `mixed_newline` — the line breaks are mixed, or a lone CR stands in the file
- `unreadable` — the operating system refuses to read the file

The results of a save (exactly five):

- `saved` — the bytes were written (the result carries the new `sha256`)
- `external_change` — the note on disk no longer carries the expected hash;
  nothing was written
- `unencodable` — a character cannot be carried by the encoding (the result
  carries the `line` and `column` of the first one)
- `write_failed` — a write step failed; the `cause` carries why
- `read_only` — the target cannot be saved (with a `reason` as above)

The causes of `write_failed` (exactly four):

- `permission` — the operating system denied the write
- `locked` — a sharing or lock violation (Windows `winerror` 32 / 33)
- `no_space` — the device reports no space
- `other` — every other operating-system error

The extra results of `save_note_as` and `create_note` (exactly two):

- `exists` — the name (or one that differs only in case) is taken
- `invalid_name` — the name breaks a portable-name rule; the `reason`
  carries the rule word

The reasons of `invalid_name` (exactly five):

- `empty` — an empty path or an empty segment
- `reserved_char` — a reserved character or a control character in a segment
- `reserved_name` — a Windows reserved name, or a `.` segment
- `trailing_dot_or_space` — a segment ending in `.` or a space
- `too_long` — a segment over 255 UTF-8 bytes

The recovery reject (exactly one):

- `recovery_inside_vault` — a recovery folder inside the vault is refused

The encodings of the reading core (exactly two): `utf-8` and `cp932`.

## Finding kinds (`diagnose`)

`broken_link`, `ambiguous_link`, `fragment_missing`, `orphan_note`,
`duplicate_name`, `empty_note`, `skipped_file` are always present.
`heading_jump`, `fence_no_language` join `counts` and `findings` when
`diagnose --checks markdown` is given; `missing_front_key` joins them when
`diagnose --require-key NAME` is given; `unreferenced_attachment` joins
them when `diagnose --checks attachments` is given and
`duplicate_note_content` joins them when `diagnose --checks duplicates`
is given. The seven base kinds are byte-identical to the report without
the flags. A finding row carries `note`, `line` (0 = the whole note, 1 =
the frontmatter), `kind`, and where they apply `name` (the link target
name, the folded duplicate name, the skip reason, the `<prev>-<this>`
heading levels, the required key or the content checksum) and `paths`
(the members of a `duplicate_name` or `duplicate_note_content` group).
See `docs/diagnose.md`, `docs/markdown-checks.md` and
`docs/diagnose-checks.md`.

## Link reasons (`index --explain`, exactly nine)

`no_such_note`, `no_such_attachment`, `empty_target`, `no_such_block_id`,
`heading_missing`, `block_id_missing`, `several_notes`,
`several_attachments`, `several_block_owners`. A `several_*` row also
carries `candidates` (the ascending candidate paths). See
`docs/resolution.md`.

## Note diff states (`diff`, exactly four)

`added`, `removed`, `changed`, `same`. A `changed` row carries `fields`
(`field`, `a`, `b`); the field names are the `index` per-note fields
(`links.<state>`, `links_by_type.<kind>`, `backlinks`, `collapsed_blocks`,
`comments`, `math_blocks`, `math_inline`) and `tags`. See `docs/diff.md`.

## Round-trip results (`convert --check`, exactly two)

`same`, `differs`. The check also reports `blocks_shifted` (the number of
blocks that do not line up after the round trip). See `docs/convert.md`.

## Pack, diet and chunks words (0.8.1, closed sets)

The 0.8.1 commands add these closed sets; no other word is emitted. See
`docs/pack.md` and `docs/tokens.md`.

- Diet rules (exactly four): `fullwidth_alnum`, `trailing_space`,
  `blank_runs`, `space_runs`.
- Pack granularities (exactly four): `full`, `sections`, `outline`, `info`.
- Pack directions (exactly three): `out`, `in`, `both`.
- Pack inspection words (exactly four): `outside_reference`, `broken_link`,
  `placeholder_unfilled`, `over_budget`.
- Pack verify words (exactly two): `reproduced`, `changed`.
- Pack verify causes (exactly four): `note_changed`, `note_missing`,
  `template_changed`, `buffer_not_verifiable`.
- Pack error words (exactly seven): `no_sections`, `unknown_template`,
  `unknown_placeholder`, `ask_missing`, `bad_selection`, `output_exists`,
  `output_inside_vault`.
- Pack placeholder words (exactly seven): `materials`, `note.count`,
  `note.paths`, `context.diagnostics`, `context.changes`, `goal`,
  `constraints`. The `ask:LABEL`, `ask?:LABEL` and `select:A|B|C` forms
  carry the user-supplied label or options; a missing one is reported as
  `ask_missing`.
- Pack template names (exactly eleven): `basic`, `check`, `transform`,
  `rewrite`, `research`, `design`, `triage`, `summarize`, `document`,
  `math_verify`, `fix_from_diff`.

## Reply check words (0.9.0, closed sets)

The 0.9.0 `reply-check` command adds these closed sets; no other word is
emitted. See `docs/reply-check.md`.

- Reply quote types (exactly two): `blockquote` (a `>` range of the
  reply), `bracket` (a `「…」` span on one reply line).
- Reply quote levels (exactly four): `exact`, `spacing`, `absent`,
  `short`. The `short` level is for a quote shorter than `--min-chars`.
- Reply math levels (exactly three): `exact`, `spacing`, `absent` (no
  `short` — a math block is never too short).

The link rows reuse the existing `LINK_STATES` and `LINK_REASONS`
vocabularies; no new link word is added.

## Rename words (0.9.0, closed sets)

The 0.9.0 `rename` command adds these closed sets; no other word is
emitted. See `docs/rename.md`.

- Rename error words (exactly three): `not_found`, `case_only`,
  `target_exists`. `case_only` is a rename that differs from the
  current name only in case; `target_exists` is a name (or one that
  differs only in case) already taken in the same folder.
- Rename plan word (exactly one): `ambiguous_kept` — the rows that hold
  the ambiguous name-only links kept unchanged (an ambiguous link is
  never rewritten).

The execution stops reuse the existing `apply` words (`source_changed`,
`verification_failed`, `write_failed`, `unsupported_link`); the
name-rule words reuse the closed `NAME_ERRORS` vocabulary; the existing
`invalid_option`, `output_exists`, `input_not_found` and
`not_a_directory` are reused.

## Exit codes

- `index`: 0 = ran / 1 = with `--strict`, at least one of `broken`,
  `ambiguous` or `fragment_missing` is present / 2 = cannot run.
- `diagnose`: 0 = ran / 1 = with `--strict`, at least one finding is
  present / 2 = cannot run.
- `find`: **0 = ran (an empty list is a result) / 2 = cannot run** (1 is
  not used).
- `diff`: **0 = compared (a difference is a result) / 2 = cannot run** (1
  is not used).
- `blocks`: **0 = ran / 2 = cannot run** (1 is not used).
- `convert`: 0 = converted, or with `--check` the round trip is `same` /
  1 = with `--strict`, something was kept or changed shape, or with
  `--check` the round trip is `differs` / 2 = cannot run.
- `graph`: **0 = emitted / 2 = cannot run** (1 is not used).
- `plan`: 0 = printed / 1 = with `--strict` and `--rules`, at least one
  `move` or `blocked_collision` / 2 = cannot run.
- `tags`: **0 = printed / 2 = cannot run** (1 is not used).
- `pack`: 0 = the materials file (and the optional receipt) were written /
  2 = cannot run (any `PACK_ERROR_WORDS`, plus the reused `input_not_found`,
  `not_a_directory`, `invalid_option`).
- `pack --verify`: 0 = reproduced / 1 = changed / 2 = cannot run.
- `templates`: **0 = listed / 2 = cannot run** (1 is not used).
- `diet`: 0 = the dieted file was written / 2 = cannot run.
- `chunks`: 0 = the chunk files were written / 2 = cannot run.
- `reply-check`: **0 = ran (an empty report is a result) / 2 = cannot
  run** (1 is not used).
- `rename`: 0 = the plan was returned, or the rename was executed / 1
  = the execution was blocked (`source_changed`,
  `verification_failed`, `write_failed`) / 2 = cannot run (the
  `RENAME_ERROR_WORDS`, plus the reused `input_not_found`,
  `not_a_directory`, `invalid_option`, `output_exists`,
  `invalid_name`).
- `tasks`: **0 = ran (an empty report is a result) / 2 = cannot run**
  (1 is not used).
- `export-html`: 0 = the HTML file was written / 2 = cannot run (the
  `EXPORT_HTML_ERROR_WORDS`).
- `export-site`: 0 = the site was written / 2 = cannot run (the
  `EXPORT_SITE_ERROR_WORDS`).

## Output contract (`notes_version: 1`)

- Output with `--format json` always contains `"notes_version": 1`.
- The public functions `index_vault(path, ...)`, `block_tree(text=None, *,
  path=None, dialect="auto")`, `convert_text(text, to, *, indent="2",
  strict=False)`, `graph_vault(path, ...)`, `plan_vault(path, ...)` and
  `tags_vault(path, ...)` return a dict in the same shape as the CLI
  (`convert_text` additionally returns `output_text`). The 0.5.0 commands
  add the functions `diagnose_vault(path, ...)`, `find_vault(path, *,
  predicates=[...])`, `diff_vaults(path_a, path_b, ...)` and
  `convert_check(path, to, ...)`, all with the same contract.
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
  `tags` never writes a file. `pack` writes the materials file and an
  optional receipt file (both new; an existing file is `output_exists`, a
  materials file inside the vault is `output_inside_vault`); the materials
  body and the input values never reach stdout or stderr. `diet` writes the
  dieted copy; `chunks` writes the chunk files into a new folder.
- Error words added in 0.3.0: `too_many_nodes` (the node count exceeds
  `--max-nodes`) and `invalid_rules` (a defective rules line; the error
  carries `line` and `reason`). The existing `input_not_found`,
  `not_a_directory`, `invalid_option` and `output_exists` are reused.
- The 0.8.1 functions `pack_vault`, `pack_verify`, `pack_diff`,
  `list_templates`, `load_template`, `diet_text`, `chunks`,
  `estimate_tokens` and `text_metrics` are public; `pack_vault` returns
  the final `text`, the per-note `notes`, the `totals`, the `inspection`
  and the `receipt` (every input that influences the output; note bodies
  are not in the receipt).
- The 0.9.0 functions `reply_check` and `rename_vault` are public, and
  so is the helper `paths_from_receipt`. `reply_check` returns
  `quotes`, `math`, `links` and `totals`; the quote and math strings
  never appear in the result (only their hashes, char counts, line
  ranges and match paths), and the link target strings do appear (the
  resolved path, or the raw target when broken). `rename_vault` returns
  the plan (`path`, `new_name`, `new_path`, `moves`, `rewrites`,
  `ambiguous_kept`, the counts) and, with `execute=True`, writes the
  renamed file and the spliced note bytes through a temporary file, and
  writes an undo log compatible with `undo_apply_log` (the log carries
  no note bodies — only paths, link target strings, spans and hashes).

## Tasks and export-html words (0.10.0, closed sets)

The 0.10.0 `tasks` and `export-html` commands add these closed sets; no
other word is emitted. See `docs/markdown-checks.md` and
`docs/export-html.md`.

- Diagnose checks (exactly three): `markdown`, `attachments` and
  `duplicates` (the values of `--checks`; several values can be
  comma-joined or the flag can be repeated).
- Task kinds (exactly three): `open` (`[ ]`), `done` (`[x]`/`[X]`) and
  `other` (`[c]` with any other single character). The task text is never
  emitted; only the counts and the line numbers per note are.
- Export-html `on_exists` words (exactly three): `error` (the default,
  returns `output_exists`), `overwrite` and `alias` (appends `-2`,
  `-3`, ... to the stem).
- Export-html error words (exactly five): `input_not_found`,
  `not_a_directory`, `output_exists`, `output_inside_vault` and
  `invalid_option`. `output_inside_vault` is reported when `out_dir` is
  the vault or sits inside it; the existing words are reused.

The 0.10.0 functions `tasks_vault`, `render_html_body` and `export_html`
are public. `tasks_vault` returns `totals` (`notes`, `notes_with_tasks`,
`open`, `done`, `other`) and `notes` (`note`, `open`, `done`, `other`,
`lines` — only the notes with tasks, sorted by path); the task text never
appears. `render_html_body(text)` returns an HTML fragment string (no
`<html>`/`<head>`/`<body>`); `export_html(vault, note, out_dir, ...)`
returns `{"path": REL, "exit_code": 0}` on success or an error dict on
failure (the original `.md` file is never touched, and the same input
always produces byte-identical output).

## Export-site words (0.11.0, closed sets)

The 0.11.0 `export-site` command adds these closed sets; no other word
is emitted. See `docs/export-site.md`.

- Export-site `on_exists` words (exactly two): `error` (the default,
  returns `output_exists`) and `overwrite`. `alias` is refused with
  `invalid_arguments`.
- Export-site link states (exactly five): `resolved`, `outside`,
  `broken`, `ambiguous`, `fragment_missing`. `outside` is the state of a
  wikilink that resolves to a note outside the selection; the other
  four reuse the existing link-state words.
- Export-site embed states (exactly two): `attached` (an image or
  non-image attachment that exists in the vault) and `unresolved` (the
  attachment does not exist, or the path contains `..`). Note embeds
  are not counted.
- Export-site error words (exactly seven): `input_not_found`,
  `not_a_directory`, `output_exists`, `output_inside_vault`,
  `output_collision`, `invalid_arguments` and `invalid_option`.
  `output_collision` is reported when a note named `sitemap.md` or an
  attachment named `sitemap.html` exists in the vault (it would collide
  with the generated sitemap); the existing words are reused.
- Export-site image extensions (exactly six): `png`, `jpg`, `jpeg`,
  `gif`, `svg`, `webp`.
- Export-site notice words (exactly one, `EXPORT_SITE_NOTICE_WORDS`,
  0.38.0): `graph_empty` — `--graph-page` on a vault without notes
  writes no `graph.html` and reports the notice in the return value
  (`notices`) and the text summary (`notices graph_empty`); a notice is
  not an error, the exit code stays 0.

The 0.11.0 function `export_vault` is public. It returns
`{"notes_version": 1, "command": "export-site", "pages": N,
"attachments": M, "links": {...}, "embeds": {...}, "files": [...],
"manifest": [...], "manifest_sha256": SHA, "exit_code": 0}` on success
(the `manifest_sha256` is stable for the same selection), or an error
dict on failure. The `render_html_body` image fix (`![alt](path)` →
`<img>` for allowed relative paths, or the alt text otherwise) is the
only change to the `export-html` output.

## Property words (0.28.0, closed sets)

The properties of a note (the leading `---` YAML or `+++` TOML region)
come with their own closed lists. See `docs/properties.md`.

- Region formats (exactly three): `yaml`, `toml`, `none`.
- Property types (exactly seven): `string`, `number`, `boolean`, `date`,
  `list`, `empty`, `other`. The definition files use the first five
  (`empty` and `other` are not definable).
- Ops (exactly five): `set`, `remove`, `rename_key`, `list_add`,
  `list_remove`.
- Rejection words (exactly five): `not_editable`, `type_mismatch`,
  `no_properties`, `key_exists`, `key_missing`.
- Property finding kinds (exactly four, the last four of
  `FINDING_KINDS`): `property_missing_required`,
  `property_type_mismatch`, `property_value_not_allowed`,
  `property_key_variant`.
- Definition error reasons (exactly eight): `unreadable`, `bad_json`,
  `bad_schema`, `unknown_key`, `bad_type`, `bad_values`, `bad_required`,
  `bad_text`. The text report carries the word `invalid_properties` with
  the key name and the reason.
- The `props-apply --format` values (exactly two): `yaml` and `toml` —
  the region a note without properties gets when a `set` opens one. The
  report of `props-apply` is text only.
- The undo rows of a `props-apply` run: `line_edit NOTE:LINE A->B` (the
  report of `undo`), with the line counts the run changed.
- The `props-inventory` rows: `key`, `notes`, `paths`, `types`,
  `values` (`value`, `count`, `paths`) and the `key_variants` groups.
  The variant fold of the keys (and of the `tag_variants` groups of
  `tags`): one leading `#` dropped, then NFKC, casefold, and every `-`,
  `_` and blank character removed.
- The error words the new commands report: the existing closed error
  words (`input_not_found`, `not_a_directory`, `invalid_option`,
  `output_exists`, `unsupported_encoding`) and, per note, the skip words
  (`too_large`, `unreadable`) and `unencodable` (a new character the
  note encoding cannot carry).

## Diagram words (0.28.0, closed sets)

The ` ```mermaid ` fence renders under a closed subset; see
`docs/diagrams.md`.

- Directions (exactly five): `td`, `tb`, `bt`, `lr`, `rl` (`tb` reads as
  `td`; an omitted direction reads as `td`).
- Node shapes (exactly five): `square`, `round`, `stadium`, `diamond`,
  `circle` (the shapes outside the list draw as squares).
- Link styles (exactly three): `solid`, `dotted`, `thick`.
- Error words (exactly nine, no SVG): `missing_header`, `bad_direction`,
  `unclosed_label`, `bad_edge`, `bad_node`, `too_large`,
  `unsupported_diagram_type`, `bad_slice`, `bad_value` (the last two
  answer the mermaid pie).
- Notice words (exactly eight, the render continues):
  `unsupported_subgraph`, `unsupported_style`, `unsupported_click`,
  `unsupported_shape`, `unsupported_link_type`, `unsupported_directive`,
  `unsupported_label_markup`, `self_loop_skipped`.
- The finding kinds of `diagnose --checks mermaid` (exactly two):
  `mermaid_syntax_error`, `mermaid_unsupported`.
- The input error words of the `diagram` command: `input_not_found`,
  `not_a_directory`, `block_not_found`, `output_exists`,
  `unsupported_encoding`, `too_large`, `unreadable`, `invalid_option`.
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`ノード N、線 M の図` /
  `diagram with N nodes and M edges`, `ガントチャート` / `Gantt chart`,
  `ER図` / `ER diagram`) and the one line under a figure
  with notices (`N 行は描いていません` / `N line(s) are not drawn`).
- The marker id of the figure SVGs: the per-document number in document
  order (`arrow-1`, `arrow-2`, ...); the standalone `diagram` SVG keeps
  `arrow`.
- The fixed classes of the SVG: `node` (one group per node), `edge` (one
  path per edge) and `edge-label` (one text per labeled edge); the
  colors ride `currentColor` and `none`, and every coordinate carries
  one decimal.

## Math words (0.29.0, closed sets)

The math conversion turns one `$...$` or `$$...$$` expression into
MathML; see `docs/math.md`.

- The reason words (exactly five): `unsupported_command`,
  `unsupported_environment`, `unbalanced`, `empty`, `macro_recursion`.
- The finding kind of `diagnose --checks math` (exactly one):
  `math_not_rendered` (the finding carries the note,
  the note line, the `reason` and the `command`; the body of the
  expression is not reported).
- The checks of `diagnose --checks` (exactly six): `markdown`,
  `attachments`, `duplicates`, `mermaid`, `math`, `chart` (0.35.0 adds
  `canvas`; the list is exactly seven, see the canvas words below).
- The return value of `latex_to_mathml`: the keys `command` (the name of
  the first command or environment that stopped the render, `null` for
  the other reasons), `mathml`, `reason` and `state`.
- The return value of `latex_to_unicode`: the keys `text` and `state`
  (`converted` or `not_converted`; no partial conversion).
- The marker id of the diagram figures rides the document numbering
  above; the `diagram` command with `--json -o FILE` writes the SVG file
  and prints the JSON summary.

## Chart words (0.30.0, closed sets)

The ` ```chart ` fence renders the bar, the line and the pie charts
under a closed notation; see `docs/diagrams.md`.

- The chart kinds (exactly three): `bar`, `line`, `pie`.
- The error words (exactly eleven, no SVG): `missing_type`, `bad_type`,
  `missing_labels`, `missing_values`, `length_mismatch`, `bad_number`,
  `bad_value`, `bad_line`, `unclosed_list`, `mixed_values_and_series`,
  `too_large`.
- The notice words (exactly two, the render continues):
  `unsupported_key`, `duplicate_key` (the later line of one key wins).
- The finding kinds of `diagnose --checks chart` (exactly two, the last
  two of `FINDING_KINDS`): `chart_syntax_error`, `chart_unsupported`.
- The limits: 24 labels, 6 series, 12 pie elements, 60 characters for
  one label, title, unit or series name.
- The data colors (exactly eight, in order): `#0072B2`, `#E69F00`,
  `#009E73`, `#D55E00`, `#CC79A7`, `#56B4E9`, `#F0E442`, `#999999` (the
  ninth element rides the first again); the point shapes of the line
  series (exactly six, in order): `circle`, `square`, `triangle`,
  `diamond`, `plus`, `cross`.
- The fixed classes of the SVG: `chart-title`, `chart-axis`,
  `chart-grid`, `chart-label`, `chart-value`, `chart-legend`,
  `chart-bar`, `chart-line`, `chart-point`, `chart-slice`; the SVG
  carries no `id`, no script and no marker.
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`棒グラフ` / `bar chart`, `折れ線グラフ` /
  `line chart`, `円グラフ` / `pie chart`; the title follows). The note
  line under a figure rides the diagram word above.
- The return values of `render_chart`: the keys `svg`, `notices`,
  `errors`, `series` and `points`; `find_chart_blocks` returns `index`,
  `start`, `end` and `body`. `render_mermaid` answers the state diagrams
  with the `nodes`/`edges` shape, the pie charts with the
  `series`/`points` shape, the gantt charts with the `sections`/`tasks`
  shape and the ER diagrams with the `entities`/`relations` shape.

## Gantt and ER words (0.31.0, closed sets)

The ` ```mermaid ` fence draws the gantt charts and the ER diagrams
under two closed subsets; see `docs/diagrams.md`.

- The gantt tags (exactly three): `done`, `active`, `crit`; the tags
  outside the list (e.g. `milestone`, `vert`) ride the notice
  `unsupported_tag` and the task draws as the plain task.
- The gantt directive heads that ride the notice
  `unsupported_directive` (exactly nine): `axisFormat`, `tickInterval`,
  `excludes`, `includes`, `todayMarker`, `weekday`, `weekend`,
  `inclusiveEndDates`, `topAxis`.
- The gantt error words (exactly nine, no SVG): `missing_header`,
  `unsupported_date_format`, `bad_task`, `bad_date`, `bad_duration`,
  `unknown_id`, `duplicate_id`, `no_tasks`, `too_large`.
- The gantt notice words (exactly three, the render continues):
  `unsupported_directive`, `unsupported_click`, `unsupported_tag`.
- The gantt limits: 100 tasks, 20 sections, 2000 days of the whole
  period, 60 characters for one name (the title, a section, a task, an
  id). The day widths ride the period (16, 8, 4, 2 per day) and the
  ticks sit 7, 14, 28 or 56 days apart.
- The ER directions (exactly five): `tb`, `td`, `lr`, `rl`, `bt` (`tb`
  reads as `td`; the default is `lr`).
- The ER error words (exactly eight, no SVG): `missing_header`,
  `bad_direction`, `bad_entity`, `bad_relation`, `bad_cardinality`,
  `unclosed_block`, `bad_attribute`, `too_large`.
- The ER notice words (exactly five, the render continues):
  `unsupported_style`, `unsupported_click`, `unsupported_directive`,
  `unsupported_attribute_comment`, `self_loop_skipped`.
- The ER cardinality pairs (exactly four on one side): `||`, `|o`, `}o`,
  `}|` on the left and `||`, `o|`, `o{`, `|{` on the right; the line
  rides `--` (solid) or `..` (dotted, `stroke-dasharray="4 3"`).
- The ER limits: 100 entities, 200 relations, 50 attributes of one
  entity, 60 characters for one name, label, type or key text.
- The fixed classes of the two SVGs: `gantt-grid`, `gantt-section`,
  `gantt-label`, `task` (with `task-done`, `task-active`, `task-crit`)
  and `node entity`, `entity-name`, `entity-attr`, `edge`,
  `edge-label`; the two SVGs carry no marker and no `id`.
- The `--json` counts of `diagram`: the gantt answers `sections` and
  `tasks`, the ER diagram answers `entities` and `relations`.

## Saved search words (0.32.0, closed sets)

The named searches of a vault live in `.sieve-notes/searches.json`;
see `docs/searches.md`.

- The error words (exactly eight): `bad_json`, `bad_schema`,
  `bad_name`, `duplicate_name`, `bad_where`, `bad_predicate`,
  `too_many`, `name_not_found`. A broken predicate carries the reason
  word of the `find` grammar as `reason`: `bad_syntax`,
  `unknown_predicate` or `bad_glob`.
- The finding kinds of `diagnose --searches` (exactly two):
  `search_invalid` (the reason word rides the finding) and
  `search_empty`.
- The limits: 100 searches, 20 predicates of one search, 60 characters
  for one name, 200 characters for one description.
- The fixed human words (Japanese and English, `--lang ja|en`): the
  change kinds of the dry run of `search-save`, `search-remove` and
  `search-rename` (`増える` / `added`, `変わる` / `changed`,
  `減る` / `removed`).
- The return values: `read_searches` answers `searches` and `errors`
  (one error record per defect, the whole-file defects without a search
  number), `searches_vault` answers `totals` (`searches`) and one row
  per search (`search`, `name`, `predicates`, and with `--counts`
  `where`, `description`, `matches` or `invalid` with `reason`),
  `run_search` answers the `find` shape with the command word
  `search-run`, and `save_search` / `remove_search` / `rename_search`
  answer the action (`dry_run` / `executed`), the totals and the
  `added` / `changed` / `removed` name lists.

## Saved view words (0.33.0, closed sets)

The named tables of a vault live in `.sieve-notes/views.json`;
see `docs/views.md`.

- The column forms (exactly six): `name`, `path`, `tags`,
  `links_out`, `links_in` and the `property:KEY` form.
- The error words (exactly twelve): `bad_json`, `bad_schema`,
  `bad_name`, `duplicate_name`, `bad_columns`, `bad_column`,
  `bad_sort`, `bad_where`, `bad_predicate`, `unknown_search`,
  `too_many`, `name_not_found`. A broken predicate carries the reason
  word of the `find` grammar as `reason`: `bad_syntax`,
  `unknown_predicate` or `bad_glob`; the export refusals ride the
  existing words `output_exists` and `output_inside_vault`.
- The finding kinds of `diagnose --views` (exactly two):
  `view_invalid` (the word rides the finding) and `view_empty`.
- The limits: 50 views, 12 columns of one view, 20 predicates of one
  `where`, 5000 rows of one table, 60 characters for one name, 200
  characters for one description.
- The fixed human words (Japanese and English, `--lang ja|en`): the
  column headings (`名前` / `Name`, `パス` / `Path`, `タグ` / `Tags`,
  `リンク（出）` / `Links out`, `リンク（入）` / `Links in`, a
  `property:KEY` column is headed with the `KEY`) and the change kinds
  of the dry run of `view-save`, `view-remove` and `view-rename`
  (`増える` / `added`, `変わる` / `changed`, `減る` / `removed`).
- The return values: `read_views` answers `views` and `errors` (one
  error record per defect, the whole-file defects without a view
  number), `views_vault` answers `totals` (`views`) and one row per
  view (`view`, `name`, `columns`, and with `--counts` `search`,
  `where`, `sort`, `description`, `rows` or `invalid` with `reason`),
  `run_view` answers the `columns` (key and label), the `rows`
  (`path` and `cells`) and the `totals` (`notes`, `truncated` when the
  cap cut rows), `export_view` answers the `format`, the `out`, the
  totals (`notes`, `rows`), and `save_view` / `remove_view` /
  `rename_view` answer the action (`dry_run` / `executed`), the totals
  and the `added` / `changed` / `removed` name lists.

## Diagram and math words (0.34.0, closed sets)

The ` ```mermaid ` fence draws the sequence diagrams, the mind maps and
the timelines; see `docs/diagrams.md`. The words ride the same finding
kinds the other mermaid subsets carry (`mermaid_syntax_error` and
`mermaid_unsupported`).

- The error words of the sequence diagrams (exactly four):
  `missing_header`, `bad_participant`, `bad_message`, `too_large`.
- The notice words of the sequence diagrams (exactly five):
  `unsupported_arrow`, `unsupported_subgraph`,
  `unsupported_directive`, `unsupported_style`, `self_loop_skipped`.
- The error words of the mind maps (exactly five): `missing_header`,
  `bad_indent`, `multiple_roots`, `bad_node`, `too_large`.
- The notice words of the mind maps (exactly three):
  `unsupported_shape`, `unsupported_style`, `unsupported_directive`.
- The error words of the timelines (exactly five): `missing_header`,
  `bad_period`, `bad_event`, `bad_section`, `too_large`.
- The notice words of the timelines (exactly two):
  `unsupported_directive`, `unsupported_style`.
- The limits: 20 participants and 200 messages of one sequence diagram
  with 200 characters for one message text or display name; 200 nodes,
  a depth of 8 and 60 characters for one node text of one mind map;
  50 periods, 10 events of one period, 20 sections and 60 characters
  for one text of one timeline.
- The fixed human words (Japanese and English, `--lang ja|en`) of the
  `aria-label`: `シーケンス図` / `Sequence diagram`,
  `マインドマップ` / `Mind map`, `年表` / `Timeline` (the `title`
  follows).
- The math conversion draws the equation environments (exactly
  thirteen): `align`, `align*`, `flalign`, `flalign*`, `eqnarray`,
  `eqnarray*`, `equation`, `equation*`, `multline`, `multline*`,
  `gather*`, `Vmatrix`, `smallmatrix`; see `docs/math.md`. The
  environments that stay outside (exactly six): `CD`, `alignat`,
  `alignat*`, `subequations`, `displaymath`, `math`.

## Canvas words (0.35.0, closed sets)

The `.canvas` files (JSON Canvas 1.0) draw under a closed subset; see
`docs/canvas.md`.

- The node types (exactly four): `text`, `file`, `link`, `group`.
- The sides (exactly four): `top`, `right`, `bottom`, `left`; the ends
  (exactly two): `none`, `arrow`.
- The colors (exactly six, in order): `#D32F2F`, `#F57C00`, `#F9A825`,
  `#388E3C`, `#0097A7`, `#7B1FA2` (a `#RGB`/`#RRGGBB` hex reads in
  lowercase).
- The error words (exactly nine, no SVG): `bad_json`, `bad_schema`,
  `bad_node`, `duplicate_id`, `bad_edge`, `unknown_node`, `bad_color`,
  `no_nodes`, `too_large`.
- The notice words (exactly one, the draw continues): `file_missing`.
- The finding kinds of `diagnose --checks canvas` (exactly two, the last
  two of `FINDING_KINDS`): `canvas_invalid`, `canvas_file_missing`.
- The input error words of the `canvas` command: `input_not_found`,
  `not_a_directory`, `output_exists`, `unsupported_encoding`,
  `too_large`, `unreadable`, `invalid_option`.
- The limits: 500 nodes, 1000 arrows, an absolute coordinate up to
  100000, a whole-canvas width and height up to 20000, and a `text`
  field that reads up to 2000 characters (a longer text cuts at the
  limit).
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`キャンバス` / `Canvas`) and the one line
  under a figure with notices (`見つからないファイル N 件` /
  `N missing file(s)`).
- The marker ids of the SVG: one per head color, numbered in the
  document order (`arrow-1`, `arrow-2`, ...); the standalone `canvas`
  SVG keeps `arrow` first (`arrow-2` follows when a second head color
  rides).
- The fixed classes of the SVG: `canvas-group`, `canvas-group-label`,
  `canvas-node` (one group per node with `canvas-text`, `canvas-file`
  or `canvas-link`), `canvas-broken`, `edge` (one path per edge) and
  `edge-label`; the colors ride `currentColor` and the node colors, and
  every coordinate carries one decimal.
- The return values of `render_canvas`: the keys `svg`, `notices`,
  `errors`, `nodes`, `edges` and `groups`; `list_canvases` answers the
  rows of the `canvases` command.

## Class words (0.36.0, closed sets)

The ` ```mermaid ` class diagrams draw under a closed subset; see
`docs/diagrams.md`.

- The relation tokens (exactly eight): `<|--`, `*--`, `o--`, `-->`,
  `..>`, `..|>`, `--`, `..`. The reversed forms (`--|>`, `--*`, `--o`,
  `<--`, `<..`, `<|..`) read as `bad_relation`.
- The relation kinds of the markers (exactly six): `inherit`,
  `compose`, `aggregate`, `associate`, `depend`, `realize` (the plain
  lines carry no marker).
- The visibility marks a member may carry (exactly four): `+`, `-`,
  `#`, `~`.
- The heads the reader skips with the notice (exactly six): `note`,
  `namespace`, `direction`, `click`, `cssClass`, `title`.
- The error words (exactly six, no SVG): `missing_header`,
  `unsupported_diagram_type`, `class_none`, `bad_relation`,
  `bad_member`, `too_large`.
- The notice words (exactly one, the rest draws): `unsupported_syntax`.
- The limits: 200 classes, 200 relations, and a member, label, name or
  multiplicity text of up to 200 characters.
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`クラス図` / `Class diagram`).
- The marker ids of the SVG: one per relation kind, numbered in the
  first-use order from the per-document number (`arrow-1`, `arrow-2`,
  ...); the standalone `diagram` SVG keeps `arrow` first (`arrow-2`
  follows when a second relation kind rides).
- The fixed classes of the SVG: `node` (one group per class box),
  `band` (the two band lines of each box), `edge` (one path per
  relation), `edge-label` (the labels and the multiplicities); the
  colors ride `currentColor` and every coordinate carries one decimal.
- The return values of `render_mermaid` for a class diagram: the keys
  `svg`, `notices`, `errors`, `classes`, `relations` and `markers`.
- The `diagram` command: the JSON form carries the `classes` and the
  `relations` counts, and the error words ride the exit code 2 (the
  notices keep the exit code 1).

## Journey and quadrant chart words (0.39.0, closed sets)

The ` ```mermaid ` user journeys and quadrant charts draw under a
closed subset; see `docs/diagrams.md`.

- The five score colors of the journey faces (exactly five, all in the
  fixed eight): `#D55E00` (score 1), `#E69F00` (score 2), `#F0E442`
  (score 3), `#56B4E9` (score 4), `#009E73` (score 5).
- The heads the journey reader skips with the notice (exactly two):
  `accTitle`, `accDescr`.
- The journey error words (exactly six, no SVG): `missing_header`,
  `unsupported_diagram_type`, `journey_none`, `bad_task`, `bad_score`,
  `too_large`.
- The journey notice words (exactly one, the rest draws):
  `unsupported_syntax`.
- The journey limits: 200 tasks, 50 distinct people, and a name of up
  to 200 characters.
- The heads the quadrant chart reader skips with the notice (exactly
  five): `accTitle`, `accDescr`, `classDef`, `class`, `style`.
- The quadrant chart error words (exactly seven, no SVG):
  `missing_header`, `unsupported_diagram_type`, `chart_none`,
  `bad_axis`, `bad_point`, `point_out_of_range`, `too_large`.
- The quadrant chart notice words (exactly one, the rest draws):
  `unsupported_syntax`.
- The quadrant chart limits: 200 points, one name of up to 200
  characters, and the square frame of the fixed side 280.
- The type words that left the mermaid type list when the two subsets
  started to draw (both removed): `journey`, `quadrantChart` (the list
  carries exactly nine words now).
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`ユーザージャーニー` / `User journey` and
  `4象限図` / `Quadrant chart`; the title follows when the code
  carries one).
- The fixed classes of the SVG: the journey rides `journey-section`,
  `journey-task`, `journey-face`, `journey-eye`, `journey-mouth`,
  `journey-person` and `journey-legend`; the quadrant chart rides
  `quadrant-frame`, `quadrant-axis`, `quadrant-name`, `quadrant-point`
  and `quadrant-label`; neither SVG carries a marker or an `id`, the
  colors ride `currentColor` and every coordinate carries one decimal.
- The return values of `render_mermaid`: the journey carries the keys
  `svg`, `notices`, `errors`, `sections`, `tasks` and `actors`; the
  quadrant chart carries `svg`, `notices`, `errors`, `points` and
  `quadrants`.
- The `diagram` command: the JSON form carries the `sections`, `tasks`
  and `actors` counts for a journey and the `points` and `quadrants`
  counts for a quadrant chart, and the error words of both ride the
  exit code 2 (the notices keep the exit code 1).

## Calendar words (0.40.0, closed sets)

The `calendar` command counts the dated notes of one month or one year
and draws the grid; see `docs/calendar.md`.

- Calendar error words (exactly six, `CALENDAR_ERROR_WORDS`, all with
  the exit code 2 and nothing written): `bad_month` (a `--month` value
  outside `YYYY-MM` or a month that does not exist), `bad_year` (a
  `--year` value that is not a 4-digit number or a year outside
  1900–2999), `input_not_found`, `not_a_directory`, `output_exists`
  (the `-o` file exists) and `invalid_option` (an unknown value of
  `--format`, `--week-start` or `--lang`, a missing `--month`/`--year`,
  `--month` and `--year` together, `--format html` with `--year`, or
  `--tasks` with `--year`).
- Calendar formats (exactly four, `CALENDAR_FORMATS`): `svg` (the
  default), `md`, `html`, `json`.
- Calendar week starts (exactly two, `CALENDAR_WEEK_STARTS`): `mon`
  (the default) and `sun`.
- Calendar languages (exactly three, `CALENDAR_LANGS`): `ja`, `en` and
  `auto` (the weekday names ride the ja names).
- The weekday header names (Japanese and English, Monday first): `月`
  `火` `水` `木` `金` `土` `日` and `Mon` `Tue` `Wed` `Thu` `Fri` `Sat`
  `Sun`; the `sun` week start rotates the Sunday to the head.
- The count marks of the svg lean on shape, not on shade: a day of one
  note draws its cell with the thick border, a day of two or more
  notes draws one dot per note (the fifth and past ride the cap of
  four) of the one blue `#0072B2`, and the exact count always rides
  the number at the bottom right of the cell.
- The `json` format carries five keys (`month`, `week_start`, `days`,
  `total`, `weeks`); `days` carries one `{"count": N, "day": D}` item
  per day with notes (the zero days stay out). The note names and the
  bodies ride no output; the html alone carries the note page paths as
  the link targets.
- The fixed human words (Japanese and English): the `aria-label` of the
  SVG (`月間カレンダー` / `Monthly calendar`, followed by the month).
- The fixed classes of the SVG: `calendar-title`, `calendar-weekday`,
  `calendar-cell`, `calendar-day`, `calendar-count`, `calendar-dot`,
  `calendar-link`; the cells outside the month stay empty, the text
  rides `currentColor` and every coordinate carries one decimal.
- The `export-site` `--calendar` flag embeds the same grid in the month
  pages of `--date-pages` (the day cell of one note links at the note
  page, the day cell of two or more notes links at the `#d-DD` anchor
  of the day heading); alone it is refused with `invalid_option`, and
  the flagless run keeps the previous bytes.

## Task due and calendar tasks words (0.41.0, closed sets)

The due dates of the task lines ride the `tasks --due-month` counts and
the `calendar --tasks` overlays; no new error word rides (the
`--due-month` refusals reuse `bad_month`, the same word the calendar
rides). See `docs/calendar.md`.

- The due forms of one task line (exactly two): `📅 YYYY-MM-DD` and
  `due:: YYYY-MM-DD` (at most one space after the mark; the `due::`
  field stands at the line start or after a blank). The first form in
  the line wins when a line carries several; the completion `✅` and
  the other emoji marks (`🛫`, `⏳`, `➕`) ride unread.
- A date text that is not a real calendar day (`2026-02-30`) is no due
  and no error: the count rides `totals.bad_due` (the whole vault,
  whatever the month).
- The `tasks --due-month` result: `totals` gains `due`,
  `due_open`, `due_done` and `due_other` (the tasks whose due falls in
  the month, by the task kind) and `bad_due`; each note gains `due`
  (its count in the month, only while it rides above zero). The text
  summary gains the same five lines. The task text and the date text
  ride no output.
- The `calendar --tasks` result: `days` gains `tasks`, `tasks_open`,
  `tasks_done` and `tasks_other` per day with due tasks (the days
  without due tasks stay out; the four keys ride even when a value is
  0), and the result gains `tasks_total`. `total` keeps counting the
  dated notes alone.
- The due mark of the svg: one small square of `#D55E00` (the fixed
  eight's red family, `CALENDAR_TASKS_COLOR`) and the count at the
  bottom left of every day with due tasks, never proportional. The
  new classes: `calendar-task-mark` (the square) and `calendar-tasks`
  (the count).
- The md cell appends ` [T:M]` to a day with due tasks (`31 [T:1]`,
  `30 (1) [T:2]`).
- The html lists the notes with due tasks after the dated notes (a
  note that rides both lists stays one link); the href keeps the
  0.40.0 form.
- The `export-site` `--calendar-tasks` flag rides `--date-pages
  --calendar` (alone it is refused with `invalid_option`): the month
  pages gain the marks and the day sections gain the due-task note
  links, and the months that carry due tasks without dated notes gain
  their month page. The index count of a month rides the entries of
  its page (the dated notes plus the due-task note entries after the
  per-day dedupe); `date_pages` counts these pages, and the flagless
  run keeps the previous bytes.

## Year grid words (0.43.0, closed sets)

The `calendar --year YYYY` command draws one year of the dated notes as
one grid; see `docs/calendar.md`.

- The year formats (exactly three, `CALENDAR_YEAR_FORMATS`): `svg` (the
  default), `md`, `json`. The `html` format and the task overlay ride
  the month alone (`invalid_option` with `--year`).
- The year range (1900 through 2999, `CALENDAR_YEAR_MIN` and
  `CALENDAR_YEAR_MAX`): a value outside rides `bad_year`; `--month` and
  `--year` are exclusive.
- The count levels (exactly four, `CALENDAR_YEAR_LEVELS`, the pairs of
  the lower bound and the radius): `((1, 3), (2, 4), (4, 5), (7, 6))` —
  one note rides the radius 3, two or three the radius 4, four to six
  the radius 5, seven and past the radius 6, and a day of zero notes
  rides the small dot (`CALENDAR_YEAR_EMPTY_R`, the radius 1). The
  counted circles ride the one blue `#0072B2`
  (`CALENDAR_YEAR_COUNT_COLOR`); the dot and the text ride
  `currentColor`. The size carries the count, never the shade.
- The grid: the columns are the weeks (the week of January 1 through
  the week of December 31 under the week start, 53 columns for 2026),
  the rows are the seven weekdays, the days outside the year stay
  empty, and no `<title>` rides the SVG.
- The month names above the columns of the first days (Japanese and
  English, `CALENDAR_MONTH_NAMES`): `1月` … `12月` and `Jan` … `Dec`;
  the `auto` rides the ja names.
- The weekday rail of the left edge (`CALENDAR_YEAR_RAIL_ROWS`): the
  every-other rows from the head — `月` `水` `金` with the Monday week
  start and `日` `火` `木` `土` with the Sunday start (the Sunday start
  names its closing Saturday too).
- The fixed human words (Japanese and English): the `aria-label` of the
  SVG (`年間カレンダー` / `Yearly calendar`, followed by the year); the
  total row of the md (`合計` / `Total`, with the headers `月` `ノート数`
  `日付のある日の数` / `Month` `Notes` `Days with notes`).
- The fixed classes of the SVG: `calendar-year-title`, `calendar-year-month`,
  `calendar-year-weekday`, `calendar-year-dot` (the empty day),
  `calendar-year-count` (the counted day) and `calendar-link` (the
  linked circle of the dates index); every coordinate carries one
  decimal.
- The `json` format carries six keys (`year`, `week_start`, `weeks`,
  `months`, `days`, `total`): `months` one `{"month": M, "total": N,
  "days": D}` item per month of the year, `days` one
  `{"date": "YYYY-MM-DD", "count": N}` item per day with notes (the
  zero days stay out). The note names and the bodies ride no output.
- The `export-site` `--date-pages --calendar` dates index carries one
  year grid per year of the dated notes above the month list (the
  newest year first, the `<h2>` year heading, the Monday week start),
  and the circle of every counted day links at that day's heading of
  its month page (`YYYY-MM.html#d-DD`); the circles of the zero days
  ride no link, and the flagless run keeps the previous bytes.

## Git history diagram words (0.42.0, closed sets)

The ` ```mermaid ` git history diagrams (`gitGraph`) draw under a
closed subset; see `docs/diagrams.md`.

- The git history error words (exactly seven, `GIT_ERROR_WORDS`, no
  SVG, the exit code 2): `git_none`, `bad_command`, `bad_commit`,
  `unknown_branch`, `duplicate_branch`, `merge_self`, `too_large`.
- The git history notice words (exactly one, `GIT_NOTICE_WORDS`, the
  rest draws): `unsupported_syntax`.
- The commit type words (exactly three, `GIT_COMMIT_TYPES`):
  `NORMAL`, `REVERSE`, `HIGHLIGHT`.
- The heads the git history reader skips with the notice (exactly
  four, `GIT_UNSUPPORTED_HEADS`): `cherry-pick`, `accTitle`,
  `accDescr`, `options`.
- The git history limits (`GIT_LIMIT_COMMITS`, `GIT_LIMIT_BRANCHES`,
  `GIT_LIMIT_TEXT`): 200 commits, 20 branches, and a branch name, id
  or tag of up to 200 characters.
- The branch colors ride the fixed eight in creation order (the chip
  of the branch, the lane line, the curves and the commit shapes) and
  the ninth branch and past ride the gray `#999999`; the kind of a
  commit rides its shape (the circle, the circle with the cross, the
  square, the double circle of a merge), so nothing leans on the color
  alone.
- The `diagram` command answers the `commits`, `branches`, `merges`
  and `tags` counts of a git history, the error words ride the exit
  code 2 (the notices keep the exit code 1), and `diagnose --checks
  mermaid` reports the subset through the same closed kinds.
- The word that left the mermaid type list when the subset started to
  draw: `gitGraph` (the list carries exactly eight words now).
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`Git の履歴図` / `Git history diagram`).
- The fixed classes of the SVG: `git-lane`, `git-link`, `git-label`,
  `git-label-name`, `git-commit`, `git-commit-inner`, `git-reverse`,
  `git-highlight`, `git-tag`, `git-tag-name` and `git-id`; the SVG
  carries no marker or `id`, the text rides `currentColor` and every
  coordinate carries one decimal.
- The return values of `render_mermaid`: the git history carries the
  keys `svg`, `notices`, `errors`, `commits`, `branches`, `merges` and
  `tags`.

## Kanban board words (0.44.0, closed sets)

The ` ```mermaid ` kanban boards (`kanban`) draw under a closed subset;
see `docs/diagrams.md`.

- The kanban error words (exactly six, `KANBAN_ERROR_WORDS`, no SVG,
  the exit code 2): `kanban_none`, `bad_column`, `bad_card`,
  `bad_meta`, `duplicate_id`, `too_large`.
- The kanban notice words (exactly one, `KANBAN_NOTICE_WORDS`, the
  rest draws): `unsupported_syntax`.
- The kanban priorities (exactly four, `KANBAN_PRIORITIES`):
  `Very High`, `High`, `Low`, `Very Low`. The stripe of a priority
  rides the fixed color (`KANBAN_PRIORITY_COLORS`: `Very High`
  `#D55E00`, `High` `#E69F00`, `Low` `#56B4E9`, `Very Low`
  `#999999`), and the priority word rides the meta line, so nothing
  leans on the color alone.
- The kanban meta keys (exactly three, `KANBAN_META_KEYS`):
  `assigned`, `ticket`, `priority` (any order, any of them left out;
  a key outside the three rides the notice while the rest of the card
  draws).
- The kanban limits (`KANBAN_LIMIT_COLUMNS`, `KANBAN_LIMIT_CARDS`,
  `KANBAN_LIMIT_TEXT`): 12 columns, 200 cards, and a column name, a
  card text or a meta value of up to 100 characters.
- The `diagram` command answers the `columns` and `cards` counts of a
  kanban board, the error words ride the exit code 2 (the notices keep
  the exit code 1), and `diagnose --checks mermaid` reports the subset
  through the same closed kinds.
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`かんばん` / `Kanban board`).
- The fixed classes of the SVG: `kanban-column`, `kanban-header`,
  `kanban-card`, `kanban-stripe`, `kanban-text` and `kanban-meta`; the
  SVG carries no marker or `id`, the text rides `currentColor` and
  every coordinate carries one decimal.
- The return values of `render_mermaid`: the kanban board carries the
  keys `svg`, `notices`, `errors`, `columns` and `cards`.

## Task board words (0.44.0, closed sets)

The `tasks --format kanban` command writes the tasks of a vault as the
board code text; see `docs/diagrams.md`.

- The board columns (exactly five, `KANBAN_COLUMN_ORDER`, the output
  order, the empty columns stay out): `todo` (`[ ]`), `doing` (`[/]`),
  `done` (`[x]`/`[X]`), `cancelled` (`[-]`), `other` (`[c]` with any
  other single character).
- The column names (`KANBAN_COLUMN_NAMES`, `--lang ja|en`): Japanese
  `未着手`/`進行中`/`完了`/`中止`/`その他`, English `To Do`/`In
  Progress`/`Done`/`Cancelled`/`Other`.
- The card ids ride the output order (`t1`, `t2`, ...), the `ticket`
  of every card rides `ノートの相対パス:行番号`, and the card text
  rides the first 100 characters and the ellipsis when it ran over.
- The board error word (the exit code 2): `kanban_none` (the vault
  carries no task at all). The board of more than 200 tasks carries
  the first 200 and the notice `kanban_truncated` rides the standard
  error (the exit code 1).
- The public function `tasks_kanban_cards(path, ...)` returns the
  ordered cards (`columns`, `cards`, `truncated`) or an error dict;
  the text builder stays private.

## Sankey diagram words (0.45.0, closed sets)

The ` ```mermaid ` sankey diagrams (`sankey-beta`, the `sankey` word
rides the same subset) draw under a closed subset; see
`docs/diagrams.md`.

- The sankey error words (exactly seven, `SANKEY_ERROR_WORDS`, no
  SVG, the exit code 2): `sankey_none`, `bad_row`, `bad_value`,
  `self_link`, `cycle`, `duplicate_link`, `too_large`.
- The sankey notice words (exactly one, `SANKEY_NOTICE_WORDS`, the
  rest draws): `unsupported_syntax`.
- The sankey limits (`SANKEY_LIMIT_NODES`, `SANKEY_LIMIT_LINKS`,
  `SANKEY_LIMIT_TEXT`, `SANKEY_LIMIT_VALUE`, `SANKEY_MAX_DECIMALS`):
  60 nodes, 200 flows, a node name of up to 100 characters, one value
  of at most 10⁹ with at most three decimals (the value reads a number
  above zero).
- The node colors ride the fixed eight in the first-seen order
  (`SANKEY_COLORS`) and the ninth node and past ride the gray
  `#999999`; the band carries the color of its source node at the
  stroke opacity 0.4, and the `<title>` of every band reads
  `元 → 先: 量`, so nothing leans on the color alone.
- The word that left the mermaid type list when the subset started to
  draw: `sankey` (the list carries exactly seven words now).
- The `diagram` command answers the `nodes` and `links` counts of a
  sankey diagram, the error words ride the exit code 2 (the notices
  keep the exit code 1), and `diagnose --checks mermaid` reports the
  subset through the same closed kinds.
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`サンキー図` / `Sankey diagram`).
- The fixed classes of the SVG: `sankey-link`, `sankey-node` and
  `sankey-name`; the SVG carries no marker or `id`, the names ride
  `currentColor` and every coordinate carries one decimal (the exact
  arithmetic rides the fractions; the one-decimal output is the only
  rounding).
- The return values of `render_mermaid`: the sankey diagram carries
  the keys `svg`, `notices`, `errors`, `nodes` and `links`.

## Task flow words (0.45.0, closed sets)

The `tasks --format sankey` command writes the tasks of a vault as the
flow code text; see `docs/diagrams.md`.

- The task states (exactly three, `SANKEY_TASK_STATES`, the row order,
  the zero counts stay out): `open`, `done`, `other`. The state names
  ride `SANKEY_STATE_NAMES` (`--lang ja|en`): Japanese
  `未着手`/`完了`/`その他`, English `To Do`/`Done`/`Other`.
- One row reads `ノートの相対パス,状態の名前,件数` per note and state
  (the notes ride the path order); the note name that reads as a state
  name rides the `./` prefix, and the name that carries a comma (or a
  quote) rides in quotes with the doubled quote.
- The flow error word (the exit code 2): `sankey_none` (the vault
  carries no task at all). The scan of more than 60 notes rides the
  first 60 of the path order and the notice `sankey_truncated` rides
  the standard error (the exit code 1).
- The public function `tasks_sankey_rows(path, ...)` returns the
  ordered rows (`rows`, `truncated`) or an error dict; the text
  builder stays private.

## XY chart words (0.46.0, closed sets)

The ` ```mermaid ` XY charts (`xychart-beta`) draw under a closed
subset; see `docs/diagrams.md`.

- The XY chart error words (exactly eight, `XYCHART_ERROR_WORDS`, no
  SVG, the exit code 2): `missing_x_axis`, `missing_series`,
  `bad_line`, `bad_number`, `length_mismatch`, `bad_range`,
  `value_out_of_range`, `too_large`.
- The XY chart notice words (exactly one, `XYCHART_NOTICE_WORDS`, the
  rest draws): `unsupported_syntax`.
- The XY chart value rule rides `XYCHART_LIMIT_VALUE` and
  `XYCHART_MAX_DECIMALS`: one value or one range end carries at most
  three decimals and its absolute value stays at 10⁹ or below (the
  label, series and text limits ride the chart fence's own
  `CHART_LIMIT_LABELS`, `CHART_LIMIT_SERIES` and `CHART_LIMIT_TEXT`).
- The colors and the point shapes ride the chart fence's own
  `CHART_COLORS` and `CHART_POINT_SHAPES` counting through the bars
  and the lines together (the fixed eight and the fixed six; the
  second series carries the second of each).
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`棒グラフ` / `bar chart` for the bars only,
  `折れ線グラフ` / `line chart` for the lines only,
  `棒と折れ線のグラフ` / `bar and line chart` for the two together;
  the title follows when the code carries one) and the legend names of
  the unnamed series (`系列 %d` / `Series %d`).
- The fixed classes of the SVG ride the chart fence's own classes
  (`chart-grid`, `chart-axis`, `chart-bar`, `chart-line`,
  `chart-point`, `chart-value`, `chart-label`, `chart-legend`,
  `chart-title`); the SVG carries no marker or `id`, the texts ride
  `currentColor` and every coordinate carries one decimal (the exact
  arithmetic rides the fractions; the one-decimal output is the only
  rounding).
- The return values of `render_mermaid`: the XY chart carries the
  keys `svg`, `notices`, `errors`, `labels` and `series`.
- The `diagram` command answers the `labels` and `series` counts of an
  XY chart, the error words ride the exit code 2 (the notices keep the
  exit code 1), and `diagnose --checks mermaid` reports the subset
  through the same closed kinds. The bare `xychart` word stays outside
  the drawn subsets (the header check names it
  `unsupported_diagram_type`), and the drawn header is
  `xychart-beta`.

## Task text functions (0.46.0, closed sets)

The tasks texts leave the CLI's private walk; see `docs/diagrams.md`.

- The public functions `tasks_gantt_text` and `tasks_timeline_text`
  (0.48.0, the same arguments and the same {"text", "truncated"} or
  error-dict shape the two above ride) answer the due tasks of a vault
  as the gantt and the timeline code texts (one section per note in
  the gantt, one period per date in the timeline; the due rides the
  `📅`/`due::` forms naming a real calendar day, the states riding
  `[ ]`, `[/]` and `[x]`); the caps ride the renderers' own constants
  (`GANTT_LIMIT_TASKS`, `GANTT_LIMIT_SECTIONS`, `GANTT_LIMIT_DAYS`,
  `TIMELINE_LIMIT_EVENTS`, `TIMELINE_LIMIT_PERIODS`), the cut naming
  itself through `truncated`, and a vault without due tasks answers
  `gantt_none` / `timeline_none` (both joining the closed error words
  of their own diagram families, `GANTT_ERROR_WORDS` and
  `TIMELINE_ERROR_WORDS`).
- The public functions `tasks_kanban_text` and `tasks_sankey_text`
  (the arguments `path`, `lang="ja"`, `include_hidden_dirs=False`,
  `max_file_bytes=5000000`, `max_files=20000`) return
  {"text", "truncated"} or an error dict: the `text` is the exact
  string the `tasks --format kanban|sankey` standard output carries,
  and the error dicts (`kanban_none`, `sankey_none` included) ride
  through untouched.
- The CLI writes through the two functions, so the output keeps the
  bytes of the previous releases.

## Packet diagram words (0.47.0, closed sets)

The ` ```mermaid ` packet diagrams (`packet-beta`) draw under a closed
subset; see `docs/diagrams.md`.

- The packet error words (exactly four, `PACKET_ERROR_WORDS`, no SVG,
  the exit code 2): `missing_field`, `bad_field`, `not_contiguous`,
  `too_large`.
- The packet notice words (exactly two, `PACKET_NOTICE_WORDS`, the
  rest draws): `label_wide`, `unsupported_syntax`.
- The packet limits ride `PACKET_LIMIT_FIELDS` (100),
  `PACKET_LIMIT_BITS` (2048) and `PACKET_LIMIT_TEXT` (60, one label or
  the title); the layout rides `PACKET_ROW_BITS` (32), `PACKET_BIT_W`
  (16), `PACKET_ROW_H` (44), `PACKET_MARGIN` (16),
  `PACKET_GUTTER_PAD` (12) and `PACKET_LABEL_PAD` (8).
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`パケット図` / `Packet diagram`; the title
  follows when the code carries one).
- The fixed classes of the SVG: `packet-field`, `packet-bit` and
  `packet-label`; the SVG carries no marker or `id`, the frames and
  the text ride `currentColor` and every coordinate carries one
  decimal.
- The return values of `render_mermaid`: the packet diagram carries
  the keys `svg`, `notices`, `errors`, `fields` and `rows`.

## Block diagram words (0.47.0, closed sets)

The ` ```mermaid ` block diagrams (`block-beta`) draw under a closed
subset; see `docs/diagrams.md`.

- The block error words (exactly five, `BLOCK_ERROR_WORDS`, no SVG,
  the exit code 2): `missing_block`, `bad_block`, `bad_columns`,
  `bad_span`, `too_large`.
- The block notice words (exactly one, `BLOCK_NOTICE_WORDS`, the rest
  draws): `unsupported_syntax`.
- The block limits ride `BLOCK_LIMIT_BLOCKS` (100),
  `BLOCK_LIMIT_COLUMNS` (12) and `BLOCK_LIMIT_TEXT` (60, one label);
  the layout rides `BLOCK_MIN_UNIT` (48), `BLOCK_UNIT_PAD` (32),
  `BLOCK_MARGIN` (16) and `BLOCK_GAP` (16).
- The fixed human words (Japanese and English, `--lang ja|en`): the
  `aria-label` of the SVG (`ブロック図` / `Block diagram`).
- The fixed classes of the SVG: `block-box` and `block-text`; the SVG
  carries no marker or `id`, the frames and the text ride
  `currentColor` and every coordinate carries one decimal.
- The return values of `render_mermaid`: the block diagram carries the
  keys `svg`, `notices`, `errors`, `blocks` and `rows`.
- The `block-beta` word rides the drawn subsets from this release (the
  word left `MERMAID_DIAGRAM_TYPE_WORDS`, so the header check no
  longer names it `unsupported_diagram_type`), and the `diagram`
  command answers the `blocks` and `rows` counts of a block diagram
  the way it answers the packet counts.

## Tree view diagram words (0.52.0, closed sets)

A ` ```mermaid ` fence whose header line reads `treeView-beta` (the
`treeView` word rides the same subset) draws the indent tree of one
folder layout; see `docs/diagrams.md`.

- The tree view error words (exactly four, `TREEVIEW_ERROR_WORDS`, no
  SVG, the exit code 2): `missing_node`, `bad_node`, `bad_depth`,
  `too_large`.
- The tree view notice words (exactly one, `TREEVIEW_NOTICE_WORDS`,
  the SVG draws): `unsupported_syntax`.
- The tree view limits: 200 nodes in total, 40 characters per name
  and 8 nesting levels (`TREEVIEW_LIMIT_NODES`, `TREEVIEW_LIMIT_NAME`,
  `TREEVIEW_MAX_DEPTH`).
- The fixed classes of the SVG: `treeview-folder`, `treeview-file`,
  `treeview-name`, `treeview-line` and `chart-title` (the title); the
  SVG carries no marker or `id`, and the marks, the lines and the
  names ride `currentColor`.
- The return value of `render_mermaid`: the tree view diagram carries
  `nodes` (the count of the drawn rows).

## Ishikawa diagram words (0.51.0, closed sets)

A ` ```mermaid ` fence whose header line reads `ishikawa-beta` (the
`ishikawa` word rides the same subset) draws the cause-and-effect
bones of one problem; see `docs/diagrams.md`.

- The ishikawa error words (exactly five, `ISHIKAWA_ERROR_WORDS`, no
  SVG, the exit code 2): `missing_event`, `missing_cause`, `bad_node`,
  `bad_depth`, `too_large`.
- The ishikawa notice words (exactly none, `ISHIKAWA_NOTICE_WORDS` is
  the empty tuple): the ishikawa draws no notices.
- The ishikawa limits: 8 categories at most, 60 node lines in total,
  40 characters per name and 2 cause levels
  (`ISHIKAWA_LIMIT_CATEGORIES`, `ISHIKAWA_LIMIT_NODES`,
  `ISHIKAWA_LIMIT_NAME`, `ISHIKAWA_MAX_DEPTH`).
- The fixed classes of the SVG: `ishikawa-spine`, `ishikawa-head`,
  `ishikawa-category`, `ishikawa-bone`, `ishikawa-tick` and
  `ishikawa-cause`; the SVG carries no marker or `id`, and the spine,
  the bones, the ticks, the head and the cause names ride
  `currentColor`.
- The return value of `render_mermaid`: the ishikawa diagram carries
  `categories` (the count of the drawn categories).

## Treemap diagram words (0.50.0, closed sets)

A ` ```mermaid ` fence whose header line reads `treemap-beta` draws the
nested rectangles of one breakdown (the sections nesting by the indent,
the leaves carrying a positive number, the split riding the value share
with the direction alternating by the level).

- The treemap error words (exactly five, `TREEMAP_ERROR_WORDS`, no SVG,
  the exit code 2): `missing_node`, `bad_node`, `bad_value`, `bad_depth`,
  `too_large`.
- The treemap notice words (exactly two, `TREEMAP_NOTICE_WORDS`, the
  SVG draws): `label_hidden`, `unsupported_syntax`.
- The treemap limits: 100 nodes in total, 40 characters per name and 3
  nesting levels (`TREEMAP_LIMIT_NODES`, `TREEMAP_LIMIT_NAME`,
  `TREEMAP_MAX_DEPTH`).
- The fixed classes of the SVG: `treemap-section`, `treemap-leaf`,
  `treemap-label` and `treemap-name`; the SVG carries no marker or `id`,
  every rectangle carries its `<title>`, and the labels ride
  `currentColor`.
- The return value of `render_mermaid`: the treemap diagram carries
  `sections` and `leaves` (the node counts of the drawn tree).
