# The monthly calendar (`calendar`)

`calendar PATH --month YYYY-MM` counts the dated notes of one month and
draws the month grid. The date of a note follows the same rule the date
pages of `export-site --date-pages` use: the frontmatter `date` first
(`2026-12-03`, a quoted form, `2026-12-03T09:30` or `2026-12-03 09:30` —
the date part only), otherwise a file stem of the form `YYYY-MM-DD`. A
date that is not a real calendar day is no date. The grid depends on
nothing but the month and the notes: no clock, no today. With `-o FILE`
it writes one new file (an existing file is never overwritten, exit code
2, `output_exists`) and prints nothing; without `-o` the grid goes to
standard output. A month without dated notes draws the empty grid (exit
code 0, `total` 0).

```
sieve_notes.py calendar PATH --month YYYY-MM [--week-start mon|sun]
                     [--format svg|md|html|json] [-o FILE]
                     [--lang ja|en|auto] [--tasks] [--aliases]
                     [--include-hidden-dirs]
```

Defaults: `--week-start mon`, `--format svg`, `--lang auto`. The
weekday names ride `月 火 水 木 金 土 日` (`Mon` `Tue` `Wed` `Thu` `Fri`
`Sat` `Sun` with `--lang en`); `auto` rides the Japanese names.
`--include-hidden-dirs` and the excluded folders follow `index`. The
note names and the bodies ride no output: the counts ride alone.

## What you see

The svg carries the month as the title, the weekday header row and one
row per week; the cells outside the month stay empty. A day with notes
carries the exact count at the bottom right of its cell and a mark that
leans on shape, not on shade: one note draws the cell border thick, two
or more notes draw one dot per note beside the day number (the fifth
and past ride the cap of four) in the one blue `#0072B2`.

The markdown form is the same grid as a table, one row per week:

```markdown
| 月 | 火 | 水 | 木 | 金 | 土 | 日 |
| --- | --- | --- | --- | --- | --- | --- |
|  | 1 | 2 | 3 (2) | 4 | 5 | 6 |
```

The html form is one self-contained file in the fixed export style (no
scripts, no external resources): the day cell of a day with notes
carries the count and the list of that day's notes as links (the
ascending note order, the note's first heading as the link text, else
the file name; the href is the page path of the vault root).

## `--tasks`

With `--tasks`, the due tasks of the month ride the grid beside the
dated notes (the counts stay separate). The due of one task line reads
the first `📅 YYYY-MM-DD` or `due:: YYYY-MM-DD` form of the line (the
completion `✅` and the other emoji marks ride unread; a date that is
not a real calendar day counts nowhere). The svg draws one small
square of `#D55E00` and the due count at the bottom left of every day
with due tasks, the md appends ` [T:M]` to the cell, and the html
lists the notes with due tasks after the dated notes (a note that
rides both lists stays one link). The task text rides no output:

```console
$ sieve-notes calendar ./vault --month 2026-12 --tasks --format md
| 月 | 火 | 水 | 木 | 金 | 土 | 日 |
| --- | --- | --- | --- | --- | --- | --- |
|  | 1 | 2 | 3 (2) [T:1] | 4 | 5 | 6 |
```

(the same vault with one open task due on the 3rd: the note count and
the due count ride their own marks)

## `--format json`

The json carries the counts alone:

```json
{
  "days": [
    {
      "count": 2,
      "day": 3
    }
  ],
  "month": "2026-12",
  "total": 2,
  "week_start": "mon",
  "weeks": 5
}
```

`days` carries one item per day with notes (the zero days stay out),
`total` is the month total and `weeks` is the number of the grid rows.
With `--tasks`, a day with due tasks carries `tasks`, `tasks_open`,
`tasks_done` and `tasks_other` beside the note keys (a day with due
tasks and no dated notes carries no note keys), and the object gains
`tasks_total` — the month's due-task total beside `total`.

## The month pages of the site

`export-site VAULT OUT_DIR --date-pages --calendar` embeds the same grid
at the head of every month page (`dates/YYYY-MM.html`): the day cell of
a day with one note links at that note's page, the day cell of a day
with two or more notes links at the same day's heading in the list
below the grid (`#d-DD`). Without `--calendar` the month pages keep
their previous bytes. See `docs/export-site.md`.

## The month pages of the site with the tasks

`export-site VAULT OUT_DIR --date-pages --calendar --calendar-tasks`
adds the same marks to the month page grids and lists the notes with
due tasks under the day headings; a month that carries due tasks
without dated notes gains its month page too. See
`docs/export-site.md`.

## Errors and exit codes

Every refusal rides the exit code 2 and writes nothing:

| Word | When |
|---|---|
| `bad_month` | `--month` outside `YYYY-MM`, or a month that does not exist (`2026-13`) |
| `input_not_found` | the vault path does not exist |
| `not_a_directory` | the vault path is a file |
| `output_exists` | the `-o` file exists |
| `invalid_option` | an unknown `--format`, `--week-start` or `--lang` value, or a missing `--month` |

The words ride the module as `CALENDAR_ERROR_WORDS` (with
`CALENDAR_FORMATS`, `CALENDAR_WEEK_STARTS` and `CALENDAR_LANGS`); see
`docs/vocabulary.md`.
