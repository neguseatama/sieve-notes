# The safe execution of a plan (`apply` and `undo`)

`apply PATH --rules FILE` carries out a `plan --rules` placement: the notes
move to their destinations and the links that would break are rewritten, so
that **every link keeps pointing at the same note after the run**. The
default run is a dry run and writes nothing. `--execute` performs the writes
and requires `--undo-log FILE`, a new file **outside the vault** (a log
inside the vault is `invalid_option`). `undo LOG` reverses an executed run
from its log.

```
sieve_notes.py apply PATH --rules FILE [--execute --undo-log FILE]
                      [--no-names] [--format text|json]
sieve_notes.py undo LOG [--no-names] [--format text|json]
```

`--order` and `--order-file` do not belong to `apply` (they plan an order,
not a placement): using them is `invalid_option`. `--undo-log` without
`--execute`, or `--execute` without `--undo-log`, is `invalid_option`. The
rules file follows `docs/plan.md` (the same eight predicates, the same
decoding policy). Only moves are executed — no renames, no attachment
moves, no folder deletions (a folder that emptied stays), and the
destination folder is created when it does not exist.

## The rewrite rules

The goal is one: before and after the run, every link points at the same
note (or the same attachment). On top of that, the link form is kept as
close to the original as possible. The table below lists every form the
engine counts (measured against the real engine) and what `apply` does
with it when a rewrite is needed. A link whose string still resolves to
the same note is **kept**, and a rewrite that produces the original string
is reported as `kept` too.

| Form | Example | Resolution | Rewritten to |
|---|---|---|---|
| name-only wikilink | `[[index]]` | by note name, folder independent | kept — a move never changes it |
| path wikilink | `[[ideas/plan]]`, `[[ideas/plan.md]]` | by suffix from the vault root | the target's new vault-relative path; the file name, the `.md` presence, the alias and the `#` fragment are kept verbatim |
| `./` `../` wikilink | `[[./plan]]`, `[[../ideas/plan]]` | relative to the note's folder | recomputed from the note's **new** folder (`./…`/`../…` style) |
| embed | `![[figures/diagram.png]]` | like a wikilink | the same rules; attachments never move |
| Markdown link | `[t](ideas/plan.md)` | path suffix or note name | recomputed relative to the note's new folder, always in `./`/`../` form |
| Markdown `./` `../` | `[t](./ideas/plan.md)` | relative to the note's folder | recomputed from the new folder |
| percent-encoding | `[t](my%20doc.md)` | decoded for resolution | the file name part is kept verbatim; a recomputed folder part re-encodes every character the original encoded, plus the characters that would break the link form (space, `(`, `)`, `#`, `%` for Markdown; `[`, `]`, `|`, `#`, `%` for wikilinks) |
| attachment link | `[img](figures/diagram.png)` | by name/path | recomputed when the note that holds it moves; kept otherwise |
| block reference | `((id))` | block IDs of the vault | never rewritten (no path inside) |
| self form | `[[#sec]]`, `[t](#sec)` | the note itself | kept (it follows the note) |
| external URL | `[t](https://example.com/a)` | counted, `broken` | kept — not a vault path, and its state compares as unchanged |
| empty target | `[[]]`, `[[|alias]]` | counted, `broken` (`empty_target`) | kept |
| `<…>` wrapper | `[t](<a.md>)` | counted, `broken` (the raw base carries `>`) | kept |
| code fence, inline code, math | | not counted | never rewritten |
| `%%` and HTML comments | `%% [[ideas/plan]] %%` | counted | rewritten like any other link of the line |

What `apply` never rewrites into: it does not rename files, it does not
touch attachment bytes, and it does not edit any text outside the link
spans. The bytes of a rewritten file stay verbatim everywhere else — the
line endings (LF and CRLF), the BOM and the encoding included: a rewrite
is spliced into the file bytes at the exact character span of the old link
target (the offsets walk the decoded text once, so CRLF pairs and
multi-byte characters keep their bytes). A rewritten string must be
writable in the file's own encoding; a CP932 file whose codec does not
round trip byte for byte, or a rewrite with a character the codec cannot
express, stops with `unsupported_encoding`.

## The pre-verification (both in the dry run and before the execution)

