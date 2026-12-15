# The HTML export (`export-html`)

`export-html` renders one note to a self-contained HTML file. The output
carries a fixed minimal style and no scripts, no external resources and no
timestamps. The original `.md` file is never touched.

```
sieve_notes.py export-html PATH NOTE --out DIR
                          [--on-exists error|overwrite|alias]
                          [--lang CODE] [--include-frontmatter]
                          [--math raw|mathml] [--toc]
                          [--embeds keep|expand] [--aliases]
                          [--footnotes raw|render]
                          [--highlight none|syntax]
                          [--paper a4|a5|b5|letter]
                          [--orientation portrait|landscape]
                          [--margin narrow|normal|wide]
                          [--format text|json]
```

`PATH` is the vault, `NOTE` is the vault-relative path of one note, and
`DIR` is the output directory (it must sit outside the vault; otherwise
the run stops with `output_inside_vault`). The output path is `DIR / NOTE`
with the `.md` suffix replaced by `.html` (the folder structure is
preserved).

## `on_exists`

- `error` (the default) — the run stops with `output_exists` when the
  output file already exists (the case-insensitive match is used, so a
  pre-existing `Index.html` blocks `index.md`).
- `overwrite` — the output file is replaced.
- `alias` — a `-2`, `-3`, ... suffix is appended to the stem until a free
  name is found, and the resulting path is returned.

## `render_html_body(text)`

The pure function the export uses. It returns an HTML fragment (no
`<html>`, `<head>` or `<body>` element) and follows a fixed rule set.

- Frontmatter is skipped entirely; `%%…%%` comment blocks are skipped, and
  an inline `%%…%%` pair renders away (the surrounding spaces stay; the
  pairs inside code spans and inline math stay, a lone `%%` stays).
- Headings: `<hN id="ID">INLINE</hN>`. The `ID` is the heading text with
  inline formatting stripped to its display text and spaces replaced by
  `-`; duplicates get `-2`, `-3`, ... suffixes. A `^ID` that ends the
  heading line carries away and the heading keeps its own id (no `blk-`
  id is added to a heading). A closing `#` run that follows one or more
  blanks at the end of the line carries away (`## 末尾 ##` renders
  `<h2 id="末尾">末尾</h2>`; `## C#` keeps its `C#`). A Setext underline
  right after a paragraph (`=` run, or a `-` run of two or more) turns
  the whole paragraph into the heading of level 1 or 2 (the lines join
  with one blank; a `---` after a blank stays a horizontal rule, and
  the frontmatter `---` stays frontmatter).
- Paragraphs: `<p>INLINE</p>`. A `^ID` that follows one or more spaces
  at the end of the paragraph's last line carries away and the
  paragraph carries `id="blk-ID"` (the first occurrence of an ID only;
  the paragraph that already expands an embed takes no `blk-` id). A
  paragraph whose first line begins with `<` renders the same way (the
  raw HTML stays escaped and an angle URL becomes a link:
  `<div>生</div>` renders `<p>&lt;div&gt;生&lt;/div&gt;</p>`), and a
  `^ID` on such a paragraph stays as written.
- Indented code blocks: a run of lines that starts with four spaces or
  a tab after a blank line (or at the top of the note) renders as
  `<pre><code>BODY</code></pre>` (the first four spaces or the tab go
  away, the deeper indent stays, internal blank lines join the run, the
  trailing blank lines do not). A line that continues a list item keeps
  the paragraph form, and a list marker after the indent stays a list.
- Lists: `<ul>` or `<ol>`, nested. The bullet markers are `-`, `*` and
  `+`; a change of the marker kind (the bullet character, or the `.`
  versus `)` separator of the numbers — the `1.` and the `1)` form)
  closes the open list and opens a new one, and the first number of an
  ordered list rides a `start` attribute when it is not 1
  (`<ol start="3">`). A task item (`[ ]`,
  `[x]`/`[X]` or `[c]` after the marker) is
  `<li class="task" data-done="true|false"><input type="checkbox" disabled> TEXT</li>`
  (done items also carry `checked`). Other items are `<li>INLINE</li>`.
  A `^ID` that follows one or more spaces at the end of the item's line
  carries away and the item carries `id="blk-ID"`.
- Code fences: `<pre><code class="language-L">BODY</code></pre>` (no class
  when there is no language). The body is the lines between the opening
  and closing fences, escaped with `&`, `<`, `>`, `"`, and a trailing
  newline is kept. With `highlight='syntax'` a block whose language is
  in the list wraps its tokens in `<span class="tok-X">` forms instead
  (see `docs/highlight.md`).
