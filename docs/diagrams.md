# Diagrams: the mermaid and chart fences as SVGs

Notes carry ` ```mermaid ` and ` ```chart ` fences. Sieve Notes 0.30.0
reads closed subsets of both and renders them as deterministic inline
SVGs: the same input always produces the same bytes, the drawing colors
ride the fixed eight-color cycle and `currentColor` (the stroke, the
text, the axis and the pie borders), and the SVG carries no script, no
`foreignObject`, no external reference, no timestamp, no randomness and
no `id`. The fence itself never changes: the SVG is made when the
diagram is shown or exported, and the original code stays what it is.

```mermaid
flowchart LR
A[Start] --> B{Ok?}
B -->|yes| C(Done)
B -->|no| D[Retry]
D --> A
```

```chart
type: bar
title: 月別の件数
unit: 件
labels: [1月, 2月, 3月]
values: [12, 18, 9]
```

## The command

```console
$ sieve-notes diagram note.md
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0.0 0.0 360.0 144.0" ...>
```

`SRC` is either a file that carries nothing but diagram code, or a note
(the command takes the `--block N` fence of the note, 1-based, the
default is 1). The mermaid and the chart fences of one note share one
count in the order they appear; a note without chart fences counts the
mermaid fences exactly as before. A bare code file reads as chart code
when its first line opens with `type:` and as mermaid code otherwise.
Without `-o OUT.svg` the SVG rides the standard output; with `-o` the
SVG rides the file and an existing output path refuses with exit code
2 (`--json` and `-o` ride together: the file is written, the summary
stays on the standard output). The exit codes are 0 (drawn without
notices), 1 (the closed words of the sections below rode along — the
drawable part still drew when `-o` is given) and 2 (the input is
wrong: the file, the block, the output path, or an unknown option).
`--json` prints the counts only (`ok`, `notices`, `errors` and
`nodes`/`edges` for the flowcharts and the state diagrams, `series`/
`points` for the charts and the pies), and `--lang ja|en` picks the
fixed words of the `aria-label`.

## The flowchart subset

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

The boxes ride the fixed width table (8 per halfwidth character, 14 per
fullwidth character, 20 per label line, 16/12 padding on one side), the
layers sit 72 apart with 40 between the boxes, and the placement runs
the same steps for every direction (the back edges run reversed, the
barycenter orders the layers, the cross-layer links cross the bands at
free channels).

## The chart fence

The ` ```chart ` fence (a `~~~chart` fence counts the same) carries one
chart in its own closed notation: one `key: value` line each, a line
that starts with `#` is a comment, a blank line carries nothing.

| Key | Carries |
| --- | --- |
| `type` | the chart kind: `bar`, `line` or `pie` (required) |
| `title` | the title line above the drawing (optional) |
| `unit` | the unit line above the value axis of a bar or line chart (optional) |
| `labels` | the item names of one chart as a list (required) |
| `values` | the numbers of one series as a list |
| `series` | the named series of a bar or line chart (one `- name: [numbers]` line per series) |

A value rides as plain text or in quotes (`"..."` carries the commas);
a number is a decimal (`-12.5`) without an exponent, `null` or an empty
item; a list rides on one line (`[a, b, c]`). The `values` and the
`series` keys refuse to ride together. When the same key is written
twice, the later line wins with a notice; a key the table does not name
carries a notice and rides out.

| Limit | Value |
| --- | --- |
| the labels of one chart | 24 |
| the series of one bar or line chart | 6 |
| the elements of one pie chart | 12 |
| one label, title, unit or series name | 60 characters |

| Error word | The defect |
| --- | --- |
| `missing_type` | the chart carries no `type` |
| `bad_type` | the `type` is not one of the three |
| `missing_labels` | the chart carries no `labels` |
| `missing_values` | the chart carries no `values` (or a pie carries only `series`) |
| `length_mismatch` | the labels and the values of one series count differently |
| `bad_number` | a value is no decimal number |
| `bad_value` | a pie value is negative or every pie value is zero |
| `bad_line` | the line is no `key: value` form or the value form is wrong |
| `unclosed_list` | a list or a quote inside a list never closes |
| `mixed_values_and_series` | the `values` and the `series` keys ride together |
| `too_large` | the chart carries more than the limits allow |

