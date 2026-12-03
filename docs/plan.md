# The placement and order plans (`plan`)

`plan PATH` prints a plan: either where each note could be placed (from a
small rules file) or in which order the notes of each folder would stand.
It only plans — no file is moved, renamed or written, and no file is created.

```
sieve_notes.py plan PATH ( --rules FILE | --order KEY | --order-file FILE )
                         [--reverse] [--scope DIR] [--strict] [--format text|json]
                         [--include-hidden-dirs]
```

Exactly one of `--rules`, `--order`, `--order-file` must be given (zero or
two or more are `invalid_option`). `--reverse` belongs to `--order` and
`--strict` belongs to `--rules`; using them with the other modes is
`invalid_option`.

## The placement plan (`--rules FILE`)

The rules file is UTF-8 (a BOM is accepted; the same decoding policy as for
notes). One rule per line, at most 200 rules; lines whose first characters
are `#` (with or without leading spaces) and blank lines are ignored:

```
# comment
path:daily/*            => journal
property:type=book      => books/read
links-to:Index          => indexed
tag:inbox               => inbox
orphan                  => inbox
```

Each line is `PREDICATE => DESTINATION-FOLDER`. The rules are tried from the
top and the first match wins. The destination is a relative folder path with
`/` separators (`.` is the root); the file name is never changed. A missing
rules file is `input_not_found`.

### The eight predicates

| Predicate | Matches when |
|---|---|
| `name:GLOB` | the note name (the last path component without the extension) matches the glob; case-insensitive, NFC; `fnmatch` rules |
| `path:GLOB` | the path from the vault root (with `/` separators and the extension) matches the glob; `*` also spans `/` |
| `property:KEY=VALUE` | the note is a document-form note whose leading `---` block sets `KEY: VALUE` to the single string VALUE (whitespace and one pair of surrounding quotes are stripped; the comparison is case-insensitive). Lists, flow collections and empty values count as no value; outline-form notes never match |
| `links-to:NAME` | the note holds at least one resolved link to the note that NAME resolves to (the same resolution as a wikilink). When NAME does not resolve to exactly one note, the predicate matches nothing |
| `linked-from:NAME` | the note receives at least one resolved link from that note (same rule) |
| `tag:NAME` | the note carries the tag `NAME` or a nested tag below `NAME/` (`tag:inbox` matches `inbox` and `inbox/to-read`, not `inboxes`). NAME is read like a frontmatter item: one leading `#` and the trailing `/` are dropped, then NFC and casefold; the name must satisfy the tag name rules of `docs/tags.md`, otherwise the rule is `bad_syntax`. Both tag kinds count (body and frontmatter) |
| `orphan` | the note has no incoming resolved links from other notes (the same definition as the orphan count of `index`) |
| `any` | always |

### The four state words

| Word | Meaning |
|---|---|
| `move` | the matched destination differs from the current folder |
| `stay` | the matched destination is the current folder |
| `unmatched` | no rule matched (counted only, never listed) |
| `blocked_collision` | the destination path is taken (see below) |

The destination path (`destination / file name`) is compared with the path
of every file that is in the vault right now (notes and attachments alike —
also with a file that will move away in the same plan) and with the
destination of every earlier `move` of the same run; the comparison folds
NFC and case. The notes are processed in ascending path order, so the first
note takes the destination and the later ones are blocked. A
`blocked_collision` note stays where it is, also in the link computation
below. (In practice a collision comes from notes and earlier moves: a
destination path always carries the `.md` extension and attachments never
do.)

### The links after the planned moves

The plan reports what would happen to every link of the vault if all `move`
notes were placed at their destinations (both ends of a link are
re-resolved):

- `links_before` and `links_after` — the link counts by state
  (`resolved`, `broken`, `ambiguous`, `fragment_missing`) before and after.
