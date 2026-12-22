# The tags of a vault (`tags`)

`tags PATH` observes the tags of a vault: which tags are used, how often,
and in how many notes. It is an observation: a tag is counted as a mark,
its content is never interpreted, and no file is written, moved or renamed.

```
sieve_notes.py tags PATH [--notes] [--no-names] [--format text|json]
                         [--include-hidden-dirs]
```

The vault walk, the default exclusions, the skip reasons and the error
words are the same as `index` (`input_not_found`, `not_a_directory`,
`invalid_option`; exit codes 0 / 2, and 1 is not used). There is no
`--strict`.

## What is counted as a tag

Two sources, the tag kinds:

- `inline` — a `#tag` in the note body. The same rules for document-form
  and outline-form notes.
- `frontmatter` — the `tags` list of the leading `---` block of a
  document-form note. Outline-form notes never read a property.

The rules of the `#tag` form follow the official documentation
(https://obsidian.md/help/tags) and close the points it leaves open:

- A `#` starts a tag when it stands at the line start or right after a
  blank (a character for which `str.isspace()` is true, so a full-width
  space counts). A `#` in any other place — `a#b`, `(#x)`, `[t](#s)`, a
  URL fragment, `\#x` — is not a tag. Link targets never carry a tag for
  the same reason.
- The name continues over letters, marks and numbers (the Unicode
  categories `L*`, `M*`, `N*`), the emoji symbol category (`So`), and `_`,
  `-`, `/` (nesting). Everything else ends the tag: blanks, punctuation,
  brackets, `。`.
- The trailing `/` is dropped (`#a/` counts as `a`).
- A name that is empty or digits only is not a tag (`#`, `#/` and `#1984`
  are nothing; `#y1984`, `#2024-01`, `#-` and `#_` are tags).
- A tag is not counted inside a fenced code block or inline code, inside
  math (`$…$` and `$$…$$`), inside a `%%…%%` comment, or inside the leading
  `---` block (its `tags` list is read separately). Headings, quotes,
  lists, tables and callouts count.
- A line that opens with a complete `%%…%%` pair counts as body text after
  the pair. A `%%` line without a closing pair on the same line opens a
  comment block; its lines (to the line that closes the block, or to the
  end of the note) are not counted.

## The frontmatter `tags` list

Two spellings are read (a document-form note only):

```
tags:
  - work
  - work/deep
```

```
tags: [a, b/c]
```

Each item is stripped of its surrounding whitespace, one pair of quotes
and one leading `#`; the trailing `/` is dropped. An item that then
satisfies the name rules is a `frontmatter` tag. An item that does not
(`1984`, `a b`, an empty item) is counted in `frontmatter_ignored` and is
not a tag. The other spellings (`tags: a, b`, `tags: a`, nested keys,
`tag:`, `Tags:`) are not read at all and change no count.

## Names and counting

- A name is emitted normalized: NFC, then casefold (`#C` and `#c` are the
  same tag, and so are `#ß` and `#SS`).
- Nesting is not summed up: `a` and `a/b` are two separate tags.
- Every appearance counts in `occurrences`; a note counts once in `notes`
  per tag, however often it uses the tag there. The same tag in the body
  and in the frontmatter counts for both kinds.

## The spelling variants (`tag_variants`)

The result carries `tag_variants`: the groups of two or more spellings
that fold together. The fold is the one the property keys use: one
leading `#` dropped, then NFKC, casefold, and every `-`, `_` and blank
character removed — `#Project`, `#project` and `#pro-ject` are one group
of three. The rows of the tag list keep the folded name (the case is
already merged there), so the variants report the spellings as the notes
write them: each group carries `names` (the spellings, in code point
order), the `notes` and `occurrences` counts of the spellings together
and `paths` (the vault-relative paths of the notes that carry one of
them, in code point order). The JSON report always carries the groups;
the text report lists them after the tags (`tag_variants N` and one line
per group) and shows the paths with `--notes`.

## Output

The tags are ordered by descending occurrences, then ascending name (the
normalized name), then the first raw spelling seen. `--notes` lists every
scanned note in ascending path order — also the notes without tags, with
an empty list; the tags of one note are in ascending name order.
`--no-names` replaces every displayed tag name by `t1`, `t2`, ... in the
output order of the tag list; the per-note lists keep their order and
carry the same numbers, so nothing about the structure changes.

The text form starts with the totals (`notes`, `notes_with_tags`,
`tags_distinct`, `tag_occurrences`, `frontmatter_ignored`, `excluded_dirs`
and the `skipped` words), continues with one line per tag
(`name notes=N occurrences=O`), the `tag_variants` groups and, with
`--notes`, one `note PATH` line
per note followed by the indented per-tag lines (`  name occurrences=O`).

The JSON form carries `notes_version: 1`, `command: "tags"`, the `totals`
(the fields above with `tag_variants` = the number of groups, `skipped`
with the same words as `index`), the `tags`
list (`name`, `notes`, `occurrences`, `inline`, `frontmatter`), the
`tag_variants` list (`names`, `notes`, `occurrences`, `paths`) and, with
`--notes`, `note_tags` (`path`, `tags` with `name` and `occurrences`).

## The `tag:` predicate of `plan`

The rules file of `plan` accepts the predicate `tag:NAME`. A note matches
when it carries the tag `NAME` or a nested tag below `NAME/` (`tag:inbox`
matches `inbox` and `inbox/to-read`, not `inboxes`). The name is read like
a frontmatter item (one leading `#` and the trailing `/` are dropped, then
NFC and casefold) and must satisfy the name rules — otherwise the rule is
`bad_syntax`. Both kinds count, body and frontmatter. See `docs/plan.md`.