| Notice word | What the render does |
| --- | --- |
| `unsupported_key` | the line of a key outside the table rides out |
| `duplicate_key` | the earlier line of one key rides out (the later line wins) |

The error words stop the render (no SVG, exit code 1) and carry the
1-based line inside the chart code; the line body never rides the
output.

The drawing is deterministic: the fixed width table sizes every text
(8 per halfwidth character, 14 per fullwidth character), the free
border of the canvas is 8, and the data colors ride the fixed cycle
`#0072B2`, `#E69F00`, `#009E73`, `#D55E00`, `#CC79A7`, `#56B4E9`,
`#F0E442`, `#999999` (the ninth element rides the first color again).

A bar or line chart keeps the plot 200 high; the bottom of the axis is
the smallest value or zero, the top the largest value or zero (one when
every value is zero), the step is the smallest 1, 2 or 5 times a power
of ten that covers one fifth of the span, and the axis runs to the step
multiples around the values. One item is `max(56, the widest item name
+ 8)` wide, the item names sit one line below, the grid draws one line
per tick, and the tick numbers carry the decimals the step needs. One
bar is 0.6 of the item width (0.8 shared by the series, the single
series draws its value above the bar); the points of a line sit at the
item centers, a single line draws its values above the points, and two
or more series draw a legend on top (the point shape, the color and the
name — the shapes run circle, square, triangle, diamond, plus, cross
with the series). A pie keeps the radius 80, starts at the twelve
o'clock, runs clockwise in the written order, draws one `<circle>` when
one element covers everything, leaves the zero elements out of the
drawing (the legend keeps them) and carries the legend on the right:
`label  value (share%)`, the share rounded half-up to one decimal (the
parts may not sum to 100.0).

The SVG carries the fixed classes (`chart-title`, `chart-axis`,
`chart-grid`, `chart-label`, `chart-value`, `chart-legend`,
`chart-bar`, `chart-line`, `chart-point`, `chart-slice`), the fixed
`aria-label` (Japanese: `棒グラフ`, `折れ線グラフ`, `円グラフ`; English:
`bar chart`, `line chart`, `pie chart` — the title follows) and the
one-decimal coordinates.

## The state diagrams