- Math blocks `$$…$$`: `<pre class="math">ORIGINAL</pre>` (the original
  text, escaped; not rendered).
- Blockquotes: `<blockquote>...</blockquote>` (one `<p>` per non-empty
  `>` line). A run of `>` lines that carry a second `>` themselves
  renders as a nested `<blockquote>` (recursively, so a `> > >` line
  nests two levels). A `^ID` that ends the quote's last line carries
  away and the quote carries `id="blk-ID"`.
- Callouts (`> [!type] title`):
  `<div class="callout" data-type="type"><p class="callout-title">title</p>...</div>`.
  A callout whose type carries the fold mark (`> [!type]- title` closed,
  `> [!type]+ title` open) becomes
  `<details class="callout" data-type="type"><summary class="callout-title">title</summary>...</details>`
  (the `open` attribute rides the `+` form). The plain callouts keep the
  div form. The fixed `details.callout` CSS rule rides only the output
  of the notes that carry a foldable callout.
- Tables: `<table><thead>...<tbody>...`. A `\|` in a row does not
  split the cell and renders as a single `|` (also inside a code span;
  the plain pipes of a code span keep splitting the row). The alignment
  row drives an `align` attribute (`left`, `center`, `right`) on each
  `<th>` and `<td>` that has one; the default carries no `align`.
- Horizontal rules: `<hr>`.

Inline formatting (applied inside headings, paragraphs, list items,
blockquotes and callout titles):

- `**bold**` → `<strong>bold</strong>`
- `*italic*` → `<em>italic</em>`
- `` `code` `` → `<code>code</code>`
- `~~strike~~` → `<del>strike</del>`
- `==mark==` → `<mark>mark</mark>`
- `[text](url)` → `<a href="url">text</a>` only when `url` starts with
  `http://`, `https://`, `mailto:`, `#`, or is a relative path; otherwise
  the text is emitted as plain text. A title after the destination
  (`"…"`, `'…'` or `(…)`; only blanks may follow it) rides a `title`
  attribute (`[link](https://example.org "ti tle")` →
  `<a href="https://example.org" title="ti tle">link</a>`), and an
  angle destination `<a b.md>` keeps the target without the angle
  brackets (a size may follow: `[x](<a b.md> "t")`).
- An image `[alt](src)` → `<img src="alt-src" alt="alt">` (only a
  relative path without a scheme, without a leading `/` and without
  `..` is accepted; otherwise the alt text is emitted as plain text).
  The same title forms ride a `title` attribute after the sizes
  (`![alt](c.png "t")` → `<img src="c.png" alt="alt" title="t">`).
