# The HTML export (`export-html`)

`export-html` renders one note to a self-contained HTML file. The output
carries a fixed minimal style and no scripts, no external resources and no
timestamps. The original `.md` file is never touched.

```
sieve_notes.py export-html PATH NOTE --out DIR
                          [--on-exists error|overwrite|alias]
                          [--lang CODE] [--include-frontmatter]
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

- Frontmatter and `%%…%%` comments are skipped entirely.
- Headings: `<hN id="ID">INLINE</hN>`. The `ID` is the heading text with
  inline formatting stripped to its display text and spaces replaced by
  `-`; duplicates get `-2`, `-3`, ... suffixes.
- Paragraphs: `<p>INLINE</p>`.
- Lists: `<ul>` or `<ol>`, nested. A task item (`[ ]`, `[x]`/`[X]` or
  `[c]` after the marker) is
  `<li class="task" data-done="true|false"><input type="checkbox" disabled> TEXT</li>`
  (done items also carry `checked`). Other items are `<li>INLINE</li>`.
- Code fences: `<pre><code class="language-L">BODY</code></pre>` (no class
  when there is no language). The body is the lines between the opening
  and closing fences, escaped with `&`, `<`, `>`, `"`, and a trailing
  newline is kept.
- Math blocks `$$…$$`: `<pre class="math">ORIGINAL</pre>` (the original
  text, escaped; not rendered).
- Blockquotes: `<blockquote>...</blockquote>` (one `<p>` per non-empty
  `>` line).
- Callouts (`> [!type] title`):
  `<div class="callout" data-type="type"><p class="callout-title">title</p>...</div>`.
  Fold markers (`+`/`-`) are ignored.
- Tables: `<table><thead>...<tbody>...`. The alignment row drives an
  `align` attribute (`left`, `center`, `right`) on each `<th>` and `<td>`
  that has one; the default carries no `align`.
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
  the text is emitted as plain text.
- `[[name|alias]]` → `<span class="wikilink">alias</span>` (or `name`
  when there is no alias).
- `![[name]]` → `<span class="embed">name</span>`.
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
`invalid_option`).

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
`invalid_option`).

## Not in this version

No syntax highlighting, no embedded images, no live checkboxes, no
side-by-side preview, and no batch export of a whole vault in one call
(one note per call; a script may loop over the notes).
