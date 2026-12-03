# Sieve Notes v0.4.0

English | [日本語](https://github.com/neguseatama/sieve-notes/blob/main/README.ja.md)

A command-line tool that reads a folder of Markdown notes (the vault of a
note-taking app, called a vault below) and deterministically produces:

1. **Note relation observation** — the list of notes, links, backlinks,
   broken links, and orphan notes.
2. **The block tree** — headings, paragraphs, lists, code, tables and more,
   lowered into one closed vocabulary (no note bodies are emitted).
3. **Document ⇄ outline conversion** — a pure conversion through the tree.
   The original file is never modified; the result goes to a new file.
4. **The link graph** — the note relations as a picture (`svg`) or as text
   for existing drawing tools (`dot`, `mermaid`) or for machines (`json`).
5. **Placement and order plans** — where each note could be placed, and in
   which order the notes of a folder would stand, before anything is moved.
6. **Tags** — how often each `#tag` mark and each frontmatter `tags` entry
   is used, per tag and per note, as an observation.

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

The graph of the bundled example vault (`examples/vault_wikilink`), drawn by
`graph` itself:

![Link graph of examples/vault_wikilink](examples/graph-links.svg)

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

`graph` shows the same relations as a picture or text. The nodes are `n1`,
`n2`, ... in a fixed order, the same in every format, so the picture and the
JSON can be joined. `--no-names` shares the structure without the note
names, and `--max-nodes` (default 200) stops with an error instead of
drawing a huge graph.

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

with `rules.txt`:

```
path:daily/*            => journal
name:plan               => projects
```

`plan` only plans: nothing is moved, renamed or written. The report tells
you what would happen to the links if the moves were carried out — here the
four path-form links of `index.md` would break, while the name-only
`[[index]]` links of the moved notes keep working. `unmatched` counts the
notes that no rule matched.

The tags of the bundled example vault (`examples/vault_tags`):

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

`tags` counts the `#tag` marks in the bodies and the `tags` lists in the
frontmatter, per tag (`inline` and `frontmatter` kept apart) and, with
`--notes`, per note. A `#` starts a tag at the line start or right after a
blank only — `(#x)` and `a#b` are text — a name is never digits only, and
the displayed name is the NFC casefolded form. With a rule
`tag:inbox => inbox`, `plan` moves the notes of a tag:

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

with `rules.txt`:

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
- `sieve-notes graph PATH` — the link graph
  (`--view links|folders|tree`, `--format svg|dot|mermaid|json`,
  `--scope DIR`, `--depth N`, `--max-nodes N`, `--no-names`, `-o FILE`).
- `sieve-notes plan PATH` — a placement or order plan
  (`--rules FILE`, `--order name|links|backlinks|heading|size`,
  `--order-file FILE`, `--reverse`, `--strict`).
- `sieve-notes tags PATH` — the tag counts
  (`--notes`, `--no-names`, `--include-hidden-dirs`).
- `sieve-notes --self-check` — verifies the bundled small sample
  (exit codes 0 / 1 / 2).

From Python, the six functions `index_vault` / `block_tree` /
`convert_text` / `graph_vault` / `plan_vault` / `tags_vault` return the
same shape (`notes_version: 1`).

## Supported formats

- Internal links (aliases, headings, block IDs, embeds)
- Markdown-form relative-path links
- Block references (the `((id))` form)
- Comments (`%%…%%` and HTML comments)
- Math (inline `$…$`, display `$$…$$`) — observed as ranges and counts; math bodies are never emitted
- Tags (`#tag` in bodies, `tags` in frontmatter) — observed as names and counts; a tag is a mark, its content is never interpreted
- Properties (frontmatter and `key:: value` lines)
- Callouts (including folded `> [!x]-`)
- File placement and folder layout (default exclusions:
  `.obsidian/`, `.trash/`, `logseq/`, `.git/`)
- Indentation characters (one tab or two spaces per level)

The sources per format and the rules of this version live in docs:
`docs/formats.md` (supported formats and their official sources),
`docs/vocabulary.md` (the closed vocabulary and the output contract),
`docs/resolution.md` (the link resolution rules),
`docs/convert.md` (the conversion rules and properties),
`docs/graph.md` (the link graph),
`docs/plan.md` (the placement and order plans) and
`docs/tags.md` (the tags and the `tag:` predicate).

## License

MIT License. See [LICENSE](https://github.com/neguseatama/sieve-notes/blob/main/LICENSE).

Copyright (c) 2026 Kai IWASAKI
