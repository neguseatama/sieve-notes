# Diagrams: the mermaid fence as an SVG

Many notes carry a ` ```mermaid ` fence. Sieve Notes 0.29.0 reads a
closed subset of the flowchart grammar of that fence and renders it as a
deterministic inline SVG: the same input always produces the same bytes,
the colors ride `currentColor` (the stroke and the text) and `none` (the
node fill), and the SVG carries no script, no `foreignObject`, no
external reference, no timestamp and no randomness. The fence itself
never changes: the SVG is made when the diagram is shown or exported,
and the original code stays what it is.

```mermaid
flowchart LR
A[Start] --> B{Ok?}
B -->|yes| C(Done)
B -->|no| D[Retry]
D --> A
```

## The command

```console
$ sieve-notes diagram note.md
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0.0 0.0 360.0 144.0" ...>
```

`SRC` is either a file that carries nothing but mermaid code, or a note
(the command takes the `--block N` mermaid fence of the note, 1-based,
the default is 1; a `~~~mermaid` fence counts like a ` ```mermaid `
fence). Without `-o OUT.svg` the SVG rides the standard output; with
`-o` the SVG rides the file and an existing output path refuses with
exit code 2. The exit codes are 0 (drawn without notices), 1 (the
closed words of the section below rode along — the drawable part still
drew when `-o` is given) and 2 (the input is wrong: the file, the block,
the output path, or an unknown option). `--json` prints the counts only
(`ok`, `notices`, `errors`, `nodes`, `edges`), and `--lang ja|en` picks
the fixed words of the `aria-label`.

## The notation the subset carries

The header line names the direction: `flowchart DIR` or `graph DIR`,
with `TD`, `TB` (the same as `TD`), `BT`, `LR` and `RL`; an omitted
direction reads as `TD`.

| Form | Node shape |
| --- | --- |
| `id` | a square box (the label is the `id`) |
| `id[text]` | square |
| `id(text)` | round |
| `id([text])` | stadium |
| `id{text}` | diamond |
| `id((text))` | circle |

The `id` is letters, digits and `_`. The text may ride in quotes
(`id["text"]`); a `<br>` or a `<br/>` in the text breaks the line. When
the same `id` is defined again with an explicit text or shape, the later
definition wins; an `id` that only reappears keeps its definition.

| Form | Link |
| --- | --- |
| `-->` | solid with the arrowhead |
| `---` | solid without the arrowhead |
| `-.->` | dotted with the arrowhead |
| `-.-` | dotted without the arrowhead |
| `==>` | thick with the arrowhead |
| `===` | thick without the arrowhead |

The label of a link rides as `A -->|text| B` or `A -- text --> B` (the
dotted and the thick forms take their labels the same way:
`-. text .->` and `== text ==>`). A chain (`A --> B --> C`) carries one
edge per arrow, `A & B --> C & D` carries the four edges of the two
groups, and the arrowhead sits at the end of the link only. A line that
starts with `%%` is a comment, a blank line carries nothing, and `;`
separates two statements of one line.

## The words the render reports

A form outside the subset carries a closed word with the 1-based line
inside the mermaid code. The error words stop the render (no SVG); the
notice words skip the line (or draw the plainer form the table names)
and the render continues.

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no diagram header |
| `bad_direction` | the direction word is not one of the five |
| `unclosed_label` | a `[`, a quote or a `\|` never closes |
| `bad_edge` | a link misses one of its ends or carries a wrong form |
| `bad_node` | the text where a node belongs is no `id` |
| `too_large` | the diagram carries more than the limits allow |
| `unsupported_diagram_type` | the header names another diagram type |

| Notice word | What the render does |
| --- | --- |
| `unsupported_subgraph` | the `subgraph` and `end` lines ride out, the inner statements draw flat |
| `unsupported_style` | the `style`, `classDef`, `class`, `linkStyle` lines and the `:::` form ride out |
| `unsupported_click` | the `click` line rides out |
| `unsupported_shape` | the other shapes draw as squares |
| `unsupported_link_type` | `<-->`, `o--o`, `x--x` and `~~~` draw as solid arrows |
| `unsupported_directive` | the `%%{ … }%%` line rides out |
| `unsupported_label_markup` | the other tags and the Markdown strings stay characters |
| `self_loop_skipped` | the edge from a node to itself rides out |

The line numbers stay inside the mermaid code; `find_mermaid_blocks`
carries the note line of every fence (`start`), so the note line of one
code line is `start + line`. The fixed human words of the exports come
in Japanese and English and follow the export language.

## The exports

`export-html`, `export-site` and `export-epub` take `--diagrams`. With
it, every mermaid fence the subset can draw becomes a
`<figure class="diagram">` that carries the inline SVG; a fence with
notices carries one fixed line under the figure (Japanese: `2 行は描いていません`,
English: `2 line(s) are not drawn`). A fence an error word or an
unsupported diagram type stops keeps the plain
`<pre><code class="language-mermaid">` form — with `--diagrams` or
without it, that page stays byte for byte the same. Without the flag
every page stays byte for byte the same as before. The book export
declares the `svg` property of every chapter that carries a figure, and
the book passes the EPUB validation with zero findings. The arrow marker
of every figure carries the per-document number (`arrow-1`, `arrow-2`,
... in document order), so the ids stay unique when one document holds
several figures; the standalone SVG of the `diagram` command keeps the
plain `arrow` id.

## The diagnose check

`diagnose --checks mermaid` observes every mermaid fence of the vault:
one `mermaid_syntax_error` finding per error word and one
`mermaid_unsupported` finding per notice, each with the note and the
note line of the code line. The counts and the rows ride the report only
when the check runs; the other checks and the plain output stay what
they are.

## The library API

`render_mermaid(text, lang="ja")` renders one mermaid code text and
returns `svg` (the string, or `None` when an error word stopped the
render), `notices`, `errors` (the closed words with their lines) and
the `nodes`/`edges` counts. `find_mermaid_blocks(note_text)` returns one
entry per mermaid fence: `index` (1-based), `start` and `end` (the note
lines of the opening and the closing fence) and `body`. Both live in the
`sieve_notes` module and carry the same contract as the commands.
