# Canvas: the `.canvas` files as SVGs

A vault can carry `.canvas` files (JSON Canvas 1.0): nodes, arrows and
groups placed with coordinates of their own. Sieve Notes 0.35.0 reads a
closed subset of the format and draws it as a deterministic inline SVG:
the same input always produces the same bytes, the drawing colors ride
`currentColor` and the fixed six canvas colors, and the SVG carries no
script, no `foreignObject`, no external reference, no timestamp, no
randomness and no network access. The file itself never changes: the
SVG is made when the canvas is shown, listed or exported, and the
written coordinates are the only input of the placement (the drawing
adds no layout of its own).

```json
{"nodes":[
 {"id":"n1","type":"text","text":"# 計画\n設計から始める","x":0,"y":0,"width":240,"height":100},
 {"id":"n2","type":"file","file":"a.md","x":320,"y":0,"width":240,"height":100},
 {"id":"n3","type":"file","file":"zz.md","x":320,"y":160,"width":240,"height":100,"color":"4"}],
 "edges":[{"id":"e1","fromNode":"n1","toNode":"n2","fromSide":"right","toSide":"left","label":"参照"}]}
```

## The command

```console
$ sieve-notes canvas c.canvas
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0.0 0.0 576.0 276.0" ...>
notice file_missing node n3
```

`SRC` is one `.canvas` file. Without `-o OUT.svg` the SVG rides the
standard output; with `-o` the SVG rides the file and an existing
output path refuses with exit code 2 (`--json` and `-o` ride together:
the file is written when the canvas draws, the summary stays on the
standard output). The exit codes are 0 (drawn without notices), 1 (the
closed words of the sections below rode along — an error word draws no
SVG at all, a notice draws with the words printed after the SVG) and 2
(the input is wrong: the file, the output path, or an unknown option).
`--json` prints the counts only (`ok`, `nodes`, `edges`, `groups`,
`notices`, `errors`), and `--lang ja|en` picks the fixed words of the
`aria-label`. `--vault PATH` names the folder the `file` nodes resolve
against; without it the command takes the first parent of `SRC` that
carries `.obsidian` or `.sieve-notes`, or the direct parent.

`canvases VAULT` lists the `.canvas` files of a vault (the folders that
start with `.` ride out; nothing is written): one line per canvas with
the node, edge, `file` node and missing counts and the status word
(`ok`, or the first error word, or the read reason of the file). The
exit code is 0 when every canvas reads clean, 1 when one carries an
error word or a missing file, and 2 on an input error.

## The format (the subset the reader uses)

The top level is one object with `nodes` (an array) and `edges` (an
array; it may stay out). Unknown keys ride out silently on every level
(the top level, the nodes and the arrows), so the files of future
extensions of the format keep reading.

Every node carries `id` (a string), `type`, `x`, `y`, `width` and
`height` (integers; `width` and `height` are 1 or more) and an optional
`color`. The four types carry their own field:

| `type` | Field | Draws as |
| --- | --- | --- |
| `text` | `text` (a string) | the written characters, line by line, Markdown uninterpreted |
| `file` | `file` (a vault-relative path), `subpath` (optional) | the file name without the `.md`, then the `subpath` text (one line) |
| `link` | `url` (a string) | the `url` text (no network access) |
| `group` | `label` (optional) | a dashed rectangle with the label at its top-left corner |

An edge carries `id`, `fromNode` and `toNode` (strings), the optional
`fromSide` and `toSide` (`top`, `right`, `bottom`, `left`), the
optional `fromEnd` and `toEnd` (`none`, `arrow`; the defaults are
`none` at the start and `arrow` at the end), the optional `label` and
`color`. An edge whose `fromNode` or `toNode` names no node of the
canvas is an error.

A `color` is `"1"` through `"6"` (the fixed canvas colors) or a
`#RGB`/`#RRGGBB` hex (read in lowercase):

| Value | Hex |
| --- | --- |
| `1` | `#D32F2F` |
| `2` | `#F57C00` |
| `3` | `#F9A825` |
| `4` | `#388E3C` |
| `5` | `#0097A7` |
| `6` | `#7B1FA2` |

The limits of the reader and the closed words of every defect ride
`docs/vocabulary.md` (the canvas words of 0.35.0).

