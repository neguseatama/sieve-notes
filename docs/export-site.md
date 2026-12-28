# The vault export (`export-site`)

`export-site` exports an entire vault (or a selection of notes) as
interlinked static HTML. One `X.html` is written per selected `X.md`, a
`sitemap.html` lists every page, and every attachment referenced by an
embed of a selected note is copied byte-identical to the same relative
path. The original `.md` files are never touched.

```
sieve_notes.py export-site VAULT OUT_DIR
                          [--root REL ...] [--hops N]
                          [--direction out|in|both] [--component]
                          [--where PRED ...] [--exclude REL ...]
                          [--on-exists error|overwrite]
                          [--lang CODE] [--include-frontmatter]
                          [--no-attachments]
                          [--math raw|mathml] [--toc]
                          [--embeds keep|expand] [--aliases] [--tag-pages]
                          [--date-pages [--calendar [--calendar-tasks]]]
                          [--theme default|dark|print]
                          [--footnotes raw|render]
                          [--highlight none|syntax]
                          [--backlinks] [--local-graph [--depth N]]
                          [--graph-page] [--graph-color tag|folder|none]
                          [--json]
```

`VAULT` is the vault root, `OUT_DIR` is the output directory (it must sit
outside the vault; otherwise the run stops with
`output_inside_vault`). `--json` switches the stdout to the full return
dict (the default text form is a one-line summary with the counts; no
note content is emitted either way).

## Selection

The selection reuses the `pack` logic. `--root` (repeatable) names the
starting notes; when no `--root` is given the whole vault is selected.
`--hops N` (default 1) expands the selection by following resolved
note-to-note links for `N` levels in the `--direction` (default `both`;
`out` follows outgoing links, `in` follows incoming links). `--component`
expands each root to its weakly connected component first. `--where PRED`
(repeatable) keeps only the notes that match every predicate (the same
eight predicates as `plan`). `--exclude REL` (repeatable) drops paths
from the selection.

## Pages

Each selected note `X.md` becomes `X.html` using the same rendering as
`export-html` (the same style, the same title logic, the same block and
inline rules), with one difference: the links are rewritten so the pages
interlink.

### Wikilinks

`[[target]]` is resolved against the vault. The outcome selects one of
five states:

- **resolved** — the target is in the selection. The link becomes
  `<a class="wikilink" href="REL.html">display</a>` where `REL` is the
  relative path from this page to the target (with `.md` → `.html`);
  every internal `href` and `src` of the pages, the sitemap, the
  backlinks and the tag/date pages rides the URL form (the characters a
  URL cannot carry are percent-encoded, see `docs/export-html.md`).
  - A heading fragment `#heading` (when the heading exists) appends
    `#heading_id` to the href — the same id the target page's `<hN>`
    carries.
  - A block-ref fragment `#^id` produces a page link only (no fragment).
  - A self-fragment `[[#heading]]` (no target, just a heading) produces
    `href="#heading_id"` (a link within the same page).
- **outside** — the target resolves but is not in the selection. The
  link becomes `<span class="wikilink" data-state="outside">display</span>`
  (no href).
- **broken** — no target matches. The link becomes
  `<span class="wikilink" data-state="broken">display</span>`.
- **ambiguous** — more than one target matches. The link becomes
  `<span class="wikilink" data-state="ambiguous">display</span>`.
- **fragment_missing** — the target note exists but the heading or block
  ID does not. The link becomes
  `<span class="wikilink" data-state="fragment_missing">display</span>`.

The `display` text is the alias (the part after `|`) when one is given,
otherwise the whole content (target plus fragment).

With `--aliases`, a name-only link that no file name matches falls back to
the frontmatter `aliases` values (the rules are documented in
`docs/aliases.md`): one owner resolves the link to that note's page, two
or more owners give `ambiguous`, and the link counts, the backlinks and
the selection expansion follow the resolution. A link that carries a path
never uses an alias.

### Embeds

`![[name]]` is resolved against the vault. The outcome selects one of
three forms:

- **image attachment** (the extension is `png`, `jpg`, `jpeg`, `gif`,
  `svg` or `webp`, and the file exists) —
  `<img src="REL" alt="NAME">` where `REL` is the relative path to the
  attachment and `NAME` is the embed target with `#` and after stripped.