- The URL of an internal target (the `href` of a link or an embed, the
  `src` of an image, and the same values on the site pages, the sitemap,
  the backlinks and the book's manifest and nav) percent-encodes, per
  path segment, the characters a URL cannot carry: the blank, the
  control characters and the marks `%`, `#`, `?`, `"`, `<`, `>`, `^`,
  `{`, `|`, `}` plus the backslash and the backtick. `/` stays the
  separator and every non-ASCII character stays as written; a `%` that
  already opens a two-digit hexadecimal escape is kept (`<a b.md>` →
  `a%20b.md`, `my%20note.md` stays `my%20note.xhtml`, `100%.md` →
  `100%25.xhtml` in the book, `ノート.md` → `ノート.xhtml`).
- An angle URL with the `http`, `https` or `mailto` scheme
  (`<https://example.org>`) → `<a href="URL">URL</a>` without the angle
  brackets; any other scheme (a `javascript:` URL for example) keeps the
  escaped text.
- A bare `http://` or `https://` URL in the prose → the same
  `<a href="URL">URL</a>` link. The URL ends at `<`, `>`, `"`, a
  whitespace or a non-ASCII character, and a trailing `.` `,` `;` `:`
  `!` `?` `)` `]` stays outside the link. No automatic link is drawn
  inside a markdown link's text or URL, inside code, or inside a link
  that already exists.
- `[[name|alias]]` → `<span class="wikilink">alias</span>` (or `name`
  when there is no alias).
- `![[name]]` → `<span class="embed">name</span>`; with the vault, an
  image embed renders `<img src="SRC" alt="NAME">` (the name resolves
  before the `|`, so `![[figures/c.png|200]]` rides `width="200"` and
  `![[figures/c.png|200x100]]` rides `width="200" height="100"`; a
  suffix that is not a size keeps the alias behavior).
- A backslash before an ASCII punctuation mark keeps only the
  punctuation (`\*no\*` renders `*no*` as text, `\#` is a `#` and no
  tag); before any other character the backslash stays. Code spans,
  code fences and math keep their backslashes.
- `#tag` → `<span class="tag">#tag</span>` (a `#` at the line start or
  right after a blank).
- Raw HTML such as `<b>` is escaped (`&lt;b&gt;`), never interpreted.
- Inline math `$…$` → `<code class="math">ORIGINAL</code>` (escaped, not
  rendered).

Each block is one HTML line; list items are one line each; a code or math
block keeps its inner newlines. The fragment ends with a trailing newline.

## `export_html(vault, note, out_dir, ...)`

The library function the CLI wraps. Returns
`{"notes_version": 1, "command": "export-html", "path": REL, "exit_code": 0}`
on success (the `path` is the relative path of the written file inside
`out_dir`), or `{"notes_version": 1, "command": "export-html",
"error": WORD, "exit_code": 2}` on failure (`input_not_found`,
`not_a_directory`, `output_exists`, `output_inside_vault`,
`invalid_option`). With `math='mathml'` the success result also carries
the `math` summary (see `docs/math.md`), with `footnotes='render'` the
`footnotes` counts, and with `highlight='syntax'` the `highlight`
counts (see `docs/highlight.md`).

## `math='mathml'`

`--math mathml` converts rendered `$...$` and `$$...$$` expressions to
MathML (an expression that is not rendered keeps the raw form). The
supported notation, the four reason words and the `<annotation>` are
documented in `docs/math.md`. With `mathml`, the return value carries the
`math` summary `{"rendered": n, "not_rendered": n, "reasons": {...}}`;
with the default `raw` there is no `math` key.

## `toc=True`

`--toc` inserts a table of contents (`<nav class="toc"><p>目次</p>...</nav>`
(`Contents` with `--lang en`)) after the first `<h1>` of the body. The
entries are the headings after the first one (an `h1` first heading is
the title and is not listed); a page with fewer than 2 entries gets no
toc. Deeper headings nest one `<ul>` level down.

## `embeds='expand'`

`--embeds expand` inlines the body of an embedded note: `![[note]]`,
`![[note#heading]]` (the section from that heading to the next heading of
the same or a higher level) and `![[note#^block]]` (that one block, its
`^id` marker stripped) become `<div class="embed-note">BODY</div>` in
place of the paragraph that holds them (the embed must fill the whole
paragraph). Nested embeds expand up to depth 3. An embed that would nest
deeper, a cycle (the page itself and every note already being expanded
count as one), and a missing heading or block ID keep the
`<span class="embed">` form. An embed inside other text, inside a
heading, or with a `|` alias keeps the span form too. `export_html` does
not report the expansion counts (see `export_vault`). With the default
`embeds='keep'` the output is unchanged.

The expanded body carries no source line of its own. The heading ids
inside the expanded body carry an `embed-N-` prefix (`N` is the expansion
order within the page, starting at 1; a nested expansion numbers the
parent before its children), so the ids of the page stay unique, and the
heading ids outside expansions are unchanged. An embed that is not
expanded keeps the same `<p>`-wrapped form as `keep` (an image embed
stays `<p><img ...></p>`, a missing target stays
`<p><span class="embed">...</span></p>`) — only the expanded embeds
become `<div class="embed-note">`.

The return value carries `embeds` with the same keys and the same
counting as `export_vault`: the two attachment states (`attached`,
`unresolved`) in every mode, plus `expanded`, `cycle`, `depth_limit`
and `fragment_missing` with `expand` (the counts of this one note).

## Inline comments

An inline `%%…%%` pair is a writer's hidden note: every export removes
it from the rendered body (the text before and after stays, the spaces
around the pair are not squeezed together). The pairs inside code spans,
code blocks and inline math stay, and a `%%` without its pair stays.
The `%%`-only comment blocks were already hidden and stay hidden. The
observation tools (`index`, `pack`, the reply check) keep reading the
comments they always read.

## `footnotes='render'`

`--footnotes render` draws the footnote syntax: the `[^id]` markers
become superscript links, the `[^id]: text` definitions gather into one
`<section class="footnotes">` at the end of the body, and the return
value carries `footnotes` (`rendered`, `undefined`, `unused`). The
default `raw` keeps the 0.18.0 bytes. The rules and the CSS are
documented in `docs/footnotes.md`.

## `highlight='syntax'`

`--highlight syntax` colors the fenced code: a block whose language is
one of the ten listed languages (`python`, `json`, `javascript`,
`shell`, `yaml`, `css`, `typescript`, `sql`, `html`, `toml`; see
`docs/highlight.md`) wraps its tokens in `<span class="tok-k">`,
`.tok-s`, `.tok-c` and `.tok-n` forms, and the token colors ride the
`<style>` element after the theme override. The return value carries
`highlight` (`blocks`, `languages`, `plain`). The default `none` keeps
the 0.20.0 bytes.

## The print paper and the orientation (`paper`, `orientation`)

`paper` (CLI `--paper a4|a5|b5|letter`, the constant `EXPORT_PAPER`)
and `orientation` (CLI `--orientation portrait|landscape`, the constant
`EXPORT_ORIENTATION`) name the print sheet; both are optional, and the
default (no value) keeps the 0.21.0 bytes. When a value is given, the
export appends one `@page` rule at the very end of the page's
`<style>` element (right before `</style>`, after the theme override
and the other fixed strings), so the browser print and the PDF export
pick the sheet:

- both values — `@page{size:A4 landscape}` (the sheet word and the
  direction word, one space between)
- `paper` only — `@page{size:A4}` (`a4` becomes `A4`, `a5` becomes
  `A5`, `b5` becomes `B5`, and `letter` stays `letter`)
- `orientation` only — `@page{size:portrait}` or
  `@page{size:landscape}`

The rule names the size only. The margins are not touched: the `print`
theme's own `@page{margin:18mm}` rule stays where it is and both rules
apply. Any theme combines with any sheet. An unknown word (a `a3`
sheet, for example) is refused with `invalid_arguments`, and so are the
values on `export_slides` (the slide paper is fixed) and `export_epub`
(a book has no sheet). The return value stays the same (no key is
added).

## The print margin (`margin`)

`margin` (CLI `--margin narrow|normal|wide`, the constant
`EXPORT_MARGIN`) names the print margin; it is optional, and the
default (no value) keeps the 0.22.0 bytes. When a value is given, the
export appends one `@page{margin:Xmm}` rule at the very end of the
page's `<style>` element, behind the sheet rule (`narrow` is 10mm,
`normal` 18mm, `wide` 25mm):

