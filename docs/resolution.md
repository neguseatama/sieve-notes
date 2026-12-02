# Link resolution rules

The rules by which Sieve Notes 0.3.1 resolves links. The official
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

## Resolving `((id))` (block_ref)

The `id:: <value>` lines (block properties) of the whole vault are searched:

- exactly one found: `resolved`
- none found: `broken`
- more than one found: `ambiguous`

The official documentation defines this syntax (the outliner form's block
reference `((block-uuid))`) but not how it is resolved across a vault, so the
rule above is used.

## Not counted

- External URLs (with a scheme such as `http://`, and `mailto:` and similar).
- Links inside code blocks (within fences) and inline code (between backticks).
- The Markdown-form `[text](#section)` (an in-page reference without a path).
- Empty targets (`[[]]`, `[ ]`).

## Other rules

- Text after `|` is an alias (display name) and is ignored.
- In Markdown-form paths, `%XX` is decoded and the `<` `>` wrapper is
  removed. `./` and `../` resolve relative to the note's folder. Wikilink-form
  paths are matched by suffix from the vault root.
- A self-link (a `resolved` link to the same note) is not counted as a
  backlink (it is counted in the link count).
- The word `file_limit` (files beyond `--max-files`) belongs to the closed
  vocabulary in `docs/vocabulary.md`.
