# Sieve Notes v0.2.0

English | [日本語](https://github.com/neguseatama/sieve-notes/blob/main/README.ja.md)

A command-line tool that reads a folder of Markdown notes (the vault of a
note-taking app, called a vault below) and deterministically produces:

1. **Note relation observation** — the list of notes, links, backlinks,
   broken links, and orphan notes.
2. **The block tree** — headings, paragraphs, lists, code, tables and more,
   lowered into one closed vocabulary (no note bodies are emitted).
3. **Document ⇄ outline conversion** — a pure conversion through the tree.
   The original file is never modified; the result goes to a new file.

It runs on the standard library alone (no runtime dependencies).
Python 3.10 or later. It works offline and sends no telemetry.

## What it does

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

`index` observes the relations of the whole vault. For machines use
`--format json` (the `notes_version: 1` contract).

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

`blocks` prints the structure of one note as type, depth and line range.
Note bodies are never emitted.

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

`convert` converts between the document form and the outline form.
It never overwrites an existing output file (exit code 2).

## Examples

- `sieve-notes index PATH` — observe the vault relations.
  `--strict` exits 1 when a broken link, an ambiguous resolution or a
  missing fragment is present. `--no-names` omits the link target names.
- `sieve-notes blocks FILE` — the block tree of one note.
  `--dialect auto|document|outline` selects the dialect.
- `sieve-notes convert FILE --to outline|document -o OUT` — conversion.
  `--indent tab|2|4` selects the item indentation (the default is two spaces).
- `sieve-notes --self-check` — verifies the bundled small sample
  (exit codes 0 / 1 / 2).

From Python, the three functions `index_vault` / `block_tree` /
`convert_text` return the same shape (`notes_version: 1`).

## Supported formats

- Internal links (aliases, headings, block IDs, embeds)
- Markdown-form relative-path links
- Block references (the `((id))` form)
- Comments (`%%…%%` and HTML comments)
- Math (inline `$…$`, display `$$…$$`) — observed as ranges and counts; math bodies are never emitted
- Properties (frontmatter and `key:: value` lines)
- Callouts (including folded `> [!x]-`)
- File placement and folder layout (default exclusions:
  `.obsidian/`, `.trash/`, `logseq/`, `.git/`)
- Indentation characters (one tab or two spaces per level)

The sources per format and the rules of this version live in docs:
`docs/formats.md` (supported formats and their official sources),
`docs/vocabulary.md` (the closed vocabulary and the output contract),
`docs/resolution.md` (the link resolution rules) and
`docs/convert.md` (the conversion rules and properties).

## License

MIT License. See [LICENSE](https://github.com/neguseatama/sieve-notes/blob/main/LICENSE).

Copyright (c) 2026 Kai IWASAKI