The result vault is assembled **in memory** (paths moved, link strings
rewritten) and every link is resolved again. The run stops with exit code 1
and writes nothing when any of the four checks fails; the `blocked` rows
name the reason and the affected note, link or path.

1. **The link states are identical.** Every link keeps its state
   (`resolved` → `resolved`, `broken` → `broken`, `ambiguous` →
   `ambiguous`) and its target (the note it pointed at, considered after
   the moves; an ambiguous row compares its candidate set). A move that
   would *repair* a broken link or *resolve* an ambiguity cannot be
   expressed by rewriting — the run stops with `unsupported_link`
   (`verification_failed` when the assembled vault still disagrees).
2. **The destinations are sound.** No file sits at a destination path (the
   plan reports those as `blocked_collision` and they do not move), the
   destination is inside the vault, and no path component is a symlink
   (`target_outside_vault`); a destination that cannot be created stops
   with `verification_failed`.
3. **The sources are unchanged.** The plan records the hash of every file;
   the execution re-reads the vault and compares (a file that changed,
   appeared or vanished since the plan stops with `source_changed`).
4. **The encoding survives.** Every rewritten text must be expressible in
   the encoding of its own file (`unsupported_encoding`).

## The execution

The rewritten note contents are written through a temporary file in the
same folder and replaced in one step, then the notes move into their
destinations. A failure in the middle rolls the executed steps back (the
rewritten bytes, the moves, the created folders, newest first); what could
not be restored is reported as `leftover` rows with `write_failed`. After
the writes, the real vault is indexed exactly like the `index` command and
the link rows must agree with the verified virtual vault; a disagreement
is reported (`verification_failed`, exit code 1) and the undo log is
written so the run can be reversed.

## The undo log and `undo`

The log is a JSON document (`notes_version: 1`, `kind:
sieve-notes-undo-log`) with:

- `vault` — the vault path as given to `apply` (run `undo` from the same
  working directory, or give `apply` an absolute path),
- `moves` — every move as `{"from": old path, "to": new path}`,
- `rewrites` — every rewrite as `{"note": path after the move, "line",
  "start", "end", "link_type", "before", "after"}`; `start`/`end` are the
  character offsets of the **after** string inside its line as the file
  stands after the run,
- `hashes` — the sha256 of every file of the vault as it stands right
  after the run.

The log carries no note bodies — only paths, link target strings, spans
and hashes. `undo` refuses to start when one file of the vault differs
from the logged hash (`undo_state_changed`; files added or removed count
too). The undone vault is assembled in memory and re-resolved (it must
agree with the executed state), then the rewrites are reversed (the
original strings spliced back at the logged spans) and the moves are
reversed. The log itself flips to `state: "undone"`; running `undo` again
reports `already_undone` with exit code 0 and changes nothing.

## The output

The first line is `apply dry_run`, `apply executed`, `undo undone`,
`undo already_undone` or `apply blocked` / `undo blocked`; then the counts
(`moves`, `rewritten_links`, `rewritten_notes`), the move rows, the
rewrite rows, and (when stopped) the `blocked` rows and `leftover` rows:

```
apply dry_run
moves 3
rewritten_links 4
rewritten_notes 1
move daily/2026-11-28.md -> tagged/2026-11-28.md
blocked_collision b/twins.md -> tagged
rewrite tagged/index.md:3 wikilink rewritten from=daily/2026-11-28|きょうの記録 to=tagged/2026-11-28|きょうの記録
blocked unsupported_link watcher.md:3 wikilink
leftover /tmp/…/notes/b.md
```

A `rewrite` row carries the note path **after** the move, the line, the
link kind, the result word (`rewritten` or `kept`) and the `from=`/`to=`
strings (omitted by `--no-names`). `--format json` emits the same report
as the `notes_version: 1` contract (`totals`, `plans`, `rewrites`,
`blocked`, `leftover`). The words of this version are listed in
`docs/vocabulary.md` ("Apply and undo words").

The bundled example `examples/vault_apply` collects the cases of this
document: CRLF, BOM and CP932 notes, the protected regions, the relative
and percent-encoded forms, a `blocked_collision` pair, and (with its
second rules file) the `unsupported_link` stop.
