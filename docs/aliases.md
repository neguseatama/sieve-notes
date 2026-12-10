# Alias link resolution (`--aliases`)

A note can list alternative names for itself in the frontmatter `aliases`
value. With the `aliases` option, a `[[name]]` link that no file name
matches falls back to those lists. The option is off by default; with it
off, the output is byte-identical to the report without it. Every command
below stays read-only.

```
sieve_notes.py index PATH [--aliases] [--explain] [--scope FOLDER]
sieve_notes.py diagnose PATH [--aliases] [--checks WORD,...] [--strict]
sieve_notes.py graph PATH [--view links] [--format svg] [--aliases]
sieve_notes.py pack PATH --root REL ... -o FILE [--hops N] [--aliases]
sieve_notes.py export-html PATH NOTE --out DIR [--aliases]
sieve_notes.py export-site VAULT OUT_DIR [--aliases]
sieve_notes.py export-slides VAULT NOTE --out DIR [--aliases]
```

`rename`, `plan`, `apply` and `undo` do not take the option: a move
rewrites the links that point at a note, and an alias link already points
at its target after the option resolves it, so no rewrite is needed.

## Reading the `aliases` values

The leading `---` block of a note is read with the same parts that read
the `tags` lists (see `docs/tags.md`). Three spellings name the same two
aliases:

```yaml
---
aliases: [計画書, プラン]
---
```

```yaml
---
aliases:
  - 計画書
  - プラン
---
```

```yaml
---
aliases: 計画書
---
```

- One pair of surrounding quotes is stripped: `["計画書"]` and `[計画書]`
  read the same.
- Empty values and non-string values are ignored: an empty list, an empty
  `aliases:` with no `- name` lines, and a flow mapping contribute
  nothing.
- The singular `alias` key is not read.
- A note that cannot be read owns nothing.

## Resolution rules

The rules of `docs/resolution.md` run first and are unchanged:

- A link that a file name or a path resolves keeps its state
  (`resolved`, `ambiguous` or `fragment_missing`). A file name beats an
  alias: a note named `計画書.md` wins over the alias `計画書`.
- Only a link whose state is `broken` is looked up again, with the same
  name-matching rules (NFC normalization, case-insensitive).
- Exactly one note owning the alias resolves the link to that note. A
  `#heading` or `#^block` fragment is then checked against that note like
  any other link and gives `resolved` or `fragment_missing`.
- Two or more notes owning the alias give `ambiguous`; with
  `index --explain` the reason is `several_notes` and the `candidates`
  are the ascending owner paths.
- A link that carries a path (`[[folder/name]]`) never uses an alias.
- `[[alias|display]]` keeps the written display text.

## Output changes

- `index` gains `alias_resolved` in the totals while the option is on:
  the number of reported links whose target was found through an alias,
  whatever the fragment state is. A link resolved through an alias no
  longer appears in `broken_links`.
- `diagnose` no longer reports an alias-resolved link as a
  `broken_link` finding; a missing fragment on it stays a
  `fragment_missing` finding.
- `graph` draws an alias link as an edge to the owning note.
- `pack` follows alias links when the selection walks (`hops`,
  `component`, and the `links-to` and `linked-from` predicates of
  `--where`), and the receipt records the option so `pack --verify`
  reproduces the output.
- `export-html`, `export-site` and `export-slides` turn an alias link
  into a link to the page of the owning note (the written display text is
  kept); the link counts and the backlinks follow the resolution.

## Not in this version

No rewriting of alias links, no editing of the `aliases` values, no
`alias` (singular) reading, and no heading aliases.
