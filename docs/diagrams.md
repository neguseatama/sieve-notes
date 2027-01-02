# Diagrams: the mermaid and chart fences as SVGs

Notes carry ` ```mermaid ` and ` ```chart ` fences. Sieve Notes 0.54.0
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
`points` for the charts and the pies, `sections`/`tasks` for the gantt
charts, `entities`/`relations` for the ER diagrams,
`participants`/`messages` for the sequence diagrams, `nodes`/`depth`
for the mind maps, `sections`/`periods`/`events` for the
timelines, `sections`/`tasks`/`actors` for the user journeys and
`points`/`quadrants` for the quadrant charts, `columns`/`cards`
for the kanban boards, `nodes`/`links` for the sankey diagrams,
`labels`/`series` for the XY charts, `fields`/`rows` for the packet
diagrams and `blocks`/`rows` for the block diagrams),
and `--lang ja|en`
picks the fixed words of the
`aria-label`.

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

## The gantt charts

A ` ```mermaid ` fence whose header line reads `gantt` draws the task
bars of one plan. The lines ride the `title 文` (the title rides the
`aria-label`), the `dateFormat YYYY-MM-DD` line (the only format; the
same calendar rides when the line is absent), the `section 名` rows, the
task lines, the `%%` comment lines and the blank lines.

A task line reads `名前 : 項目, 項目, …` and the items ride in the fixed
order: the tags, the id, the start, the end or the length.

| Item | Form |
| --- | --- |
| the tags | `done`, `active`, `crit` (any of them, several ride together) |
| the id | letters, digits and `_`, opening with a letter or `_` |
| the start | `YYYY-MM-DD`, or `after ID` with one id of an earlier task; the omitted start rides the end of the previous task (the first task answers `bad_task`) |
| the end | `YYYY-MM-DD` (the bar runs to the start of that day, so the end date stays out) or the length `Nd` (days) and `Nw` (weeks = 7N days, N ≥ 1) |

An end that rides alone (one date or one length after the tags and the
id) omits the start; the first date of a line is the start only when an
end form follows it. The tags, the id and the start may all ride out;
the end always rides. The tasks before the first `section` line draw
without a section row.

| Limit | Value |
| --- | --- |
| the tasks of one chart | 100 |
| the sections of one chart | 20 |
| the whole period (the first start to the last end) | 2000 days |
| one name (the title, a section, a task, an id) | 60 characters |

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no `gantt` header |
| `unsupported_date_format` | the `dateFormat` line carries another format |
| `bad_task` | a line outside the forms, an item outside the order, a missing start on the first task, an end at or before the start |
| `bad_date` | a date the calendar does not carry (and the end date a length names past the last day of the calendar) |
| `bad_duration` | a length outside `Nd`/`Nw` with N ≥ 1 (`3h`, `0d`, `5`, `3.5d`) |
| `unknown_id` | the `after` id that no earlier task defined |
| `duplicate_id` | the id an earlier task already carries |
| `no_tasks` | the chart carries no task |
| `too_large` | the chart carries more than the limits allow |

| Notice word | What the render does |
| --- | --- |
| `unsupported_directive` | the `axisFormat`, `tickInterval`, `excludes`, `includes`, `todayMarker`, `weekday`, `weekend`, `inclusiveEndDates`, `topAxis` and `%%{ … }%%` lines ride out |
| `unsupported_click` | the `click` line rides out |
| `unsupported_tag` | a tag outside the three (`milestone`, `vert`, ...) rides out and the task draws as the plain task |

The drawing is deterministic: the day width rides the whole period (60
days or fewer draw 16 per day, 120 or fewer 8, 240 or fewer 4, the
longer periods 2), the ticks sit 7, 14, 28 or 56 days apart from the
first day (about 112 pixels between two ticks), the tick dates carry
`YYYY-MM-DD`, and only the ticks up to the last end draw. One row is 28
high: the section rows and the task rows of the label column (the class
`gantt-section` on a section name, `gantt-label` on a task name), with
the date texts one row above (the class `gantt-grid`, the same class on
the vertical tick lines). The label column is the widest name + 16
wide, one bar is 16 high with the corner radius 3, and the fill rides
the sections in the order of the fixed eight-color cycle (the tasks
before the first section ride the first color). `done` draws the fill
at the opacity 0.4 (`task-done`), `active` the stroke 2 wide
(`task-active`), `crit` the `#D55E00` fill (`task-crit`); the classes
stack with the tags. The SVG carries `role="img"` and the fixed
`aria-label` (Japanese: `ガントチャート`, English: `Gantt chart` — the
title follows), no script, no `foreignObject`, no external reference,
no timestamp, no randomness, no `id` and the one-decimal coordinates.
The dates ride `datetime.date` and the render never reads the clock.

```mermaid
gantt
title Plan
dateFormat YYYY-MM-DD
section A
Design :a1, 2026-01-05, 5d
Build :after a1, 7d
section B
Test :crit, 2026-01-20, 3d
```

## The ER diagrams