## The drawing

The bounding rectangle of every node moves so its top-left corner sits
at (8, 8) (the free border of 8); the `viewBox` and the `width`/`height`
of the SVG are that rectangle plus the border, and the coordinates
carry one decimal. The draw order is the groups, the arrows and the
other nodes, each in the array order.

A node draws as one `<rect rx="8">`: the stroke rides `currentColor`
(or the `color`), a `color` also fills the rectangle at one tenth
(`fill-opacity="0.1"`), a group adds `stroke-dasharray="6 4"`, and a
`file` node whose file does not exist in the vault adds the
`canvas-broken` class, the `stroke-dasharray="3 3"` dash and the
`file_missing` notice. The text rides the fixed width table of the
diagrams (halfwidth 8, fullwidth 14, one line 20, `font-size="14"`):
the written lines wrap at the character boundaries to the node width
(the text margin of one side is 12), the lines that fit are
`floor((height - 24) / 20)`, and a count beyond that shrinks the last
kept line to end with the ellipsis (`…`). A `file` node draws the first
line only.

An edge connects the midpoints of the named sides with one cubic curve;
an edge that names no side reads the center difference of its nodes
(the horizontal pair wins the tie, `dx > 0` draws from `right` to
`left`, otherwise `dy > 0` draws from `bottom` to `top`). The control
points ride the outward directions of the sides at the offset
`min(150, max(40, distance / 2))` (one decimal). The arrowhead rides
one `<marker>` per head color (`orient="auto-start-reverse"`, the ids
`arrow-N` the documents number per figure, like the diagram figures);
`fromEnd: "arrow"` sets `marker-start`, `toEnd: "arrow"` sets
`marker-end`. The label sits at the middle of the curve (t = 0.5),
centered, `y` at the middle plus 5.

The SVG keeps the fixed classes: `canvas-group`,
`canvas-group-label`, `canvas-node` with `canvas-text`, `canvas-file`
or `canvas-link`, `canvas-broken`, `edge`, `edge-label`.

## The export (`--diagrams`)

`export-html`, `export-site` and `export-epub` take `--diagrams`: a
note paragraph that carries nothing but one `![[x.canvas]]` embed
renders as a `<figure class="diagram">` with the inline SVG (the
notices print one fixed line under the figure), and the marker ids
share the per-document counter of the diagram figures. A canvas whose
render carries an error word keeps the plain embed link form, an embed
inside a longer paragraph keeps the link form, a `[[x.canvas]]` link
always stays a link, and without `--diagrams` every export answers the
same bytes as before.

## The diagnose check

`diagnose --checks canvas` observes the `.canvas` files of the vault:
one `canvas_invalid` per canvas that does not read or whose parse stops
on an error word (the finding name carries the word), and one
`canvas_file_missing` per `file` node that no vault file matches (the
finding name carries the node id).

## The errors and the notices (closed words)

An error answers no SVG and exit code 1; the position of the node or
the arrow rides instead of a line number (the 1-based `index` or the
`id`). A notice draws and rides exit code 1.

| Word | Kind | Meaning |
| --- | --- | --- |
| `bad_json` | error | the file is no JSON text |
| `bad_schema` | error | the top level is no object, or `nodes` (or `edges`) is no array |
| `bad_node` | error | a node misses a required field, carries a wrong type, an unknown `type`, or a `width`/`height` below 1 |
| `duplicate_id` | error | a node id or an arrow id repeats inside its own array |
| `bad_edge` | error | an arrow misses `id`/`fromNode`/`toNode`, or carries an unknown side or end word |
| `unknown_node` | error | an arrow names a `fromNode` or `toNode` that no node carries |
| `bad_color` | error | a `color` sits outside the closed set |
| `no_nodes` | error | the canvas carries no node |
| `too_large` | error | a limit rode over (the counts, a coordinate, the whole canvas) |
| `file_missing` | notice | a `file` node names no file of the vault |

The word lists ride the module as `CANVAS_ERROR_WORDS`,
`CANVAS_NOTICE_WORDS` and `CANVAS_FINDING_KINDS` (the finding kinds of
`diagnose`), and `render_canvas(text, *, vault=None, lang="ja")` and
`list_canvases(vault)` carry the library forms.