- **other attachment** (a `pdf`, etc., that exists) —
  `<a class="embed" href="REL#fragment">display</a>` where the `#fragment`
  (such as `#page=3`) is kept.
- **unresolved** — the attachment does not exist, or the path contains
  `..` —
  `<span class="embed" data-state="unresolved">display</span>`.
- **note embed** — when the target is a note (not an attachment) —
  `<span class="embed">display</span>` (unchanged from `export-html`).

With `--embeds expand`, a note embed that fills a whole paragraph is
inlined as `<div class="embed-note">BODY</div>` instead: `![[note]]`
carries the whole body, `![[note#heading]]` the section from that heading
to the next heading of the same or a higher level, and `![[note#^block]]`
that one block (its `^id` marker stripped). Nested embeds expand up to
depth 3; an embed that would nest deeper, a cycle (the page itself and
every note already being expanded count as one), and a missing heading or
block ID keep the span form, as does an embed inside other text, inside a
heading, or with a `|` alias. The links inside the expanded body resolve
and count for the page that embeds it. With the default `keep` the output
is unchanged.

### Markdown links

`[text](relative_path.md#fragment)` pointing to a selected note has its
`.md` suffix rewritten to `.html` (the rest of the URL, including any
`#fragment`, is kept). Every other markdown link (external URL, self
fragment, a path that does not resolve to a selected note) is left
unchanged. The `javascript:` and other disallowed schemes follow the
`export-html` rule (the link text is emitted as plain text).

## Backlinks

At the end of each page (before `</body>`), a backlinks nav lists every
other selected note that links to this page:

```html
<nav class="backlinks"><p>リンク元</p><ul>
<li><a href="REL.html">Title</a></li>
...
</ul></nav>
```

The heading is `リンク元` by default (`Linked from` when `--lang en` is
given). The sources are sorted by path ascending; each source appears
once; the source itself is excluded. A page with no backlinks omits the
nav entirely.

With `--backlinks`, the same nav carries the richer section instead:
the heading word follows `--lang` (`このノートを指しているノート` in
Japanese, `Notes that link here` in English), the sources ride in the
sitemap order, and the embed sources (`![[note]]`) count like the
`index` backlinks do. Without the flag the 0.37.0 bytes stay.

## The local graph and the whole-site graph

`--local-graph` turns each page into a place to keep walking from. Under
the backlinks nav, one `<nav class="local-graph">` carries the heading
(`近傍のノート` in Japanese, `Nearby notes` in English) and the
neighborhood figure of the page: the notes within `--depth N` steps of
it (1 to 3, the default 1), drawn the way `graph --focus NOTE --depth N
--theme currentcolor --mark-orphans` draws them. The figure is inline
SVG: the notes carry their group colors when `--graph-color` is given
and the legend rides under the figure, the center draws with the thick
border, and every node is wrapped in the link of its page, so one click
walks to that note's page and reads on. `--depth` without
`--local-graph` refuses with `invalid_option`.

`--graph-page` adds the same figure for the whole site: `graph.html`
draws every selected note with its edges (the same build, the nodes
riding the links of their pages), the sitemap lists it at the head, and
`--graph-color tag|folder|none` colors both figures like `graph
--color-by` does (the fixed eight colors on the ascending values; a
note the value misses draws uncolored). A vault without notes writes no
`graph.html` and answers the `graph_empty` notice (the export itself
succeeds; the notice rides the return value and the text summary).
A note named `graph.md`, or an attachment named `graph.html`, collides
with the whole-site page the way `sitemap.md` collides with the
sitemap (`output_collision`). `--graph-color` without `--graph-page`
and `--local-graph` refuses with `invalid_option` (exit 2, nothing is
written). The selection narrows both figures: only the exported pages
draw, the links to the other notes stay as they were.

## Sitemap

`sitemap.html` lists every selected page, sorted by path:

```html
<h1>サイトマップ</h1>
<ul>
<li><a href="REL.html">Title</a></li>
...
</ul>
```

The title is `サイトマップ` by default (`Sitemap` when `--lang en` is
given). If a note named `sitemap.md` exists in the vault, or an
attachment named `sitemap.html`, the run stops with `output_collision`
(exit 2, nothing is written). With `--tag-pages`, the sitemap ends with a
link to `tags/index.html` (the tag word). With `--graph-page`, the
sitemap begins with a link to `graph.html` (the graph word).

