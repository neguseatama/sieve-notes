# The saved searches (`searches`)

A vault can carry named search conditions: one name and one description
over the `find --where` predicates, kept in
`.sieve-notes/searches.json` of the vault root (the same folder and the
same reading as `properties.json` of `docs/properties.md`). The
predicates are exactly the eight words of the `plan` rules, interpreted
by the same implementation as `find`; no new search language. Nothing
is written by the reading commands, and the write commands touch the
definition file only.

```
{"schema": 1, "searches": [
  {"name": "下書き", "where": ["property:status=draft"]},
  {"name": "下書きの x タグ", "where": ["property:status=draft", "tag:x"],
   "description": "仕上げる前のもの"}
]}
```

## The definition file

| Field | Rule |
|---|---|
| `name` | required; a string of 1..60 characters, no control character, no leading or trailing whitespace |
| `where` | required; a non-empty array of predicate strings, 1..20 of them; the array is AND |
| `description` | optional; a string of up to 200 characters |

The file carries `{"schema": 1, "searches": [...]}` with up to 100
searches in file order. An unknown key at the top level or inside one
search is `bad_schema`; the reading allows the fields above only. Two
searches whose names fold together (NFKC, case-insensitive — `Ａ` and
`a`) are `duplicate_name`, and the later one stays out of the list.

The write commands write the canonical form: indent 2, the key order
`name`, `where`, `description` (the description key rides only when
present), one trailing newline, non-ASCII characters as written. The
write goes through a temporary file in the same folder, so a failure
leaves the old file in place. A file that already matches the canonical
form is left untouched, which is why saving the same name with the same
content restores the original bytes, and why removing a search and
saving it back brings the bytes back when the search was the last one.

`--searches FILE` reads another file instead of the vault root one (the
same idea as `--schema` of the properties definition).

## The predicates

The `where` strings are the `find --where` values (see
`docs/find.md`); a predicate the grammar does not accept is stored as
written: the listing answers `invalid` with the reason word and
`diagnose --searches` reports `search_invalid` with the reason, and the
commands that evaluate the search refuse with `bad_predicate`.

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

## The commands

### `searches PATH [--counts] [--searches FILE]`

The listing: one row per search with the position in the file, the name
and the predicate count. `--counts` evaluates every search against the
current vault (one vault index serves every search) and adds
`matches=N`; a search with a broken predicate answers `invalid` with
the reason word and no count.

```console
$ sieve-notes searches examples/vault_searches --counts
searches 2
1 下書き 1 matches=2
2 下書きの x タグ 2 matches=1
```

The JSON form carries `totals` (`searches`) and, per row, `name`,
`predicates`, `where` and `description`, plus `matches` with
`--counts` and `invalid`/`reason` for a broken predicate.

### `search-run PATH NAME [--searches FILE]`

Runs one saved search. The name matches exactly (no pattern, no
folding), and the output is the `find` shape (`notes N` and the paths;
the JSON carries `totals` and `notes` with the command word
`search-run`), so a saved search and the same predicates of `find` list
the same notes.

```console
$ sieve-notes search-run examples/vault_searches 下書き
notes 2
a.md
b.md
```

### `search-save PATH NAME --where PRED [--where PRED ...] [--description TEXT]`

Saves one search. A name that folds to an existing search replaces it
in place; otherwise the search appends at the end of the file. The
default is a dry run: the action word, the resulting search count and
the names of the searches the run adds, changes or removes (the change
words ride `--lang ja|en`):

```console
$ sieve-notes search-save examples/vault_searches 下書き --where tag:x
search-save dry_run
searches 2
変わる 1
  変わる 下書き
```

`--execute` writes the definition file (the folder `.sieve-notes/` is
created when missing) and nothing else. No undo record is made; the
inverse operation brings the bytes back.

### `search-remove PATH NAME` and `search-rename PATH NAME NEW_NAME`

Remove or rename one saved search (the name matches under the same
fold as the replace of `search-save`). The rename keeps the predicates
and the description, and the search keeps its place; the new name must
not fold to another search (`duplicate_name`). The dry run is the
default; `--execute` writes the definition file only.

### `find --search NAME` and `props-apply --search NAME`

Both commands accept the predicates of one saved search as a condition:
the saved predicates join the `--where` predicates (and the
`--property` conditions of `find`) with AND, and a name the file does
not carry is `name_not_found`. `props-apply --search` selects the
targets of a batch edit the way the saved search names them.

### `diagnose --searches [--searches-file FILE]`

The saved search findings, the same construction as
`diagnose --properties`: one `search_invalid` per search whose
predicate breaks (the reason word of the `find` grammar rides the
finding) and one `search_empty` per well-formed search the current
vault matches on no note. The finding row carries the search name and
the number of the search in the file. A malformed definition file
refuses the run with the word of the defect.

## Error words

The words are closed; the whole-file defects and the write failures
exit 2, and the broken-predicate marking exits 1 on the listing.

| Word | Fires when |
|---|---|
| `bad_json` | the file is not readable JSON text |
| `bad_schema` | the shape differs, a key is unknown or `schema` is not 1 |
| `bad_name` | the name is missing, not a string, empty, longer than 60 characters, carries a control character or has leading/trailing whitespace |
| `duplicate_name` | two names fold together (NFKC, case-insensitive) |
| `bad_where` | `where` is not an array, is empty or carries a non-string |
| `bad_predicate` | a command that evaluates the search hits a predicate the grammar does not accept; the JSON error carries `search`, `predicate` and the reason word `bad_syntax`, `unknown_predicate` or `bad_glob` |
| `too_many` | the file carries more than 100 searches or one `where` carries more than 20 predicates |
| `name_not_found` | `search-run`, `search-remove`, `search-rename` or `--search` names a search the file does not carry |

## Exit codes

0 = ran / 1 = the listing marks an invalid search, or the findings of
`diagnose --searches` are present / 2 = cannot run (a broken
definition file, a missing name, a failed write,
`input_not_found`, `not_a_directory`, `invalid_option`).

## Not in this version

No reordering, no folders and no sharing of the saved searches, no
full-text search of the note bodies (the predicate list is the whole
grammar), no writing of the search results into a note, and no
editor surface (the commands and the library functions are the whole
surface).
