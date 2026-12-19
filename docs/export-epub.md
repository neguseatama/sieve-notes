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
                 [--author TEXT] [--description TEXT] [--cover PATH]
                 [--publisher TEXT] [--rights TEXT]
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
`content.opf`, `nav.xhtml`, `style.css` and the referenced images. With
`--cover`, the cover entry sits right after `OEBPS/content.opf` and
before the chapters, with the cover page (`OEBPS/cover.xhtml`) right
after the cover image (the rest keeps the ascending name order; a book
without a cover keeps the order above). Every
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
  With `--cover`, a `<nav epub:type="landmarks">` rides after the toc
  nav, with one `<li><a epub:type="cover" href="cover.xhtml">Cover</a>
  </li>` landmark.
- `content.opf` — `dc:identifier` is `urn:uuid:` plus a deterministic
  UUID (the SHA-256 of the book title, the language, the chapter bytes
  and the image bytes, shaped into a version 5 UUID), `dc:title` is
  `--title` (the vault folder name by default), `dc:language` is `--lang`,
  and `dcterms:modified` is the fixed constant
  `2000-01-01T00:00:00Z` (no real time enters the output). The metadata
  elements ride the DC order (`dc:identifier`, `dc:title`,
  `dc:creator`, `dc:publisher`, `dc:description`, `dc:rights`,
  `dc:language`, `dcterms:modified`; the optional elements only when
  their options are given). The manifest lists the nav, the CSS, the
  cover (with `--cover`), the cover page (with `--cover`, after the
  cover image), every chapter (chapters containing MathML carry
  `properties="mathml"`) and every image; the chapter and the image
  `href` values of the manifest and the nav ride the URL form (the
  characters a URL cannot carry are percent-encoded, see
  `docs/export-html.md`; the entry names keep the written names), and
  the spine puts the cover page first (with `--cover`,
  `idref="cover-page"`) and follows the chapter order after it.
- `style.css` — the same fixed minimal CSS the HTML exports inline.
- Images — every image attachment (`png`, `jpg`, `jpeg`, `gif`, `svg`,
  `webp`) that an embed or a link of a selected note references is
  copied byte-identical to `OEBPS/REL`, and an embed of one displays
  the copied file. A link to an attachment (an image included) keeps
  the unresolved display. Any other attachment (a PDF, etc.) is not
  included: its embed becomes text, and the count is reported as
  `attachments_skipped`.

## The metadata and the cover

`--author TEXT`, `--description TEXT`, `--publisher TEXT` and
`--rights TEXT` ride the `content.opf` metadata as `<dc:creator>`,
`<dc:description>`, `<dc:publisher>` and `<dc:rights>` (the text is
XML escaped; the surrounding spaces are stripped, and an empty text —
one that is empty or blank after the strip — is refused with
`invalid_arguments`). All four are optional; without them the
metadata keeps the 0.22.0 form.

`--cover PATH` names one image inside the vault (a vault-relative path
with the `png`, `jpg`, `jpeg` or `gif` extension). The book carries the
image bytes byte-identical as `OEBPS/cover.EXT` (`EXT` is the
lower-cased extension), separate from the attachments the chapters
embed (an embedded copy of the same image keeps its own entry), the
manifest gains `<item id="cover-image" href="cover.EXT"
media-type="image/..." properties="cover-image"/>` (after the CSS
item, before the chapters), and the metadata gains
`<meta name="cover" content="cover-image"/>` (after
`dcterms:modified`). The return value carries `cover` only when the
cover is given: `{"path": REL, "bytes": N, "page": true}` (the
vault-relative path as given, and the image size in bytes); the
metadata texts do not enter the return value.

With `--cover`, the book also carries one cover page:
`OEBPS/cover.xhtml`, an XHTML chapter that carries the cover image
only (`<img src="cover.EXT" alt="" style="max-width:100%;
max-height:100vh"/>`, no other content and no external resource). The
manifest lists it as `<item id="cover-page" href="cover.xhtml"
media-type="application/xhtml+xml"/>` (after the cover image), the
spine puts it first (before every chapter), and the nav's landmarks
carry one `cover` landmark that points at it. The page is written only
when `--cover` is given; a book without a cover keeps the 0.22.0
files and bytes.

The run stops with `invalid_arguments` when the cover path is absolute,
points outside the vault (a `..` segment or a link that leaves the
vault), the file is missing, the extension is not one of the four, the
content does not match the extension (the file head is checked), or an
entry named `cover.EXT` would collide with another entry
(`output_collision`).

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
- `cover` — `{path, bytes}` with `--cover` only (the vault-relative
  path of the cover image and its size in bytes)

The same input always produces the same bytes, so the `sha256` is stable.

## Refusals

`input_not_found`, `not_a_directory`, `output_inside_vault` (the output
file inside the vault), `output_exists`, `output_collision` (an
attachment or chapter whose page name would collide with another entry,
case-insensitively, or a cover whose `cover.EXT` name would),
`invalid_arguments` (an output path that does not end with `.epub`, an
unknown word for `--footnotes`, a value for `paper` or `orientation`
(a book has no print sheet), an empty or blank `--author` or
`--description`, a cover path outside the vault, a missing cover file,
a cover extension outside the four, or a cover content that does not
match its extension), `invalid_option`
(an unknown word for `--on-exists`,
`--math`, `--direction`, `--hops`, an unknown `--root`, or a selection
that ends up empty).

## Exit codes

0 = the book was written / 2 = cannot run (the words above).

## Not in this version

No nested toc, no cover page (a cover XHTML), no `publisher` or other
metadata, and no PDF or print export.