## Tag pages

With `--tag-pages` (`tag_pages=True`), the export adds a page per tag of
the selected notes, using the same tag reading as `tags` (the `#tag`
marks of the bodies and the `tags` frontmatter lists; the same name
normalization). Without the flag nothing of this is written and the
output is unchanged.

- `tags/index.html` — the tag word as the heading (`タグ`, `Tags` with
  `--lang en`) and one `<li>` per tag in the ascending name order:
  `<li><a href="NAME.html">NAME</a> (N)</li>` where `N` is the number of
  selected notes carrying the tag.
- `tags/NAME.html` — one page per tag; the heading is `#NAME`, and the
  list carries every selected note carrying the tag, in the ascending
  path order, as `<li><a href="REL">TITLE</a></li>` (the `href` is
  relative to the tag page; `TITLE` is the note's title). A nested tag
  (`x/y`) gets its own folder (`tags/x/y.html`); a parent tag without
  tags of its own gets no page.
- Every note page that carries tags ends (before the backlinks nav) with
  `<nav class="note-tags"><p>タグ</p><ul><li><a
  href="tags/NAME.html">NAME</a>...</ul></nav>` (the links relative to
  the note page).

The return value gains `tag_pages` (the number of the tag pages without
`tags/index.html`), and the manifest covers the tag pages like any other
file. When a tag page name would collide with an existing page name
(a note `tags/idea.md`, an attachment, the tag index itself — the
comparison folds case, so a case-insensitive file system cannot merge
them silently), the run stops with `output_collision` before anything is
written.

## Date pages

With `--date-pages` (`date_pages=True`), the export adds a page per
month for the dated notes of the selection. The date of a note is the
frontmatter `date` (`2026-11-28`, a quoted form, `2026-11-28T09:30` or
`2026-11-28 09:30` — the date part only; it wins over the file name),
otherwise a file stem of the form `YYYY-MM-DD` (`daily/2026-11-28.md`).
A date that is not a real calendar day (`2026-02-30`) is no date: the
note is not reported as an error and simply stays out of the date pages.

- `dates/index.html` — the heading `日付` (`Dates` with `--lang en`) and
  one `<li>` per month in the ascending order:
  `<li><a href="YYYY-MM.html">YYYY-MM</a> (N)</li>` where `N` is the
  number of the month's notes (with `--calendar`, one year grid per
  year of the dated notes rides above the list).
- `dates/YYYY-MM.html` — one page per month; the heading is `YYYY-MM`,
  followed by one `<h2 id="YYYY-MM-DD">YYYY-MM-DD</h2>` per day in the
  ascending order and the list of that day's notes (the ascending path
  order, the note titles as the display text, the `href` relative to the
  date page).
- Every dated note page ends (before the tag nav and the backlinks nav —
  the order is date, tags, backlinks) with
  `<nav class="note-date"><p>日付</p><p><a href="REL#YYYY-MM-DD">
  YYYY-MM-DD</a></p></nav>` (`Date` with `--lang en`).

With `--calendar` (together with `--date-pages`; alone the word is
refused with `invalid_option` and nothing is written), the head of every
month page carries the inline SVG grid of that month — the same grid the
`calendar` command draws (see `docs/calendar.md`, the `--lang` of the
export names the weekdays). The day cell of a day with one note links
at that note's page (the href relative to the date page), the day cell
of a day with two or more notes links at the same day's heading in the
list below the grid (`#d-DD`). The day headings of the list carry the
`d-DD` anchor beside their own date id
(`<h2 id="YYYY-MM-DD"><a id="d-DD"></a>YYYY-MM-DD</h2>`), so the note
date navs keep pointing at the same fragments. Without `--calendar` the
month pages keep their previous bytes.

With `--calendar`, the dates index also carries the year grids: one
`<h2>YYYY</h2>` heading and one inline SVG year grid per year of the
dated notes (the newest year first, above the month list) — the same
grid the `calendar --year` command draws (the Monday week start). The
circle of every day with notes links at that day's heading of its month
page (`href="YYYY-MM.html#d-DD"`), and the circles of the days without
notes ride no link. Without `--calendar` the index keeps its previous
bytes.