A ` ```mermaid ` fence whose header line reads `stateDiagram-v2` or
`stateDiagram` draws through the same placement as the flowchart subset
(the same steps, the same constants). The `direction TB|TD|LR|RL|BT`
line sets the direction (the default is `TB`, the same as `TD`).

| Form | Meaning |
| --- | --- |
| `id` | one state (the label is the `id`) |
| `state "text" as id` | one state with the text as the label |
| `id : text` | one description line under the label (repeatable) |
| `A --> B` | one transition |
| `A --> B : text` | one transition with a label |
| `[*] -->` | the start (one filled circle, every `[*]` collects into the same one) |
| `--> [*]` | the end (one double circle, every `[*]` collects into the same one) |

The states draw as the rounded boxes (`rx=8`) with the fixed classes:
`node` on a state box, `state-start` on the start circle, `state-end`
on the end circle, `edge` on a transition, `edge-label` on a label. The
forms outside the subset carry their notices and their lines ride out
while the rest draws.

| Notice word | What the render does |
| --- | --- |
| `unsupported_subgraph` | the `state X {` line rides out (the matching `}` too), the inner statements draw flat |
| `unsupported_shape` | `<<choice>>`, `<<fork>>` and `<<join>>` draw as the plain state |
| `unsupported_directive` | the `note …` and `end note` lines with the lines between, a `--` line, a `hide …` line and a `%%{ … }%%` line ride out |
| `unsupported_style` | the `classDef`, `class` and `style` lines and the `:::` form ride out |
| `unsupported_click` | the `click` line rides out |
| `self_loop_skipped` | the transition from a state to itself rides out |

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no state diagram header |
| `bad_direction` | the direction word is not one of the five |
| `bad_edge` | a transition misses one of its ends or carries a link form other than `-->` |
| `bad_node` | a state line or an endpoint carries a wrong form |
| `unclosed_label` | the quoted text of a `state` line never closes |
| `too_large` | the diagram carries more than 200 states or 400 transitions, or one text more than 200 characters |

## The mermaid pie charts

A ` ```mermaid ` fence whose header line reads `pie` (with the optional
`showData`) draws through the chart pie renderer: the `pie title text`
header and the `title text` lines name the title, and the
`"label" : number` lines carry the elements (the number is zero or
more). The legend carries the value and the share of every element
whatever `showData` says; the drawing, the colors, the limits (12
elements) and the 60-character texts match the ` ```chart ` pie.

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no `pie` header |
| `bad_slice` | the line is no `"label" : number` form |
| `bad_value` | a slice is negative or every slice is zero |
| `too_large` | the pie carries more than the limits allow |

## The words the render reports

A form outside the subset carries a closed word with the 1-based line
inside the code. The error words stop the render (no SVG); the notice
words skip the line (or draw the plainer form the table names) and the
render continues. The error word table of the flowchart section above
carries two more words for the mermaid pie (`bad_slice`, `bad_value`);
the state diagram and the pie sections name their own.

The line numbers stay inside the code; `find_mermaid_blocks` and
`find_chart_blocks` carry the note line of every fence (`start`), so
the note line of one code line is `start + line`. The fixed human words
of the exports come in Japanese and English and follow the export
language.

## The exports

`export-html`, `export-site` and `export-epub` take `--diagrams`. With
it, every mermaid and chart fence the subsets can draw becomes a
`<figure class="diagram">` that carries the inline SVG; a fence with
notices carries one fixed line under the figure (Japanese:
`2 行は描いていません`, English: `2 line(s) are not drawn`). A fence an
error word or an unsupported diagram type stops keeps the plain
`<pre><code class="language-mermaid">` or
`<pre><code class="language-chart">` form — with `--diagrams` or
without it, that page stays byte for byte the same. Without the flag
every page stays byte for byte the same as before. The book export
declares the `svg` property of every chapter that carries a figure, and
the book passes the EPUB validation with zero findings. The arrow
marker of every figure carries the per-document number (`arrow-1`,
`arrow-2`, ... in document order), so the ids stay unique when one
document holds several figures; the standalone SVG of the `diagram`
command keeps the plain `arrow` id (the chart SVG carries no marker at
all).

## The diagnose check

`diagnose --checks mermaid` observes every mermaid fence of the vault:
one `mermaid_syntax_error` finding per error word and one
`mermaid_unsupported` finding per notice, each with the note and the
note line of the code line — the state diagrams and the pie charts ride
the same check. `diagnose --checks chart` observes every chart fence:
one `chart_syntax_error` per error word and one `chart_unsupported` per
notice. The counts and the rows ride the report only when the check
runs; the other checks and the plain output stay what they are.

## The library API

`render_mermaid(text, lang="ja")` renders one mermaid code text and
returns `svg` (the string, or `None` when an error word stopped the
render), `notices`, `errors` (the closed words with their lines) and
the `nodes`/`edges` counts (`series`/`points` for a pie).
`render_chart(text, lang="ja")` renders one chart code text and returns
`svg`, `notices`, `errors`, `series` and `points`.
`find_mermaid_blocks(note_text)` and `find_chart_blocks(note_text)`
return one entry per fence: `index` (1-based), `start` and `end` (the
note lines of the opening and the closing fence) and `body`. All four
live in the `sieve_notes` module and carry the same contract as the
commands.
