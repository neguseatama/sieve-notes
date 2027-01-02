## [0.54.0] - 2027-01-02

### Added

- The ` ```mermaid ` fences whose header line reads `architecture-beta` draw the composition of one system as the service boxes over the fixed grid: the `group` lines carry the frames that wrap their members, the `service` lines carry the boxes with one of the five icons (a word outside the five draws as the server shape), and the connection lines join the four edges of the boxes with the straight lines, the one-turn lines and the arrowheads the arrow forms name.
- The placement walks the connections in the written order (a taken cell moves the partner along the same direction and answers the `layout_conflict` notice), and every fence the diagram touches rides the architecture: the `diagram` command (the service, the group and the connection counts in `--json`), the diagnose check, the exports and the site; the caps and the broken forms answer the closed words of `ARCHITECTURE_ERROR_WORDS` with the exit code 2.

## [0.53.0] - 2027-01-02

### Added

- The ` ```mermaid ` fences whose header line reads `venn-beta` draw the overlap of two or three sets as the circles: the `set` lines carry the names with the optional display names, the `union` lines carry the regions over the defined names with the optional labels, the circles ride the fixed eight colors at the quarter opacity, and the labels ride the outer side of every circle (the region labels the pair midpoints or the shared centre).


## [0.52.0] - 2027-01-02

### Added

- The ` ```mermaid ` fences whose header line reads `treeView-beta` (the `treeView` word rides the same subset) draw the indent tree of one folder layout: one row per node, the names written bare or quoted, the trailing `/` naming a folder and drawing bold, and the `%%` comment lines skipping.
- The drawing rides the marks beside the names (a rectangle for a folder, a circle for a file), the lines running from each parent to its children (the vertical line running to the last child, the horizontal one to the child's mark), and the title riding the canvas centre; the marks, the lines and the names ride `currentColor`, and the decorated lines (`:::class`, `icon(…)`) answer the `unsupported_syntax` notice with the bare name drawing.
- Every fence the diagram touches rides the tree view: the `diagram` command (the node count in `--json`), the diagnose check, the exports and the site; the caps (200 nodes, 40 characters, 8 nesting levels) and the broken forms answer the closed words of `TREEVIEW_ERROR_WORDS` with the exit code 2.


## [0.51.0] - 2027-01-01

### Added

- The ` ```mermaid ` fences whose header line reads `ishikawa-beta` (the `ishikawa` word rides the same subset) draw the cause-and-effect bones of one problem: the first non-blank line names the effect, the lines at the same indent carry the top-level categories (1 to 8) and the deeper ones their causes (two levels of them), and the `%%` comment lines skip.
- The drawing rides the spine left to right with the categories alternating above and below (one column per pair), the bones at the column inset, the cause rows one indent step per level with the tick to each line, and the head box carrying the effect at the spine's right end; the category boxes ride the fixed eight colors by their number and the spine, the bones, the ticks and the head ride `currentColor`.
- Every fence the diagram touches rides the ishikawa: the `diagram` command (the category count in `--json`), the diagnose check, the exports and the site; a code without the effect or without the categories, a broken indent, a tab, the fourth cause level or the caps (60 node lines, 40 characters) answer the closed words of `ISHIKAWA_ERROR_WORDS` with the exit code 2.


## [0.50.0] - 2027-01-01

### Added

- The ` ```mermaid ` fences whose header line reads `treemap-beta` draw the nested rectangles of one breakdown: the `"name"` sections nest by the indent (three levels at most), the `"name": value` leaves carry a positive number, and the rectangles split the area by the value share with the direction alternating by the level, the edges riding the cumulative ratio rounded once.
- The color of a node rides the top-level node's number through the fixed eight colors, the labels and the head names ride `currentColor` with the fixed width table, and every rectangle carries its `<title>` so the color never rides alone; a rectangle too small for its label draws without it and answers the `label_hidden` notice, and the closed words ride `TREEMAP_ERROR_WORDS` (`missing_node`, `bad_node`, `bad_value`, `bad_depth`, `too_large`) and `TREEMAP_NOTICE_WORDS` (`label_hidden`, `unsupported_syntax`).
- Every fence the diagram touches rides the treemap: the `diagram` command (the section and the leaf counts in `--json`), the diagnose check, the exports and the site.


## [0.49.0] - 2027-01-01

### Added

- The ` ```mermaid ` fences whose header line reads `radar-beta` draw the axes and the curves of one balance as the polygons over the axes: 3 to 12 axes, 1 to 6 curves, the closed range riding `max` over `min` with the outside values clipping to the edge and the notice, the rings riding `ticks` steps of the radius as the polygons or the plain circles, and the fixed eight colors and the six point shapes counting through the curves.
- The drawing answers the one-decimal coordinates, the `currentColor` strokes and the `レーダーチャート` / `Radar chart` `aria-label` with the title, and every fence the diagram touches rides it: the `diagram` command (the axis and the curve counts in `--json`), the diagnose check, the exports and the site.


## [0.48.0] - 2026-12-31

### Added

- `tasks --format gantt` writes the due tasks of a vault as the gantt code text: one section per note (the notes ascending by path, the tasks in the date order with the line breaking the tie), the task states riding the `active` and `done` words, the ids `t1`, `t2`, ... in the output order, and the one-day length on every bar.
- `tasks --format timeline` writes the same due tasks as the timeline code text: one period per date (the dates ascending, inside a date the note path and the line), the events carrying the state mark (`[ ]`, `[/]`, `[x]`), and the continuation lines aligned under their date.
- The due rides the closed forms the calendar counts ride (`📅 YYYY-MM-DD` or `due:: YYYY-MM-DD` naming a real calendar day), with the `[ ]`, `[/]` and `[x]` tasks drawing and the `[-]` tasks, the completion-`✅`-only ones and the tasks without a due staying out; the label carries the line's own words with the date forms off, the colons and the semicolons riding as spaces, cut at 40 characters plus one ellipsis and answering the dash when nothing is left.
- The public functions `tasks_gantt_text` and `tasks_timeline_text` answer the same bytes the standard output carries (the `text` key with the `truncated` flag of the walk), and the caps ride the renderers' own constants (100 tasks, 20 sections, 2000 days in the gantt; 10 events of one date and 50 dates in the timeline) — the rows past them stay out and the cut names itself through `truncated` and the CLI's own notices (`gantt_truncated` / `timeline_truncated`).
- A vault without due tasks answers the new closed words `gantt_none` / `timeline_none` (joining `GANTT_ERROR_WORDS` and `TIMELINE_ERROR_WORDS`, the same place the `kanban_none` and the `sankey_none` words ride), and the two texts ride the docs: the tasks shapes of `docs/vocabulary.md` and the tasks paragraph of both READMEs.

## [0.47.0] - 2026-12-31

### Added

- The ` ```mermaid ` fence draws the packet diagrams (`packet-beta`): the `title` line names the `aria-label`, the field lines run `開始-終了: "ラベル"` (or `ビット: "ラベル"` for one bit) and carry the bit fields from bit 0 without a gap or an overlap, one row carries 32 bits (the width 16 per bit, the height 44, the rows touching), a field that crosses a row boundary splits into the row fragments with the label on the first fragment only, and the bit number of every row head rides the column at the left.
- The ` ```mermaid ` fence draws the block diagrams (`block-beta`): the `columns N` line (optional, 1 to 12) fixes the grid, the blocks run left to right and a block that does not fit the remaining columns moves to the head of the next row, the `space` word reserves the room of its span without drawing, the `<br/>` of a label wraps the text, and the unit width carries the widest line of every block over its span (at least 48).
- The closed words ride the command walk: the packet errors (`missing_field`, `bad_field`, `not_contiguous`, `too_large` past the limits of 100 fields, 2048 bits and 60 characters) and the block errors (`missing_block`, `bad_block`, `bad_columns`, `bad_span`, `too_large` past the limits of 100 blocks, 12 columns and 60 characters) ride the exit code 2, and the `label_wide` notice (the field still draws) plus the arrow lines, the `block:` nesting, the shapes outside the rectangles and the lines outside the closed forms ride out with the `unsupported_syntax` notice while the rest draws. The word lists ride the module as `PACKET_ERROR_WORDS`, `PACKET_NOTICE_WORDS`, `BLOCK_ERROR_WORDS` and `BLOCK_NOTICE_WORDS`, and `diagnose --checks mermaid` and the three exports carry the two diagrams through the same engine.
- The two diagrams ride the docs: the packet and the block sections of `docs/diagrams.md`, the word lists of `docs/vocabulary.md`, and the two examples of both READMEs.

## [0.46.0] - 2026-12-30

### Added

