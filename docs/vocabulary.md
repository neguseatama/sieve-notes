# Closed vocabulary and output contract

The words that appear in the output of Sieve Notes 0.1.0 are limited to the
closed lists below. No other word is emitted.

## Link kinds

- `wikilink` — `[[…]]`
- `embed` — `![[…]]`
- `markdown_link` — `[text](path)` (relative paths only; external URLs are not links here)
- `block_ref` — the `((id))` form

External URLs are not counted. Links inside code blocks and inline code are
not counted. The form `![alt](image.png)` is counted as `markdown_link`; the
word `embed` is reserved for `![[…]]`.

## Link states

- `resolved` — resolved to exactly one target
- `broken` — no target
- `ambiguous` — more than one target
- `fragment_missing` — the note exists, but the heading or block ID does not

## Block kinds

`heading`, `paragraph`, `list_item`, `code`, `quote`, `callout`, `table`,
`html`, `rule`, `frontmatter`, `comment`, `properties`.

Each block has a kind, a depth and a line range (1-based, both ends
inclusive). Note bodies are never emitted.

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

## Exit codes

- `index`: 0 = ran / 1 = with `--strict`, at least one of `broken`,
  `ambiguous` or `fragment_missing` is present / 2 = cannot run.
- `blocks`: **0 = ran / 2 = cannot run** (1 is not used).
- `convert`: 0 = converted / 1 = with `--strict`, something was kept or
  changed shape / 2 = cannot run.

## Output contract (`notes_version: 1`)

- Output with `--format json` always contains `"notes_version": 1`.
- The public functions `index_vault(path, ...)`,
  `block_tree(text=None, *, path=None, dialect="auto")` and
  `convert_text(text, to, *, indent="2", strict=False)` return a dict in the
  same shape as the CLI (`convert_text` additionally returns `output_text`).
- No absolute path appears in the output. Paths are relative to the given
  folder (POSIX form, `/` separated).
- Per-note fields of `index`: relative path, link counts (by state), counts by
  kind, backlink count, number of folded blocks, number of comments.
  Contents are never emitted, only counts.
- List of broken links: the note's relative path, line number, link kind and
  state word. Link target names are shown by default (intended for local
  use); `--no-names` omits the name field.
