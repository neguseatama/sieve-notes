# The predicate search (`find`)

`find PATH --where PRED` lists the notes that match the predicates. The
predicates are exactly the eight words of the `plan` rules, interpreted by
the same implementation (one matcher builder serves `plan --rules` and
`find --where`). Nothing is written.

```
sieve_notes.py find PATH --where PRED [--where PRED ...]
                         [--format text|json] [--include-hidden-dirs]
```

## The predicates

| Predicate | Matches a note when |
|---|---|
| `name:GLOB` | the note name (without the extension, NFC, case-insensitive) matches the glob |
| `path:GLOB` | the vault-relative path (NFC, case-insensitive) matches the glob |
| `property:KEY=VALUE` | the note is a document note and its frontmatter `KEY` has the value `VALUE` (folded) |
| `links-to:NAME` | the note resolves a link to the note `NAME` (a wikilink-form name) |
| `linked-from:NAME` | the note `NAME` resolves a link to this note |
| `tag:NAME` | the note carries the tag `NAME` or a nested tag below `NAME/` |
| `orphan` | no other note links to it (the same counting as `index`) |
| `any` | always |

Several `--where` values are joined with AND: a note is listed only when it
satisfies every predicate. A name that does not resolve to exactly one note
(`links-to:` / `linked-from:`) matches nothing — the same rule a `plan`
rule follows.

## Output

The text form starts with the count and lists the paths in vault order (the
order `index` reports the notes in):

```console
$ sieve-notes find examples/vault_wikilink --where tag:plan
notes 2
daily/2026-11-28.md
index.md
```

```console
$ sieve-notes find examples/vault_wikilink --where tag:plan --where orphan
notes 0
```

The JSON form carries `totals` (`notes` = the listed count) and `notes`
(one `path` per listed note).

## Exit codes

0 = ran (an empty list is a result, not a failure) / 2 = cannot run
(`input_not_found`, `not_a_directory`, `invalid_option`). A malformed
`--where` value is `invalid_option`; the JSON error names the `--where`
position (1-based) and the reason word of the `plan` rule grammar
(`bad_syntax`, `unknown_predicate`, `bad_glob`).

## Not in this version

No `--scope`, no tag or link extraction into the listing (use `index`,
`tags` or `graph` for the numbers), and no OR combination — several
`--where` values are AND. The closed eight words are the whole grammar.