- `changed_links` — every link whose state changes, with the note containing
  the link (its path before the move), the line, the link kind, and the
  target of the link before (`from`) and after (`to`) the move; `null` when
  there is no target in that state. Sorted like the `broken_links` of
  `index`. A link that keeps its state is not listed, even when its target
  moved.
- `transitions` — the counts per state change (for example
  `resolved→broken`); zero pairs are not emitted.

Name-only wikilinks (`[[index]]`) keep resolving after a move; path-form
links break when their path no longer matches; two equal names can make a
suffix resolution `ambiguous`; a relative link follows the note that holds
it.

### Output and exit codes

The text form starts with the counts (`notes`, `move`, `stay`, `unmatched`,
`blocked_collision`, `links_before`, `links_after`, one `transitions` line
per change), followed by one line per `move` and per `blocked_collision`
(`move PATH -> DEST rule=N`, N is the rule's line in the rules file), and
one `changed` line per changed link. `stay` and `unmatched` notes appear as
counts only. The JSON form carries the same content as structure
(`notes_version: 1`, `command: "plan"`, `mode: "rules"`).

### `--explain` (rules mode)

`--explain` keeps the whole output above and adds two things, in the text
form after `links_after` (the rule table) and after the
`blocked_collision` rows (the unmatched rows):

- `rule N matched=M` — one line per rule of the rules file, rules without a
  single match included. `M` is the number of notes this rule decided (the
  first matching rule wins), so the sum of the `matched` counts is the
  number of notes minus the `unmatched` ones. `N` is the rule's line in the
  rules file, the same number the `move` rows carry.
- `unmatched PATH` — one line per note that no rule decided, in vault
  order (the order `index` reports the notes in).

The JSON form carries the same two things as `rule_matches`
(`{"rule": N, "matched": M}` per rule) and `unmatched_notes`
(`{"path": ...}` per note). Without `--explain` both fields are absent and
the output is the plain rules output.

Exit codes: 0 = plan printed / 1 = with `--strict`, at least one `move` or
`blocked_collision` / 2 = cannot run (`invalid_option`, `input_not_found`,
`not_a_directory`, `unsupported_encoding`, `invalid_rules`).

A rule defect stops the plan with `invalid_rules` and names the line and a
closed reason word: `bad_syntax`, `unknown_predicate`, `bad_glob`,
`bad_destination`, `too_many_rules`. A destination may not start with `/`,
contain `..`, `\`, be empty, or use a Windows reserved name (`CON`, `COM1`,
...).

## The order plan (`--order KEY` / `--order-file FILE`)

Each folder (the notes directly inside it) gets its ranking; files are not
moved and names are not changed.

| Key | Value | Default direction |
|---|---|---|
| `name` | the note name (NFC, case-insensitive) | ascending |
| `links` | the outgoing resolved note-to-note links (self links excluded; the same counting as the graph edges) | descending |
| `backlinks` | the incoming resolved links from other notes (the same counting as `index`) | descending |
| `heading` | the first heading; a note without a heading stands last | ascending |
| `size` | the file size in bytes | descending |

Notes with the same value keep the name order (ascending, not flipped by
`--reverse`); `--reverse` flips only the direction. `--order-file FILE`
takes a reference order, one note name or path per line (resolved like a
wikilink): the listed notes get the positions 1, 2, ... in file order and
the unlisted notes follow in name order; the positions are shared by all
folders, so the same number means the same place in the reference order. A
line that resolves to nothing (or to a note that is already ranked) counts
in `unresolved_lines` and is not used. `--reverse` with `--order-file` is
`invalid_option`.

The text form prints `folder PATH` and then one line per note
(`  RANK PATH VALUE`; no value for `--order-file`, `-` for a note without a
heading). The folders are sorted by path with the root first. The JSON form
(`mode: "order"`) carries `key` (the key word, or `null` for
`--order-file`), the `folders` list with `rank`/`path`/`value` per note and
`unresolved_lines`. Exit codes: 0 = printed / 2 = cannot run.
