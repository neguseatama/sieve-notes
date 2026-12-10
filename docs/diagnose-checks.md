# The attachment and duplicate checks (`diagnose --checks`)

`diagnose --checks attachments` and `diagnose --checks duplicates` add
one finding kind each to the report. They observe; they never modify,
move or delete a file and they never write one. Several values can be
comma-joined (`--checks attachments,duplicates`) or the flag can be
repeated (`--checks attachments --checks duplicates`).

```
sieve_notes.py diagnose PATH [--checks markdown|attachments|duplicates]
                             [--require-key NAME ...]
                             [--format text|json] [--strict] [--no-names]
                             [--include-hidden-dirs] [--max-file-bytes N]
                             [--max-files N]
```

When no check is selected, the output is byte-identical to the report
without `--checks`. The new kinds appear after the existing ones in
`FINDING_KINDS` and in `counts`. `--strict` exits 1 when any finding of
the selected kinds is present.

## The two new finding kinds

| Kind | One finding per | Reported as |
|---|---|---|
| `unreferenced_attachment` | attachment that no note references (the same judgment as `attachments`; a reference inside a `%%...%%` comment counts) | the attachment path, line `0` |
| `duplicate_note_content` | group of two or more readable notes whose body content is equal (one finding per group) | the first path, line `0`, the checksum of the content as the `name`, the group members in `paths` |

The body content of a note is the note without its leading `---` block,
with the newlines normalized to LF and the surrounding whitespace
stripped; the `name` is the SHA-256 of that text in UTF-8 (hex, 64
digits). Notes whose content differs only in the frontmatter or only in
the line endings share a group. A note whose stripped body is empty is
not a member (the `empty_note` kind reports it), and a note that could
not be read is a member of nothing (the `skipped_file` kind reports it).
`--no-names` omits the checksum and keeps the `paths` list.

## Output

The text form starts with the count of each active kind in the order of
`FINDING_KINDS` (the seven base kinds first, then the optional kinds),
then lists the findings, one row per finding, ordered by note path, line,
kind and name. The JSON form carries `counts` (one number per active
kind; the new keys appear only when the matching check was given) and
`findings`, plus `totals` (`findings`, `notes`, `excluded_dirs`).

## Not in this version

No merging or deleting of duplicate notes, and no deleting of unreferenced
attachments. The placement of notes is the job of `plan`.
