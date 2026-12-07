# The editor engine: safe reading, writing and incremental observation

The 0.7.0 engine added the library core an editor program uses to open,
edit and save notes; 0.8.0 adds the measurement of the body, the
listings of the one-pass index and two refusal fixes of the new-note
checks. These are public functions of the `sieve_notes`
module — there is no new command and nothing in the CLI output changes.
The words below join the closed vocabulary of `docs/vocabulary.md`.

## The reading core (`open_note`)

`open_note(vault, relpath)` reads one note and reports what an editor
needs to save it back without touching any byte outside the text:

- `text` — the note body with the line breaks normalized to `\n`.
- `encoding` — `utf-8` or `cp932` (the same decode policy the observation
  uses: UTF-8 BOM, then UTF-8, then CP932, then refusal).
- `bom` — whether the file starts with a UTF-8 BOM.
- `newline` — `lf`, `crlf` or `none`. `none` means the file carries no
  line break at all; such a file stays editable, and a save writes the
  line breaks the text carries (`lf` behaviour).
- `sha256` — the hash of the bytes as they sit on disk. The save compares
  it against the disk state, so the value is what makes the save safe.
- `mode` — `editable` or `read_only`.

A note the editor must not save back comes as `mode` `read_only` with a
`reason` of the closed six-word vocabulary and without content fields:

| Reason | Meaning |
|---|---|
| `symlink` | the note or a folder on its path is a symbolic link |
| `outside_vault` | the path escapes the vault (`..`, an absolute path, a drive path) |
| `too_large` | the file is over the engine's file size limit |
| `unsupported_encoding` | the bytes are not UTF-8 and not CP932 |
| `mixed_newline` | LF and CRLF line breaks are mixed, or a lone CR stands in the file (the `newline` field then reports `mixed`) |
| `unreadable` | the operating system refuses to read it |

The line-break shapes the reading core accepts are exactly the ones a
byte-faithful save can reproduce:

| Shape | `newline` | Editable |
|---|---|---|
| LF only | `lf` | yes |
| CRLF only | `crlf` | yes |
| no line break | `none` | yes |
| LF and CRLF mixed, or a lone CR | `mixed` | no (`mixed_newline`) |

The observation reads every one of these files the same way (it folds CR
and CRLF to LF at the entry), so a mixed file is counted by `index` while
the editor keeps it read-only. A path that does not name a file reports
the error word `input_not_found`.

## The save family (`save_note`, `save_note_as`, `create_note`)

`save_note(vault, relpath, text, *, expected_sha256, encoding, bom,
newline, overwrite=False)` runs four steps:

1. The save refuses (`external_change`, nothing written) unless the bytes
   on disk still carry `expected_sha256`. `overwrite=True` skips the check
   for a change the user confirmed explicitly.
2. The text is encoded with the `encoding`, `bom` and `newline` the note
   was opened with. A character the codec cannot carry — or one the codec
   does not carry back unchanged — refuses the save (`unencodable`) with
   the line and column (1-based, in code points) of the first one.
3. The bytes go through a temporary file in the same folder, are read back
   and compared, inherit the permissions of the note and replace it with
   `os.replace` in one step.
4. Every failure leaves the note byte-identical, leaves no temporary file
   behind and reports `write_failed` with a cause: `permission`,
   `locked` (a sharing or lock violation), `no_space` or `other`.

Result words: `saved` (with the new `sha256`), `external_change`,
`unencodable`, `write_failed`, `read_only`. A note `open_note` calls
`read_only` cannot be saved (`read_only` with the same reason); a note
that vanished from the disk is an external change like any other, and with
`overwrite=True` the save recreates it.

`save_note_as(vault, new_relpath, text, *, encoding, bom, newline)` saves
under a new path. An existing name — or one that differs only in case —
is never written (`exists`), the portable name rules apply
(`invalid_name`), and the parent folders are created when missing.

`create_note(vault, relpath, text="", *, newline="lf")` creates a note as
UTF-8 without a BOM. The name rules are the names every system accepts:

| Word | Rule |
|---|---|
| `empty` | an empty path or an empty segment (`a//b`) |
| `reserved_char` | one of ``\ / : * ? " < > |`` or a control character in a segment (`/` separates segments) |
| `reserved_name` | a Windows reserved name with or without an extension (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`), and a `.` segment |
| `trailing_dot_or_space` | a segment ending in `.` or a space |
| `too_long` | a segment over 255 UTF-8 bytes |

`create_note` and `save_note_as` refuse a path outside the vault
(`outside_vault`; a parent folder that is a symbolic link counts as
outside for `create_note` because the write would land there) and refuse
an existing name or one that differs only in case (`exists`) — the case
check covers the parent folders too, so `OK/other.md` next to an `ok`
folder is refused: a case-insensitive file system would merge the two.

The name rules are judged before the inside/outside decision, so a name
the rules refuse is reported as a name: `create_note(v, "a:b.md")`
reports `invalid_name` / `reserved_char` (a one-letter prefix before a
colon is not a drive path here), and `../x.md` keeps reporting
`outside_vault`.

## Recovery files (outside the vault)

While the user types, the editor can keep a recovery file outside the
vault:

- `write_recovery(recovery_dir, vault, relpath, text, *, base_sha256)`
  writes the recovery file of one note: a JSON document with the keys
  `base_sha256`, `relpath` and `text` (ascending, `ensure_ascii` off),
  written through a temporary file and replaced in one step. The file name
  is the hash of the absolute vault path and the note path, so the same
  note always maps to the same file. A folder inside the vault is refused
  (`recovery_inside_vault`) — the engine only writes into the vault when
  the user saves.
- `list_recovery(recovery_dir, vault=None)` lists the recovery files by
  file name. With `vault`, an entry of that vault also carries
  `base_unchanged` — whether the original note still carries the base
  hash (a note that moved on, or is gone, reports `False`) — and a folder
  inside the vault is refused. Entries of other vaults carry `None` there.
- `discard_recovery(recovery_dir, vault, relpath)` removes the recovery
  file of one note and reports whether a file was removed.
- `should_write_recovery(changes_since_last, idle_seconds, *,
  change_limit, idle_limit)` is the pure decision to flush: enough changes
  since the last one, or any change and enough idle time. The clock is
  never read — the caller owns both numbers.

## Incremental observation (`build_vault_index`)

`build_vault_index(vault, **options)` walks the vault once — the same
walk, the same reading, the same exclusion and skip rules and the same
per-note parse as `index` — and returns a `VaultIndex`:

- `index.resolve_note(relpath, text)` resolves one buffer (the unsaved
  text of the note being edited) against the index and returns the row
  `index --explain` prints for a note with exactly this content: the state
  and per-type counts, the backlinks, the per-note counters and one
  `broken_links` row per link that is not resolved — the same words, the
  same reasons and the same candidates. No other note is read again.
- `index.update_note(relpath, text)` folds a saved note into the index
  (headings, block IDs, links and counters); a path the index does not
  know yet joins it. It returns the row of the saved text.
- `index.backlinks(relpath)` reports the backlinks of the stored view. A
  link can only contribute to a note when its lookup key matches the
  note's folded path, a suffix of it, or one of its block IDs, so only
  those stored links are resolved — the result is exact while the cost
  stays with the contributors.
- `index.rebuild()` reads the vault again (the whole pass of a fresh
  build) — the way to pick up changes made outside the editor and to
  refresh every backlink after a batch of saves.

The contract of the incremental observation: **after any edit, the row of
`resolve_note` is exactly the row `index --explain` prints for a vault in
which the note on disk carries the same text.** The observation-side calls
never write a file.

## The listings (`note_paths`, `attachment_paths`)

`index.note_paths()` returns the vault-relative paths of the notes the
observation read, and `index.attachment_paths()` the files the
observation counts as attachments — both in ascending order, from the
same walk the index was built with. The exclusion rules (the hidden
folders and the default exclusions) are the ones `index` uses, so a
folder tree needs no walk of its own. A note the walk listed but the
observation could not read (too large, unreadable, unsupported encoding)
stays out — the same notes the rows of `index` report — and a note that
joins through `update_note` is listed from then on. Attachments are
never read. Nothing is written.

## The token estimate (`estimate_tokens`)

`estimate_tokens(text)` returns the size estimate a display can show while
the user types: every ASCII code point counts 1 and every other code point
counts 6, and the sum divided by 4 is rounded up — about 0.25 token per
ASCII and 1.5 tokens per other character. The three factors live in one
place in the module. An empty
text is 0; counting is per code point, not per grapheme cluster. The value
is a rough guide; the wording around it belongs to the display.

## The measurement (`text_metrics`)

`text_metrics(text, *, encoding="utf-8", bom=False, newline="lf")`
measures the body the editor keeps in its buffer and returns a dict with
exactly four integer keys — pure data for a display to word as it likes
(no "about" or "KB" here, no clock):

| Key | Value |
|---|---|
| `chars` | the code points of the text without the line-break characters (`\n` and `\r`) |
| `lines` | 0 for an empty text; otherwise the number of `\n` plus one, minus one when the text ends with a line break (`"a\n"` is 1, `"a\nb"` is 2, `"\n"` is 1). A lone `\r` is not a line break here — exactly what a buffer shows; the saved bytes normalize it (see `bytes`) |
| `bytes` | what a save of the same text would write with the given `encoding`, `bom` and `newline` — the same encoding path as `save_note`, so the BOM and CRLF count — or `None` when a character cannot be encoded (the same criterion as `unencodable`) |
| `tokens` | the value of `estimate_tokens(text)` |

Expectations: `""` → 0/0/0/0; `"a\n"` → 1/1/2/1; `"あ\n"` with utf-8 and
LF → 1/1/4/2; the same with cp932 and CRLF → 1/1/4/2; the same with
utf-8, BOM and CRLF → 1/1/8/2; and `"あ😀"` with cp932 carries `bytes`
`None`. A misuse — a non-string text, an unknown `encoding`, a non-bool
`bom`, `cp932` with a BOM, or `newline` outside `lf`/`crlf`/`none` — is
the existing word `invalid_option`.

## What this version does not do

No screens (the editor itself), no delete, rename or move (the range of
`apply`), no automatic per-save refresh of every backlink (`rebuild()`
does that on demand), no file watching, no concurrent editing, no note
formatting or completion, no preview rendering, no `pack`.