- `margin` only — one `@page{margin:10mm}` (for `narrow`) at the end
- with a sheet — the size rule first, then the margin rule
  (`@page{size:A4}`, then `@page{margin:25mm}`)
- with the `print` theme — the theme's own `@page{margin:18mm}` rule
  stays where it is, and the margin rule rides the end of the style,
  so the later rule wins

`export_vault` rides the margin rule on every page, the sitemap and
the tag and date pages included (the same rule the sheet rides). An
unknown word (`tight`, for example) is refused with
`invalid_arguments`, and so is the value on `export_slides` and
`export_epub` (a book and a slide deck carry no print margin). The
return value stays the same (no key is added).

## `aliases=True`

`--aliases` resolves a name-only link that no file name matches through
the frontmatter `aliases` values of the notes (the rules are documented
in `docs/aliases.md`): a link with one owner points at the page of the
owning note, and the display text keeps what is written. An embed target
that no file name matches follows the same rule with `embeds='expand'`.

The full HTML document is:

```
<!doctype html>
<html lang="LANG">
<head>
<meta charset="utf-8">
<title>TITLE</title>
<style>STYLE</style>
</head>
<body>
BODY
</body>
</html>
```

The `TITLE` is the text of the first `<h1>` of the body (inline
formatting stripped), or the file name without its extension when there is
no first-level heading. The `STYLE` is a fixed minimal CSS, the same for
every note. The `LANG` is `ja` by default (override with `--lang`).
`include_frontmatter=True` keeps the frontmatter in the body (otherwise it
is dropped). The same input always produces byte-identical output.

## Exit codes

0 = the file was written / 2 = cannot run (`input_not_found`,
`not_a_directory`, `output_exists`, `output_inside_vault`,
`invalid_option`, `invalid_arguments`).

## Not in this version

No embedded images, no live checkboxes, no
side-by-side preview, and no batch export of a whole vault in one call
(one note per call; a script may loop over the notes).
