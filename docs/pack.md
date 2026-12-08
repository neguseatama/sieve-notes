# Packing materials for an AI (`pack`, `templates`, `diet`, `chunks`)

The 0.8.1 commands pick a selection of notes, format each one at a chosen
granularity, wrap the bodies with stable delimiters, and write the result
to a new file outside the vault. A receipt records every input that
influences the output (the selection, the granularity, the template, the
goal and the constraints); `pack --verify` re-runs the receipt against the
same vault and reports whether the output is reproduced byte for byte. The
public functions are `pack_vault`, `pack_verify`, `pack_diff`,
`list_templates`, `load_template`, `diet_text`, `chunks`, `estimate_tokens`
and `text_metrics`.

## The material format

Each selected note becomes one block in the materials text:

```
%%--note path=index.md granularity=full sha256=ab12cd34--%%
<body>
%%--end--%%
```

- The opening line is `%%--note path=<rel> granularity=<gran> sha256=<8>--%%`
  followed by one `\n`. The `<rel>` is the vault-relative POSIX path; the
  `<gran>` is one of the four granularities; the `<8>` is the first eight
  hex characters of the sha256 of the body bytes (UTF-8, LF line endings).
- The body follows as-is. At the `full` granularity the body is byte-identical
  to the disk note (after the shared decode policy and LF normalization);
  at the other granularities the body is the formatted extract.
- The closing line is `%%--end--%%` followed by one `\n`. A single `\n`
  separates the body from the closing line, so the body always ends with a
  line break.

Concatenating the blocks of the selected notes (in the selection order)
yields the materials text. When a template is given, the materials text and
the other context values replace the matching placeholders of the template
body (one pass, no re-expansion); the template body itself never appears
unsubstituted in the output.

## Granularity (exactly four)

| Granularity | Body of one note |
|---|---|
| `full` | the whole body of the note, byte-identical to the disk bytes (after LF normalization) |
| `sections` | the joined sections whose heading text matches one of the requested `--section` headings; a missing heading stops with `no_sections` |
| `outline` | the heading lines of the note, each followed by a newline, in order |
| `info` | a fixed block of nine fields: `path`, `title`, `tags`, `out_links`, `in_links`, `chars`, `lines`, `bytes`, `tokens` (the last four are the `text_metrics` of the body) |

The default granularity is `full`. The CLI of this version exposes `full`
through `--granularity`; `sections`, `outline` and `info` are reachable
through the library API and the templates that select them.

## Selection

The selection is a deterministic pipeline. Every step narrows the set, and
every step uses the same closed vocabulary as `index`, `find` and `plan`:

1. `roots` (repeatable) — the relative paths the selection starts from. At
   least one is required; an unknown root or an empty list stops with
   `bad_selection`.
2. `component` (flag) — when set, the weakly connected component of the
   link graph that holds each root joins the selection (the same components
   the `graph` command reports).
3. `hops N` (default 0) — follow resolved links for `N` levels in the given
   `direction`. A note already in the selection is not traversed again.
4. `direction` (default `out`) — `out` follows outgoing links, `in` follows
   incoming links, `both` follows both.
5. `where` (repeatable) — the eight predicates of `plan` and `find`
   (`name`, `path`, `property`, `links-to`, `linked-from`, `tag`, `orphan`,
   `any`), joined with AND. A note stays in the selection only when it
   matches every predicate.
6. `exclude` (repeatable) — the relative paths to drop, last.

An empty selection at the end stops with `bad_selection`. The selection
order is the ascending POSIX path order (the same order `index` reports).

## The receipt

The receipt is a JSON document (UTF-8, LF, sorted keys, two-space indent)
with the keys below. Note bodies are never in the receipt; the per-note
list carries the path, the sha256 of the body bytes and the source
(`disk` or `buffer`) so `pack_verify` can re-read the vault and compare
byte for byte.

| Key | Value |
|---|---|
| `engine_version` | the `NOTES_VERSION` of the engine that wrote the receipt |
| `selection` | `roots`, `hops`, `direction`, `component`, `where`, `exclude` |
| `granularity` | the granularity per note path |
| `section_headings` | the requested section headings (or `null`) |
| `diet` | whether the diet was applied |
| `template` | `{name, sha256}` or `null` |
| `goal` | the goal text (or `""`) |
| `constraints` | the constraints text (or `""`) |
| `values` | the `--ask` values and the `select:` choices |
| `notes` | one `{path, sha256, source}` per selected note |
| `output` | `{sha256, tokens}` of the final text |

The receipt carries every input that influences the output. Re-running
`pack_vault` with the parameters of the receipt reproduces the same bytes
when none of the inputs changed; `pack_verify` is the helper that does
exactly that.

## `pack_verify`

`pack_verify(vault, receipt)` re-runs `pack_vault` with the parameters
recorded in the receipt and compares the output. It returns one of two
results (the closed `PACK_VERIFY_WORDS` vocabulary):

- `reproduced` — every disk note's sha256 still matches, no buffer note
  was used, the template body's sha256 still matches and the output sha256
  still matches.
