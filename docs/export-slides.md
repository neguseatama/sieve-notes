# The slide export (`export-slides`)

`export-slides` renders one note as a slide deck in a single
self-contained HTML file. The body (frontmatter and comments stripped) is
split into slides; each slide is a `<section class="slide">` with a slide
number. The inline CSS carries `scroll-snap`, `@page` and `break-after`
rules, so the deck scrolls one slide at a time and prints one slide per
page. No script and no external resource is included; the original `.md`
file is never touched.

```
sieve_notes.py export-slides VAULT NOTE --out DIR
                             [--split hr|h1|h2]
                             [--on-exists error|overwrite|alias]
                             [--lang CODE] [--no-attachments]
                             [--math raw|mathml] [--aliases]
                             [--format text|json]
```

## Splitting

`--split` selects what starts a new slide:

- `hr` (the default) — every horizontal rule (`---`) ends a slide.
- `h1` — every heading of level 1 or shallower starts a new slide.
- `h2` — every heading of level 2 or shallower starts a new slide.

The heading that starts a slide stays on it. Empty slides are dropped; a
note with no content is refused with `empty_note`. The first heading
(`fm` `title:` value when the frontmatter carries one, else the text of
the first `<h1>`, else the file name) becomes the `<title>`.

## Output rules

The output is one HTML file named `NOTE.slides.html` in `--out DIR`
(`DIR` must sit outside the vault; otherwise the run stops with
`output_inside_vault`). Attachments referenced by embeds of the note are
copied byte-identical next to the file (`--no-attachments` skips the
copy). `on_exists` is `error` (the default), `overwrite` or `alias` (a
`-2`, `-3`, ... suffix on the stem). The same input always produces
byte-identical output.

## `math='mathml'` and `aliases`

`--math mathml` converts rendered `$...$` and `$$...$$` expressions to
MathML (see `docs/math.md`); the return value carries the `math` summary
of the deck. `--aliases` resolves a name-only link that no file name
matches through the frontmatter `aliases` values (see `docs/aliases.md`).

`export_slides` does not accept `toc` or `embeds`: a deck is one page
with no table of contents, and an embed expands to nothing but its own
slide content (passing `toc` is refused with `invalid_arguments`; there
is no `embeds` argument).

## Return value

`export_slides(vault, path, out_dir, ...)` returns a dict with
`notes_version: 1`, `command: "export-slides"`, `path` (the relative
output path), `slides`, `split`, `attachments`, the `links` and `embeds`
state counts, `sha256` (the file) and `exit_code: 0`. With
`math='mathml'` it also carries the `math` summary. A failure returns
`{"error": WORD, "exit_code": 2}` (`input_not_found`, `not_a_directory`,
`output_exists`, `output_inside_vault`, `empty_note`, `invalid_option`).

## Exit codes

0 = the deck was written / 2 = cannot run (`input_not_found`,
`not_a_directory`, `output_exists`, `output_inside_vault`, `empty_note`,
`invalid_option`).