A ` ```mermaid ` fence whose header line reads `erDiagram` draws the
entity boxes and the relation lines. The `direction TB|TD|LR|RL|BT`
line sets the axis (the default is `LR`, `TB` reads as `TD`).

| Form | Carries |
| --- | --- |
| `A 左 線 右 B : ラベル` | one relation line |
| `実体 {` … `}` | the attribute block of one entity |
| the bare entity name | one entity without attributes |

The entity names ride the bare form (letters, digits, `_` and `-`,
opening with a letter or `_`) or the quoted form (`"..."`), and a
relation line defines the entities it names. The line rides `--`
(solid) or `..` (dotted); the left cards are `||` (exactly one), `|o`
(zero or one), `}o` (zero or more) and `}|` (one or more), and the
right cards are `||`, `o|`, `o{` and `|{`. The label rides as one word
without spaces or in quotes; a line without it answers `bad_relation`.

| Attribute line | Carries |
| --- | --- |
| `型 名前 [PK\|FK\|UK[, …]] ["コメント"]` | the type and the name ride the table, the keys join with `, `, the comment draws nothing |

| Limit | Value |
| --- | --- |
| the entities of one diagram | 100 |
| the relations of one diagram | 200 |
| the attributes of one entity | 50 |
| one name, label, type or key text | 60 characters |

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no `erDiagram` header |
| `bad_direction` | the direction word is not one of the five |
| `bad_entity` | an entity name outside the two forms |
| `bad_relation` | a relation line outside the form (a missing label, a wrong line form, a shape outside the glyphs) |
| `bad_cardinality` | a cardinality pair outside the eight |
| `unclosed_block` | the `{` of an attribute block never closes |
| `bad_attribute` | an attribute line outside the form |
| `too_large` | the diagram carries more than the limits allow |

| Notice word | What the render does |
| --- | --- |
| `unsupported_style` | the `style`, `classDef` and `class` lines and the `:::` form ride out |
| `unsupported_click` | the `click` line rides out |
| `unsupported_directive` | the alias brackets (`id[名前]`) and the `%%{ … }%%` lines ride out (the id stays) |
| `unsupported_attribute_comment` | the comment of an attribute line draws nothing |
| `self_loop_skipped` | the relation of an entity to itself rides out |

The placement rides the same layered steps as the flowchart subset (the
back edges run reversed, the barycenter orders the layers, the
constants stay) with the layering running from the earlier entity to
the later one; two relations of the same pair draw two lines. The box
carries the name header (32 high, centered) and one row of 20 per
attribute (the columns type, name and keys — the keys column only when
an attribute carries keys — with 16 between the columns and 16 on one
side); the width is the wider of the header and the table. The relation
lines carry the crow's foot marks at both ends (the two ticks of `||`,
the tick and the open circle of `|o` and `o|`, the crow's foot with the
open circle of `}o` and `o{`, the crow's foot with one tick of `}|` and
`|{`), the dotted line carries `stroke-dasharray="4 3"`, and the labels
ride the middle of the lines. The SVG carries the fixed classes (`node
entity` on a box, `entity-name`, `entity-attr`, `edge` on the lines and
the marks, `edge-label`), no marker and no `id`, and the same surface
rules as the gantt.

```mermaid
erDiagram
CUSTOMER ||--o{ ORDER : places
ORDER ||--|{ ITEM : contains
CUSTOMER {
string name
int id PK
}
```

## The sequence diagrams

A ` ```mermaid ` fence whose header line reads `sequenceDiagram` draws
the participant boxes on top, the lifelines under them and the messages
between the lifelines. The `title 文` line rides the drawing above the
boxes and the `aria-label`; the `%%` lines are comments and the blank
lines carry nothing.

| Form | Carries |
| --- | --- |
| `participant ID` | one participant (the box shows the `ID`) |
| `participant ID as 表示名` | one participant with the display name |
| `actor ID [as 表示名]` | the same box with the class `node actor` |
| `A->>B: 文` | a solid message with the arrowhead |
| `A-->>B: 文` | a dotted message with the arrowhead |
| `A->B: 文` | a solid message without the arrowhead |
| `A-->B: 文` | a dotted message without the arrowhead |
| `A->>+B: 文` / `A->>-B: 文` | the activation marks ride out with a notice and the message draws |

The `ID` rides letters, digits and `_`. A message that names a
participant the code never defined registers it there (the display
name stays the `ID`; an explicit definition of the same `ID` later
renames the box). The text after the first colon may stay empty (the
message draws without a label).

| Limit | Value |
| --- | --- |
| the participants of one diagram | 20 |
| the messages of one diagram | 200 |
| one message text or display name | 200 characters |

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no `sequenceDiagram` header |
| `bad_participant` | a `participant`/`actor` line outside the two forms |
| `bad_message` | a line outside the message forms (a wrong arrow, a missing sender or receiver) |
| `too_large` | the diagram carries more than the limits allow |

| Notice word | What the render does |
| --- | --- |
| `unsupported_arrow` | an arrow outside the four (`-x`, `-)`, `--x`, `--)`, `<<->>`) draws as the solid arrowhead form |
| `unsupported_subgraph` | the `loop`/`alt`/`else`/`opt`/`par`/`and`/`critical`/`option`/`break`/`rect`/`box` lines and their `end` ride out; the messages inside draw flat |
| `unsupported_directive` | the `activate`, `deactivate`, `autonumber`, `Note …`, `links`, `link`, `create`, `destroy` and `%%{ … }%%` lines ride out; the `+`/`-` marks of a message ride out and the message draws |
| `unsupported_style` | the `classDef`, `class` and `style` lines ride out |
| `self_loop_skipped` | the message of a participant to itself rides out |

The drawing is deterministic: the boxes ride the fixed width table
(the width = the text width + 32, the height 44, the corner radius 8)
and sit on one row with the top at the free border 8 (36 lower when a
`title` rides). The lifeline of the first participant sits at
`8 + the box width / 2`; the next one sits `max((the left box width +
the right box width) / 2 + 24, 120)` right of it. A message line sits
40 under the bottom of the boxes (the first one), the label rides 8
above the line at its middle, and the lifelines run from the bottom of
the boxes to 32 under the last message. A message text that does not
fit between its two lifelines widens the rightmost interval between
them by the missing room (the check runs over the messages with the
fewest participants between them first, ties in the written order).
The arrowhead rides the `<marker>` form, the dotted lines carry
`stroke-dasharray="6 4"`, and the SVG keeps the classes `node`,
`node actor`, `lifeline`, `edge`, `edge-label` and `diagram-title`.

```mermaid
sequenceDiagram
participant U as 利用者
participant S as サーバー
U->>S: 要求
S-->>U: 応答
```

## The mind maps

A ` ```mermaid ` fence whose header line reads `mindmap` draws the
indentation tree with the root on the left and the children to the
right. The indentation carries the tree (spaces only): the first node
line is the root, a deeper line rides the previous node as its child,
a line of the same width rides it as its sibling, and a shallower line
matches one of the widths of the ancestors above it (a second line of
the root width is one root too many).

| Form | Carries |
| --- | --- |
| `本文` | one node (the text rides the box) |
| `ID[本文]` | the same node (the id rides out) |
| `ID(本文)`, `ID((本文))`, `ID{{本文}}`, `ID))本 文((`, `ID)本文(` | the same node; the shape rides out with a notice and the box draws plain |

| Limit | Value |
| --- | --- |
| the nodes of one map | 200 |
| the depth (the root rides as the depth 1) | 8 |
| one node text | 60 characters |

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no `mindmap` header |
| `bad_indent` | a tab in the indentation, or a shallower line that no ancestor width matches |
| `multiple_roots` | a second line of the root width |
| `bad_node` | an empty body or a bracket that never closes |
| `too_large` | the map carries more than the limits allow |

| Notice word | What the render does |
| --- | --- |
| `unsupported_shape` | a bracket form other than `ID[本文]` draws as the plain box |
| `unsupported_style` | the `::icon(…)` and `:::class` markers ride out |
| `unsupported_directive` | the `%%{ … }%%` lines ride out |

The drawing is deterministic: the box of one node rides the fixed
width table (the width = the text width + 32, the height 44, the
corner radius 8). The column of the depth `d` sits at the free border
8 plus the widest box of every shallower column plus 56 per step, the
leaves stack top down 60 apart, and the center of a parent rides the
mean of the centers of its first and last child. The edge leaves the
parent at the middle of its right side, bends at `x = the parent right
+ 28` and reaches the child at the middle of its left side (no
arrowhead). The root box carries the class `node mindmap-root` and the
stroke 2 wide; the other boxes ride `node`.

```mermaid
mindmap
  root((計画))
    設計
      画面
      API
    実装
```

## The timelines

A ` ```mermaid ` fence whose header line reads `timeline` draws one
column per period with the event boxes under it. The `期` text rides
any form (a year, a month, a word).

| Form | Carries |
| --- | --- |
| `title 文` | the title line above the drawing |
| `section 名` | the band above the period boxes of the section |
| `期 : 出来事 [: 出来事 …]` | one column with its events |
| `: 出来事 [: 出来事 …]` | more events of the previous period |
| `%%` | a comment line |

| Limit | Value |
| --- | --- |
| the periods of one timeline | 50 |
| the events of one period | 10 |
| the sections of one timeline | 20 |
| one period, event, section or title text | 60 characters |

| Error word | The defect |
| --- | --- |
| `missing_header` | the first line is no `timeline` header |
| `bad_period` | the line carries no colon, or the period text stays empty (an event line before the first period too) |
| `bad_event` | an event text stays empty |
| `bad_section` | the section name stays empty |
| `too_large` | the timeline carries more than the limits allow |

| Notice word | What the render does |
| --- | --- |
| `unsupported_directive` | the `%%{ … }%%` lines ride out |
| `unsupported_style` | the `classDef`, `class` and `style` lines ride out |

The drawing is deterministic: the width of one column is the widest
text of the column (the period and its events) + 32, the columns sit
16 apart, and the period boxes (the height 44, the corner radius 8)
ride one row (36 lower when a `title` rides, 28 lower still when a
section band rides). The event boxes stack under their period box 16
apart, and the horizontal axis runs through the middle of the period
boxes behind them (the class `timeline-axis`). The section bands (the
height 28, the text centered) span the columns of their periods; each
`section` line opens one band. The boxes ride the classes `node` and
`node event`, the bands `timeline-section`, and the title
`diagram-title`.

```mermaid
timeline
  title 沿革
  2026 : 設計
  2027 : 実装 : 公開
```

## The class diagrams

A ` ```mermaid ` fence whose header line reads `classDiagram` draws the
class boxes (three bands: the stereotype over the name, the attribute
band and the method band), the relation lines between them, and the
line labels. The `class` lines declare the classes and the one-line
`Name : member` form adds a member to a class; a name a relation names
before any declaration rides an empty box. The members draw as they
are written: the `+` `-` `#` `~` marks stay in the text, and the
parentheses move the member into the methods band. A `<<...>>` line as
the first body line rides the stereotype band above the name.

| Form | Carries |
| --- | --- |
| `class Name` | one empty class |
| `class Name { … }` | one class; the body carries one member per line |
| `Name : member` | one member line of that class |
| `<<...>>` | the stereotype band (the first body line only) |
| `A <|-- B` | the inheritance: the hollow triangle on A, A one layer above B |
| `A *-- B` | the composition: the filled diamond on A, A one layer above B |
| `A o-- B` | the aggregation: the hollow diamond on A, A one layer above B |
| `A --> B` | the association: the open arrowhead on B, the line runs left to right |
| `A ..> B` | the dependency: the open arrowhead on B, the dotted line |
| `A ..|> B` | the realization: the hollow triangle on B, the dotted line, B one layer above A |
| `A -- B` / `A .. B` | the plain solid / dotted line without a mark |
| `"1" -- "*"` | the quoted multiplicities beside the line ends (both sides may ride alone) |
| `A <|-- B : label` | the label rides the middle of the line |

The relation tokens run in the written direction only; the reversed
forms (`--|>`, `--*`, `--o`, `<--`, `<..`, `<|..`) read as
`bad_relation`. The lines the reader cannot carry (`note`,
`namespace`, `direction`, `click`, `cssClass`, `title`, a generics
`~` in a name, a `<<...>>` past the first body line, a `%%{ directive`
line) ride out with the `unsupported_syntax` notice, keeping the line
number, and the rest of the diagram draws.

| Limit | Value |
| --- | --- |
| Classes | 200 |
| Relations | 200 |
| One member, label or name text | 200 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_header` | the first line does not read `classDiagram` |
| `unsupported_diagram_type` | the first line names another known diagram type |
| `class_none` | the diagram carries no class at all |
| `bad_relation` | a relation line the closed tokens cannot carry |
| `bad_member` | a body that never closes, a name the characters rule refuses, an empty one-line member |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the lines and forms the table above names |

The drawing is deterministic: the box width carries the widest line
(the stereotype, the name and the members) + 32, the name band is 44
high (+20 with a stereotype), the member bands ride the lines times 20
+ 12 (an empty band stays 12), and the bands separate with one
horizontal line each. The marked side of the inheritance, the
realization, the composition and the aggregation sits one layer above
its partner (the layers ride 72 apart, the boxes of one layer ride the
appearance order from the left, 40 apart); the other relations run
left to right between the nearer box edges. The multiplicity texts
ride 16px along the line and 6px beside it, and the arrowhead markers
carry one marker per relation kind in the first-use order (the fixed
per-document numbering). The boxes ride the class `node`, the band
lines `band`, the relation lines `edge`, and the labels and the
multiplicities `edge-label`.

```mermaid
classDiagram
  class Animal {
    +name
    +speak()
  }
  class Dog
  Animal <|-- Dog
```

## The user journeys

A ` ```mermaid ` fence whose header line reads `journey` draws the
user journey: the section bands stack top to bottom, the tasks of one
section ride left to right under their band, and the people of one
task ride the small dots under the task. The face circle carries the
score: the five colors ride the fixed eight from the red family to the
green family (`1` `#D55E00`, `2` `#E69F00`, `3` `#F0E442`,
`4` `#56B4E9`, `5` `#009E73`), the five mouths ride the same score
(the deep frown, the slight frown, the flat line, the slight smile and
the big smile), and the eyes stay the two dots of `currentColor`. The
people ride the fixed eight in the first-seen order (the ninth person
and past ride the gray), and the legend under the figure carries one
dot and the name of every person.

| Form | Carries |
| --- | --- |
| `title 題` | the title over the figure (optional) |
| `section 名前` | one band over the tasks that follow it (0+) |
| `題: 点数` | one task of the score, nobody |
| `題: 点数: 人1, 人2` | one task with its people (0+) |

The task line carries two colons at most: the name stays before the
first one, the score rides the second field (the whole number 1 to 5)
and the comma-split people ride the third. The tasks before the first
`section` line draw without a band, an empty section still draws its
band, and the same person keeps the color of the first appearance.

| Limit | Value |
| --- | --- |
| Tasks | 200 |
| People (the distinct names) | 50 |
| One name | 200 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_header` | the first line does not read `journey` |
| `unsupported_diagram_type` | the first line names another known diagram type |
| `journey_none` | the diagram carries no task at all |
| `bad_task` | a line the task form cannot carry (a missing name or score, a third colon, an empty person name) |
| `bad_score` | a score that is not the whole number 1 to 5 |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the `accTitle:`/`accDescr:` lines, the `%%{ directive` lines and the bare `section` line without a name |

```mermaid
journey
title 一日
section 朝
起きる: 3: 私
食べる: 5: 私, 猫
section 昼
働く: 2: 私
```

## The quadrant charts

A ` ```mermaid ` fence whose header line reads `quadrantChart` draws
the square frame of the fixed side (280), the cross that splits it
into the four quadrants, the axis end names outside the frame and the
points. The quadrant 1 name rides the top right corner, the quadrant 2
the top left, the quadrant 3 the bottom left and the quadrant 4 the
bottom right. The point coordinates ride the frame with the y flipped
(the y of the code runs upward), the points ride the one blue
`#0072B2`, and the name of one point rides beside its dot: right of
the dot while the name stays inside the frame, then left of the dot,
and the right side stays when neither side carries it.

| Form | Carries |
| --- | --- |
| `title 題` | the title over the figure (optional) |
| `x-axis 左 --> 右` | the x-axis ends (the right end may ride alone; the line may stay out) |
| `y-axis 下 --> 上` | the y-axis ends (the top end may ride alone; the line may stay out) |
| `quadrant-1`〜`quadrant-4 名前` | the corner names (optional) |
| `名前: [x, y]` | one point of the coordinates 0 to 1 |

The last axis line wins, the axis lines may stay out entirely (the
chart draws the same frame and points, and the missing end names ride
no text), the bare `quadrant-1` line rides no name and no count, and
duplicate point names draw twice without a notice.

| Limit | Value |
| --- | --- |
| Points | 200 |
| One name | 200 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_header` | the first line does not read `quadrantChart` |
| `unsupported_diagram_type` | the first line names another known diagram type |
| `chart_none` | the diagram carries no point at all |
| `bad_axis` | an axis line the form cannot carry (an empty axis line, an empty end, two or more `-->` parts) |
| `bad_point` | a point line the form cannot carry |
| `point_out_of_range` | a coordinate outside 0 to 1 |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the `classDef`/`class`/`style`/`accTitle:`/`accDescr:` lines, the `::` style suffix of a point, the `%%{ directive` lines and the `quadrant-5` lines past the four corners |

```mermaid
quadrantChart
title 配置
x-axis 低 --> 高
y-axis 下 --> 上
quadrant-1 拡大
quadrant-2 宣伝
quadrant-3 見直し
quadrant-4 改善
案A: [0.3, 0.6]
案B: [0.8, 0.2]
```

## The git history diagrams

A ` ```mermaid ` fence whose header line reads `gitGraph` draws the
branch and commit history. One lane per branch rides the horizontal
line of the figure: the `main` rides the top lane and the created
branches follow in creation order. The branch name rides the left edge
as the chip of the branch color, and the colors ride the fixed eight
in creation order (the ninth branch and past ride the gray `#999999`).
The commits ride the shared column of the command order, left to
right, evenly spaced. The lane line joins the first and the last
commit of the branch, the first commit of a created branch rides the
curve from the fork commit (the last commit of the branch the `branch`
line was written on), and the merge commit rides the curve from the
last commit of the merged branch.

The kind of a commit picks its shape, so no kind leans on the color
alone: the `NORMAL` commit rides the circle, the `REVERSE` commit the
circle with the cross, the `HIGHLIGHT` commit the square, and the
`merge` commit the double circle. The `id` of a commit rides the text
under it, the `tag` rides the small chip over it, and a commit without
them rides no text (no automatic names are made). The text rides
`currentColor` and every coordinate carries one decimal.

| Form | Carries |
| --- | --- |
| `gitGraph` | the header (the direction is the fixed left to right; a tail like `gitGraph LR:` rides the notice and the graph draws) |
| `commit` | one commit on the current branch |
| `commit "メッセージ"` | the short form (the message rides the `id`) |
| `commit id: "文字" tag: "文字" type: NORMAL\|REVERSE\|HIGHLIGHT` | the attributes (the order rides free, every one may stay out) |
| `branch 名前` | one branch is created and the walk moves onto it |
| `checkout 名前` / `switch 名前` | the walk moves onto the branch |
| `merge 名前` | the branch merges into the current one (the `id:`/`tag:`/`type:` attributes ride it) |
| `cherry-pick`, `options`, `accTitle:`, `accDescr:`, `%%{ directive` | the notice skips the line and the rest draws |

The first branch is `main`. The `type` word reads the closed set
`NORMAL`, `REVERSE`, `HIGHLIGHT`.

| Limit | Value |
| --- | --- |
| Commits | 200 |
| Branches | 20 |
| One branch name, id or tag | 200 characters |

| Error word (no SVG) | When |
| --- | --- |
| `git_none` | the graph carries no commit at all |
| `bad_command` | a line no command of the table reads |
| `bad_commit` | an attribute form the table cannot carry, or a `type` outside the closed set |
| `unknown_branch` | a `checkout`/`switch`/`merge` branch that no `branch` created |
| `duplicate_branch` | the same name created twice with `branch` |
| `merge_self` | the merge of the branch the walk rides |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the `cherry-pick`/`options`/`accTitle:`/`accDescr:` lines, the `%%{ directive` lines and the header tail (`gitGraph LR:`) |

```mermaid
gitGraph
  commit id: "初期"
  branch develop
  checkout develop
  commit
  commit tag: "v0.1"
  checkout main
  merge develop
  commit
```

## The kanban boards

A ` ```mermaid ` fence whose header line reads `kanban` draws the
columns and the cards of one board. The two-level indentation carries
the board: the first column line fixes the column depth, a line of
that depth is a column, a deeper line is the card of the newest
column, and the empty lines and the `%%…%%` comments ride nowhere.

The card may carry the `@{ ... }` meta tail: the `assigned`, `ticket`
and `priority` keys ride in any order and any of them stays out. A
`priority` takes the stripe of its fixed color at the left edge of the
card (`Very High` `#D55E00`, `High` `#E69F00`, `Low` `#56B4E9`,
`Very Low` `#999999`), and the priority word rides the meta line too,
so nothing leans on the color alone. The meta line rides the last line
of the card and carries the values only, joined with ` / ` in the
`assigned`, `ticket`, `priority` order.

The columns ride the written order left to right (the width 220, the
room 16 between them), the header box sits at the top of the column
frame (the height 36 for one line, the name wraps at the fixed width
table when one line cannot carry it), and the cards ride under it (the
width 196, the text wraps at 172, the room 12 between the cards). The
card of a text and a meta carries one line per row of the fixed table
(the height `rows × 20 + 24`, the header `rows × 20 + 16`), and every
column frame takes the height of the tallest column, so the frames
close together. The frames, the boxes and the text ride `currentColor`,
and a card without a `priority` carries no stripe.

The text of a card runs to the last `]` of the line, or to the last `]`
before the meta tail when the line carries one — the tail is the last
`@{` of the line, so a text that carries `[`, `]` or `@{` itself keeps
reading.

| Form | Carries |
| --- | --- |
| `kanban` | the header (a tail like `kanban ja` rides the notice and the board draws) |
| `列のid[列の名前]` | one column (the name wraps when one line cannot carry it) |
| `カードのid[カードの文字]` | one card of the newest column |
| `@{ assigned: '名前', ticket: 'ID', priority: 'High' }` | the meta tail of a card (the order rides free, every one may stay out) |
| `%%{ directive`, `ticketBaseUrl: …`, a key outside the closed three | the notice skips the line (or the key) and the rest draws |

| Limit | Value |
| --- | --- |
| Columns | 12 |
| Cards | 200 |
| One column name, card text or meta value | 100 characters |

| Error word (no SVG) | When |
| --- | --- |
| `kanban_none` | the board carries no column at all |
| `bad_column` | a column line the table cannot carry (a column line that carries the meta tail rides it too) |
| `bad_card` | a card line the table cannot carry, or a card shallower than the column |
| `bad_meta` | a `@{ … }` tail the table cannot carry, or a `priority` outside the closed four |
| `duplicate_id` | an id that repeats (the ids of the columns and the cards share one namespace) |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the `%%{ directive` lines, the `ticketBaseUrl:` lines, a key outside the closed three and the header tail |

```mermaid
kanban
  todo[未着手]
    a1[設計を書く]@{ priority: 'High' }
    a2[Write the README]
  doing[作業中]
    b1[実装]@{ assigned: '岩崎', ticket: 'T-1' }
  done[完了]
```

## The sankey diagrams

A ` ```mermaid ` fence whose header line reads `sankey-beta` (the
`sankey` word rides the same subset) draws the flows of one diagram as
the bands whose width carries the value. The rows read the CSV
three-field form `元,先,量` (the empty lines ride nowhere; the name
that carries a comma rides in quotes and the doubled quote rides back
as one quote; every field loses the edge blanks). The value reads a
number above zero with at most three decimals and at most 10⁹.

The column of one node rides the longest path of its incoming flows
(the nodes without incoming flows ride the column 0), and the value of
one node rides the larger of its incoming sum and its outgoing sum.
The scale carries the tallest column (`k = 120 ÷ the largest node-value
sum of one column`), so the node height rides the value × k and the
band width rides the value × k. The nodes of one column stack top down
in the first-seen order (the top edge rides y 16, the room between the
nodes is 12), the node rides the width 12 rectangle of its color (the
fixed eight in the first-seen order, the ninth node and past ride the
gray `#999999`), and the name rides right of the node (`x+12+8`, at
the center +5) in `currentColor`, so nothing leans on the color alone.
The band rides from the right edge of its source to the left edge of
its target through the cubic curve whose control points carry the x
midpoint and the end y of each side; the width of the band carries the
value, the color carries the source node, the stroke rides the opacity
0.4, and the `<title>` of every band reads `元 → 先: 量`. The bands
touch their nodes at the positions stacked in the written order (the
outgoing bands over the out sum, the incoming bands over the in sum).
The drawing order is the bands, the nodes and the names; the names ride
`currentColor` and every coordinate carries one decimal.

| Form | Carries |
| --- | --- |
| `sankey-beta` / `sankey` | the header |
| `元,先,量` | one flow (the CSV three-field row) |
| `"名前"` | the quoted field (the commas ride inside; the doubled quote rides back as one quote) |
| `%%{ directive`, the `---` settings fence | the notice skips the row (the `---` fence rides one notice at its opening line) and the rest draws |

| Limit | Value |
| --- | --- |
| Nodes | 60 |
| Flows | 200 |
| One node name | 100 characters |
| One value | above 0, at most three decimals, at most 10⁹ |

| Error word (no SVG) | When |
| --- | --- |
| `sankey_none` | the diagram carries no flow at all |
| `bad_row` | a row the three-field form cannot carry (the quotes that do not close ride it too) |
| `bad_value` | a value that is no number, at or below zero, or past the limits |
| `self_link` | a flow whose source and target are the same node |
| `cycle` | a flow that closes a loop of the flows written so far |
| `duplicate_link` | the same `元,先` pair written twice |
| `too_large` | a count or a name past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the `%%{ directive` lines and the `---` settings fence |

```mermaid
sankey-beta
A,B,10
A,C,5
B,D,10
C,D,5
```

## The XY charts

A ` ```mermaid ` fence whose header line reads `xychart-beta` draws
the bar and the line series of one chart over one axis. The chart
carries the `title` line (a quoted text, optional), the `x-axis` line
(the label list; the labels may ride in quotes, and a name the code
writes before the list rides out with the notice), the `y-axis` line
(the quoted name and the `最小 --> 最大` range, each part optional)
and the `bar` and `line` lines (the value lists, each zero and past,
one to six together). The values ride the number rule of the sankey
values without the positive-only part: a number carries at most three
decimals and its absolute value stays at 10⁹ or below.

A chart that carries one kind (the bars only or the lines only) with
no pinned range rides the ` ```chart ` fence's own renderer, so the
same data answers the same bytes the ` ```chart ` fence answers (the
`aria-label` included; the `y-axis` name rides the `unit`, the `title`
rides the `title`). A pinned range fixes the axis: the plot keeps the
height 200 and the value `v` rides `y = y_bottom − (v − 最小) ÷ (最大
− 最小) × 200`, and the tick step rides the chart's own rule applied
to the span (the smallest 1, 2 or 5 times a power of ten that covers
one fifth of the span; the low end opens the tick walk and the high
end closes it when the step does not land on it, and the tick texts
carry the decimals the step and the two ends need). The bars grow from
zero when the range holds it, else from the nearer end, so the base
never leaves the plot. The values outside the range refuse.

The bar and the line draw over one axis: the bars first (the width and
the slot of the one-series bar, so the same data keeps the same bar),
the lines over them at the bar centers. The fixed eight colors and the
six point shapes count through the bars and the lines together (the
second series carries the second color and the second shape), so
nothing leans on the color alone. The legend of a chart with two
series and past rides the chart's own legend walk (the entries wrap at
the plot width), the unnamed series ride the names 系列 1, 系列 2, ...
/ `Series 1`, `Series 2`, ... following `--lang`, and the legend rides
under the label row when the drawing is the XY's own (the pinned range
or the overlap), so the plot edges stay where the chart without the
legend puts them. The SVG carries no marker or `id`, the axes, the
grid and the texts ride `currentColor`, and every coordinate carries
one decimal.

| Form | Carries |
| --- | --- |
| `xychart-beta` | the header (a tail after the word rides the notice) |
| `title "文字"` | the title (optional) |
| `x-axis [ラベル, …]` | the label list (required; the labels may ride in quotes) |
| `x-axis "名前" [ラベル, …]` | the label list with the name dropped (the notice names the line) |
| `y-axis "名前" 最小 --> 最大` | the axis name and range (each part optional; the name only, the range only and neither all ride) |
| `bar [数, …]` / `line [数, …]` | one series (each zero and past, one to six together) |
| `%%{ directive`, the other lines | the notice skips the line and the rest draws |

| Limit | Value |
| --- | --- |
| Labels | 24 |
| Series | 6 (the bars and the lines together) |
| One text | 60 characters (a label, the title and the axis name) |
| One number | at most three decimals, the absolute value at 10⁹ or below |

| Error word (no SVG) | When |
| --- | --- |
| `missing_x_axis` | the code carries no `x-axis` list |
| `missing_series` | the code carries no `bar` and no `line` |
| `bad_line` | a line the closed forms cannot carry |
| `bad_number` | a number outside the number rule |
| `length_mismatch` | a series whose value count does not match the label count |
| `bad_range` | a range whose ends cross or whose form does not read |
| `value_out_of_range` | a value outside the pinned range |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the header tail, the numeric `x-axis`, the `%%{ directive` lines, the name the code wrote over the label list, the duplicate `title`/`x-axis`/`y-axis` line (the later line wins) and the lines outside the closed forms |

```mermaid
xychart-beta
  title "売上"
  x-axis [1月, 2月, 3月]
  y-axis "件" 0 --> 10
  bar [3, 5, 2]
  line [1, 2, 4]
```

## The packet diagrams

A ` ```mermaid ` fence whose header line reads `packet-beta` draws the
bit fields of one packet layout. The `title` line (optional) names the
figure in the `aria-label`, and the field lines run
`開始-終了: "ラベル"` (a range of bits, the ends inclusive) or
`ビット: "ラベル"` (one bit). The fields run from bit 0 without a gap
or an overlap, one row carries 32 bits (the width 16 per bit, the
height 44, the rows touching), a field that crosses a row boundary
splits into the row fragments, and the label rides the first fragment
only, centered. The bit number of every row head rides the column at
the left (the column takes the width of the widest number plus 12),
and a label wider than its fragment allows rides the `label_wide`
notice while the field still draws.

| Form | Carries |
| --- | --- |
| `packet-beta` | the header (a tail after the word rides the notice) |
| `title 文字` | the title of the `aria-label` (optional; the first one rides) |
| `開始-終了: "ラベル"` | one field over the bit range |
| `ビット: "ラベル"` | one field of one bit |
| `%%{ directive`, the other lines | the notice skips the line and the rest draws |

| Limit | Value |
| --- | --- |
| Fields | 100 |
| Bits | 2048 |
| One label or the title | 60 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_field` | the code carries no field at all |
| `bad_field` | a line that starts like a bit range but does not carry the field form, or a field whose end runs before its start |
| `not_contiguous` | a first field that does not start at bit 0, or a field that leaves a gap or overlaps the chain (the word rides the line of the last field the chain still held on) |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `label_wide` | a label wider than its fragment allows (the field draws) |
| `unsupported_syntax` | the header tail, a line outside the closed forms, the duplicate `title` line (the first one rides) and the `%%{ directive` lines |

```mermaid
packet-beta
  title 通信の形式
  0-15: "送信元ポート"
  16-31: "宛先ポート"
  32-63: "シーケンス番号"
```

## The block diagrams

A ` ```mermaid ` fence whose header line reads `block-beta` places the
blocks of one grid. The `columns N` line (optional, 1 to 12, before
the blocks) fixes the column count; without it every block rides one
row. The blocks of one line run left to right, a block that does not
fit the remaining columns moves to the head of the next row, and the
`space` word (or `space:幅`) reserves the room of its span without
drawing. A block carries `id`, `id["ラベル"]`, `id:幅`,
`id["ラベル"]:幅`, and the `<br/>` of a label wraps the text. The unit
width carries the widest line of every block over its span (at least
48: the widest line plus 32, divided by the span, rounded up), the
blocks of one row take the row height (the label lines of the row's
tallest block, so one line sits at 44), and a block runs the width of
its span over the unit and the rooms it spans.

| Form | Carries |
| --- | --- |
| `block-beta` | the header (a tail after the word rides the notice) |
| `columns N` | the column count (optional, 1 to 12, before the blocks) |
| `id` / `id["ラベル"]` / `id:幅` / `id["ラベル"]:幅` | one block (the span at least 1 and at most the column count) |
| `space` / `space:幅` | the room of one span without drawing |
| the arrow lines, the `block:` nesting, the shapes outside the rectangles, the other lines | the notice skips the line and the rest draws |

| Limit | Value |
| --- | --- |
| Blocks | 100 |
| Columns | 12 |
| One label | 60 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_block` | the code carries no block at all |
| `bad_block` | a token the table cannot carry, or an id that repeats |
| `bad_columns` | a `columns` line that is not an integer of 1 to 12, one that repeats, or one that rides after a block |
| `bad_span` | a span below 1 or above the column count |
| `too_large` | a count or a text past the limits |

| Notice word (the line skips, the rest draws) | When |
| --- | --- |
| `unsupported_syntax` | the arrow lines, the `block:` nesting, the shapes outside the rectangles, the header tail, the `%%{ directive` lines and the lines outside the closed forms |

```mermaid
block-beta
  columns 3
  a["入力"] b["処理"] c["出力"]
  d["保存"]:3
```

## The radar diagrams

A ` ```mermaid ` fence whose header line reads `radar-beta` draws the
axes and the curves of one balance as the polygons over the axes. The
first axis rides straight up and the others follow clockwise; the
`axis` lines (one or more, they add up) carry the axis ids with their
optional labels (3 to 12 in total, the label rides when the id alone
is too bare), and the `curve` lines carry the id, the optional label
and one value per axis (1 to 6 curves). The values ride the closed
range `max` over `min` (the defaults: the largest value over 0); a
value outside the range clips to its edge with the notice. The rings
ride `ticks` steps of the radius (the `graticule` word picks the
polygon rings or the plain circles), the fixed eight colors and the
six point shapes count through the curves (one shape per curve, so
the colors never ride alone), and the legend rides under the chart
unless `showLegend false` keeps it out. The note line under the chart
names the range the values ride.

| Form | Carries |
| --- | --- |
| `radar-beta` | the header (a tail after the word rides the notice) |
| `title 文字` | the title of the `aria-label` (optional; the first one rides) |
| `axis id, id["ラベル"], …` | the axes (3 to 12 in total, the lines add up) |
| `curve id["ラベル"]{値, …}` | one curve with one value per axis (1 to 6) |
| `max 数` / `min 数` | the closed range (the defaults: the largest value over 0) |
| `ticks 数` | the ring count (1 to 10, 5 by default) |
| `graticule polygon\|circle` | the ring form (polygon by default) |
| `showLegend true\|false` | the legend (drawn by default) |
| the other lines | the notice skips the line and the rest draws |

| Limit | Value |
| --- | --- |
| Axes | 3 to 12 |
| Curves | 1 to 6 |
| Rings | 1 to 10 |
| One label or the title | 40 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_axis` | the code carries no axis line at all |
| `bad_axis` | an axis line no item form reads, an id that repeats, or 3 axes or fewer / 13 or more in total |
| `missing_curve` | the code carries no curve at all |
| `bad_curve` | a value list that no number reads, a value count that misses the axes, a duplicate curve id, or 7 curves or more |
| `bad_range` | `max` at or below `min` |
| `bad_option` | a `ticks`, `graticule` or `showLegend` value outside its closed set |
| `too_large` | a label or the title past 40 characters |

| Notice word | When |
| --- | --- |
| `value_clipped` | a curve carries a value outside the range (the point clips to the edge, the curve draws) |
| `unsupported_syntax` | the header tail, a line outside the closed forms (the `curve x{a: 1}` form included), the duplicate `title` and setting lines (the first one rides) and the `%%{ directive` lines |

```mermaid
radar-beta
  title 能力
  axis a["速さ"], b["力"], c["技"]
  curve x["A"]{3, 4, 5}
  curve y["B"]{5, 3, 2}
  max 5
```

## The treemap diagrams

A ` ```mermaid ` fence whose header line reads `treemap-beta` draws the
nested rectangles of one breakdown: the `"name"` sections nest by the
indent (three levels at most, the child area riding the section's head
band), the `"name": value` leaves carry the values, and the rectangles
split the area by the value share — the top level left to right, the
children of a section up to down, the next level left to right again.
The edges ride the cumulative ratio rounded once. The color of a node
rides the top-level node's number through the fixed eight colors; the
labels and the head names ride `currentColor` with the fixed width
table, and every rectangle carries its `<title>` so the color never
rides alone. A rectangle too small for its label draws without it (the
`<title>` stays) with the notice.

| Form | Carries |
| --- | --- |
| `treemap-beta` | the header (a tail after the word rides the notice) |
| `title 文字` | the title of the `aria-label` (optional; the first one rides) |
| `"名前"` | one section (the children nest under it, written by the indent) |
| `"名前": 数` | one leaf with a positive number (integers and decimals ride) |
| the other lines | the notice skips the line and the rest draws |

| Limit | Value |
| --- | --- |
| Nesting | 3 levels (the leaf inside the section inside the section) |
| Nodes | 100 in total |
| One name | 40 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_node` | the code carries no node at all |
| `bad_node` | a line no form reads, an indent no open level rides, a tab, a leaf carrying children, or a section without children |
| `bad_value` | a leaf without a value, a value that is no positive number, a value written on a section form, or a leaf whose name already rode as a section |
| `bad_depth` | the nesting past the three levels |
| `too_large` | the 101st node or a name past 40 characters |

| Notice word | When |
| --- | --- |
| `label_hidden` | a rectangle too small for its label (the first one names the line, the `<title>` stays) |
| `unsupported_syntax` | the header tail, the duplicate `title`, and the lines that carry the mermaid words the subset does not know (the `classDef`, the `style`, the `click`, the `linkStyle` and the `:::`) |

```mermaid
treemap-beta
  title 予算
"開発"
  "Web"
    "画面": 6
    "API": 4
  "運用": 5
"営業": 15
```

## The ishikawa diagrams

A ` ```mermaid ` fence whose header line reads `ishikawa-beta` (the
`ishikawa` word rides the same subset) draws the cause-and-effect
bones of one problem. The first non-blank line names the effect; the
lines at the same indent carry the top-level categories and the
deeper ones their causes (two levels of them), the nesting written by
the indent. The categories ride the spine left to right, the even
numbers above and the odd below (one column per pair), the bones at
the column inset, the cause rows one indent step per level with the
tick to each line, and the head box carries the effect at the spine's
right end. The category boxes ride the fixed eight colors by their
number; the spine, the bones, the ticks and the head ride
`currentColor`.

| Form | Carries |
| --- | --- |
| `ishikawa-beta` / `ishikawa` | the header |
| 結果 | the first non-blank line (the effect the head box names) |
| 大分類 | the lines at the effect's indent (1 to 8) |
| 原因 | the indented lines under a category (two levels of them) |
| `%% …` | the comment line (it skips) |

| Limit | Value |
| --- | --- |
| Categories | 1 to 8 |
| Node lines | 60 in total |
| One name | 40 characters |
| Cause levels | 2 (the cause and the sub-cause) |

| Error word (no SVG) | When |
| --- | --- |
| `missing_event` | the code carries no effect line at all |
| `missing_cause` | the code carries no category at all |
| `bad_node` | a line no form reads, an indent shallower than the effect's or no open level rides, a tab, or a cause before the first category |
| `bad_depth` | the fourth cause level |
| `too_large` | the 9th category, the 61st node line or a name past 40 characters |

| Notice word | When |
| --- | --- |
| — | the ishikawa draws no notices (`ISHIKAWA_NOTICE_WORDS` is empty) |

```mermaid
ishikawa-beta
    遅い画面
    通信
        回線が細い
        再送が多い
    画面
        画像が大きい
            未圧縮
    人
```

## The tree view diagrams

A ` ```mermaid ` fence whose header line reads `treeView-beta` (the
`treeView` word rides the same subset) draws the indent tree of one
folder layout. One row per node: the name written bare (no blanks) or
quoted (`"…"` / `'…'`, the blanks riding inside), the trailing `/`
naming a folder, and the `%%` comment lines skipping. The nesting
rides the indent; the marks run beside the names (a rectangle for a
folder, a circle for a file, so the shape never rides the color
alone), the lines run from each parent to its children (the vertical
line to the last child, the horizontal one to the child's mark), the
folder names ride bold, and the title rides the canvas centre.

| Form | Carries |
| --- | --- |
| `treeView-beta` / `treeView` | the header |
| `title 文字` | the title of the `aria-label` (optional; the first one rides) |
| 名前 | one node (bare, no blanks; the trailing `/` names a folder) |
| `"名前"` / `'名前'` | one node carrying blanks (the quotes do not draw) |
| `名前:::クラス` / `icon(名前)` | the notice: the bare name draws |
| `%% …` | the comment line (it skips) |

| Limit | Value |
| --- | --- |
| Nesting | 8 levels |
| Nodes | 200 in total |
| One name | 40 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_node` | the code carries no node at all |
| `bad_node` | a line no form reads, an indent no open level rides, one shallower than the top, a tab, or an unterminated quote |
| `bad_depth` | the ninth nesting level |
| `too_large` | the 201st node or a name past 40 characters |

| Notice word | When |
| --- | --- |
| `unsupported_syntax` | the decorated lines (the `:::class` suffix and the `icon(…)` wrap; the bare name draws) |

```mermaid
treeView-beta
    title 構成
    my-project/
        src/
            index.js
        "read me.md"
```

## The venn diagrams

A ` ```mermaid ` fence whose header line reads `venn-beta` draws the
overlap of two or three sets as the circles. The `set` lines carry
the name with the optional display name (2 to 3 sets in total), and
the `union` lines carry one or more defined names with the optional
region label (a pair of two sets, the three pairs of three, or all
three; the same pair never rides twice). The names ride bare (no
blanks) or quoted (`"…"`, the blanks riding inside). The circles
ride the fixed eight colors at the quarter opacity, the set labels
ride the outer side of every circle, the union labels ride the pair
midpoints (or the shared centre of all three), and the title rides
the canvas centre.

| Form | Carries |
| --- | --- |
| `venn-beta` | the header |
| `title 文字` | the title of the `aria-label` (optional; the first one rides; `"…"` carries the blanks) |
| `set 名前` / `set 名前["表示名"]` | one set (2 to 3 in total) |
| `union 名前,名前[,名前]["表示名"]` | one region over the defined names |
| `text`・`style`・`:大きさ`・字下げした行、the other lines | the notice skips the line and the rest draws |

| Limit | Value |
| --- | --- |
| Sets | 2 to 3 |
| One name | 40 characters |
| One display name or the title | 40 characters |

| Error word (no SVG) | When |
| --- | --- |
| `missing_set` | the code carries no set at all |
| `bad_set` | a `set` line no form reads, a name that repeats, or 1 set / 4 or more sets |
| `bad_union` | a `union` line no form reads, a name the sets never defined, a single name, or the same pair twice |
| `too_large` | a display name or the title past 40 characters |

| Notice word | When |
| --- | --- |
| `label_wide` | a display name wider than 80 pixels (the text still draws) |
| `unsupported_syntax` | the header tail, a line outside the closed forms and the `%%` comment lines |

```mermaid
venn-beta
  title 良い機能
  set A["望ましい"]
  set B["実現できる"]
  union A,B["作れる"]
```

## The architecture diagrams

A ` ```mermaid ` fence whose header line reads `architecture-beta`
draws the composition of one system: the `service` lines carry the
boxes of the fixed grid, the `group` lines carry the frames that wrap
their members (one frame inside another), and the connection lines
join the edges of the boxes. A service or a group line carries the
name, the icon word (one of `cloud`, `database`, `disk`, `internet`,
`server`; another word answers the notice and the box draws as the
server shape) and the optional display name, and the `in` target puts
the box in a frame or the frame in another frame. A connection line
carries the name and the edge of one side, the arrow form and the
edge and the name of the other side; the two edges of one direction
draw the straight line, a horizontal edge against a vertical edge
draws the line that turns once, and the arrowheads ride the ends the
arrow form names. The placement walks the connections in the written
order (the first service rides the cell under the placed rows, the
partner rides the neighbor cell of the placed side in the direction
of its edge, and a taken cell moves the partner along the same
direction with the notice), the frames draw as the dashed rounded
rectangles with the display name at the top left corner, and the
icons ride the fixed glyphs (the ellipse, the rounded rectangle, the
circle, the rectangle and the diamond).

| Form | Carries |
| --- | --- |
| `architecture-beta` | the header |
| `group 名前(アイコン)[表示名] [in 親]` | one frame |
| `service 名前(アイコン)[表示名] [in グループ]` | one box |
| `名前:辺 矢印 辺:名前` | one connection (the edges `T`/`B`/`L`/`R`, the arrows `--`/`-->`/`<--`/`<-->`) |
| the other lines | the notice skips the line and the rest draws |

| Error word (no SVG) | When |
| --- | --- |
| `missing_service` | the code carries no service at all |
| `bad_service` | a `service` line no form reads, a name that repeats, or an `in` target the groups never define |
| `bad_group` | a `group` line no form reads, a name that repeats, an `in` target the groups never define, or a frame no member rides in |
| `bad_edge` | a connection line no form reads, an edge past the four letters, the same service on both sides, or a name the services never define |
| `too_large` | a name or a display name past 40 characters, past 40 services, past 10 groups, past 80 connections, or a frame past the second nesting level |

| Notice word | When |
| --- | --- |
| `unknown_icon` | an icon outside the five words (the box draws as the server shape) |
| `layout_conflict` | a placement that moves the partner past a taken cell |
| `label_wide` | a display name wider than 80 pixels (the text still draws) |
| `unsupported_syntax` | the header tail, a line outside the closed forms and the `%%` comment lines |

```mermaid
architecture-beta
  group api(server)[API]
  service db(database)[Database] in api
  service disk1(disk)[Storage 1] in api
  service server(server)[Server]
  db:L -- R:server
  disk1:T -- B:server
```

## The words the render reports

A form outside the subset carries a closed word with the 1-based line
inside the code. The error words stop the render (no SVG); the notice
words skip the line (or draw the plainer form the table names) and the
render continues. The error word table of the flowchart section above
carries two more words for the mermaid pie (`bad_slice`, `bad_value`);
the state diagram, the pie, the gantt, the ER, the sequence, the mind
map, the timeline, the class diagram, the user journey, the quadrant
chart, the git history, the kanban, the sankey, the XY chart, the
radar, the venn and the architecture sections name their own.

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
document holds several figures (a class diagram counts one number per
relation kind its lines use); the standalone SVG of the `diagram`
command keeps the plain `arrow` id first (the chart SVG carries no
marker at all).

## The diagnose check

`diagnose --checks mermaid` observes every mermaid fence of the vault:
one `mermaid_syntax_error` finding per error word and one
`mermaid_unsupported` finding per notice, each with the note and the
note line of the code line — the state diagrams, the pie charts, the
sequence diagrams, the mind maps, the timelines, the class diagrams,
the user journeys, the quadrant charts, the git history diagrams, the
kanban boards and the sankey diagrams ride the same check. `diagnose --checks chart` observes every chart fence:
one `chart_syntax_error` per error word and one `chart_unsupported` per
notice. The counts and the rows ride the report only when the check
runs; the other checks and the plain output stay what they are.

## The library API

`render_mermaid(text, lang="ja")` renders one mermaid code text and
returns `svg` (the string, or `None` when an error word stopped the
render), `notices`, `errors` (the closed words with their lines) and
the `nodes`/`edges` counts (`series`/`points` for a pie,
`sections`/`tasks` for a gantt chart, `entities`/`relations` for an
ER diagram, `participants`/`messages` for a sequence diagram,
`nodes`/`depth` for a mind map, `sections`/`periods`/`events` for a
timeline, `classes`/`relations` for a class diagram with the
`markers` count of its relation kinds, `sections`/`tasks`/`actors`
for a user journey, `points`/`quadrants` for a quadrant chart,
`commits`/`branches`/`merges`/`tags` for a git history diagram,
`columns`/`cards` for a kanban board and `nodes`/`links` for a sankey
diagram).
`render_chart(text, lang="ja")` renders one chart code text and returns
`svg`, `notices`, `errors`, `series` and `points`.
`find_mermaid_blocks(note_text)` and `find_chart_blocks(note_text)`
return one entry per fence: `index` (1-based), `start` and `end` (the
note lines of the opening and the closing fence) and `body`. All four
live in the `sieve_notes` module and carry the same contract as the
commands.
