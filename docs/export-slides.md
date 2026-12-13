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
                             [--theme default|dark|print]
                             [--speaker-notes keep|hide|split]
                             [--footnotes raw|render]
                             [--highlight none|syntax]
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

## `theme`

`--theme dark` and `--theme print` append the fixed theme override
right after the base CSS (see `docs/themes.md`); the slide rules follow
after the override, so the slide layout survives. `print` leaves out
the `@page{margin:18mm}` of the override (the deck keeps
`@page{size:A4 landscape;margin:0}`).

## `math='mathml'` and `aliases`

`--math mathml` converts rendered `$...$` and `$$...$$` expressions to
MathML (see `docs/math.md`); the return value carries the `math` summary
of the deck. `--aliases` resolves a name-only link that no file name
matches through the frontmatter `aliases` values (see `docs/aliases.md`).
`--highlight syntax` colors the fenced code of the listed languages (see
`docs/highlight.md`); the token colors sit between the theme override
and the slide rules, and the return value carries `highlight`
(`blocks`, `languages`, `plain`, summed over the slides).

`export_slides` does not accept `toc` or `embeds`: a deck is one page
with no table of contents, and an embed expands to nothing but its own
slide content (passing `toc` is refused with `invalid_arguments`; there
is no `embeds` argument).

## Speaker notes (`speaker_notes='keep'|'hide'|'split'`)

A speaker note is a callout of the type `speaker` that stands directly
in the slide (`> [!speaker] title`; the title can be empty). Several
may sit on one slide. A callout inside a list or a quote is an ordinary
callout and is never treated as a speaker note.

- `keep` (the default) — the speaker callouts stay in the slides like
  any callout (the output is unchanged).
- `hide` — the speaker callouts are removed from the slides; everything
  else stays the same.
- `split` — the slides are the `hide` output, and a second file
  `NAME.notes.html` (the deck `deck.slides.html` becomes
  `deck.notes.html`) carries the notes: `<h1>発表者ノート</h1>`
  (`Speaker notes` with `--lang en`) and one
  `<section class="slide-notes" id="notes-N">` per slide that carries
  notes, in the slide order. The section heading is
  `<h2>N / TOTAL slide-first-heading</h2>` (the display text of the
  first heading of the slide; a slide without a heading gets
  `<h2>N / TOTAL</h2>`), followed by the callout content (the
  `callout-title` paragraph first, then the paragraphs).

With `hide` and `split` the return value gains `speaker_notes`
(`{"slides_with_notes": n, "notes": n}`, the callout count); `split`
also gains `notes_path` (the file name) and `notes_sha256`. The
`on_exists` check covers both files: `error` stops with
`output_exists` when either exists, and `alias` picks the smallest
`-k` suffix for which neither `NAME.slides-k.html` nor
`NAME.notes-k.html` exists, so both files share one suffix. The notes
file carries the same base CSS and theme override as the deck (without
the slide rules).

## Return value

`export_slides(vault, path, out_dir, ...)` returns a dict with
`notes_version: 1`, `command: "export-slides"`, `path` (the relative
output path), `slides`, `split`, `attachments`, the `links` and `embeds`
state counts, `sha256` (the file) and `exit_code: 0`. With
`math='mathml'` it also carries the `math` summary. With
`footnotes='render'` it also carries `footnotes` (`rendered`,
`undefined`, `unused`, summed over the slides; the footnote CSS sits
between the theme override and the slide rules, and each slide's
definitions gather at the end of the slide that referenced them). A
failure returns `{"error": WORD, "exit_code": 2}` (`input_not_found`,
`not_a_directory`, `output_exists`, `output_inside_vault`, `empty_note`,
`invalid_option`, `invalid_arguments`).

## Exit codes

0 = the deck was written / 2 = cannot run (`input_not_found`,
`not_a_directory`, `output_exists`, `output_inside_vault`, `empty_note`,
`invalid_option`, `invalid_arguments`).
