# The predicate search (`find`)

`find PATH --where PRED` lists the notes that match the predicates. The
predicates are exactly the eight words of the `plan` rules, interpreted by
the same implementation (one matcher builder serves `plan --rules` and
`find --where`). `--property` adds the property conditions. Nothing is
written.

```
sieve_notes.py find PATH [--where PRED ...] [--property KEY ...]
                         [--search NAME] [--format text|json]
                         [--include-hidden-dirs]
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

## The property conditions

`--property KEY` and `--property KEY=VALUE` are conditions of their own,
read with the properties reader (`docs/properties.md`):

| Condition | Matches a note when |
|---|---|
| `--property KEY` | a property entry carries the key `KEY` (the key text as written, any type) |
| `--property KEY=VALUE` | a scalar value text of `KEY` is equal to `VALUE` (`string`, `number`, `boolean`, `date`), or `VALUE` is one of the elements of a `list` |

The key and the value are compared as written (no case folding, no
normalization — the spelling variants of a key are what `key_variants`
reports). An `empty` or `other` entry matches no value, and the first `=`
splits the condition: everything after it is the value. Several
`--property` values are joined with AND, with each other and with the
`--where` predicates; at least one condition is required. A condition with
an empty key is `invalid_option`; the JSON error names the `--property`
position (1-based).

## The saved search

`--search NAME` rides the predicates of one saved search of
`.sieve-notes/searches.json` (`docs/searches.md`): they join the
`--where` predicates and the `--property` conditions with AND, and the
name matches exactly. A name the file does not carry is
`name_not_found`, a predicate of the search the grammar does not accept
is `bad_predicate` (the JSON error carries the `search` number, the
`predicate` position and the reason word), and a structurally broken
definition file refuses with the word of the defect.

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
(`bad_syntax`, `unknown_predicate`, `bad_glob`). A malformed `--property`
value (an empty key) names the `--property` position. A `--search` name
the file does not carry is `name_not_found`.

## Not in this version

No `--scope`, no tag or link extraction into the listing (use `index`,
`tags` or `graph` for the numbers), and no OR combination — several
`--where` values and `--property` values are AND. The closed eight words
are the whole predicate grammar.

The `property:KEY=VALUE` predicate of the rules keeps its own reading: it
reads the single-string frontmatter values with folded keys and values
(the 0.26 reading, unchanged) and does not see lists. `--property` reads
the properties region instead.