- The ` ```mermaid ` fence draws the XY charts (`xychart-beta`): the `title` line, the `x-axis` label list (the labels may ride in quotes, the name before the list rides out with the `unsupported_syntax` notice) and the `y-axis` line (the quoted name and the `最小 --> 最大` range, each part optional) carry the chart, and the `bar` and `line` lines ride the values (each zero and past, one to six together). A chart of one kind with no pinned range rides the chart fence's own renderer, so the same data answers the same bytes the ` ```chart ` fence answers; a pinned range fixes the axis and the chart's own tick rule rides the span (the smallest 1, 2 or 5 times a power of ten that covers one fifth of it, the low end opens the walk and the high end closes it when the step does not land on it), and the values outside the range refuse.
- The bar and the line draw over one axis: the bars first (the width and the slot of the one-series bar, so the same data keeps the same bar), the lines over them at the bar centers, the fixed eight colors and the six point shapes counting through the bars and the lines together, and the legend of a chart with two series and past rides the chart's own legend walk (the unnamed series ride the names 系列 1, 系列 2, ... / `Series 1`, `Series 2`, ... following `--lang`) under the label row, so the plot edges stay where the chart without the legend puts them.
- The closed words ride the command walk: the errors (`missing_x_axis`, `missing_series`, `bad_line`, `bad_number` past the three decimals or the 10⁹ ceiling, `length_mismatch`, `bad_range`, `value_out_of_range`, `too_large` past the limits of 24 labels, 6 series and 60 characters) ride the exit code 2, and the header tail, the numeric `x-axis`, the `%%{ directive` lines, a name the code wrote over the label list and the lines outside the closed forms ride out with the `unsupported_syntax` notice while the rest draws. The word lists ride the module as `XYCHART_ERROR_WORDS`, `XYCHART_NOTICE_WORDS`, `XYCHART_LIMIT_VALUE` and `XYCHART_MAX_DECIMALS`, and `diagnose --checks mermaid` and the three exports carry the chart through the same engine.
- The tasks texts leave the CLI's private walk: `tasks_kanban_text(path, *, lang, include_hidden_dirs, max_file_bytes, max_files)` and `tasks_sankey_text(path, *, lang, include_hidden_dirs, max_file_bytes, max_files)` answer the exact string the standard output carries (the `text` key) with the `truncated` flag of the scan, and the error dicts (`kanban_none`, `sankey_none` included) ride through. The CLI writes through them, so the output keeps the bytes of the previous releases.
- The XY chart rides the docs: the XY chart section of `docs/diagrams.md`, the word lists of `docs/vocabulary.md`, and the chart example of both READMEs.

## [0.45.0] - 2026-12-30

### Added

- The ` ```mermaid ` fence draws the sankey diagrams (`sankey-beta`, the `sankey` word rides the same subset): the CSV three-field rows carry the `元,先,量` flows (the quoted field carries the commas and the doubled quote rides back as one quote), the column of one node rides the longest path of its incoming flows, the node value rides the larger of its in and out sums, and the scale carries the tallest column, so the node heights and the band widths ride the value.
- The nodes ride the fixed eight colors in the first-seen order (the ninth node and past ride the gray `#999999`), every band carries the color of its source node at the stroke opacity 0.4 with the `<title>` of `元 → 先: 量`, and the names ride right of their nodes in `currentColor`, so nothing leans on the color alone.
- The closed words ride the command walk: the errors (`sankey_none`, `bad_row`, `bad_value`, `self_link`, `cycle`, `duplicate_link`, `too_large` past the limits of 60 nodes, 200 flows, 100 characters and one value of at most 10⁹ with three decimals) ride the exit code 2, and the `%%{ directive` lines and the `---` settings fence ride out with the `unsupported_syntax` notice while the rest draws. The word lists ride the module as `SANKEY_ERROR_WORDS`, `SANKEY_NOTICE_WORDS`, `SANKEY_TASK_STATES`, `SANKEY_STATE_NAMES` and `SANKEY_COLORS`, and `diagnose --checks mermaid` and the three exports carry the diagram through the same engine.
- The `tasks` command gains `--format sankey`: the tasks of a vault ride back as the same flow code text (one `note,state,count` row per note and task state in the `未着手`/`完了`/`その他` order with the zero counts out, the note name that reads as a state name rides the `./` prefix, and the scan rides the first 60 notes with the `sankey_truncated` notice on the standard error), so the flow rides the fence of a note again; a vault without tasks refuses with `sankey_none`. The sankey rides the docs: the sankey section of `docs/diagrams.md`, the word lists of `docs/vocabulary.md`, and the flow example of both READMEs.

## [0.44.0] - 2026-12-29

### Added

