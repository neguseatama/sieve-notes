# Sieve Notes v0.54.0

English | [日本語](https://github.com/neguseatama/sieve-notes/blob/main/README.ja.md)

A command-line tool that reads a folder of Markdown notes (the vault of a
note-taking app, called a vault below) and deterministically produces
observations, plans, conversions, the safe execution of plans, the editor
engine an editor program uses, and the materials an AI can read from a
selection of notes:

1. **Note relation observation** — the list of notes, links, backlinks,
   broken links, and orphan notes.
2. **The block tree** — headings, paragraphs, lists, code, tables and more,
   lowered into one closed vocabulary (no note bodies are emitted).
3. **Document ⇄ outline conversion** — a pure conversion through the tree.
   The original file is never modified; the result goes to a new file.
4. **The link graph** — the note relations as a picture (`svg`) or as text
   for existing drawing tools (`dot`, `mermaid`) or for machines (`json`),
   narrowed to one note's neighborhood or a saved search's selection and
   colored by tag or folder.
5. **Placement and order plans** — where each note could be placed, and in
   which order the notes of a folder would stand, before anything is moved.
6. **Tag observation** — how often each `#tag` mark and each frontmatter
   `tags` entry is used, per tag and per note, as an observation.
7. **Vault health and comparisons** — the findings worth fixing before you
   touch anything (`diagnose`), the notes that match predicates (`find`),
   and the observation difference between two vaults (`diff`).
8. **The safe execution of plans** — `apply` carries out a `plan --rules`
   placement and rewrites the links that would break so that every link
   keeps pointing at the same note (a dry run first, `undo` from the log).
9. **The editor engine** — the library core an editor program uses: open,
   save and create notes without touching any byte outside the text,
   recovery files outside the vault, incremental observation that always
   agrees with the whole-vault view, and a token size estimate for the
   display.
10. **Packing materials for an AI** — `pack` selects notes from a vault,
    wraps each one at a chosen granularity behind stable delimiters, writes
    a materials file outside the vault and a receipt that reproduces the
    output byte for byte; `templates` lists the bundled templates, `diet`
    writes a leaner copy of one note, and `chunks` splits one note body
    into token-budgeted chunk files.
11. **Reply checking** — `reply-check` compares a reply's quotes, math
    blocks and links against the material notes: blockquote and bracket
    quotes match at `exact`, `spacing`, `absent` or `short` levels,
    display-math blocks at `exact`, `spacing` or `absent`, and `[[…]]`
    links are resolved with their `in_scope` flag. The quote and math
    strings never leave the function; only their hashes, char counts,
    line ranges and match paths do.
12. **Renaming** — `rename` changes a note or attachment name and
    rewrites every link that points at it, so every link keeps pointing
    at the same target. The plan lists each rewrite with its line;
    `--execute` applies it atomically and writes an undo log that `undo`
    rolls back byte for byte. Code fences and `%%…%%` comments are
    skipped; ambiguous name-only links stay as `ambiguous_kept`.
13. **Markdown checks, task items and HTML export** — `diagnose --checks
    markdown` adds the `heading_jump` and `fence_no_language` findings,
    `diagnose --require-key NAME` adds the `missing_front_key` finding;
    `tasks` counts the task items of a vault (the task text is never
    emitted); `export-html` writes one self-contained HTML file per note
    call (a fixed minimal style, no scripts, no external resources, no
    timestamps; the original `.md` file is never touched); `export-site`
    writes an entire vault (or a selection) as interlinked static HTML
    with a sitemap and copied attachments; with `--backlinks`,
    `--local-graph` and `--graph-page` the site walks: every page ends
    with the notes that point to it and its own neighborhood figure, and
    the whole-site `graph.html` joins them (with `--graph-color` both
    figures take the color assignment and the legend). The exports take
    `--math mathml` (LaTeX to MathML, with a `math` summary in the
    result),
    `--toc`, `--embeds expand` and `--aliases`; `docs/math.md` documents
    the supported math notation. `export-epub` writes the selection as an
    EPUB 3 book (chapters, nav, package and images; byte-identical
    output), and `export-site` gains `--tag-pages` for one page per tag.
    The exports take `--theme dark|print` for a fixed dark or print look,
    `export-slides` writes the `[!speaker]` callouts to a separate notes
    file with `--speaker-notes split`, and `export-site` gains
    `--date-pages` for one page per month of the dated notes. The
    `calendar` command draws one month of the dated notes as a
    seven-column grid (the day carries its note count; the note names
    ride no output; `docs/calendar.md`), `--year` draws the whole year
    as one week-column grid of the count circles, and `export-site
    --date-pages --calendar` embeds the same grid at the head of every
    month page and the year grids at the dates index.
    The `tasks` command gains `--due-month YYYY-MM` (the first
    `📅 YYYY-MM-DD` or `due:: YYYY-MM-DD` of a task line rides the
    month's due counts, the task text rides nowhere), `calendar --tasks`
    overlays the due tasks on the grid (one small square and the count
    at the bottom left of the day), and `export-site --calendar-tasks`
    carries the same marks and the due-note links to the month pages.
    Every export hides an inline `%%…%%` comment, `--footnotes render` draws
    the `[^id]` footnotes (`docs/footnotes.md`), `export-html` reports
    the same `embeds` counts as `export_vault`, and the math notation
    gains the logic and the set symbols. The exports take `--highlight
    syntax` to wrap the fenced code of the fourteen listed languages in
    colored token spans (`docs/highlight.md`), and a paragraph that
    begins with `<` renders like every other paragraph (the `<p>`
    fences, the inline formatting, and the escaped `<`). The HTML
    exports take `--paper`/`--orientation` for the print sheet (one
    `@page` rule at the end of the style), `export-epub` gains
    `--author`, `--description` and `--cover` (the book metadata and
    the cover image), and the highlight list adds `typescript`, `sql`,
    `html` and `toml`. The HTML exports take `--margin` for the print
    margin (one `@page{margin}` rule behind the sheet rule),
    `export-epub` writes a cover page at the head of the book and
    gains `--publisher` and `--rights` when `--cover` rides along,
    and the highlight list adds `rust`, `go`, `java` and `c`.
14. **Alias links and tidy-up observations** — `--aliases` resolves a
    `[[name]]` link that no file name matches through the frontmatter
    `aliases` values of the notes (one owner resolves the link, two or
    more give `ambiguous`); `diagnose --checks attachments,duplicates`
    adds the `unreferenced_attachment` and `duplicate_note_content`
    findings (the attachments no note references, and the groups of notes
    whose body content is equal; observation only).

It runs on the standard library alone (no runtime dependencies).
Python 3.10 or later. It works offline and sends no telemetry.

## What it does

```console
$ sieve-notes index ./vault
notes 3
links wikilink=4 embed=1 markdown_link=1 block_ref=1
link_states resolved=5 broken=1 ambiguous=0 fragment_missing=1
orphan_notes 1
excluded_dirs 2
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
math_blocks 2
math_inline 3
note a.md resolved=2 broken=1 ambiguous=0 fragment_missing=0 backlinks=1 collapsed=1 comments=2 math_blocks=1 math_inline=2
broken a.md:7 wikilink broken ghost
```

`index` observes the relations of the whole vault. For machines use
`--format json` (the `notes_version: 1` contract). `--scope FOLDER`
reports one folder out of the whole-vault resolution (the backlinks from
outside the scope are kept), and `--explain` adds the `reason` of every
broken link, with the `candidates` paths when a name matches several notes:

```console
$ sieve-notes index examples/vault_wikilink --scope ideas
notes 1
links wikilink=1 embed=0 markdown_link=0 block_ref=0
link_states resolved=1 broken=0 ambiguous=0 fragment_missing=0
orphan_notes 0
excluded_dirs 0
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
math_blocks 0
math_inline 0
note ideas/plan.md resolved=1 broken=0 ambiguous=0 fragment_missing=0 backlinks=3 collapsed=0 comments=0 math_blocks=0 math_inline=0
```

```console
$ sieve-notes index examples/vault_health --explain
notes 9
links wikilink=9 embed=0 markdown_link=0 block_ref=0
link_states resolved=6 broken=1 ambiguous=1 fragment_missing=1
orphan_notes 4
excluded_dirs 0
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
math_blocks 0
math_inline 0
note d.md resolved=1 broken=1 ambiguous=1 fragment_missing=1 backlinks=0 collapsed=0 comments=0 math_blocks=0 math_inline=0
broken d.md:2 wikilink ambiguous x reason=several_notes candidates=a/x.md,b/x.md
broken d.md:3 wikilink broken nope reason=no_such_note
broken d.md:4 wikilink fragment_missing a#無い見出し reason=heading_missing
```

(the full listing also carries the other note rows; the three broken links
of `d.md` are the interesting rows here)

The graph of the bundled example vault (`examples/vault_wikilink`), drawn by
`graph` itself:

![Link graph of examples/vault_wikilink](examples/graph-links.svg)

```console
$ sieve-notes graph ./vault --view links --format json
{
  "command": "graph",
  "components": [
    {
      "id": "c1",
      "paths": [
        "daily/2026-11-28.md",
        "ideas/plan.md",
        "index.md"
      ],
      "size": 3
    }
  ],
  "cycles": [
    {
      "id": "s1",
      "paths": [
        "daily/2026-11-28.md",
        "ideas/plan.md",
        "index.md"
      ],
      "size": 3
    }
  ],
  "edges": [
    {
      "from": "n1",
      "links": 1,
      "to": "n3"
    },
    {
      "from": "n2",
      "links": 1,
      "to": "n3"
    },
    {
      "from": "n3",
      "links": 1,
      "to": "n1"
    },
    {
      "from": "n3",
      "links": 3,
      "to": "n2"
    }
  ],
  "exit_code": 0,
  "isolated": [],
  "nodes": [
    {
      "id": "n1",
      "kind": "note",
      "path": "daily/2026-11-28.md"
    },
    {
      "id": "n2",
      "kind": "note",
      "path": "ideas/plan.md"
    },
    {
      "id": "n3",
      "kind": "note",
      "path": "index.md"
    }
  ],
  "notes_version": 1,
  "totals": {
    "components": 1,
    "cycles": 1,
    "edges": 4,
    "isolated": 0,
    "links_outside_scope": 0,
    "nodes": 3
  },
  "view": "links"
}
```

`graph` shows the same relations as a picture or text. The nodes are `n1`,
`n2`, ... in a fixed order, the same in every format, so the picture and the
JSON can be joined. The `links` JSON also carries `components` (weakly
connected groups, `c1`...), `cycles` (groups whose notes reach each other,
`s1`...) and `isolated` (the notes without an edge). `--no-names` shares the
structure without the note names, and `--max-nodes` (default 200) stops with
an error instead of drawing a huge graph.

A large vault reads better narrowed: `--focus NOTE` draws the notes within
`--depth N` steps of one note (the links count in both directions), and
`--search NAME` / `--where PRED` keep the notes a saved search or a `find`
condition matches, with an edge only when both ends stay. `--color-by tag`
(or `folder`) colors the notes by their values and draws the legend under
the figure, `--theme currentcolor` follows the text color of the screen the
figure lands on, and `--mark-orphans` dashes the border of every note
without an edge. The focused, colored neighborhood of the bundled tag
example vault (`examples/vault_tags`):

![Focused and colored neighborhood of examples/vault_tags](examples/graph-focus.svg)

```console
$ sieve-notes graph ./vault --focus index.md --color-by tag --format json
{
  "command": "graph",
  "groups": [
    {
      "color": "#0072B2",
      "count": 1,
      "key": "daily"
    },
    {
      "color": "#E69F00",
      "count": 1,
      "key": "planning"
    },
    {
      "color": "#009E73",
      "count": 1,
      "key": "work"
    }
  ],
  "view": "links"
}
```

(the full JSON also carries the `nodes`, the `edges` and the `totals`; the
`--focus index.md` neighborhood of the example vault is index, journal and
notes/meeting)

The written site becomes a site to walk through. `export-site` with
`--backlinks --local-graph --graph-page` ends every page with the section
of the notes that point to it (the embed sources included, in the sitemap
order) and the neighborhood figure of the page — every node rides the
link of its page and the center draws with the thick border, so one click
walks from a page to the notes around it — and writes the whole-site
`graph.html` the sitemap lists at the head. `--graph-color tag` colors
both figures the way `--color-by` does and draws the legend:

```console
$ sieve-notes export-site ./vault site --backlinks --local-graph \
    --graph-page --graph-color tag
pages 4 attachments 0 links resolved=2 outside=0 broken=0 ambiguous=0
fragment_missing=0 embeds attached=0 unresolved=0 files 6
```

(the site of the example vault: `graph.html` draws the four notes with
their edges and the tag legend, `journal.html` ends with the backlinks
section naming 索引 and its own neighborhood figure, and the sitemap
begins with the link to `graph.html`)

The monthly calendar draws one month of the dated notes as a
seven-column grid. A day carries its note count (one note draws the
cell border thick, two or more draw one dot per note in the one blue)
and the note names ride no output; `--format svg` draws the same grid
as an inline SVG, and `--format html` links every day's notes:

```console
$ sieve-notes calendar ./vault --month 2026-12 --tasks --format md
| 月 | 火 | 水 | 木 | 金 | 土 | 日 |
| --- | --- | --- | --- | --- | --- | --- |
|  | 1 | 2 | 3 (2) [T:1] | 4 | 5 | 6 |
| 7 | 8 | 9 | 10 | 11 | 12 | 13 |
| 14 | 15 | 16 | 17 | 18 | 19 | 20 |
| 21 | 22 | 23 | 24 | 25 | 26 | 27 |
| 28 | 29 | 30 | 31 |  |  |  |
```

(a vault with two notes dated 2026-12-03 and one open task due that
day: the `[T:1]` cell rides the due count beside the note count,
`--week-start sun` rotates the Sunday to the head, and
`export-site --date-pages --calendar --calendar-tasks` embeds the same
grid at the head of every month page)

The yearly calendar draws the whole year as one grid: the columns are
the weeks, the rows are the weekdays, and every day carries one circle
whose size carries the note count (the small dot for an empty day, the
blue circles for the days with notes — one note the smallest, seven and
past the largest), so the flow of the written days shows at a glance;
`export-site --date-pages --calendar` lays the same grid per year above
the month list of the dates index, and every counted day links at its
month page:

```console
$ sieve-notes calendar ./vault --year 2026 --format md
| 月 | ノート数 | 日付のある日の数 |
| --- | --- | --- |
| 2026-01 | 0 | 0 |
| 2026-02 | 0 | 0 |
...
| 2026-11 | 1 | 1 |
| 2026-12 | 2 | 1 |
| 合計 | 3 | 2 |
```

(the same vault: the svg carries the 53 week columns of 2026 with the
radius-3 circle on 2026-11-30 and the radius-4 circle on 2026-12-03,
and `--week-start sun` rotates the Sunday to the head row)

```console
$ sieve-notes plan ./vault --rules rules.txt
notes 3
move 2
stay 0
unmatched 1
blocked_collision 0
links_before resolved=8 broken=1 ambiguous=0 fragment_missing=0
links_after resolved=4 broken=5 ambiguous=0 fragment_missing=0
transitions resolved→broken=4
move daily/2026-11-28.md -> journal rule=1
move ideas/plan.md -> projects rule=2
changed index.md:3 wikilink from=daily/2026-11-28.md to=-
changed index.md:4 wikilink from=ideas/plan.md to=-
changed index.md:5 wikilink from=ideas/plan.md to=-
changed index.md:8 markdown_link from=ideas/plan.md to=-
```

with `rules.txt`:

```
path:daily/*            => journal
name:plan               => projects
```

`plan` only plans: nothing is moved, renamed or written. The report tells
you what would happen to the links if the moves were carried out — here the
four path-form links of `index.md` would break, while the name-only
`[[index]]` links of the moved notes keep working. `unmatched` counts the
notes that no rule matched.

`apply` executes a plan safely: the links that would break are rewritten,
so that every link keeps pointing at the same note. The default is a dry
run; `--execute` writes and needs `--undo-log FILE` outside the vault, and
`undo` reverses the run from that log (the vault must be untouched since
the execution):

```console
$ sieve-notes apply examples/vault_wikilink --rules rules.txt
apply dry_run
moves 3
rewritten_links 4
rewritten_notes 1
move daily/2026-11-28.md -> tagged/2026-11-28.md
move ideas/plan.md -> hub/plan.md
move index.md -> tagged/index.md
rewrite tagged/index.md:3 wikilink rewritten from=daily/2026-11-28|きょうの記録 to=tagged/2026-11-28|きょうの記録
rewrite tagged/index.md:4 wikilink rewritten from=ideas/plan#進め方 to=hub/plan#進め方
rewrite tagged/index.md:5 wikilink rewritten from=ideas/plan#^step-1 to=hub/plan#^step-1
rewrite tagged/index.md:8 markdown_link rewritten from=ideas/plan.md to=../hub/plan.md
```

with `rules.txt`:

```
tag:plan => tagged
links-to:index => hub
orphan => lonely
```

The name-only `[[index]]` links and the embeds need no rewrite; the four
path-form links of `index.md` are rewritten to the new locations. The
executed run verifies the vault afterwards, and the undo log lets
`undo` restore the exact previous bytes:

```console
$ sieve-notes undo ../sieve-undo.json
undo undone
moves 3
rewritten_links 4
rewritten_notes 1
move tagged/2026-11-28.md -> daily/2026-11-28.md
move hub/plan.md -> ideas/plan.md
move tagged/index.md -> index.md
rewrite tagged/index.md:3 wikilink rewritten from=tagged/2026-11-28|きょうの記録 to=daily/2026-11-28|きょうの記録
rewrite tagged/index.md:4 wikilink rewritten from=hub/plan#進め方 to=ideas/plan#進め方
rewrite tagged/index.md:5 wikilink rewritten from=hub/plan#^step-1 to=ideas/plan#^step-1
rewrite tagged/index.md:8 markdown_link rewritten from=../hub/plan.md to=ideas/plan.md
```

The properties of one note (the metadata region at the top) come with
their own commands. `props` reports the region format and one row per
key, with a closed type list; `--values` adds the value texts. The
example note carries a YAML region:

```console
$ sieve-notes props examples/vault_props/note.md --values
format yaml
title string editable Trip plan
status string editable draft
tags list editable [japan, 2027]
draft boolean editable true
due date editable 2027-04-02
```

`props-inventory` aggregates the keys of a vault (the note counts, the
types, the top values, the spelling variants and, on every row and every
value row, the paths of the notes; the text shows the paths with
`--notes`), and `props-apply`
rewrites single keys under byte rules: only the lines of the touched
keys change, the comment of a touched line survives, the body never
moves, and the execution is undoable with `undo`. The default is a dry
run that shows the changed region lines per note; `--execute` writes and
requires `--undo-log FILE` outside the vault:

```console
$ sieve-notes props-apply examples/vault_props --ops ops.json --note note.md
props-apply dry_run
notes 1
changed 1
rejected 0
note.md
  - status: draft
  + status: published
```

`diagnose --properties` reports the property findings of a definition
file at `.sieve-notes/properties.json` (a missing required key, a wrong
type, a value outside the allowed ones and a variant spelling).
`docs/properties.md` documents the type list, the ops and the byte rules.

The named searches of a vault live in `.sieve-notes/searches.json`: one
name, one description and the `find --where` predicates under it. The
`searches` command lists them (`--counts` adds the note count every
search matches in the current vault) and `search-run` runs one with the
`find` output shape; `search-save`, `search-remove` and
`search-rename` edit the file (a dry run by default; `--execute` writes
the definition file only, and a name that folds to an existing search
replaces it in place). `find` and `props-apply` ride a saved search
with `--search NAME` (AND with `--where`), and `diagnose --searches`
reports a broken predicate and a search the vault matches on no note.
`docs/searches.md` documents the file shape, the commands and the error
words.

```console
$ sieve-notes searches examples/vault_searches --counts
searches 2
1 下書き 1 matches=2
2 下書きの x タグ 2 matches=1
```

The named views of a vault live in `.sieve-notes/views.json`: one table
per name, with the columns from a closed list (`name`, `path`, `tags`,
`links_out`, `links_in` and `property:KEY`), the conditions (a saved
search and/or `--where` predicates, AND) and one optional sort. The
`views` command lists them (`--counts` adds the row count every view
builds in the current vault) and `view-run` builds the table; the rows
sort by the sort column (the numbers by value, the texts by the folded
order, the empty cells last, the ties by path). `view-save`,
`view-remove` and `view-rename` edit the file (a dry run by default;
`--execute` writes the definition file only), and `view-export` writes
the table as a new csv, md or html file outside the vault.
`docs/views.md` documents the file shape, the columns, the sort rules
and the error words.

```console
$ sieve-notes views examples/vault_views --counts
views 2
1 下書き一覧 2 rows=2
2 優先度 2 rows=4
```

The ` ```mermaid ` and ` ```mermaid
classDiagram
  class Animal {
    +name
    +speak()
  }
  class Dog
  Animal <|-- Dog
```

```chart ` fences of a note draw as
deterministic inline SVGs. The closed flowchart subset carries the five
node shapes, the six link forms with their labels, the chains, the `&`
groups and the five directions; the closed state diagram subset draws
the states, the start and the end and the labeled transitions through
the same placement, and the mermaid pie rides the chart renderer. The
closed gantt subset draws the task bars of a plan (the day width rides
the whole period, the section colors ride the fixed cycle, the tags
carry the classes) and the closed ER subset draws the entity boxes and
the relation lines with the crow's foot ends through the same layered
placement. The closed sequence subset draws the participant boxes, the
lifelines and the four message forms; the closed mind map subset draws
the indentation tree with the root on the left; the closed timeline
subset draws one column per period with the event boxes under it; the
closed class diagram subset draws the three-band class boxes and the
relation lines with the hollow triangle, the diamond and the open
arrowhead markers (the marked side of the inheritance, the
realization, the composition and the aggregation sits one layer above
its partner). The closed user journey subset draws the tasks of one
section band as the face circles of the score (the score colors ride
the red family to the green family of the fixed eight, the people ride
the small dots of their first-seen colors and the legend under the
figure), and the closed quadrant chart subset draws the square frame
of the fixed side with the axis end names outside, the corner names of
the four quadrants and the points of the one blue (the y runs upward);
the closed git history subset draws the branch lanes with the name
chips of the branch colors, the commits of the shared command order
(the circle, the circle with the cross, the square and the double
circle of a merge carry the kinds), the id text under the commit and
the tag chip over it. The closed kanban subset draws the columns and
the cards of one board (the two-level indentation carries them, the
`@{ … }` tail of a card rides the assignee, the ticket and the
priority, and the priority takes the stripe of its fixed color while
its word rides the meta line, so nothing leans on the color alone),
and `tasks --format kanban` writes the tasks of a vault back as the
same board code text (the columns ride the task marks, the note path
and the line ride the `ticket` of every card, and the board rides the
fence of a note again). The closed sankey subset draws the flows of
one diagram as the bands whose width carries the value (the CSV
three-field rows carry the `元,先,量` forms, the node colors ride the
fixed eight in the first-seen order, and every band carries the color
of its source node with the `<title>` of its value), and
`tasks --format sankey` writes the tasks of a vault as the same flow
code text (one `note,state,count` row per note and task state, so the
flow rides the fence of a note again). `tasks --format gantt` writes
the due tasks of a vault as the gantt code text (one section per
note, the tasks in the date order with the one-day bars, the task
states riding the `active` and `done` words) and `tasks --format
timeline` writes the same due tasks as the timeline code text (one
period per date, the events carrying the state mark), so the plan
rides the fence of a note again. The closed XY chart subset
draws the bar and the line series of one chart over one axis (the
`title` line, the `x-axis` label list and the `y-axis` name and range
follow the writing Mermaid's documents carry, a chart with no pinned
range rides the chart fence's own renderer and the same data answers
the same bytes, a pinned range fixes the axis, and the bars and the
lines draw over one axis with the fixed eight colors and the six
point shapes counting through the series together). The closed packet
diagram subset draws the bit fields of one packet layout (the rows
carry 32 bits each, a field that crosses a row boundary splits into
the row fragments, the label rides the first fragment only, and the
bit number of every row head rides the column at the left), and the
closed block diagram subset places the blocks of one grid (the blocks
run left to right over the `columns` count, a block that does not fit
the remaining columns moves to the head of the next row, the
`space` word reserves the room of its span without drawing, and the
`<br/>` of a label wraps the text). The closed radar diagram subset
draws the axes and the curves of one balance as the polygons over the
axes (3 to 12 axes, 1 to 6 curves, the values riding the closed range
or clipping to its edge with the notice, the fixed eight colors and
the six point shapes counting through the curves, and the polygon or
the circle rings riding `ticks` steps of the radius). The closed
venn diagram subset draws the overlap of two or three sets as the
circles (the sets with their optional display names, the union
regions with the optional labels, the fixed eight colors at the
quarter opacity). The closed architecture diagram subset draws the
composition of one system as the service boxes over the fixed grid
(the `group` frames wrapping their members, the connections joining
the four edges of the boxes, and the five fixed icon words drawing
the small glyph of every box). The chart fence draws the bar, the line and the pie charts
in its own notation (the 1-2-5 ticks, the fixed eight colors, the
legend); the same input always renders to the same bytes, and the
fence itself never changes. `diagram note.md` shows one block on the
standard output, `--diagrams` replaces the fences of the three exports
with `<figure class="diagram">` (a fence the subsets cannot draw keeps
the plain code form), and `diagnose --checks mermaid` and
`--checks chart` report the closed words of the lines they skip. The
example figures of `docs/diagrams.md`:

The `treemap-beta` fences draw the nested rectangles of one breakdown: the sections nest by the indent, the leaves carry a positive number, the rectangles split the area by the value share, and every rectangle carries its `<title>` so the color never rides alone.

The `ishikawa-beta` fences (the `ishikawa` word rides the same subset) draw the cause-and-effect bones of one problem: the first line names the effect, the lines at its indent carry the categories, and the indented lines carry their causes over the spine and the bones, with the head box naming the effect.

The `treeView-beta` fences (the `treeView` word rides the same subset) draw the indent tree of one folder layout: one row per node with its mark beside the name (a rectangle for a folder, a circle for a file) and the lines running from each parent to its children.

```mermaid
flowchart LR
A[Start] --> B{Ok?}
B -->|yes| C(Done)
B -->|no| D[Retry]
D --> A
```

```mermaid
stateDiagram-v2
[*] --> Idle
Idle --> Running : start
Running --> Idle : stop
Running --> [*]
```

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

```mermaid
erDiagram
CUSTOMER ||--o{ ORDER : places
ORDER ||--|{ ITEM : contains
CUSTOMER {
string name
int id PK
}
```

```mermaid
sequenceDiagram
participant U as 利用者
participant S as サーバー
U->>S: 要求
S-->>U: 応答
```

```mermaid
mindmap
  root((計画))
    設計
      画面
      API
    実装
```

```mermaid
timeline
  title 沿革
  2026 : 設計
  2027 : 実装 : 公開
```

```mermaid
journey
title 一日
section 朝
起きる: 3: 私
食べる: 5: 私, 猫
section 昼
働く: 2: 私
```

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

```mermaid
kanban
  todo[未着手]
    a1[設計を書く]@{ priority: 'High' }
    a2[Write the README]
  doing[作業中]
    b1[実装]@{ assigned: '岩崎', ticket: 'T-1' }
  done[完了]
```

```mermaid
sankey-beta
A,B,10
A,C,5
B,D,10
C,D,5
```

```mermaid
xychart-beta
  title "売上"
  x-axis [1月, 2月, 3月]
  y-axis "件" 0 --> 10
  bar [3, 5, 2]
  line [1, 2, 4]
```

```chart
type: bar
labels: [1月, 2月, 3月]
values: [12, 18, 9]
```

A `.canvas` file of the vault (a JSON Canvas 1.0 file: nodes, arrows
and groups placed with coordinates of their own) draws as a
deterministic inline SVG, exactly as it is placed — no layout of its
own, the same bytes for the same input. `canvas c.canvas` draws one
file on the standard output, `canvases vault` lists the canvases of a
vault with their counts and statuses, `--diagrams` turns the solo
`![[x.canvas]]` embeds of the three exports into
`<figure class="diagram">`, and `diagnose --checks canvas` reports the
canvases that do not read and the `file` nodes that no vault file
matches. The reader rules and the closed words ride `docs/canvas.md`.
The example of `docs/canvas.md`:

```json
{"nodes":[
 {"id":"n1","type":"text","text":"# 計画\n設計から始める","x":0,"y":0,"width":240,"height":100},
 {"id":"n2","type":"file","file":"a.md","x":320,"y":0,"width":240,"height":100},
 {"id":"n3","type":"file","file":"zz.md","x":320,"y":160,"width":240,"height":100,"color":"4"}],
 "edges":[{"id":"e1","fromNode":"n1","toNode":"n2","fromSide":"right","toSide":"left","label":"参照"}]}
```

The math conversion (`--math mathml`) carries the wider command set: the
symbols and the fences, the font commands (`\mathcal`, `\mathfrak`,
`\boldsymbol` and friends, drawn from the fixed Unicode tables), the
accents and the lines, the structures (`\binom`, `\dfrac`,
`\underbrace`, `\xrightarrow`, `\overset`, the brace groups and the
infix fractions), the `array`, `split` and `gather` environments, the
equation tag and the `\newcommand` definitions of one formula. An
expression the conversion cannot render keeps the raw code form, and
`diagnose --checks math` reports each one with its note, line, reason
and command; `latex_to_unicode` turns a simple expression into the
Unicode text for the surfaces without MathML. `docs/math.md` carries
the command tables.

The tags of the bundled example vault (`examples/vault_tags`):

```console
$ sieve-notes tags examples/vault_tags
notes 4
notes_with_tags 4
tags_distinct 7
tag_occurrences 12
frontmatter_ignored 0
excluded_dirs 0
skipped symlink_skipped=0 too_large=0 unreadable=0 unsupported_encoding=0 file_limit=0
inbox notes=3 occurrences=4
planning notes=1 occurrences=2
work/deep notes=1 occurrences=2
daily notes=1 occurrences=1
inbox/read-later notes=1 occurrences=1
work notes=1 occurrences=1
整理 notes=1 occurrences=1
tag_variants 0
```

`tags` counts the `#tag` marks in the bodies and the `tags` lists in the
frontmatter, per tag (`inline` and `frontmatter` kept apart) and, with
`--notes`, per note. A `#` starts a tag at the line start or right after a
blank only — `(#x)` and `a#b` are text — a name is never digits only, and
the displayed name is the NFC casefolded form. The spellings that fold
together (case, `-`, `_` and blank differences) are reported as
`tag_variants`, with the counts and the notes of each group. With a rule
`tag:inbox => inbox`, `plan` moves the notes of a tag:

```console
$ sieve-notes plan examples/vault_tags --rules rules.txt
notes 4
move 3
stay 0
unmatched 1
blocked_collision 0
links_before resolved=2 broken=0 ambiguous=0 fragment_missing=0
links_after resolved=2 broken=0 ambiguous=0 fragment_missing=0
move index.md -> inbox rule=1
move journal.md -> inbox rule=1
move notes/ideas.md -> inbox rule=1
```

with `rules.txt`:

```
tag:inbox => inbox
```

```console
$ sieve-notes blocks ./vault/notes/plan.md
dialect document
block frontmatter depth=0 lines=1-3
block heading depth=0 lines=4-4
block paragraph depth=1 lines=6-7
block math depth=1 lines=9-12
block list_item depth=2 lines=14-14
...
```

`blocks` prints the structure of one note as type, depth and line range.
Note bodies are never emitted.

```console
$ sieve-notes convert ./vault/notes/plan.md --to outline -o plan-outline.md
kept_as_text_fold_state 0
kept_as_text_block_id 0
kept_as_text_properties 0
kept_as_text_frontmatter 0
kept_as_text_unsupported 0
list_became_paragraphs 0
ordered_list_became_bullets 0
lists_merged 0
output plan-outline.md
```

`convert` converts between the document form and the outline form.
It never overwrites an existing output file (exit code 2). `--check`
converts to the other dialect and back and reports whether the block
structure survives the round trip, without writing anything:

```console
$ sieve-notes convert examples/vault_mixed/overview.md --to outline --check
round_trip same
blocks_shifted 0
```

A round trip that moves a block (for example the `collapsed::` / `id::`
property lines of an outline) reports `round_trip differs` and the number
of shifted blocks, with exit code 1.

The bundled health vault (`examples/vault_health`, nine notes with a cycle,
an ambiguous name, a missing note and a missing heading):

```console
$ sieve-notes diagnose examples/vault_health
broken_link 1
ambiguous_link 1
fragment_missing 1
orphan_note 4
duplicate_name 1
empty_note 0
skipped_file 0
a/x.md:0 orphan_note
a/x.md:0 duplicate_name x a/x.md,b/x.md
b/x.md:0 orphan_note
d.md:0 orphan_note
d.md:2 ambiguous_link x
d.md:3 broken_link nope
d.md:4 fragment_missing a#無い見出し
e.md:0 orphan_note
```

`diagnose` counts the findings per kind first and then lists them, one row
per finding (line 0 means the finding is about the whole note; the two
notes named `x` form the `duplicate_name` group). `--strict` exits 1 when
any finding is present.

`find` lists the notes that match predicates — the same eight predicates as
`plan`, one `--where` per predicate, joined with AND. `--property KEY`
keeps the notes that carry the property, `--property KEY=VALUE` the notes
whose scalar value matches or whose list carries the value; several
`--property` values are AND with each other and with the predicates:

```console
$ sieve-notes find examples/vault_wikilink --where tag:plan
notes 2
daily/2026-11-28.md
index.md
```

`diff` compares the observations of two vaults — the notes that were added,
removed or changed (the `index` record or the tag set), and the aggregate
difference of the link states and the orphan count. It is not a line diff
of the bodies:

```console
$ sieve-notes diff examples/vault_health examples/vault_health
added 0
removed 0
changed 0
same 9
link_states resolved 6->6
link_states broken 1->1
link_states ambiguous 1->1
link_states fragment_missing 1->1
orphan_notes 4->4
```

`plan --rules --explain` adds the per-rule match counts (rules that matched
nothing included) and one row per note that no rule decided:

```console
$ sieve-notes plan examples/vault_health --rules rules.txt --explain
rule 1 matched=0
rule 2 matched=0
rule 3 matched=4
move a/x.md -> lonely rule=3
...
unmatched a.md
unmatched b.md
```

with `rules.txt`:

```
tag:plan => tagged
links-to:index => hub
orphan => lonely
```

## Examples

- `sieve-notes index PATH` — observe the vault relations.
  `--strict` exits 1 when a broken link, an ambiguous resolution or a
  missing fragment is present. `--no-names` omits the link target names,
  `--scope FOLDER` reports one folder out of the whole-vault resolution,
  `--explain` adds the reason of every broken link and `--aliases`
  resolves a name-only link that no file name matches through the
  frontmatter `aliases` values.
- `sieve-notes diagnose PATH` — the health findings, counts per kind first.
  `--strict` exits 1 when any finding is present; `--no-names` omits the
  names; `--checks markdown|attachments|duplicates` adds the optional
  kinds and `--aliases` follows the frontmatter `aliases` values.
- `sieve-notes find PATH --where PRED [--where PRED ...]` — the notes that
  match the predicates of `plan`, joined with AND; `--property KEY` and
  `--property KEY=VALUE` add the property conditions (AND), and
  `--search NAME` rides the predicates of one saved search
  (`.sieve-notes/searches.json`).
- `sieve-notes searches PATH [--counts] [--searches FILE]` — the saved
  searches (the position, the name and the predicate count; `--counts`
  adds the note count of every search in the current vault).
- `sieve-notes search-run PATH NAME` — one saved search as a `find`
  listing (the name matches exactly).
- `sieve-notes search-save PATH NAME --where PRED ... [--description TEXT]
  [--searches FILE] [--execute]` — saves one search (a name that folds
  to an existing search replaces it in place, a new one appends at the
  end; the dry run is the default). `search-remove PATH NAME` and
  `search-rename PATH NAME NEW_NAME` edit the file the same way.
- `sieve-notes views PATH [--counts] [--views FILE]` — the saved views
  (the position, the name and the column count; `--counts` adds the row
  count of every view in the current vault).
- `sieve-notes view-run PATH NAME [--views FILE] [--lang ja|en]` — one
  saved view as a table (the heading line and one line per row, the
  cells tab-separated; the name matches exactly).
- `sieve-notes view-export PATH NAME --format csv|md|html --out FILE
  [--views FILE] [--lang ja|en]` — writes the table as one new file
  outside the vault (all or nothing).
- `sieve-notes view-save PATH NAME --columns COL[,COL...]
  [--search NAME] [--where PRED ...] [--sort COL[:asc|desc]]
  [--description TEXT] [--views FILE] [--execute]` — saves one view (a
  name that folds to an existing view replaces it in place, a new one
  appends at the end; the dry run is the default).
  `view-remove PATH NAME` and `view-rename PATH NAME NEW_NAME` edit the
  file the same way.
- `sieve-notes diff PATH_A PATH_B` — the difference between two vault
  observations (not a line diff of the bodies).
- `sieve-notes blocks FILE` — the block tree of one note.
  `--dialect auto|document|outline` selects the dialect.
- `sieve-notes convert FILE --to outline|document -o OUT` — conversion.
  `--indent tab|2|4` selects the item indentation (the default is two
  spaces); `--check` reports the round trip without writing.
- `sieve-notes graph PATH` — the link graph
  (`--view links|folders|tree`, `--format svg|dot|mermaid|json`,
  `--scope DIR`, `--depth N`, `--max-nodes N`, `--no-names`, `--aliases`,
  `-o FILE`).
- `sieve-notes plan PATH` — a placement or order plan
  (`--rules FILE`, `--order name|links|backlinks|heading|size`,
  `--order-file FILE`, `--reverse`, `--strict`, `--explain` with `--rules`).
- `sieve-notes tags PATH` — the tag counts
  (`--notes`, `--no-names`, `--include-hidden-dirs`).
- `sieve-notes pack PATH --root REL [--root REL ...] [--hops N]
  [--direction out|in|both] [--component] [--template NAME] [--goal TEXT]
  [--constraints TEXT] [--ask LABEL=VALUE ...] [--budget N] [--diet]
  [--aliases] -o OUT [--receipt FILE]` — packs a selection of notes into one materials
  file (the materials body and the input values go to the file, not to
  stdout; the count and the inspection counts are printed). `pack --verify
  RECEIPT PATH` re-runs a receipt against the vault and exits 0 when the
  output is reproduced, 1 when it changed.
- `sieve-notes templates` — the pack templates (name and description, one
  per line).
- `sieve-notes diet FILE -o OUT` — a leaner copy of one note (the link set
  is unchanged; the saved tokens are printed).
- `sieve-notes chunks FILE --max-tokens N -o DIR` — splits one note body
  into token-budgeted chunk files (`chunk-001.md`, `chunk-002.md`, ...).
- `sieve-notes reply-check PATH REPLY_FILE (--path REL ... | --receipt
  FILE) [--min-chars N] [--format text|json]` — compares a reply's
  quotes, math blocks and wikilinks against the material notes (the
  quote and math strings never leave the function; only their hashes,
  char counts, line ranges and match paths do). `--path REL` names the
  material notes; `--receipt FILE` reads them from a pack receipt.
- `sieve-notes rename PATH REL NEW_NAME [--execute] [--undo-log FILE]
  [--format text|json]` — renames one note or attachment and rewrites
  the links of every other note so they keep pointing at the same
  target. The default is a dry run; `--execute` writes and requires
  `--undo-log FILE` outside the vault (`undo` reverses it byte for
  byte).
- `sieve-notes diagnose PATH [--checks markdown|attachments|duplicates]
  [--require-key NAME ...] [--strict] [--no-names] [--aliases]
  [--format text|json]` — the health findings (the seven base kinds,
  plus `heading_jump` and `fence_no_language` with `--checks markdown`,
  plus `missing_front_key` with `--require-key`, plus
  `unreferenced_attachment` with `--checks attachments` and
  `duplicate_note_content` with `--checks duplicates`; several check
  values can be comma-joined).
- `sieve-notes tasks PATH [--due-month YYYY-MM]
  [--format text|json|kanban|sankey|gantt|timeline] [--lang ja|en]` — the task items
  of a vault (counts only by default; the task text is never emitted;
  `--due-month` adds the month's due counts, the due of one task line
  reading the first `📅 YYYY-MM-DD` or `due:: YYYY-MM-DD` of the
  line). `--format kanban` writes the tasks as the board code text
  (the columns ride the task marks, the empty columns stay out, the
  `ticket` of every card carries the note path and the line, and the
  board carries the first 200 cards). `--format sankey` writes the
  tasks as the flow code text (one `note,state,count` row per note and
  task state, the states in the `未着手`/`完了`/`その他` order with
  the zero counts out, and the scan rides the first 60 notes;
  `docs/diagrams.md`). `--format gantt` and `--format timeline`
  draw the due tasks (a `📅` or `due::` form naming a real
  calendar day, the state in `[ ]`, `[/]` or `[x]`): one section
  per note in the gantt (the tasks in the date order with the
  one-day bars) and one period per date in the timeline (the
  events carrying the state mark); the caps (100 tasks, 20
  sections, 2000 days, 10 events of one date, 50 dates) keep
  the drawn text inside the renderers' own subsets, the cut
  naming itself through `truncated` and the standard error's
  notice. The texts ride the module's own
  `tasks_kanban_text`, `tasks_sankey_text`, `tasks_gantt_text`
  and `tasks_timeline_text` functions, so the
  callers take the exact strings the standard output carries.
- `sieve-notes export-html PATH NOTE --out DIR [--on-exists error|overwrite|alias]
  [--lang CODE] [--include-frontmatter] [--aliases] [--format text|json]` — one
  self-contained HTML file per note call (no scripts, no external
  resources, no timestamps; the original `.md` file is never touched).
- `sieve-notes export-site VAULT OUT_DIR [--root REL ...] [--hops N]
  [--direction out|in|both] [--component] [--where PRED ...]
  [--exclude REL ...] [--on-exists error|overwrite] [--lang CODE]
  [--include-frontmatter] [--no-attachments] [--aliases] [--json]` —
  exports an
  entire vault (or a selection) as interlinked static HTML (one
  `X.html` per `X.md`, a `sitemap.html`, and a copy of every referenced
  attachment; the original `.md` files are never touched).
- `sieve-notes calendar PATH --month YYYY-MM [--week-start mon|sun]
  [--format svg|md|html|json] [-o FILE] [--lang ja|en|auto] [--tasks]
  [--aliases] [--include-hidden-dirs]` — draws one month of the dated
  notes as a seven-column grid (the frontmatter `date`, else a
  `YYYY-MM-DD` file name; each day carries its note count and the note
  names ride no output; `--tasks` overlays the due tasks of the month;
  `-o` writes one new file, without it the grid prints;
  `docs/calendar.md`).
- `sieve-notes calendar PATH --year YYYY [--week-start mon|sun]
  [--format svg|md|json] [-o FILE] [--lang ja|en|auto] [--aliases]
  [--include-hidden-dirs]` — draws one year of the dated notes as one
  grid (the columns are the weeks, the rows are the weekdays, and the
  circle of each day carries its count by its size; 1900 through 2999;
  `docs/calendar.md`).
- `sieve-notes --self-check` — verifies the bundled small sample
  (exit codes 0 / 1 / 2).

From Python, the ten functions `index_vault` / `diagnose_vault` /
`find_vault` / `diff_vaults` / `block_tree` / `convert_text` /
`convert_check` / `graph_vault` / `plan_vault` / `tags_vault` return the
same shape (`notes_version: 1`), and the searches carry their own
functions: `read_searches` reads the definition file (`searches` and
`errors`), `searches_vault` returns the listing with the counts,
`run_search` runs one saved search with the `find` shape, and
`save_search` / `remove_search` / `rename_search` edit the file (a dry
run by default, `execute=True` writes). The editor engine is a library
API too:
`open_note` / `save_note` / `save_note_as` / `create_note` read and write
a note without touching any byte outside its text, `write_recovery` /
`list_recovery` / `discard_recovery` keep the recovery files outside the
vault, `build_vault_index` answers the per-note questions of an editor
(`resolve_note` / `update_note` / `backlinks` / `rebuild`) with the same
values the whole-vault observation prints, and `estimate_tokens` gives
the display a size guide. `text_metrics` measures the body in four
integers (characters, lines, bytes as saved, tokens), and the vault
listings `note_paths` / `attachment_paths` hand a folder tree its files.
The 0.8.0 pack helpers are library functions too: `pack_vault` /
`pack_verify` / `pack_diff` / `list_templates` / `load_template` /
`diet_text` / `chunks` carry the same contract. The 0.9.0 helpers
`reply_check` / `paths_from_receipt` and `rename_vault` are library
functions too: `reply_check` returns the quotes, math, links and totals
(the quote and math strings never appear; only their hashes, char
counts, line ranges and match paths do), and `rename_vault` returns the
plan or, with `execute=True`, writes the renamed file and the spliced
note bytes and an undo log compatible with `undo_apply_log`. The 0.10.0
functions `tasks_vault`, `render_html_body` and `export_html` are
library functions too: `tasks_vault` returns the totals and the
per-note counts and line numbers (the task text never appears),
`render_html_body` returns an HTML fragment string, and `export_html`
returns the relative output path or an error word. The 0.11.0 function
`export_vault` is a library function too: it returns the page and
attachment counts, the link and embed state counts, the sorted file
list, and a stable `manifest_sha256`.
`docs/editor.md`, `docs/pack.md`, `docs/reply-check.md`,
`docs/rename.md`, `docs/markdown-checks.md`, `docs/export-html.md` and
`docs/export-site.md` document the contracts; `docs/tokens.md` documents
the token estimate, the body measurement and the diet. The notation
forms the exports render are listed in `docs/notation.md` (one minimal
input per form).

## Supported formats

- Internal links (aliases, headings, block IDs, embeds)
- Markdown-form relative-path links
- Block references (the `((id))` form)
- Comments (`%%…%%` and HTML comments)
- Math (inline `$…$`, display `$$…$$`) — observed as ranges and counts; math bodies are never emitted
- Tags (`#tag` in bodies, `tags` in frontmatter) — observed as names and counts; a tag is a mark, its content is never interpreted
- Properties (frontmatter and `key:: value` lines)
- Callouts (including folded `> [!x]-`)
- File placement and folder layout (default exclusions:
  `.obsidian/`, `.trash/`, `logseq/`, `.git/`)
- Indentation characters (one tab or two spaces per level)

The sources per format and the rules of this version live in docs:
`docs/formats.md` (supported formats and their official sources),
`docs/vocabulary.md` (the closed vocabulary and the output contract),
`docs/resolution.md` (the link resolution rules and the link reasons),
`docs/convert.md` (the conversion rules, properties and the round-trip
check), `docs/graph.md` (the link graph and its components),
`docs/plan.md` (the placement and order plans),
`docs/tags.md` (the tags and the `tag:` predicate),
`docs/properties.md` (the properties of a note: the type list, the ops
and the byte rules), `docs/diagrams.md` (the mermaid and chart fences
as SVGs: the notation tables, the words and the exports),
`docs/canvas.md` (the `.canvas` files as SVGs: the reader rules and
the closed words), `docs/diagnose.md` (the health findings), `docs/markdown-checks.md` (the
`diagnose --checks markdown` and `--require-key` findings),
`docs/diagnose-checks.md` (the attachment and duplicate findings),
`docs/aliases.md` (the alias link resolution), `docs/find.md` (the
predicate
search), `docs/diff.md` (the vault comparison), `docs/editor.md` (the
editor engine: safe reading and writing, recovery, incremental
observation), `docs/tokens.md` (the token estimate, the body measurement
and the diet), `docs/pack.md` (the materials pack, the receipt, the
templates and the inspection), `docs/reply-check.md` (the reply check),
`docs/rename.md` (the rename of a note or attachment),
`docs/export-html.md` (the HTML export), `docs/footnotes.md` (the
footnote rendering), `docs/highlight.md` (the code highlighting) and
`docs/export-site.md` (the
vault export).

## License

MIT License. See [LICENSE](https://github.com/neguseatama/sieve-notes/blob/main/LICENSE).

Copyright (c) 2026 Kai IWASAKI
