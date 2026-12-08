# The markdown checks (`diagnose --checks`)

`diagnose --checks markdown` adds two finding kinds to the report, and
`diagnose --require-key NAME` (repeatable) adds a third. They observe; they
never modify, move or delete a file and they never write one.

```
sieve_notes.py diagnose PATH [--checks markdown] [--require-key NAME ...]
                             [--format text|json] [--strict] [--no-names]
                             [--include-hidden-dirs] [--max-file-bytes N]
                             [--max-files N]
```

When `--checks` and `--require-key` are both absent, the output is
byte-identical to the report without them. The new kinds appear after the
existing seven in `FINDING_KINDS` and in `counts`.

## The three new finding kinds

| Kind | One finding per | Reported as |
|---|---|---|
| `heading_jump` | heading that is two or more levels deeper than the previous heading of the same note (the first heading is never compared) | the note, the line, the `name` `<prev_level>-<this_level>` (for example `1-3`) |
| `fence_no_language` | opening line of a code fence without a language | the note, the line |
| `missing_front_key` | note whose leading `---` block is missing a required key (one finding per missing key) | the note, line `1`, the `name` of the required key |

A `#` inside a code fence, a `%%…%%` comment or a math block is not a
heading; the block parser already separates them, so the new findings only
see real headings and code fences. The required-key check is
case-insensitive (a `Title:` frontmatter key satisfies `--require-key
title`); a note without any frontmatter is reported once per required key.

## Output

The text form starts with the count of each active kind in the order of the
table above (the seven existing kinds first, then the new ones), then lists
the findings, one row per finding, ordered by note path, line, kind (in the
order above) and name.

The JSON form carries `counts` (one number per active kind; the new keys
appear only when the matching flag was given) and `findings` (one object
per finding: `note`, `line`, `kind`, and `name` where it applies), plus
`totals` (`findings`, `notes`, `excluded_dirs`).

## Exit codes

0 = ran / 1 = with `--strict`, at least one finding is present / 2 = cannot
run (`input_not_found`, `not_a_directory`, `invalid_option`).

## Not in this version

No scoring or grading of a vault, no automatic repair, and no checks
beyond `markdown`. The placement of notes is the job of `plan`.