- The ` ```mermaid ` fence draws the kanban boards (`kanban`): the two-level indentation carries the columns and the cards (the first column line fixes the column depth, a deeper line is the card of the newest column), the card may carry the `@{ … }` meta tail (the `assigned`, `ticket` and `priority` keys in any order, any of them left out), the priority takes the stripe of its fixed color at the left edge of the card while the priority word rides the meta line (the values join with ` / ` on the last line of the card), and every column frame takes the height of the tallest column.
- The `tasks` command gains `--format kanban`: the tasks of a vault ride back as the same board code text (the columns ride the task marks — `todo`/`doing`/`done`/`cancelled`/`other`, the empty columns stay out —, the card ids ride the output order (`t1`, `t2`, ...), the `ticket` of every card carries the note path and the line, and the card text rides the first 100 characters and the ellipsis when it ran over), so the board rides the fence of a note again; the board of more than 200 tasks carries the first 200 with the `kanban_truncated` notice on the standard error, and a vault without tasks refuses with `kanban_none`.
- The closed words of the board ride the command walk: the errors (`kanban_none`, `bad_column`, `bad_card`, `bad_meta`, `duplicate_id`, `too_large` past the limits of 12 columns, 200 cards and 100 characters) ride the exit code 2, and the `%%{ directive` lines, the `ticketBaseUrl:` lines, a key outside the closed three and the header tail ride out with the `unsupported_syntax` notice while the rest draws. The word lists ride the module as `KANBAN_ERROR_WORDS`, `KANBAN_NOTICE_WORDS`, `KANBAN_PRIORITIES`, `KANBAN_PRIORITY_COLORS`, `KANBAN_META_KEYS` and `KANBAN_COLUMN_NAMES`, and `diagnose --checks mermaid` and the three exports carry the board through the same engine.
- The kanban rides the docs: the kanban section of `docs/diagrams.md`, the word lists of `docs/vocabulary.md`, and the board example of both READMEs.

## [0.43.0] - 2026-12-28

### Added

- The `calendar` command gains `--year YYYY` (1900 through 2999, exclusive with `--month`): the dated notes of one year draw as one grid in `svg`, `md` and `json` — the columns are the weeks, the rows are the seven weekdays, and every day carries one circle whose size carries the note count (the small dot for an empty day, the radius 3 to 6 circles of the one blue for the counted days), the month names ride above the columns of their first days, the weekday names ride the left rail, and a year without dated notes draws the empty grid.
- `export-site --date-pages --calendar` lays the same year grid per year of the dated notes above the month list of `dates/index.html` (the newest year first under a `<h2>` heading), and the circle of every counted day links at that day's heading of its month page (`YYYY-MM.html#d-DD`).
- The year grid rides the docs: the year section of `docs/calendar.md`, the year grid words of `docs/vocabulary.md`, the dates index section of `docs/export-site.md`, and the year example of both READMEs.

## [0.42.0] - 2026-12-28

### Added

- The ` ```mermaid ` fence draws the git history diagrams (`gitGraph`): one lane per branch (the `main` rides the top lane, the created branches follow in creation order), the branch name rides the left edge as the chip of the branch color (the fixed eight in creation order, the ninth branch and past ride the gray `#999999`), and the commits ride the shared column of the command order with the lane line, the fork curve and the merge curve.
- The kind of a commit picks its shape, so no kind leans on the color alone: the `NORMAL` commit rides the circle, the `REVERSE` commit the circle with the cross, the `HIGHLIGHT` commit the square, and the `merge` commit the double circle; the `id` rides the text under the commit, the `tag` the small chip over it, and a commit without them rides no text (no automatic names are made).
- The closed forms ride the command walk: `commit` (the short `commit "message"` form and the free-order `id:`/`tag:`/`type:` attributes of the closed `NORMAL`/`REVERSE`/`HIGHLIGHT` set), `branch`, `checkout`/`switch` and `merge`; the `cherry-pick`/`options`/`accTitle:`/`accDescr:` lines, the `%%{ directive` lines and a header tail like `gitGraph LR:` ride out with the `unsupported_syntax` notice while the rest draws.
- The `diagram` command answers the `commits`, `branches`, `merges` and `tags` counts, the error words (`git_none`, `bad_command`, `bad_commit`, `unknown_branch`, `duplicate_branch`, `merge_self`, `too_large` past the limits of 200 commits, 20 branches and 200 characters) ride the exit code 2, and `diagnose --checks mermaid` reports the subset through the same closed kinds. The word lists ride the module as `GIT_ERROR_WORDS`, `GIT_NOTICE_WORDS`, `GIT_COMMIT_TYPES` and `GIT_UNSUPPORTED_HEADS`.
- The git history rides the docs: the git history section of `docs/diagrams.md`, the word list of `docs/vocabulary.md`, and the history example of both READMEs.

## [0.41.0] - 2026-12-27

### Added

- The `tasks` command gains `--due-month YYYY-MM`: the due of one task line reads the first `📅 YYYY-MM-DD` or `due:: YYYY-MM-DD` form (the completion `✅` and the other emoji marks ride unread), and the result counts the month's due tasks by the task kind beside `bad_due` (the due forms whose date is not a real calendar day); the task text and the date text ride no output.
- The `calendar` command gains `--tasks`: the due tasks of the month ride the grid beside the dated notes (the counts stay separate) — the svg draws one small square of `#D55E00` and the count at the bottom left of every day with due tasks, the md appends ` [T:M]` to the cell, the json gains `tasks`/`tasks_open`/`tasks_done`/`tasks_other` and `tasks_total`, and the html lists the notes with due tasks after the dated notes.
- `export-site --date-pages --calendar` gains `--calendar-tasks`: the month pages carry the same marks and the due-task note links under the day headings, and a month that carries due tasks without dated notes gains its month page.
- The task due rides the docs: the due sections of `docs/calendar.md` and `docs/export-site.md`, the task due section of `docs/vocabulary.md`, and the due mark example of both READMEs.

## [0.40.0] - 2026-12-27

### Added

- The `calendar` command draws one month of the dated notes (the frontmatter `date`, else the `YYYY-MM-DD` file name) as a seven-column grid in `svg`, `md`, `html` or `json` with `--week-start mon|sun` and `--lang ja|en|auto`; a day carries its exact note count and a mark that leans on shape, not on shade (one note draws the cell border thick, two or more notes draw one dot per note in the one blue `#0072B2`, the fifth and past ride the cap of four), the grid draws even for a month without dated notes, and the note names ride no output.
- `export-site --date-pages` gains `--calendar`: the head of every month page carries the same inline SVG grid, the day cell of a day with one note links at that note's page, the day cell of a day with two or more notes links at the same day's heading of the list (`#d-DD`), and the day headings carry the `d-DD` anchors beside their date ids.
- The calendar rides the docs: `docs/calendar.md`, the calendar section of `docs/vocabulary.md`, and the month grid example of both READMEs.

### Fixed

- The `quadrantChart` figures draw when the `x-axis`/`y-axis` lines stay out (the frame, the quadrants and the points stay, the missing end names ride no text); the charts that carry the axis lines keep their previous bytes.

## [0.39.0] - 2026-12-27

### Added

- The ` ```mermaid ` fence draws the user journeys (`journey`): the section bands stack top to bottom, the tasks of one section ride left to right under their band as the face circles of the score (the five colors ride the fixed eight from the red family `#D55E00` to the green family `#009E73`, the five mouths stay five fixed kinds, the eyes stay the two dots of `currentColor`), the people ride the small dots of their first-seen colors (the ninth person and past ride the gray) and the legend under the figure carries one dot and the name of every person (`accTitle:`/`accDescr:`, a `%%{ directive` line and a bare `section` ride out with the `unsupported_syntax` notice while the rest draws).
- The ` ```mermaid ` fence draws the quadrant charts (`quadrantChart`): the square frame of the fixed side 280 with the cross, the axis end names outside the frame, the corner names of the four quadrants (1 = top right, 2 = top left, 3 = bottom left, 4 = bottom right) and the points of the one blue `#0072B2` with the y flipped (the y of the code runs upward); a point name rides right of its dot while it stays inside the frame, then left of it, and the right side stays when neither side carries it (`classDef`/`class`/`style`/`accTitle:`/`accDescr:`, the `::` style suffix of a point and a `%%{ directive` line ride out with the `unsupported_syntax` notice while the rest draws).
- The `diagram` command answers the `sections`/`tasks`/`actors` counts of a journey and the `points`/`quadrants` counts of a quadrant chart, the error words of both (`journey_none`, `bad_task`, `bad_score`, `chart_none`, `bad_axis`, `bad_point`, `point_out_of_range`, `too_large` past the limits of 200 tasks, 50 people and 200 characters) ride the exit code 2, and `diagnose --checks mermaid` reports the two subsets through the same closed kinds. The word lists ride the module as `JOURNEY_ERROR_WORDS`, `JOURNEY_NOTICE_WORDS`, `JOURNEY_SCORE_COLORS`, `QUADRANT_ERROR_WORDS` and `QUADRANT_NOTICE_WORDS`.
- The two subsets ride the docs: the user journey and the quadrant chart sections of `docs/diagrams.md`, the closed word list of `docs/vocabulary.md`, and the example figures of both READMEs.

## [0.38.0] - 2026-12-26

### Added

- The `export-site` site becomes a site to walk through: `--backlinks` switches the backlinks nav of every page to the richer section (the heading word follows `--lang`, `このノートを指しているノート` in Japanese and `Notes that link here` in English, the sources ride in the sitemap order, and the embed sources count like the `index` backlinks do), `--local-graph [--depth N]` (1–3, the default 1) appends one `<nav class="local-graph">` under the backlinks nav with the neighborhood figure of the page (the `graph --focus` build with `--theme currentcolor --mark-orphans`, every node wrapped in the link of its page and the center on the thick border; a page whose neighborhood is the center alone carries no section), and `--graph-page` writes the whole-site `graph.html` the same way and lists it at the head of the sitemap (a vault without notes writes no `graph.html` and answers the `graph_empty` notice while the export itself succeeds).
- `--graph-color tag|folder|none` (the default `none`) colors the whole-site figure and the neighborhood figures the way `graph --color-by` does (the fixed eight colors on the ascending values, the legend under the figure). The word without `--graph-page` and `--local-graph`, `--depth` without `--local-graph`, a depth outside 1–3 or an unknown word refuses with `invalid_option` (the exit code 2, nothing written), and the notice word rides the module as the closed `EXPORT_SITE_NOTICE_WORDS` (the self-check carries the completeness count).
- The selection narrows the figures: only the exported pages draw, and the backlinks and the figures read the links inside that set (the links to the other notes stay as they were). A note named `graph.md` (or an attachment `graph.html`) collides with the whole-site page the way `sitemap.md` collides with the sitemap.

### Changed

- The dot output of `graph --color-by` writes `style=filled` on the colored nodes, so Graphviz paints the `fillcolor`; the uncolored nodes and every run without `--color-by` keep the 0.37.0 bytes.

## [0.37.0] - 2026-12-26

### Added

- The `graph` command narrows the drawn graph: `--focus NOTE` with `--depth N` (1–5) draws the notes within N steps of one note with the links counted in both directions and the center on a thicker border, `--search NAME` and the repeatable `--where PRED` keep the notes a saved search or a `find` condition matches with an edge only when both ends stay, and a focus that names no note (`focus_not_found`) or a filter that keeps no note (`graph_empty`) refuses with the exit code 2 and writes nothing.
- `--color-by tag|folder|none` colors the notes by the ascending values with the fixed eight colors (from the ninth value on, the last color), draws the legend under the svg figure (from nine values on, the first eight and one `others` row), and carries the assignment as `groups` (`key`, `color`, `count`) in the JSON, `fillcolor` in dot and one `style` line per colored node in mermaid.
- `--theme currentcolor` draws the svg with the text, borders, lines and arrowheads in `currentColor`, the uncolored shapes hollow and no background rectangle (the fixed theme keeps the previous bytes), and `--mark-orphans` draws the border of every note without an edge as a dashed line; both words shape the svg figure of the links view alone.
- The closed words ride the module as `GRAPH_ERROR_WORDS`, `GRAPH_COLOR_KEYS`, `GRAPH_THEMES` and `GRAPH_FOCUS_DEPTH_MAX` (the docs name them in `docs/graph.md` and `docs/vocabulary.md`, and the example figure of the focused, colored neighborhood joins both READMEs).

## [0.36.0] - 2026-12-26

### Added

- The ` ```mermaid ` fence draws the class diagrams (`classDiagram`): the three-band boxes carry the stereotype, the name and the members (the `+` `-` `#` `~` marks ride the text, the parentheses move the member into the methods band, and the one-line `Name : member` form adds a member to a class), the closed eight relation tokens draw the relation lines with one arrowhead marker per relation kind (`<|--` and `..|>` the hollow triangle, `*--` the filled diamond, `o--` the hollow diamond, `-->` and `..>` the open arrowheads, `--` and `..` the plain solid and dotted lines), the quoted multiplicities draw beside the line ends, and the marked side of the inheritance, the realization, the composition and the aggregation sits one layer above its partner while the other relations run left to right (`note`, `namespace`, `direction`, `click`, `cssClass`, `title` and the generics tilde ride out with the `unsupported_syntax` notice while the rest draws).
- The `diagram` command answers the `classes` and the `relations` counts of a class diagram, the class error words (`class_none`, `bad_relation`, `bad_member`, `too_large`) ride the exit code 2, and `diagnose --checks mermaid` reports the class findings through the same closed kinds.
- The arrowhead markers of the figures keep their per-document numbering when one figure carries several markers (a class diagram takes one number per relation kind its lines use).
- The class subset rides the docs: the class diagram section of `docs/diagrams.md`, the closed word list of `docs/vocabulary.md`, and the example figure of both READMEs.

## [0.35.0] - 2026-12-25

### Added

- The `canvas` command draws one `.canvas` file (JSON Canvas 1.0) as a deterministic inline SVG: the nodes are drawn exactly where the file places them (`text` with the written lines, `file` with the name without the `.md`, `link` with the `url` text), the groups ride first with their dashed rectangles and labels, and every edge rides one cubic curve between the midpoints of its sides with the fixed offset, the labeled middle and one arrowhead marker per head color (`canvases` lists the canvases of a vault with their counts and statuses, and both commands carry the closed error and notice words with the node or edge position instead of a line number).
- The three exports carry the canvas figures with `--diagrams`: a note paragraph that carries nothing but one `![[x.canvas]]` embed renders as a `<figure class="diagram">` with the inline SVG and the fixed notice line (a canvas whose render carries an error word keeps the plain embed link form, a `[[x.canvas]]` link stays a link, and without `--diagrams` every export answers the same bytes as before).
- `diagnose --checks canvas` observes the `.canvas` files of the vault: one `canvas_invalid` per canvas that does not read or whose parse stops on an error word and one `canvas_file_missing` per `file` node that no vault file matches (the finding name carries the word or the node id).
- `render_canvas(text, *, vault=None, lang="ja")` and `list_canvases(vault)` carry the library forms, and the word lists ride the module as `CANVAS_ERROR_WORDS`, `CANVAS_NOTICE_WORDS` and `CANVAS_FINDING_KINDS`.

## [0.34.0] - 2026-12-25

### Added

- The mermaid fence draws the sequence diagrams (`sequenceDiagram`) as a deterministic inline SVG: the participant boxes (`participant`, `actor`, the display names after `as`), the dotted lifelines and the messages of the four arrow forms (`->>`, `-->>`, `->`, `-->`), with the text of a message that does not fit widening the interval between its lifelines and the closed words for the lines outside the subset (an arrow outside the four draws as the solid arrowhead form).
- The mermaid fence draws the mind maps (`mindmap`) through the indentation tree (the root on the left, the leaves 60 apart, the parents at the mean of their children; the bracket shapes ride out with a notice and the box draws plain) and the timelines (`timeline`) as one column per period with the event boxes under it, the axis behind the boxes and the section bands above them.
- The math conversion draws the equation environments: `align`, `align*`, `flalign`, `flalign*`, `eqnarray` and `eqnarray*` ride the `aligned` table, `equation` and `equation*` the body as one expression, `multline`, `multline*` and `gather*` the `gather` table, `Vmatrix` the `vmatrix` form with the double bars and `smallmatrix` the plain `matrix` table (`alignat`, `alignat*`, `subequations`, `displaymath`, `math` and `CD` stay outside).
- `diagram` answers the `participants`/`messages` counts of the sequence diagrams, the `nodes`/`depth` counts of the mind maps and the `sections`/`periods`/`events` counts of the timelines, `diagnose --checks mermaid` observes the new closed words under the same finding kinds, and `render_mermaid` accepts all three subsets.

### Changed

- `sequenceDiagram`, `mindmap` and `timeline` draw now and no longer answer `unsupported_diagram_type`.

## [0.33.0] - 2026-12-24

### Added

- The named views of a vault live in `.sieve-notes/views.json`: one table per name, with the columns from the closed list (`name`, `path`, `tags`, `links_out`, `links_in` and `property:KEY`), the conditions (a saved search of `searches.json` and/or the `find --where` predicates, AND; neither means every note) and one optional sort.
- `views` lists the views (`--counts` adds the row count every view builds in the current vault) and `view-run` builds one table (the heading line and one line per row, the cells tab-separated; the JSON carries `columns` with the labels and `rows` with `path` and `cells`; the rows cap at 5000 with `truncated: true` in `totals`). The sort compares the numbers by value and the texts by the folded order, keeps the empty cells last for both orders and the ties by path ascending.
- `view-export` writes the table as one new csv (UTF-8 with BOM), md (`| a | b |` with `\|` for a cell pipe) or html (one self-contained `<table>`, the texts escaped) file outside the vault (`output_exists` and `output_inside_vault` refuse the `--out` path; the write is all or nothing).
- `view-save`, `view-remove` and `view-rename` edit the definition file (a dry run by default; `--execute` writes the canonical form through a temporary file, and a name that folds to an existing view replaces it in place).
- `diagnose --views` reports the `view_invalid` and `view_empty` findings of the saved views.

## [0.32.0] - 2026-12-24

### Added

- The named searches of a vault live in `.sieve-notes/searches.json`: `searches` lists them (`--counts` adds the note count every search matches in the current vault) and `search-run` runs one with the `find` output shape.
- `search-save`, `search-remove` and `search-rename` edit the definition file (a dry run by default; `--execute` writes the canonical form through a temporary file, and a name that folds to an existing search replaces it in place).
- `find` and `props-apply` ride a saved search with `--search NAME` (AND with the `--where` predicates).
- `diagnose --searches` reports the `search_invalid` and `search_empty` findings of the saved searches.

## [0.31.0] - 2026-12-23

### Added

- The mermaid fence draws the gantt charts (`gantt`) as a deterministic inline SVG: the closed task notation (the tags `done`, `active` and `crit`, the ids, the `after` starts, the `Nd` and `Nw` lengths, the end dates the bars run to but keep out), the day width from the whole period with the ticks 7, 14, 28 or 56 days apart, the section colors of the fixed eight-color cycle, and the closed words for the lines outside the subset (a tag outside the three rides the `unsupported_tag` notice and the task draws as the plain task).
- The mermaid fence draws the ER diagrams (`erDiagram`) through the same layered placement as the flowcharts: the entity boxes with the name header and the attribute table (the type, the name and the PK/FK/UK keys), the relation lines with the crow's foot ends of the eight cardinality pairs, the dotted `..` lines and the `direction TB|TD|LR|RL|BT` axis.
- `diagram` answers the `sections`/`tasks` counts of the gantt charts and the `entities`/`relations` counts of the ER diagrams, `diagnose --checks mermaid` observes the new words under the same finding kinds, and `render_mermaid` accepts both subsets.

### Changed

- `gantt` and `erDiagram` draw now and no longer answer `unsupported_diagram_type`.

## [0.30.0] - 2026-12-23

### Added

- The ` ```chart ` fence draws the bar, the line and the pie charts as a deterministic inline SVG in its own closed notation: the `type`, `title`, `unit`, `labels`, `values` and `series` keys, the 1-2-5 ticks, the fixed eight-color cycle with the point shapes, the legend of the multi-series lines and the pie shares, and the closed words for the lines outside the notation (`unsupported_key` and `duplicate_key` ride with a notice).
- The mermaid fence draws the state diagrams (`stateDiagram`, `stateDiagram-v2`) through the same layered placement as the flowcharts (the rounded state boxes, one start and one end circle, the composites flattened with a notice) and the pie charts (`pie`) through the chart pie renderer.
- `diagram` counts the mermaid and the chart fences of one note together and answers the `series`/`points` counts of the charts and the pies, `diagnose --checks chart` reports the `chart_syntax_error` and `chart_unsupported` findings, the library grows `render_chart` and `find_chart_blocks`, and `render_mermaid` accepts the state diagrams and the pie charts.

### Changed

- `stateDiagram`, `stateDiagram-v2` and `pie` draw now and no longer answer `unsupported_diagram_type`.

### Fixed

- A diagram without any node and an edge whose run crosses a band one full-width box carries stopped the render with an internal error; the empty canvas draws and the run takes the straight line between the two centers now.

## [0.29.0] - 2026-12-23

### Added

- The math conversion (`latex_to_mathml`, `--math mathml`) covers the wider closed command set: the relation and arrow symbols, the floor, ceiling and angle fences, the font commands drawn from the fixed Unicode tables (`\mathit`, `\mathsf`, `\mathtt`, `\boldsymbol`, `\mathcal`, `\mathscr`, `\mathfrak`), the accents and lines, the structures (`\binom` and `{n \choose k}`, `\dfrac`/`\tfrac`, the infix fractions, `\overset`/`\underset`, the brace groups, `\xrightarrow`, `\substack` and the rest), the `array`, `split`, `gather` and `Bmatrix` environments, the equation tag, and the `\newcommand`/`\renewcommand` definitions of one formula (a body that expands itself stops with the `macro_recursion` reason).
- A formula the conversion cannot render names the command or the environment: `latex_to_mathml` returns `command` alongside the reason, and `diagnose --checks math` adds one `math_not_rendered` finding per unrendered expression with the note, the note line, the reason and the command (the body of the expression is not reported).
- `latex_to_unicode(latex)` turns a simple expression into the Unicode text for the surfaces without MathML (Greek letters, symbols, super/subscripts, `\sqrt{..}`, one-character fractions); the whole expression converts or nothing does.

### Fixed

- The diagram figures of the exports carry the per-document marker id (`arrow-1`, `arrow-2`, ... in document order), so a document with several diagrams passes the EPUB validation with zero findings; the standalone SVG of `diagram` keeps the plain `arrow` id.
- The `diagram` command with `--json` and `-o` writes the SVG file and prints the JSON summary; an existing destination still refuses with exit code 2.

## [0.28.0] - 2026-12-22

### Added

- `diagram` renders one mermaid block to a deterministic inline SVG: the closed flowchart subset (the five node shapes, the six link forms with their labels, the chains, the `&` groups, the `%%` comments and the `;` separators) draws through a layered placement (the back edges run reversed, the barycenter orders the layers, the cross-layer links cross the bands at free channels), the fixed width table sizes the boxes (8 per halfwidth character, 14 per fullwidth character), and the SVG carries the fixed classes (`node`, `edge`, `edge-label`), `currentColor`, no script and one-decimal coordinates. The forms outside the subset carry the closed words: seven error words stop the render, eight notice words skip one line (or draw the plainer form) and the render continues.
- `export-html`, `export-site` and `export-epub` take `--diagrams`: a mermaid fence the subset can draw becomes a `<figure class="diagram">` with the inline SVG (and one fixed line under it when notices rode along, in Japanese or English), and a fence an error word stops keeps the plain code form byte for byte. The book export declares the `svg` property of every chapter that carries a figure, and a book with figures passes the EPUB validation with zero findings.
- `diagnose --checks mermaid` reports the mermaid findings of a vault: one `mermaid_syntax_error` per error word and one `mermaid_unsupported` per notice, each with the note and the note line of the code line (the counts and the rows ride the report only when the check runs).
- The library API grows `render_mermaid(text, lang)` (the SVG, the notices, the errors and the counts) and `find_mermaid_blocks(note_text)` (the index, the fence lines and the body of every mermaid block), and `--self-check` verifies the diagram vocabulary (Japanese and English), the deterministic bytes and the export switch.
- The notation table, the words and the export rules live in `docs/diagrams.md`.

## [0.27.0] - 2026-12-22

### Added

- `props` reads the properties region of a note (the leading `---` YAML or `+++` TOML block) and reports every key with a closed type list and the editable flag; `--values` adds the value texts.
- `props-inventory` aggregates the keys of a vault: the note count per key, the found types, the top values, the spelling variants of the key names and, on every row and every value row, the paths of the notes (the text shows them with `--notes`).
- `props-apply` plans property edits per note and executes them under byte rules: only the lines of the touched keys change, the comment of a touched line and the body stay verbatim, the note encoding and line endings survive, and the execution is undoable with `undo`.
- `find` filters by property: `--property KEY` keeps the notes that carry the key, `--property KEY=VALUE` the notes whose scalar value matches or whose list carries the value (repeats and `--where` are AND).
- `diagnose --properties` reports the property findings of a definition file at `.sieve-notes/properties.json` (a missing required key, a wrong type, a value outside the allowed ones and a variant spelling); the findings observe only, and `tags` reports the spelling variants of the tag names as `tag_variants` with the counts and the notes of each group.

## [0.26.2] - 2026-12-20

### Fixed

- In the epub export, a link to an attachment keeps the unresolved display again, an image included; an embed of an image keeps displaying the copied file.
- A book whose note links a PDF and an image passes the EPUB validation with zero findings.
- The EPUB document names the display every attachment link keeps and the images the book copies (the ones an embed or a link references).

## [0.26.1] - 2026-12-19

### Fixed

- In the epub export, a link to an attachment the book does not carry (a PDF, an audio or a video file) keeps the unresolved display again; a link to an image keeps riding the copied file.
- A book whose note links such an attachment passes the EPUB validation with zero findings.
- The EPUB document names the attachments the book copies (the images an embed or a link references) and the display the other attachments keep.

## [0.26.0] - 2026-12-19

### Added

- `docs/notation.md` lists 105 rendered forms now (front matter, the
  blocks inside list items and callouts, the callout type list, the
  math escapes, the table cells, and the footnote forms ride the same
  fixture set).

### Changed

- A block reference displays `note > ^id`, a name-only link picks the
  shortest vault path, and a link to an attachment or to a nested
  heading resolves (the attachment file rides the export).
- A note embed with an alias transcludes the target, the alias
  renders its `==…==` pairs, and the indented block after a list
  item or a footnote definition rides the same element.
- A callout without a title names its type, a callout renders the
  list and the code block it carries, and currency dollar amounts
  stay text.

### Fixed

- The code form rows of `docs/notation.md` carry the fence runs again
  (the rendered page shows the written form).

## [0.25.0] - 2026-12-19

### Added

- `docs/notation.md` lists the notation forms the exports render (one
  minimal input per form, generated by `tools/notation_table.py` from
  the notation fixtures).

### Changed

- The default exports render the notations the Obsidian help
  documents: a note embed transcludes the target (the `keep` form
  stays available), the footnotes render (the named and the inline
  ones), a heading link displays `note > heading`, and a task with any
  mark inside the brackets reads as complete.
- A PDF embed renders the viewer element, an audio or video embed
  renders the player element, a nested callout renders as a callout
  box, and the inline `$$...$$` math keeps both delimiters.
- A paragraph line that ends with two blanks or one backslash breaks
  before the next line.

## [0.24.1] - 2026-12-15

### Fixed

- The internal `href` and `src` values percent-encode, per path segment, the characters a URL cannot carry (the blank, the control characters and the marks `%`, `#`, `?`, `"`, `<`, `>`, `\`, `^`, `{`, `|`, `}` plus the backslash and the backtick) in every export: the site pages, the sitemap, the backlinks and the tag/date pages, the slides, the single note, and the book's chapters, manifest and nav. `/` stays the separator, the non-ASCII names stay as written, and a `%` that already opens a two-digit hexadecimal escape is kept.
- The zip entry names inside the book keep the written names (the entry names are not URLs).
- A vault whose file names carry blanks writes valid URLs (a written `my%20note.md` keeps its form), and its book passes the EPUB validation.

## [0.24.0] - 2026-12-14

### Fixed

- A markdown link or image takes a `title` attribute (`[link](https://example.org "ti tle")`), and an angle destination like `<a b.md>` keeps its blanks (`docs/export-html.md`).
- Lists split on a change of the marker kind (the bullet markers `-`, `*` and `+`; the `1.` and the `1)` numbers) and an ordered list opens with `start` when the first number is not 1 (`<ol start="3">`).
- The paragraph right above turns into a Setext heading (`=====` is level 1, `-----` is level 2; a `---` after a blank stays a horizontal rule), and the closing `#` run of a heading goes away (`## C#` keeps its `C#`).
- A `>` line that carries a second `>` renders as a nested blockquote (also inside callouts), a `\|` in a table row renders as a single `|` without splitting the cell, and a backslash before an ASCII punctuation mark keeps only the punctuation (code spans, fences and math keep their backslashes).
- An image embed takes a size (`![[figures/c.png|200]]`, `|200x100`), and a run of lines indented with four spaces or a tab after a blank renders as `<pre><code>` (a list continuation keeps the paragraph form).

## [0.23.0] - 2026-12-14

### Added

- The HTML exports take `margin` (CLI `--margin narrow|normal|wide`; the constant `EXPORT_MARGIN`): when a value is given, one `@page{margin:Xmm}` rule (`narrow` is 10mm, `normal` 18mm, `wide` 25mm) rides the very end of the page's `<style>` element, behind the sheet rule (`@page{size:A4}` first, then the margin rule; the `print` theme's own margin rule stays and the later rule wins), and `export_slides` / `export_epub` refuse the value with `invalid_arguments`.
- `export_epub` writes a cover page when `cover` is given: `OEBPS/cover.xhtml` carries the cover image only (`max-width:100%`, `max-height:100vh`), rides the manifest as `cover-page`, opens the spine before every chapter, and the nav's landmarks carry one `cover` landmark (the return value's `cover` gains `page`, always true).
- `export_epub` takes `publisher` and `rights` (CLI `--publisher TEXT` / `--rights TEXT`; non-empty, the surrounding spaces are stripped): the metadata gains `dc:publisher` and `dc:rights` in the DC order (`dc:identifier`, `dc:title`, `dc:creator`, `dc:publisher`, `dc:description`, `dc:rights`, `dc:language`, `dcterms:modified`).
- The highlight list gains `rust` (`rs`), `go`, `java` and `c` (`h`; fourteen languages; the token classes and the colors stay).

