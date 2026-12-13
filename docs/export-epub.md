# The EPUB export (`export-epub`)

`export-epub` exports a selection of notes as an EPUB 3 book: one XHTML
chapter per selected note, a `nav.xhtml` table of contents, a
`content.opf` package and the image attachments the selected notes embed.
The original `.md` files are never touched. The output carries no script
and no external resource.

```
sieve_notes.py export-epub VAULT --out FILE.epub
                 [--root REL ...] [--hops N]
                 [--direction out|in|both] [--component]
                 [--where PRED ...] [--exclude REL ...]
                 [--title TEXT] [--lang CODE] [--include-frontmatter]
                 [--math raw|mathml] [--aliases]
                 [--on-exists error|overwrite|alias]
                 [--footnotes raw|render] [--highlight none|syntax]
                 [--json]
```

`VAULT` is the vault root and `FILE.epub` is the output file (it must end
with `.epub` and must sit outside the vault; otherwise the run stops with
`invalid_arguments` or `output_inside_vault`).

## Selection and chapters

The selection reuses the `export-site` logic (`--root`, `--hops`,
`--direction`, `--component`, `--where`, `--exclude`; the whole vault when
no `--root` is given). One chapter is written per selected note at
`OEBPS/REL.xhtml` (the `.md` suffix replaced by `.xhtml`, the folder
structure kept), in the ascending note path order (NFC). The rendering is
the same as `export-site` (links rewritten, `data-state` spans for links
that are outside the selection, broken or ambiguous) with three
differences: the links point at `.xhtml` pages, the void elements are
closed (`<br/>`, `<hr/>`, `<img .../>`, `<input .../>`, the boolean
attributes carry values like `disabled="disabled" checked="checked"`), and
the backlinks nav is omitted. `--include-frontmatter` keeps the
frontmatter as a `<pre class="frontmatter">`.

## The book files

The zip carries the entries in this order: `mimetype` (the content
`application/epub+zip`, no line break), `META-INF/container.xml`, and then
every `OEBPS/` entry in the ascending name order — the chapters,
`content.opf`, `nav.xhtml`, `style.css` and the referenced images. Every
entry is stored uncompressed, with the fixed `1980-01-01 00:00:00`
timestamp and fixed external attributes, so the same input produces
byte-identical output on any OS (compression would make the bytes depend
on the zlib version). All XML files (`container.xml`, the chapters,
`content.opf`, `nav.xhtml`) are well-formed XML; each chapter starts with
`<!DOCTYPE html>` (no XML declaration) and carries
`<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="ja" lang="ja">`, a
`<meta charset="utf-8"/>` and a relative `<link ... href="style.css"/>`.

- `nav.xhtml` — `<nav epub:type="toc">` with one `<li><a href="CHAPTER">
  TITLE</a></li>` per chapter, in chapter order. The title is the first
  heading of the note, else the file name (the same rule as the sitemap).
- `content.opf` — `dc:identifier` is `urn:uuid:` plus a deterministic
  UUID (the SHA-256 of the book title, the language, the chapter bytes
  and the image bytes, shaped into a version 5 UUID), `dc:title` is
  `--title` (the vault folder name by default), `dc:language` is `--lang`,
  and `dcterms:modified` is the fixed constant
  `2000-01-01T00:00:00Z` (no real time enters the output). The manifest
  lists the nav, the CSS, every chapter (chapters containing MathML carry
  `properties="mathml"`) and every image; the spine follows the chapter
  order.
- `style.css` — the same fixed minimal CSS the HTML exports inline.
- Images — every image attachment (`png`, `jpg`, `jpeg`, `gif`, `svg`,
  `webp`) that an embed of a selected note references is copied
  byte-identical to `OEBPS/REL`. Any other attachment (a PDF, etc.) is not
  included, its embed becomes text, and the count is reported as
  `attachments_skipped`.

`--math mathml` converts the math of every chapter to MathML (see
`docs/math.md`; chapters containing MathML carry `properties="mathml"`).
`--aliases` resolves a name-only link that no file name matches through
the frontmatter `aliases` values (see `docs/aliases.md`).

## `on_exists`

- `error` (the default) — the run stops with `output_exists` when the
  output file already exists (the case-insensitive match is used).
- `overwrite` — the output file is replaced.
- `alias` — a `-2`, `-3`, ... suffix is appended to the stem until a free
  name is found, and the resulting name is returned.

## Return value

`export_epub(vault, out_path, ...)` returns a dict with:

- `notes_version: 1`, `command: "export-epub"`, `exit_code: 0`
- `chapters` — the number of selected notes
- `attachments` — the number of images included
- `attachments_skipped` — the embeds of non-image attachments (they stay
  text)
- `links` — `{resolved, outside, broken, ambiguous, fragment_missing}`
- `embeds` — `{attached, unresolved}` (the image and attachment embeds)
- `math` — the math summary, with `math='mathml'` only
- `footnotes` — `{rendered, undefined, unused}` summed over every
  chapter, with `footnotes='render'` only (the rules live in
  `docs/footnotes.md`; the book's stylesheet carries the footnote rule
  in that mode)
- `path` — the file name that was written (`out-2.epub` with `alias`)
- `sha256` — the SHA-256 of the whole EPUB file
- `highlight` — `{blocks, languages, plain}` summed over every chapter,
  with `highlight='syntax'` only (the rules live in
  `docs/highlight.md`; the book's stylesheet carries the token colors
  in that mode)

The same input always produces the same bytes, so the `sha256` is stable.

## Refusals

`input_not_found`, `not_a_directory`, `output_inside_vault` (the output
file inside the vault), `output_exists`, `output_collision` (an
attachment or chapter whose page name would collide with another entry,
case-insensitively), `invalid_arguments` (an output path that does not end
with `.epub`, or an unknown word for `--footnotes`), `invalid_option`
(an unknown word for `--on-exists`,
`--math`, `--direction`, `--hops`, an unknown `--root`, or a selection
that ends up empty).

## Exit codes

0 = the book was written / 2 = cannot run (the words above).

## Not in this version

No cover image, no author metadata, no nested toc, and no PDF or print
export.
