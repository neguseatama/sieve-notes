# Renaming a note or attachment (`rename`)

The 0.9.0 `rename` changes the file name of one note or attachment and
rewrites every link that points at it, so that **every link keeps
pointing at the same target after the run**. The folder of the file
never changes — `rename` only swaps the last path component. The
default run is a dry run and writes nothing. `--execute` performs the
writes and requires `--undo-log FILE`, a new file **outside the vault**
(a log inside the vault is `invalid_option`). The undo log is the same
shape as the `apply` log, so `undo_apply_log` reverses a rename byte
for byte.

The public function is `rename_vault`.

## The CLI

```
sieve_notes.py rename PATH REL NEW_NAME [--execute] [--undo-log FILE]
                            [--no-names] [--format text|json]
```

- `PATH` — the vault.
- `REL` — the vault-relative POSIX path of the note or attachment to
  rename.
- `NEW_NAME` — the new last path component (a single segment; a `/`
  inside it is `invalid_option`).
- `--execute` — perform the rename and the rewrites; without it the
  plan is returned and nothing is written.
- `--undo-log FILE` — required with `--execute`, refused without it,
  and refused with it when `--execute` is absent. The file must sit
  outside the vault and must not exist (`output_exists`).
- `--no-names` — omit the link target strings from the output of the
  plan (kept for symmetry with `apply`; the rename plan carries no link
  strings anyway, only paths and line numbers).

## The rewrite rules

A rename changes one file name. Every link that resolved to the renamed
target before the run must still resolve to it after the run. The link
form is kept as close to the original as possible: the alias, the
heading fragment, the block ID and the page spec are kept verbatim, and
so is the link form (name-only wikilink vs path-form wikilink, `./` /
`../` style, Markdown link, embed).

| Form | Example | What `rename` does |
|---|---|---|
| name-only wikilink | `[[index]]` | kept — the new name still matches by name |
| path wikilink | `[[ideas/plan]]`, `[[ideas/plan.md]]` | the base name is swapped; the folder, the `.md` presence, the alias, the `#` fragment (heading, block ID or page spec) are kept |
| `./` `../` wikilink | `[[./plan]]`, `[[../ideas/plan]]` | recomputed from the same folder, then the base name is swapped |
| embed | `![[figures/diagram.png]]`, `![[figures/report.pdf#page=3]]` | the same rules as wikilinks; attachments are renamed too |
| Markdown link | `[t](ideas/plan.md)` | recomputed relative to the note's folder (the source folder never changes for a rename, so this is usually a base-name swap) |
| block reference | `((id))` | kept — no path inside |
| self form | `[[#sec]]`, `[t](#sec)` | kept |
| external URL | `[t](https://example.com/a)` | kept |
| empty target | `[[]]` | kept |
| code fence, inline code, math | | not counted, never rewritten |
| `%%…%%` block comment | `%%\n[[ideas/plan]]\n%%` | the lines of a block comment are skipped |
| `%%…%%` inline comment | `text %% [[ideas/plan]] %% more` | the span inside the inline pair is skipped |

What `rename` never rewrites into: it does not move the file to another
folder, it does not touch attachment bytes, and it does not edit any
text outside the link spans. The bytes of a rewritten file stay verbatim
everywhere else — the line endings (LF and CRLF), the BOM and the
encoding included: a rewrite is spliced into the file bytes at the exact
character span of the old link target.

## Ambiguous name-only links

A name-only link whose target name matches more than one note before the
rename is **ambiguous**, and a rename cannot tell which of the
candidates it points at. Such a link is never rewritten: it stays as it
was, byte for byte, and the plan lists it under `ambiguous_kept` (one
`{"path", "line"}` per occurrence). The path is the path of the note
**after** the rename (the renamed note's own ambiguous self-links are
reported under their new path).

## The plan vs the execution

The dry run assembles the post-rename vault **in memory** (the file
renamed, the link strings rewritten) and re-resolves every link. The
plan it returns carries:

- `path`, `new_name`, `new_path` — the inputs and the resulting path.
- `moves` — `{"from", "to"}` (one entry; the folder never changes).
- `rewrites` — `{"path", "line"}` per rewritten link (the path is the
  note's path **after** the rename; line is 1-based).
- `ambiguous_kept` — `{"path", "line"}` per ambiguous name-only link.
- `rewrite_count`, `ambiguous_count`.

The rewrites and the ambiguous rows are sorted by `(path, line)`. The
plan carries no link strings: only paths and line numbers.

With `--execute`, the engine re-reads the vault and hash-checks every
file against the plan (`source_changed` if any file changed, appeared
or vanished since the plan), checks the destination (no same-name file,
nothing outside the vault, no symlink on the parent chain), splices the
rewritten link strings into the note bytes through a temporary file in
the same folder, replaces the bytes in one step, then moves the file
with `os.replace`. A failure in the middle rolls the executed steps
back (the rewritten bytes, the move, newest first); what could not be
restored is reported as `leftover` rows with `write_failed`. After the
writes, the real vault is indexed exactly like the `index` command and
the link rows must agree with the verified virtual vault; a
disagreement is reported (`verification_failed`, exit code 1) and the
undo log is written so the run can be reversed.

The undo log is the same JSON shape as the `apply` log (`kind:
sieve-notes-undo-log`), so `undo_apply_log` reverses a rename: it
refuses to start when one file of the vault differs from the logged
hash (`undo_state_changed`), reverses the rewrites and the move, and
flips the log to `state: "undone"`. Running `undo` again reports
`already_undone` with exit code 0 and changes nothing.

## Rejections (the closed `RENAME_ERROR_WORDS`)

The rename is refused before any plan is built when one of the closed
`RENAME_ERROR_WORDS` applies:

- `not_found` — `REL` does not name a file the vault walk listed.
- `case_only` — `NEW_NAME` differs from the current name only in case
  (a no-op rename that a case-insensitive file system would merge
  silently). Use a different name.
- `target_exists` — a file with the same name (or one that differs
  only in case) already sits in the same folder. The case check covers
  the parent folders too, so a rename onto a name that differs only in
  case from a sibling is refused.

The existing words are reused for the rest: `invalid_option` (a
non-string argument, a `NEW_NAME` with a `/`, `--execute` without
`--undo-log`, `--undo-log` without `--execute`, or an undo log inside
the vault), `output_exists` (the undo log file already exists),
`input_not_found` and `not_a_directory` (the vault path), and
`invalid_name` with a `reason` of the closed `NAME_ERRORS` vocabulary
when `NEW_NAME` breaks a portable-name rule (`empty`,
`reserved_char`, `reserved_name`, `trailing_dot_or_space`, `too_long`).
The execution stops add the `apply` words `source_changed`,
`verification_failed`, `write_failed` and `unsupported_link` (an
ambiguous name-only link is reported as `ambiguous_kept`, not as a
stop).

## Case-insensitive file system awareness

The rename checks the destination against the **casefolded** name of
every file in the same folder, so a rename onto a name that differs
only in case from a sibling is `target_exists` — the collision a
case-insensitive file system would merge silently. The same check
catches a `case_only` rename of the file onto itself. The post-rename
listing keeps the spelling the user wrote, so the check is right on
both case-sensitive and case-insensitive file systems.

## The output

The first line is `rename dry_run`, `rename executed` or `rename
blocked`; then the counts, the move row, the rewrite rows, the
ambiguous rows and (when stopped) the `blocked` rows and `leftover`
rows:

```
rename dry_run
move ideas/plan.md -> ideas/schedule.md
rewrites 3
ambiguous_kept 0
rewrite index.md:4
rewrite index.md:5
rewrite index.md:8
```

A `rewrite` row carries the note path **after** the rename and the
1-based line. An `ambiguous` row carries the note path **after** the
rename and the 1-based line. `--format json` emits the same report as
the `notes_version: 1` contract.

## Vocabulary (closed)

The 0.9.0 command adds the closed `RENAME_ERROR_WORDS` (3): `not_found`,
`case_only`, `target_exists`. The plan word `ambiguous_kept` is the
only new plan word; it names the rows that hold the ambiguous name-only
links kept unchanged. The execution stops reuse the existing `apply`
words (`source_changed`, `verification_failed`, `write_failed`,
`unsupported_link`), and the name-rule words reuse the closed
`NAME_ERRORS` vocabulary. See `docs/vocabulary.md` and `docs/apply.md`.

## Exit codes

- `rename`: 0 = the plan was returned (or the rename was executed) /
  1 = the execution was blocked (`source_changed`,
  `verification_failed`, `write_failed`) / 2 = cannot run
  (`input_not_found`, `not_a_directory`, `invalid_option`,
  `output_exists`, `case_only`, `target_exists`, `not_found`,
  `invalid_name`).

## What this version does not do

No move across folders (use `apply` for a placement that moves a note
into another folder). No batch rename (one `rename` call swaps one
name). No rename of a folder (rename the notes inside, one at a time).
No rewrite of links inside code fences or `%%…%%` comments (they are
skipped, never rewritten).