## [0.22.0] - 2026-12-13

### Added

- The HTML exports take `paper` and `orientation` (CLI `--paper` / `--orientation`; the constants `EXPORT_PAPER`, `EXPORT_ORIENTATION`): when a value is given, the export appends one `@page` rule at the very end of the page's `<style>` element (`@page{size:A4 landscape}` with both values; the print margins stay, and `export_slides` / `export_epub` refuse the values with `invalid_arguments`).
- `export_epub` takes `author`, `description` and `cover` (CLI `--author` / `--description` / `--cover`): the book metadata gains `dc:creator` and `dc:description`, and one image of the vault (`png`, `jpg`, `jpeg`, `gif`) rides the book as `OEBPS/cover.EXT` with the `cover-image` manifest property (the return value carries `cover` (`path`, `bytes`)).
- The highlight list gains `typescript` (`ts`), `sql`, `html` (`xml`, `svg`) and `toml` (ten languages; the token classes and the colors stay).

## [0.21.0] - 2026-12-13

### Fixed

- A paragraph whose line begins with `<` now renders like every other paragraph (`export_html`, `export_vault`, `export_slides`, `export_epub`): the `<p>` fences, the inline formatting (bold, italic, code, markdown links, the automatic links; an angle URL `<https://example.org>` becomes its link), and the `<` characters stay escaped as text, so raw HTML is never interpreted (`<div>生</div>` renders `<p>&lt;div&gt;生&lt;/div&gt;</p>`). The observation tools keep their values, and the notes without such a paragraph keep the 0.20.0 bytes.

