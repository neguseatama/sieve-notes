# The footnotes (`footnotes raw|render`)

`export_html`, `export_vault`, `export_slides` and `export_epub` accept
`footnotes='raw'|'render'` (CLI `--footnotes raw|render`). The default
`raw` keeps the bytes the 0.18.0 exports produce: the `[^id]` markers
and the `[^id]: text` definitions stay in the body as ordinary text.
An invalid value is refused with `invalid_arguments`.

With `footnotes='render'` the footnote syntax is drawn:

- a reference `[^id]` in the body becomes
  `<sup class="fnref"><a id="fnref-ID" href="#fn-ID">N</a></sup>`. The
  numbers ride the first-reference order (1, 2, 3, ...); a marker that
  refers to the same id again shows the same number and carries no `id`
  attribute of its own. `ID` is the id as written (the characters
  `A-Z a-z 0-9 _ -`).
- a definition `[^id]: text` leaves the body and gathers into one
  `<section class="footnotes"><ol>...</ol></section>` at the end of the
  document, in number order. The lines that follow a definition
  directly and carry an indent belong to the same footnote, so a
  footnote body can span several lines. A line that begins with
  `[^id]:` right after a definition starts a new footnote instead of
  riding the previous one, so the definitions may stand one after
  another without a blank line (the drawn footnotes are the same as
  with a blank line between them). The footnote body renders the
  paragraph formatting (bold, italics, code, links) and closes with the
  back arrow `<a href="#fnref-ID">↩</a>`.
- a reference whose id no definition names stays as written
  (`[^id]`), and a definition no marker refers to is not output.
- the markers inside code spans, code blocks, inline math and rendered
  MathML are never touched.

`export_slides` gathers the footnotes at the end of the slide that
referenced them (not after the deck's last slide), and the numbers
restart inside each slide. A definition lives in the slide that
carries it.

The return value gains `footnotes` in the render mode (and only
there): `{"rendered": n, "undefined": n, "unused": n}` — the footnotes
drawn, the markers without a definition, the definitions without a
marker. `export_vault` sums the counts over every selected note and
`export_epub` over every chapter; `export_slides` over the slides.
With `footnotes='raw'` the return value carries no `footnotes` key.

In the render mode the exports append one fixed CSS rule right after
the theme override in the same `<style>` element (the `raw` mode keeps
the 0.18.0 style bytes):

```
section.footnotes{margin-top:24px;padding-top:8px;border-top:1px solid currentColor;font-size:.9em}
```

The rule uses the current color, so the `dark` and `print` themes keep
working unchanged. `export_epub` carries the same rule in its
stylesheet in the render mode.