- `changed` — at least one of the closed `PACK_VERIFY_CAUSES` causes is
  present: `note_changed` (a disk note's sha256 differs), `note_missing`
  (a path is gone), `template_changed` (the template body's sha256
  differs), `buffer_not_verifiable` (a buffer note was used in the
  original pack and cannot be re-read).

The CLI form `pack --verify RECEIPT PATH` exits 0 when `reproduced`, 1 when
`changed` and 2 on a usage error (a missing receipt, a malformed JSON
document, a wrong argument count).

## `pack_diff`

`pack_diff(receipt_a, receipt_b)` compares two receipts note by note and
returns `{notes: {relpath: state}, counts: {...}}`. The state of one note
is one of the closed `NOTE_DIFF_STATES` vocabulary (`added`, `removed`,
`changed`, `same`), the same words `diff` uses for two vaults. The
comparison is by sha256 only; two notes with the same body but a different
granularity are `same`.

## Inspection (exactly four)

The inspection reports what the user might want to know before sending the
materials to an AI:

| Word | One count per |
|---|---|
| `outside_reference` | a resolved outgoing link whose target is not in the selection |
| `broken_link` | a selected note with at least one broken link |
| `placeholder_unfilled` | a `{{ask:LABEL}}` or `{{select:OPTS}}` placeholder the `--ask` values did not fill |
| `over_budget` | a chunk that exceeds the `--budget` token limit (only when `--budget` is given) |

The CLI `pack` command prints the note count, the token count and the four
inspection counts to stdout. The materials body and the input values never
reach stdout or stderr — they go only to the output file (and the optional
receipt file).

## Templates (exactly eleven)

The bundled templates live in `sieve_notes/templates/`. Each one has a
frontmatter block with `name` and `description`, and a body that carries
the placeholders of the closed `PACK_PLACEHOLDER_WORDS` vocabulary plus the
`ask:`, `ask?:` and `select:` forms. `templates` lists them; `load_template`
returns the body of one.

| Name | Description |
|---|---|
| `basic` | 素材をそのまま提示する基本のテンプレート |
| `check` | 素材の事実関係を確認するテンプレート |
| `transform` | 素材を別の形式へ書き直すテンプレート |
| `rewrite` | 素材の表現を整え直すテンプレート |
| `research` | 素材から調査の糸口を取り出すテンプレート |
| `design` | 素材を元に構成案を練るテンプレート |
| `triage` | 素材を優先度順に仕分けるテンプレート |
| `summarize` | 素材を短くまとめるテンプレート |
| `document` | 素材を元に短い文書を構成するテンプレート |
| `math_verify` | LaTeX 数式の証明を段階的に検証するテンプレート |
| `fix_from_diff` | 診断と差分を元に修正案を提示するテンプレート |

### Placeholder variables (closed)

The substitution is one pass: a value is substituted as-is, and no
placeholder inside a value is re-expanded.

| Placeholder | Replaced by |
|---|---|
| `{{materials}}` | the materials text (the joined note blocks) |
| `{{note.count}}` | the number of selected notes |
| `{{note.paths}}` | the selected note paths, one per line |
| `{{context.diagnostics}}` | the `diagnose` findings of the vault (one line per finding) |
| `{{context.changes}}` | the `pack_diff` of the previous receipt and the current selection (only when `_previous_receipt` is in `values`) |
| `{{goal}}` | the `--goal` text |
| `{{constraints}}` | the `--constraints` text |
| `{{ask:LABEL}}` | the value of `--ask LABEL=VALUE`; an unfilled one stops with `ask_missing` |
| `{{ask?:LABEL}}` | the value of `--ask LABEL=VALUE`, or empty when not given |
| `{{select:A\|B\|C}}` | the chosen option, or the first option whose label appears in `values`; an unfilled one stops with `ask_missing` |

An unknown placeholder stops with `unknown_placeholder`. A template whose
`{{ask:}}` is not filled by any `--ask` value stops with `ask_missing` and
the `placeholder_unfilled` inspection reports the labels.

## Vocabulary (closed)

The 0.8.1 commands add these closed sets; no other word is emitted.

| Set | Words |
|---|---|
| `DIET_RULES` (4) | `fullwidth_alnum`, `trailing_space`, `blank_runs`, `space_runs` |
| `PACK_GRANULARITIES` (4) | `full`, `sections`, `outline`, `info` |
| `PACK_DIRECTIONS` (3) | `out`, `in`, `both` |
| `PACK_INSPECTION_WORDS` (4) | `outside_reference`, `broken_link`, `placeholder_unfilled`, `over_budget` |
| `PACK_VERIFY_WORDS` (2) | `reproduced`, `changed` |
| `PACK_VERIFY_CAUSES` (4) | `note_changed`, `note_missing`, `template_changed`, `buffer_not_verifiable` |
| `PACK_ERROR_WORDS` (7) | `no_sections`, `unknown_template`, `unknown_placeholder`, `ask_missing`, `bad_selection`, `output_exists`, `output_inside_vault` |
| `PACK_PLACEHOLDER_WORDS` (7) | `materials`, `note.count`, `note.paths`, `context.diagnostics`, `context.changes`, `goal`, `constraints` |
| `PACK_TEMPLATE_NAMES` (11) | the names of the table above |

The existing error words `input_not_found`, `not_a_directory` and
`invalid_option` are reused (the same words `index` and `find` use). The
existing `output_exists` is reused for an existing output file or an
existing receipt file.

## Exit codes

- `pack`: 0 = the materials file (and the optional receipt) were written /
  2 = cannot run (`input_not_found`, `not_a_directory`, `invalid_option`,
  `output_exists`, `output_inside_vault`, or any `PACK_ERROR_WORDS`).
- `pack --verify`: 0 = reproduced / 1 = changed / 2 = cannot run.
- `templates`: **0 = listed (1 is not used) / 2 = cannot run**.
- `diet`: 0 = the dieted file was written / 2 = cannot run (`input_not_found`,
  `output_exists`, `invalid_option`).
- `chunks`: 0 = the chunk files were written / 2 = cannot run
  (`input_not_found`, `output_exists`, `invalid_option`).

## Not in this version

No streaming output, no template authoring (the eleven templates are the
whole set), no diet on the materials text directly (the `--diet` flag of
`pack` diets each note before formatting), and no chunking across note
boundaries (one note body, one chunk series).