With `--calendar-tasks` (together with `--date-pages --calendar`; in
any other combination the word is refused with `invalid_option` and
nothing is written), the grid marks every day with due tasks the way
`calendar --tasks` does (see `docs/calendar.md`), the day sections list
the notes with due tasks after the dated notes (a note that rides both
lists stays one link), and a month that carries due tasks without
dated notes gains its month page. The index count of a month rides the
entries of its page: the dated notes plus the due-task note entries
after the per-day dedupe. Without `--calendar-tasks` the month pages
keep their previous bytes.

The return value gains `date_pages` (the number of the month pages
without `dates/index.html`), and the manifest covers the date pages like
any other file. The sitemap ends with the date index link, right after
the tag index link when `--tag-pages` is also given. A date page name
that would collide with an existing page name (a note `dates/index.md`,
an attachment, a tag page) stops the run with `output_collision` before
anything is written.

## Attachments

Every attachment referenced by an embed of a selected note (and existing
in the vault) is copied to the same relative path in `OUT_DIR`,
byte-identical. `--no-attachments` skips the copy (the `src` and `href`
of the embeds still point at the relative path; the files are simply not
written). Paths containing `..` are treated as `unresolved` (no copy, no
link).

## `on_exists`

- `error` (the default) — any output file that already exists stops the
  run with `output_exists` (nothing is written).
- `overwrite` — same-named files are overwritten; other files in
  `OUT_DIR` are left alone.
- `alias` — refused with `invalid_arguments` (the export always writes
  one file per note at a fixed path; aliasing is not supported).

All file contents are built before any file is written, so an error
leaves `OUT_DIR` untouched.

## `math='mathml'` and `toc`

`--math mathml` converts rendered `$...$` and `$$...$$` expressions on
every page to MathML (see `docs/math.md`); the return value carries the
`math` summary summed over all pages. `--toc` inserts a table of contents
after the first `<h1>` of each page (the same rules as `export-html`).

## Return value

`export_vault(vault, out_dir, ...)` returns a dict with:

- `notes_version: 1`, `command: "export-site"`, `exit_code: 0`
- `pages` — the number of selected notes
- `attachments` — the number of attachments copied (0 with
  `copy_attachments=False`)
- `links` — `{resolved, outside, broken, ambiguous, fragment_missing}`
  (wikilinks and rewritten markdown links)
- `embeds` — `{attached, unresolved}` (image and non-image attachments
  that exist; note embeds are not counted). With `embeds='expand'` the
  dict gains `expanded`, `cycle`, `depth_limit` and `fragment_missing`
  (the note embeds that were inlined, and the ones stopped by a cycle, by
  the depth bound and by a missing fragment).
- `files` — the sorted relative paths of every written file (pages,
  sitemap, attachments)
- `manifest` — one `{path, sha256}` per file, in path order
- `manifest_sha256` — the SHA-256 of the manifest serialized as
  `path\tsha256\n` per entry, in path order
- `footnotes` — `{rendered, undefined, unused}` summed over every
  selected note, with `footnotes='render'` only (the rules live in
  `docs/footnotes.md`; the footnote CSS rides every page's `<style>`
  in that mode)
- `highlight` — `{blocks, languages, plain}` summed over every selected
  note (the expanded embeds included), with `highlight='syntax'` only
  (the rules live in `docs/highlight.md`; the token colors ride every
  page's `<style>` in that mode)
- `notices` — the closed notice words (`EXPORT_SITE_NOTICE_WORDS`) the
  run reports, with `--graph-page` only when one fires (`graph_empty`:
  the vault carried no notes, so `graph.html` was not written; a
  notice is not an error, the exit code stays 0)

The `manifest_sha256` is stable: the same selection (the same vault, the
same `roots`, `hops`, `direction`, `component`, `where`, `exclude`,
`lang`, `include_frontmatter` and `copy_attachments`) always produces the
same value.

## Exit codes

0 = the site was written / 2 = cannot run (`input_not_found`,
`not_a_directory`, `output_exists`, `output_inside_vault`,
`output_collision`, `invalid_arguments`, `invalid_option`).
