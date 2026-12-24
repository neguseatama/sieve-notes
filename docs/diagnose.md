# The health findings (`diagnose`)

`diagnose PATH` lists the findings of a vault — what is worth fixing before
anything is moved or rewritten. It observes; it never modifies, moves or
deletes a file and it never writes one.

```
sieve_notes.py diagnose PATH [--format text|json] [--strict] [--no-names]
                             [--include-hidden-dirs] [--max-file-bytes N]
                             [--max-files N] [--properties] [--schema FILE]
                             [--searches] [--searches-file FILE]
                             [--views] [--views-file FILE]
```

`--properties` adds the four property findings against the definition
file (`.sieve-notes/properties.json` or `--schema FILE`); the kinds and
the shapes are listed in `docs/properties.md`. `--searches` adds the two
saved search findings against `.sieve-notes/searches.json`
(`--searches-file FILE` reads another file): one `search_invalid` per
search whose predicate breaks (the reason word of the `find` grammar
rides the finding) and one `search_empty` per well-formed search the
current vault matches on no note; the finding row carries the search
name and the number of the search in the file, and the kinds are listed
in `docs/searches.md`. The findings observe only: nothing is written
and no save is refused. `--views` adds the two saved view findings
against `.sieve-notes/views.json` (`--views-file FILE` reads another
file): one `view_invalid` per view whose conditions refuse (the word
rides the finding) and one `view_empty` per well-formed view the
current vault builds no row for; the kinds are listed in
`docs/views.md`.

## The seven finding kinds

The kinds form a closed vocabulary (exactly seven words):

| Kind | One finding per | Reported as |
|---|---|---|
| `broken_link` | link with the state `broken` | the note, the line, the target name |
| `ambiguous_link` | link with the state `ambiguous` | the note, the line, the target name |
| `fragment_missing` | link with the state `fragment_missing` | the note, the line, the target name |
| `orphan_note` | note without a backlink (the same counting as `index`) | the note path |
| `duplicate_name` | group of notes whose file name without the extension is equal after NFC and case folding | the first path, the folded name, the group |
| `empty_note` | note without a single non-blank character | the note path |
| `skipped_file` | file with one of the skip reasons (`symlink_skipped`, `too_large`, `unreadable`, `unsupported_encoding`, `file_limit`) | the path, the reason word as the name |

`duplicate_name` is one finding per group, not per note; the group members
are listed in the `paths` array of the JSON row (and comma-joined in the
text row). A note that could not be read is a `skipped_file` finding and is
never an `empty_note` or `orphan_note` finding — its content was not
observed.

## Output

The text form starts with the count of each kind in the order of the table
above, then lists the findings, one row per finding, ordered by note path,
line, kind (in the order above) and name:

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

The line number is the line of the link for the link findings and `0` for a
finding about the whole note. `--no-names` omits the target names (like
`index --no-names`) and the folded name of a `duplicate_name` group.

The JSON form carries `counts` (one number per kind) and `findings` (one
object per finding: `note`, `line`, `kind`, and `name` and `paths` where
they apply), plus `totals` (`findings`, `notes`, `excluded_dirs`).

## Exit codes

0 = ran / 1 = with `--strict`, at least one finding is present; with
`--searches`, a `search_invalid` or `search_empty` finding is present;
with `--views`, a `view_invalid` or `view_empty` finding is present /
2 = cannot run (`input_not_found`, `not_a_directory`, `invalid_option`),
or the properties, searches or views definition file is malformed.

## Not in this version

No scoring or grading of a vault, no automatic repair, and no merge of
duplicate notes. `diff` compares two vaults, it does not rank one; the
placement of notes is the job of `plan`.