### Added

- The four exports accept `highlight='none'|'syntax'` (CLI `--highlight none|syntax`; the constant `EXPORT_HIGHLIGHT`; an invalid value is `invalid_arguments`). With `syntax`, a fenced code block whose first info word names a language of the `HIGHLIGHT_LANGUAGES` list (`python` (`py`), `json`, `javascript` (`js`), `shell` (`sh`, `bash`, `zsh`), `yaml` (`yml`), `css`; case-insensitive) wraps its tokens in `<span>` forms of the fixed classes `.tok-k`, `.tok-s`, `.tok-c` and `.tok-n` (a regular expression scan, nothing runs; stripping the tags and decoding the entities gives the original code back with every space, newline and symbol unchanged), a language outside the list and a block without a language stay unhighlighted, and the inline code and the text outside the fenced blocks are never touched.
- In the `syntax` mode the token colors ride the `<style>` element right after the theme override, with one fixed string per theme (`print` adds the bold keyword and the italic comment; `export_epub` carries the default colors in the book's stylesheet; `none` keeps the 0.20.0 style bytes), and the return value carries `highlight` (`blocks`, `languages` (the canonical names, ascending, the languages that came up only), `plain`; `export_vault` and `export_epub` sum over the selected notes and chapters, `export_slides` over the slides, the `embeds='expand'` expansions included; `none` carries no key). `docs/highlight.md` documents the languages, the tokens and the colors.

## [0.20.0] - 2026-12-13

### Added

- The block markers `^id` (a `^ID` after one or more spaces at the end of a paragraph, a list item, a quote or a heading) carry away in every export (`export_html`, `export_vault`, `export_slides`, `export_epub`), the paragraph, the list item and the quote carry the `id="blk-ID"` anchor (the first occurrence of an ID only; the headings keep their own heading id and take no `blk-` id), and a resolved `[[note#^id]]` inside the export becomes a link to `note.html#blk-ID` (`fragment_missing` stays without a link, as before). The fragments an `embeds='expand'` expansion inlines lose their markers the same way and their anchors carry the `embed-N-` prefix. The code, the math, a `^` that does not end the line and the observation tools (`index_vault`, `diagnose_vault`) stay as they are, and the notes without the markers keep the 0.19.1 bytes.
- The automatic links: an angle URL with the `http`, `https` or `mailto` scheme (`<https://example.org>`) becomes `<a href="URL">URL</a>` without the angle brackets, and a bare `http://` or `https://` URL in the prose becomes the same link (the URL ends at `<`, `>`, `"`, a whitespace or a non-ASCII character, and a trailing `.` `,` `;` `:` `!` `?` `)` `]` stays outside). The URLs inside markdown links, code spans and existing links stay untouched, and no other scheme (a `javascript:` URL keeps the escaped text) ever becomes a link.
- The foldable callouts: a callout whose heading line carries the fold mark (`> [!type]- title` closed, `> [!type]+ title` open) becomes `<details class="callout" data-type="type">` (with the `open` attribute for `+`) with the title in `<summary class="callout-title">`, on every export (the EPUB chapters stay valid XHTML). The plain callouts keep the `<div class="callout" data-type="type">` form, and the fixed `details.callout` CSS rule rides only the output of the notes that carry a foldable callout.

## [0.19.1] - 2026-12-12

### Fixed

- In the `footnotes='render'` mode, a `[^id]: text` line that follows a footnote definition directly now starts a new footnote: 0.19.0 folded the adjacent definitions into the first footnote's body and counted the later markers as undefined. The indented lines keep riding the previous definition, the blank-separated definitions render exactly as before, `export_html`, `export_vault`, `export_slides` and `export_epub` draw the same two footnotes, and the fenced code, math and comment lines stay untouched. The `raw` mode and the notes without footnotes keep the 0.19.0 bytes.
- `latex_to_mathml` renders the brace commands `\{ \} \lbrace \rbrace` (the set-comprehension braces), each one as a non-stretching `<mo>` fence the literal `(`/`[` characters already carry. The expressions the 0.19.0 release rendered keep their MathML bytes.

## [0.19.0] - 2026-12-12

### Fixed

- Every export (`export_html`, `export_vault`, `export_slides`, `export_epub`) hides an inline `%%…%%` comment: the pair and its content render away, the surrounding spaces stay as written, and the pairs inside code spans, code blocks and inline math stay (`export_slides` no longer cuts a pair inside code or a line after a lone `%%`). The notes without `%%` keep the 0.18.0 output bytes, and the observation tools keep reading the comments they always read.

### Added

- The four exports accept `footnotes='raw'|'render'` (CLI `--footnotes`; the constant `EXPORT_FOOTNOTES`; an invalid value is `invalid_arguments`). With `render`, a `[^id]` reference becomes `<sup class="fnref"><a id="fnref-ID" href="#fn-ID">N</a></sup>` (the numbers ride the first-reference order; a re-reference shares the number without its own `id`), a `[^id]: text` definition (the indented lines after it belong to the same footnote) leaves the body and gathers into one `<section class="footnotes">` at the end of the document in number order with the inline formatting rendered and the back arrow; a reference without a definition stays as written, a definition without a reference is not output, and the markers inside code and math stay. `export_slides` gathers at the end of the referencing slide with per-slide numbers. The return value carries `footnotes` (`rendered`, `undefined`, `unused`; `export_vault` and `export_epub` sum over the pages and chapters) and the exports append one fixed footnote CSS rule right after the theme override, only in the render mode. `docs/footnotes.md` documents the rules.
- `export_html` returns `embeds` with the same keys and the same counting as `export_vault` (`attached` and `unresolved` in every mode; `expanded`, `cycle`, `depth_limit` and `fragment_missing` with `embeds='expand'`).
- `latex_to_mathml` renders the logic and the set notations `\land \lor \neg \implies \iff \setminus \mid \supseteq \emptyset \operatorname{...}` and the control space `\ ` (with the same family `\wedge \vee \lnot \varnothing`): the logic and the set symbols ride `<mo>`, `\operatorname{...}` is an upright `<mi mathvariant="normal">` like the function names, and the control space is an `mspace`. The older expressions keep their MathML bytes.

## [0.18.0] - 2026-12-11

### Added

- `export_html`, `export_vault` and `export_slides` accept `theme='dark'|'print'` (CLI `--theme`): one fixed override string is appended right after the base CSS in the same `<style>` element (the slide rules follow the override, and `print` keeps the slides' own `@page` rule); the sitemap, the tag pages, the date pages and the speaker-notes file carry the same theme, and `export_epub` takes no theme (`invalid_arguments`). `docs/themes.md` documents the three themes and their override strings.
- `export_slides` accepts `speaker_notes='hide'|'split'` (CLI `--speaker-notes`): a `[!speaker]` callout that stands directly in a slide is removed from the slides (`hide`), and `split` also writes `NAME.notes.html` with one `<section class="slide-notes">` per slide that carries notes; the return value gains `speaker_notes` (`slides_with_notes`, `notes`) and, with `split`, `notes_path` and `notes_sha256`, and the `on_exists` check and the `alias` suffix cover both files.
- `export_vault` accepts `date_pages=True` (CLI `--date-pages`): a `dates/index.html` and one `dates/YYYY-MM.html` page per month for the dated selected notes (the frontmatter `date` first, else a `YYYY-MM-DD` file stem; a date that is not a real calendar day is no date), a date nav on every dated note page (date, tags, backlinks in this order), a sitemap link to the date index, and a `date_pages` count in the return value.

## [0.17.1] - 2026-12-10

### Fixed

- `embeds='expand'`: the heading ids inside an expanded body carry an `embed-N-` prefix (`N` is the expansion order within the page, a nested parent before its children), so an expanded page has no duplicate ids; the ids outside expansions are unchanged.
- `embeds='expand'`: an embed that is not expanded (a cycle, a depth excess, a missing fragment, an image or another attachment, an embed with an alias) keeps the same `<p>`-wrapped form as `keep`; only the expanded embeds become `<div class="embed-note">`.

## [0.17.0] - 2026-12-10

### Added

- The `embeds='expand'`, the export `math` summary and `docs/math.md` that the 0.14.1 and 0.15.0 sections described are included in 0.17.0: `export_html` and `export_vault` take `embeds='expand'` (CLI `--embeds expand`) to inline an embedded note (`![[note]]`, `![[note#heading]]`, `![[note#^block]]`) as `<div class="embed-note">` (nested embeds expand up to depth 3; cycles, deeper embeds and missing fragments keep the span form), the `embeds` return value gains `expanded`, `cycle`, `depth_limit` and `fragment_missing`, and `export_html`, `export_vault` and `export_slides` return a `math` summary with `math='mathml'`.
- `export_epub` and the `export-epub` CLI command export a selection of notes as an EPUB 3 book: one XHTML chapter per note (the void elements closed, the boolean attributes valued, the links pointing at `.xhtml` pages, no backlinks nav), a `nav.xhtml` toc, a `content.opf` with a fixed modified date and a deterministic UUID, the referenced images, and the fixed minimal CSS. Every zip entry is stored uncompressed with a fixed timestamp, so the same input produces byte-identical output on any OS. `docs/export-epub.md` documents the composition and the refusals.
- `export_vault` accepts `tag_pages=True` (CLI `--tag-pages`): a `tags/index.html` and one `tags/NAME.html` page per tag of the selected notes (the same tag reading as `tags`), a tag nav on every tagged note page, a sitemap link to the tag index, and a `tag_pages` count in the return value. `docs/export-site.md` documents the pages, and `docs/export-slides.md` ships with this version.

## [0.16.0] - 2026-12-10

### Added

- `index`, `diagnose`, `graph`, `pack`, `export-html`, `export-site` and `export-slides` accept `aliases=True` (CLI `--aliases`): a `[[name]]` link that no file name matches falls back to the frontmatter `aliases` values (the `[a, b]` list, the `- name` block list and the single name; quotes are stripped), one owner resolves the link and two or more give `ambiguous`, and the `index` totals gain `alias_resolved` while the option is on. `docs/aliases.md` documents the rules.
- `diagnose --checks attachments` adds the `unreferenced_attachment` finding: one per attachment that no note references (the same judgment as `attachments`, a reference inside a `%%...%%` comment included).
- `diagnose --checks duplicates` adds the `duplicate_note_content` finding: one per group of readable notes whose body content is equal (the SHA-256 of the stripped body is the `name`, the members are in `paths`). Check values can be comma-joined or repeated. `docs/diagnose-checks.md` documents both findings.

## [0.15.0] - 2026-12-09

### Added

- `export_html` and `export_vault` accept `embeds='expand'` (CLI `--embeds expand`) to inline the body of an embedded note (`![[note]]`, `![[note#heading]]`, `![[note#^block]]`) into the HTML, wrapped in `<div class="embed-note">`. Nested embeds expand up to depth 3; cycles and depth excess keep the `<span class="embed">` form. The `embeds` return value gains `expanded`, `cycle`, `depth_limit` and `fragment_missing` counts.
- `export_html`, `export_vault` and `export_slides` return a `math` summary when `math='mathml'` is used (`rendered`, `not_rendered`, `reasons`). `docs/math.md` documents the supported notation and the four reason words.

### Fixed

- Image embeds `![[fig.png|300]]` now produce `<img src="..." alt="fig.png" width="300">` instead of leaving the `|300` in the alt text. The alt text defaults to the file name (not the full path). `![alt|300](path)` markdown images follow the same rule.
- `export_slides` CSS: `body` margin and max-width are zeroed (screen and print), so the first slide starts at the top edge and a 3-slide deck prints as 3 pages.

## [0.14.1] - 2026-12-09

### Fixed

- `export_html`, `export_vault` and `export_slides` now accept the `math` argument (`"raw"` or `"mathml"`) and the CLI `--math` flag, as the 0.14.0 changelog described. `export_html` and `export_vault` also accept `toc=True` (CLI `--toc`) for a table of contents; `export_slides` refuses `toc` with `invalid_arguments`.
- `docs/math.md` is now shipped (the 0.14.0 changelog mentioned it but the file was missing).
- `export_slides` CSS: the `body` margin and max-width are now zeroed in both screen and print media, so the first slide starts at the top edge and a 3-slide deck prints as exactly 3 pages.

## [0.14.0] - 2026-12-09

### Added

- `latex_to_mathml` converts a LaTeX math expression to MathML (standard library only, deterministic). The closed notation set covers letters, numbers, operators, Greek letters, symbols, function names, big operators, fractions, roots, subscripts/superscripts, fences, font variants, text, accents, spaces and environments. Unsupported input returns `not_rendered` with one of four reason words. `export_html`, `export_vault` and `export_slides` accept `math='mathml'` (CLI `--math mathml`) to replace rendered `$...$` and `$$...$$` with `<math>` elements; unrendered expressions keep the raw form. The original LaTeX is preserved in an `<annotation>` inside the MathML.
- `export_html` and `export_vault` accept `toc=True` (CLI `--toc`) to insert a table of contents (`<nav class="toc">`) after the first heading. Entries with 2+ items only, nested for deeper headings. `export_slides` refuses `toc` with `invalid_arguments`.
- `docs/math.md` documents the supported notation, the four reason words and the annotation.

### Fixed

- `export_slides` CSS: `.slide` is now `position:relative` and `.slide-no` is `position:absolute` (the number stays in its own slide); `scroll-snap-type` moved to `html` (the scroll container); the last slide no longer creates a blank print page (`break-after:auto`).

## [0.13.0] - 2026-12-09

### Added

- `export_slides` and the `export-slides` CLI command render one note as a slide deck in a single self-contained HTML file. The body (frontmatter and comments stripped) is split by `hr` (the default), `h1` or `h2`; each slide is a `<section class="slide">` with a slide number. The inline CSS carries `scroll-snap`, `@page` and `break-after` so the deck scrolls one slide at a time and prints one slide per page. No script or external resource is included. Referenced attachments are copied byte-identical. `docs/export-slides.md` documents the split modes and the output rules.

## [0.12.0] - 2026-12-09

### Added

- `attachments_vault` observes the attachments of a vault: which are referenced by notes (via resolved `![[…]]`, `[[…]]`, `[text](path)` and `![alt](path)` links), which are unreferenced, and which share the same bytes (duplicate groups by SHA-256). The `sieve-notes attachments` CLI prints the totals or full JSON. Nothing is written, moved or deleted.

### Fixed

- `rename_vault` now refuses a new name that matches an existing directory name in the vault (`target_exists`), not just an existing file in the same folder. Renaming `index.md` to `ideas` when `ideas/` is a directory is now caught.

## [0.11.0] - 2026-12-10

### Added

- `export_vault` and the `export-site` CLI command export an entire vault (or a selection of notes) as interlinked static HTML: one `X.html` per `X.md`, a `sitemap.html`, and a copy of every referenced attachment. The selection reuses the `pack` logic (`--root`, `--hops`, `--direction`, `--component`, `--where`, `--exclude`); `roots=None` selects the whole vault. Wikilinks are resolved and rewritten to relative `.html` paths (with heading fragments, block refs and self-fragments handled); embeds of images become `<img>`, embeds of other attachments become `<a class="embed">`, and broken or ambiguous targets carry a `data-state` attribute. Each page ends with a `Linked from` / `リンク元` backlinks nav. `on_exists` is `error` or `overwrite` (`alias` is refused with `invalid_arguments`); the output dir must sit outside the vault. The return carries the page and attachment counts, the link and embed state counts, the sorted file list, and a `manifest_sha256` that is stable for the same selection. `docs/export-site.md` documents the link states, the rewrite rules, the backlinks and the sitemap.

### Fixed

- `![alt](path)` in `_html_inline` now produces `<img src="path" alt="alt">` for allowed relative paths (no URL scheme, no leading `/`, no `..`), or just the alt text for disallowed paths. The previous version leaked a stray `!` before the markdown link fallback. `export_html` output is byte-identical to 0.10.2 except for this image fix.

## [0.10.2] - 2026-12-09

### Fixed

- `pack_vault` now counts a blank `{{ask:…}}` value (an empty string or whitespace-only) as `placeholder_unfilled` in the inspection (one per blank label), instead of letting it through silently. A missing key still raises `ask_missing` as before; `{{ask?:…}}` and `{{select:…}}` are unchanged.

## [0.10.1] - 2026-12-08

### Fixed

- `export_html(..., include_frontmatter=True)` now prepends the frontmatter as `<pre class="frontmatter">` (with `&`, `<`, `>`, `"` escaped) at the top of the body; the default (`False`) stays silent. `render_html_body` is unchanged.
- Markdown link URLs with nested parentheses — for example `[x](a(b)c)` — are now captured in full by counting balanced parentheses, so the `href` includes the inner parens. Disallowed schemes (`javascript:`, etc.) emit the link text only and consume the whole URL, including the trailing content that 0.10.0 leaked after the link.

## [0.10.0] - 2026-12-08

### Added

- `diagnose --checks markdown` adds two finding kinds to the report: `heading_jump` (a heading that jumps two or more levels deeper than the previous heading of the same note; the first heading is never compared) and `fence_no_language` (a code fence whose opening line carries no language). The new kinds appear after the existing seven in `FINDING_KINDS` and `counts`; without `--checks` the output is byte-identical to the previous version. `diagnose --require-key NAME` (repeatable) adds the `missing_front_key` finding: one per note whose leading `---` block lacks the required key (case-insensitive). `docs/markdown-checks.md` documents the three new findings.
- `tasks_vault` and the `tasks` CLI count the task items of a vault: a list item whose first character after the marker is `[ ]` (open), `[x]`/`[X]` (done) or `[c]` with any other single character (other), followed by a space. The task text is never emitted — only the per-note counts and the line numbers, and the text CLI prints the totals only. List items inside code fences, comments and math blocks are excluded (the existing block parser already separates them). `--format json` carries the per-note detail.
- `render_html_body` is a pure function: a note body becomes a self-contained HTML fragment (no `<html>`/`<head>`/`<body>`). Frontmatter and `%%…%%` comments are skipped; headings, paragraphs, lists (with task items), code fences, math blocks, blockquotes, callouts, tables and rules become one HTML line each; inline formatting (bold, italic, strike, mark, inline code, inline math, markdown and wikilink forms, embeds, tags) follows a fixed rule set and raw HTML is escaped. `export_html` writes one self-contained HTML file per call (a fixed minimal style, no scripts, no external resources, no timestamps); `on_exists` is `error` (the default), `overwrite` or `alias`; `out_dir` inside the vault is `output_inside_vault`. The original `.md` file is never touched, and the same input always produces byte-identical output. `docs/export-html.md` documents the rule set and the CLI.

## [0.9.0] - 2026-12-08

### Added

- `reply_check` compares a reply against the material notes: blockquote and bracket quotes are matched at `exact`, `spacing`, `absent` or `short` levels, display-math blocks at `exact`, `spacing` or `absent`, and `[[…]]` links are resolved with their `in_scope` flag. The quote and math strings never leave the function; only their hashes, char counts, line ranges and match paths do. `paths_from_receipt` builds the path list from a pack receipt. The `reply-check` CLI prints counts only by default and full JSON with `--format json`.
- `rename_vault` changes the file name of a note or an attachment and rewrites every link that points at it — wikilinks (name-only, path-form, with alias, heading, block or page-spec fragments), embeds, and markdown links — while leaving code fences and `%%…%%` comments untouched. The plan lists each rewrite with its line; `--execute` applies it atomically and writes an undo log that `undo_apply_log` rolls back byte for byte. `case_only`, `target_exists` and the existing name-rule words refuse the rename; ambiguous name-only links stay as `ambiguous_kept`.
- Three pack templates were reworded: `triage` now covers cause isolation, and `math_verify` and `fix_from_diff` each carry a `{{select:…}}` as the 0.8.0 spec required. The other eight templates are unchanged.

## [0.8.1] - 2026-12-07

### Fixed

- The pack templates ship in the wheel (and the sdist) under `sieve_notes_data/templates/`, so `pack --template`, `templates` and `--self-check` work from a clean `pip install` as they do from the source tree. The 0.8.0 wheel carried only `sieve_notes.py` and listed no templates.

## [0.8.0] - 2026-12-07

### Added

- The `pack` command selects notes from a vault, wraps each one at a chosen granularity (`full`, `sections`, `outline`, `info`) behind the stable `%%--note …--%%` / `%%--end--%%` delimiters, optionally expands one of the eleven bundled templates (`basic`, `check`, `transform`, `rewrite`, `research`, `design`, `triage`, `summarize`, `document`, `math_verify`, `fix_from_diff`), writes the materials file outside the vault (`-o`; `output_exists` if it already exists, `output_inside_vault` if it sits inside the vault), and writes an optional receipt (`--receipt`) that records every input that influences the output (the selection, the granularity, the template, the goal, the constraints and the values; note bodies are not in the receipt). The selection follows the eight predicates of `plan` (`--where`), the `--root` paths, `--hops`, `--direction` and `--component`, and the closed `PACK_INSPECTION_WORDS` (`outside_reference`, `broken_link`, `placeholder_unfilled`, `over_budget`) are reported. `pack --verify RECEIPT PATH` re-runs a receipt against the vault and exits 0 when the output is reproduced byte for byte, 1 when it changed (`note_changed`, `note_missing`, `template_changed`, `buffer_not_verifiable`).
- The `diet` command writes a leaner copy of one note: `diet_text` applies four guarded rules (`fullwidth_alnum`, `trailing_space`, `blank_runs`, `space_runs`) that remove redundant characters without changing any link (the link set Φ is checked rule by rule), and the saved tokens and the saved percent are printed. The same `--diet` flag of `pack` runs the diet on each selected note before formatting.
- The `chunks` command splits one note body into token-budgeted chunk files (`chunk-001.md`, `chunk-002.md`, ...) in a new folder: `chunks` reuses the block parser so protected blocks (frontmatter, code, math, table, comment, callout, quote, html) stay whole, headings attach to the next atom, and a single atom that exceeds the budget becomes its own `oversize` chunk.
- The `templates` command lists the eleven pack templates (name and description, one per line). `estimate_tokens` (the formula `T = ceil((ASCII_count + 6 * non_ASCII_count) / 4)`, an empty text is 0) and `text_metrics` (the four integer keys `chars`, `lines`, `bytes`, `tokens`) are public; `docs/tokens.md` documents the formulas and the diet, `docs/pack.md` documents the material format, the receipt, the templates and the inspection, and `docs/vocabulary.md` lists the new closed word sets.

## [0.7.1] - 2026-12-05

### Added

- `text_metrics(text, *, encoding="utf-8", bom=False, newline="lf")` measures the body an editor keeps in its buffer, in integers only: `chars` (the code points without the line-break characters), `lines` (0 for an empty text, otherwise the `\n` count plus one minus a trailing line break), `bytes` (what a save of the same text would write — the BOM and CRLF included — or `None` when a character cannot be encoded, the same criterion as `unencodable`) and `tokens` (the value of `estimate_tokens`). A misuse is the existing word `invalid_option`.
- The listings of the one-pass index on the `VaultIndex` of `build_vault_index`: `note_paths` reports the vault-relative paths of the notes the observation read and `attachment_paths` the files the observation counts as attachments, both ascending — the same walk and the same exclusion rules as `index`, so a folder tree needs no walk of its own.

### Fixed

- `create_note` and `save_note_as` refuse a new note whose parent folder differs only in case from a folder that already exists (`exists`, nothing created) — the collision a case-insensitive file system would merge silently.
- The name rules of a new note are judged before the inside/outside decision, so `create_note(v, "a:b.md")` reports `invalid_name` / `reserved_char` instead of mistaking the one-letter prefix for a drive path; `../x.md` keeps reporting `outside_vault`.
- `docs/editor.md` documents `text_metrics` and the listings and states the two refusal fixes.

## [0.7.0] - 2026-12-05

### Added

- The editor engine as a library API (no new command, no change to any existing output): `open_note` opens a note with its true bytes reported — the normalized text, the `encoding` (`utf-8` or `cp932`, the shared decode policy), the BOM, the line-break shape (`lf`/`crlf`/`none`), the `sha256` of the bytes on disk and the `mode`; a note the editor must not save back is `read_only` with a reason of a closed six-word vocabulary (`symlink`, `outside_vault`, `too_large`, `unsupported_encoding`, `mixed_newline`, `unreadable`).
- The safe save family: `save_note` refuses unless the disk still carries the hash the open reported (`external_change`; `overwrite=True` for a confirmed change), encodes the text with the opened `encoding`/`bom`/`newline` (`unencodable` names the line and column of the first character the codec cannot carry), writes through a temporary file in the same folder, verifies the bytes, inherits the permissions and replaces in one step — every failure leaves the note byte-identical and reports `write_failed` with a cause (`permission`/`locked`/`no_space`/`other`). `save_note_as` and `create_note` add the portable name rules (`empty`, `reserved_char`, `reserved_name`, `trailing_dot_or_space`, `too_long`) and never write an existing name or one that differs only in case (`exists`).
- Recovery files outside the vault: `write_recovery`/`list_recovery`/`discard_recovery` keep one fixed hash-named JSON per note (a folder inside the vault is `recovery_inside_vault`), `list_recovery` reports whether the original still carries the base hash (`base_unchanged`), and `should_write_recovery` is the pure flush decision that reads no clock.
- The incremental observation: `build_vault_index` walks the vault once (the same walk, reading and per-note parse as `index`) and returns a `VaultIndex` whose `resolve_note` returns, for any buffer, exactly the row `index --explain` prints for a note with that content (states, types, backlinks, counters, `broken_links` with reasons and candidates) without reading the other notes again; `update_note` folds a save into the index, `backlinks` reads the stored view, and `rebuild()` re-reads the whole vault. `estimate_tokens` is the display-side size guide (ASCII 1, other 6, divided by 4 and rounded up; an empty text is 0). `docs/editor.md` documents the contract, and `docs/vocabulary.md` lists the new closed word sets.

### Fixed

- `undo` now takes the folders an executed `apply` created back out of the vault — only the ones that stand empty (a folder still holding something is left alone). The undo log records the created folders (`created_dirs`); logs written before 0.7.0 carry no such list and keep undoing unchanged.

## [0.6.0] - 2026-12-05

### Added

- The `apply` command executes a `plan --rules` placement safely: the links that would break are rewritten so that every link keeps pointing at the same note (path-form wikilinks and embeds move to the target's new vault path, Markdown and `./`/`../` links are recomputed relative to the note's new folder, name-only links and `((id))` references are kept, external URLs and the self form are left alone). The default is a dry run; `--execute` writes and requires `--undo-log FILE` outside the vault (`invalid_option` inside it). Before anything is written, the rewritten vault is assembled in memory and re-resolved (the link states must be identical), the destinations are checked (no same-name file, nothing outside the vault, no symlinks), the sources are hash-checked against the plan, and the rewritten text must survive the file's own encoding; any stop exits 1 without writing.
- The `undo` command reverses an executed `apply` from its log (the moves, the position and the strings of every rewrite, and the hash of every file right after the run — no note bodies). A vault that changed since the execution (`undo_state_changed`) is left alone; a second `undo` reports `already_undone`.
- `docs/apply.md` documents the rewrite table for every accepted link form, the four pre-verification checks, the log format and the words of this version; `examples/vault_apply` collects the byte-preservation and stop cases (CRLF, BOM, CP932, protected regions, collisions, stops).

### Fixed

- `docs/resolution.md` and `docs/vocabulary.md` said external URLs, `[text](#section)` and `[[]]` are not counted; the engine has counted them since 0.4.0 (as `broken`, self-link and `broken` respectively). The docs now match the implementation, and `apply` documents that external URLs are not rewritten and compare as unchanged.

## [0.5.0] - 2026-12-03

### Added

- Three observation commands: `diagnose` lists the health findings of a vault (`broken_link`, `ambiguous_link`, `fragment_missing`, `orphan_note`, `duplicate_name`, `empty_note`, `skipped_file`; counts per kind first, then one row per finding, `--strict` exits 1 on any finding), `find` lists the notes that match the eight predicates of `plan` (`--where`, joined with AND), and `diff` compares the observations of two vaults note by note (`added` / `removed` / `changed` / `same`) with the aggregate difference of the link states and the orphan count.
- `index --scope FOLDER` reports one folder out of the whole-vault resolution (the note rows are the rows a full `index` prints, backlinks from outside the scope included; the totals are the sums over the reported rows), and `index --explain` adds a `reason` (a closed nine-word vocabulary) and, for an ambiguous target, the ascending `candidates` paths to every row of `broken_links`.
- `graph --format json` (the `links` view) adds `components` (weakly connected, `c1`...), `cycles` (strongly connected of size 2 or more, `s1`...), `isolated` and the three counts in `totals`; the other formats and the other views are unchanged.
- `convert FILE --to DIALECT --check` reports whether the round trip through the other dialect keeps the block structure (`round_trip same|differs` and `blocks_shifted`) without writing a file.
- `plan --rules --explain` adds the per-rule match counts (`rule 1 matched=2`, rules with zero matches included) and one `unmatched` row per note that no rule decided.

## [0.4.0] - 2026-12-03

### Added

- The `tags` command observes the tags of a vault: the `#tag` marks in note bodies (document and outline notes alike) and the `tags` lists in the frontmatter, counted per tag as `inline` and `frontmatter` with the note count and the occurrence count. `--notes` adds the per-note lists and `--no-names` replaces the tag names by `t1`, `t2`, ... Nothing is written.
- The `plan` rules accept the eighth predicate `tag:NAME`: a note matches when it carries the tag `NAME` or a nested tag below `NAME/` (for example `tag:inbox` matches `inbox` and `inbox/to-read`).

### Fixed

- An outline that contains a fenced `code` block as a child item now converts to document and back without changing from the first result on (the code is restored as its own literal block, the same way `math` already is).

## [0.3.1] - 2026-12-02

### Fixed

- In the `graph` SVG (the `links` and `folders` views), every edge now starts on the boundary of its source node and ends on the boundary of its target node (within a pixel), so the arrowhead touches the target node instead of stopping short of it.
- An unknown `--format` for `index`, `blocks` and `convert` (for example `--format yaml`) now exits with the closed error word `invalid_option` and exit code 2, like every other invalid option. The valid outputs are unchanged.
- The version statements in `docs/formats.md` and `docs/resolution.md` show the current version.

## [0.3.0] - 2026-12-02

### Added

- `graph` draws the link graph of a vault: the `links` view (resolved note-to-note links, merged per direction with a link count), the `folders` view (aggregated per folder, `--depth`) and the `tree` view (folders and notes), each emitted as `svg`, `dot`, `mermaid` or `json`. The same input always produces the same bytes.
- The `graph` SVG is a static picture: no scripts, no external references, no absolute paths, black on white, with `<title>` and `<desc>`. `--no-names` replaces every display name by the shared node identifiers (`n1`, `n2`, ...).
- `plan` prints a placement plan from a small rules file (`--rules FILE`) (one rule per line, seven predicates, first match wins) and reports how every link of the vault would resolve after the planned moves (counts before and after, the changed links, and the state transitions). It only plans: nothing is moved, renamed or written.
- `plan` also ranks the notes of each folder: `--order KEY` (five keys) or a reference order (`--order-file FILE`); `--reverse` flips the direction.

## [0.2.0] - 2026-12-01

### Added

- Math is observed: display math (`$$…$$`) is a `math` block in `blocks`, and `index` reports the `math_blocks` and `math_inline` counts for the whole vault and for each note. Math bodies are never emitted.

### Changed

- Links, comments and block references inside math are no longer counted; 0.1.0 counted them. The same symbols outside math are counted as before.

### Fixed

- The supported-formats list no longer claims tags (0.1.0 does not observe tags), and math is added to the list.

## [0.1.0] - 2026-11-29

### Added

- `index` observes the relations of a Markdown vault deterministically: notes, links, backlinks, broken links and orphan notes.
- `blocks` prints the structure of a note as a tree over a closed vocabulary (headings, paragraphs, lists, code, tables and more). Note bodies are not emitted.
- `convert` converts between the document form and the outliner form. It writes a new file and never modifies the original.
- `--self-check` verifies observation and conversion against a small bundled sample.
