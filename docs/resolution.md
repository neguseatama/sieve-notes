# Link resolution rules

The rules by which Sieve Notes 0.26.1 resolves links. The official
documentation listed in `docs/formats.md` is the basis for these rules. Where
the documentation is silent, the rule written here is the default.

## Name matching

- A note's name is its path relative to the vault root (POSIX form) without
  the `.md` extension. Names are compared case-insensitively after NFC
  normalization.
- When a link contains a path (`[[folder/name]]`), the **end** of the path
  must match, on component boundaries: `a/b` matches `x/a/b` but not `x/ab`.
- An attachment is matched by its name with the extension (also by the end of
  the path when a path is given). The content of an attachment is not read.
- With the `--aliases` option of `index`, `diagnose`, `graph`, `pack` and
  the exports, a name-only link that no file name matches falls back to the
  frontmatter `aliases` values; see `docs/aliases.md`.
- More than one candidate gives `ambiguous`, none gives `broken`, exactly one
  gives `resolved`.

## Fragments (after `#`)

- A fragment on a link to a note is checked:
  - The `#section` form: `resolved` when every part of the fragment exists
    among the headings (ATX `#` strings) of the target note, otherwise
    `fragment_missing`.
  - The `#^id` form: `resolved` when the target note contains the block ID,
    otherwise `fragment_missing`.
- **Fragments on links to attachments are not checked** (the part after `#`
  or `|` in `![[document.pdf#page=3]]` or `![[image.jpg|100x145]]`).
  Because attachments are not read, a matching name gives `resolved`, never
  `fragment_missing`.
- The `[[#section]]` form (no path) resolves to a heading in the same note.

## Finding block IDs

- A line ending in `^id` (ASCII letters, digits and `-`; at least three
  characters; digits alone are not allowed) registers that id as a block ID
  of the note.
- The value of an `id:: <value>` line (a block property) is registered as a
  block ID as well (used to resolve `((id))`).

## The block-ID anchors of the exports

The exports draw the resolved `[[note#^id]]` links at the anchor the
target page carries:

- The marker rides away from the exported text (a `^ID` after one or more
  spaces at the end of a paragraph, a list item, a quote or a heading;
  the code, the math, a `^` that does not end the line and the lines the
  export keeps verbatim stay as written).
- The paragraph, the list item and the quote carry `id="blk-ID"` (the
  first occurrence of an ID only); a heading keeps its own heading id and
  takes no `blk-` id, so a marker that ended a heading line names no
  anchor.
- The link points at `note.html#blk-ID` when the target page carries the
  anchor (the `[[#^id]]` form points at `#blk-ID` of the same page); when
  the export keeps the marker as text or the target page is outside the
  export, the link keeps the form it had before this version (no
  fragment).

## Resolving `((id))` (block_ref)

The `id:: <value>` lines (block properties) of the whole vault are searched:

- exactly one found: `resolved`
- none found: `broken`
- more than one found: `ambiguous`

The official documentation defines this syntax (the outliner form's block
reference `((block-uuid))`) but not how it is resolved across a vault, so the
rule above is used.

## Not counted

- Links inside code blocks (within fences) and inline code (between backticks).
- Links inside display and inline math ranges.

## Counted, with special states

The engine has counted the following forms since 0.4.0 (an earlier version of
this section said they are not counted — the implementation is the rule):

- External URLs (with a scheme such as `http://`, and `mailto:` and similar)
  are counted as links whose target cannot exist: `broken` with
  `no_such_note` (or `no_such_attachment` when the base carries a dot).
- The Markdown-form `[text](#section)` (an in-page reference without a path)
  is counted and resolves to the note that holds the link itself, so the
  state is `resolved` or `fragment_missing` like any other fragment check.
- Empty targets (`[[]]`, `[[|alias]]`) are counted as `broken` with the
  reason `empty_target`.
- Links inside `%%` comment pairs and HTML comments are counted like any
  other link of the line (only code and math are protected).

## Other rules

- Text after `|` is an alias (display name) and is ignored.
- In Markdown-form paths, `%XX` is decoded and the `<` `>` wrapper is
  removed. `./` and `../` resolve relative to the note's folder. Wikilink-form
  paths are matched by suffix from the vault root.
- A self-link (a `resolved` link to the same note) is not counted as a
  backlink (it is counted in the link count).
- The word `file_limit` (files beyond `--max-files`) belongs to the closed
  vocabulary in `docs/vocabulary.md`.
- `apply` rewrites what the engine counts and keeps what it keeps: links
  inside code and math are never rewritten, links inside comments are
  rewritten like any other link, and external URLs are not rewritten (their
  state and target compare as unchanged in the pre-verification). The
  rewrite rules for every accepted form are in `docs/apply.md`.

## Link reasons (`index --explain`)

With `--explain`, every row of the `broken_links` list (every link whose
state is not `resolved`) carries a `reason` from a closed nine-word
vocabulary, and a `several_*` reason additionally carries `candidates`, the
ascending paths of the targets the name matches:

| State | Reason | Candidates |
|---|---|---|
| `broken` | `no_such_note` — no note matches the target | — |
| `broken` | `no_such_attachment` — no attachment matches the target | — |
| `broken` | `empty_target` — the link has no target at all (`[[]]`, an empty Markdown URL, an empty `(( ))`) | — |
| `broken` | `no_such_block_id` — the `((id))` form names a block ID no note defines | — |
| `fragment_missing` | `heading_missing` — the note exists, the heading fragment does not | — |
| `fragment_missing` | `block_id_missing` — the note exists, the `^id` fragment does not | — |
| `ambiguous` | `several_notes` — the target matches several notes | the note paths |
| `ambiguous` | `several_attachments` — the target matches several attachments | the attachment paths |
| `ambiguous` | `several_block_owners` — the block ID is defined by several notes | the owning note paths |

The reason follows the target: a Markdown-form target whose last segment
holds a dot (an attachment form, a URL included) takes the attachment
reasons, a `.md` form or a bare name takes the note reasons. The
`candidates` paths are ascending (vault order). Without `--explain` the
rows are the plain 0.4.0 rows, byte for byte.
