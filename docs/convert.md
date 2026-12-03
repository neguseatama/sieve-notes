# Conversion rules and properties

`convert FILE --to outline|document -o OUT` is a pure conversion through the
block tree. It writes a new file and never modifies the original. An existing
output file is never overwritten (exit code 2, `output_exists`).

## Indentation

- `--indent tab|2|4` selects the indentation of one level. The default is
  **2** (two spaces).
- One indentation level is read as one tab or two spaces.
- The official documentation describes nesting in the outliner form through
  the Tab key and does not state the indentation characters in the file
  (see "Not covered" in `docs/formats.md`).

## Document → outline

- A heading becomes an item carrying the heading marker (`- # Title`). The
  content below the heading becomes its children.
- A paragraph becomes one item (the second and later lines stay as
  continuation lines under the item).
- A list item becomes a child item of the preceding paragraph (or heading).
  Nesting is kept as item nesting.
- Code, math, tables, quotes and HTML are placed as they are inside one item
  (continuation lines are indented; blank lines inside math are kept).
- An ordered item (`1.` / `1)`) loses its number, becomes a plain item, and
  is counted in `ordered_list_became_bullets`.
- A list directly under a heading (or the root) becomes a paragraph when
  converted back, so `list_became_paragraphs` is reported per item.
- When a separate run split by a blank line attaches to the same parent,
  `lists_merged` is reported once for each.
- Anything that cannot be mapped to the structure is not dropped; it is kept
  as text (see below).

## Outline → document

- An item that starts with a heading marker becomes a heading.
- An item with children becomes a paragraph followed by a list of the children.
- An item without children becomes a paragraph.
- Deep nesting becomes nested lists (two-space indentation, canonical form).
- When the content of an item starts with a fence, `$$`, quote, table,
  comment or HTML marker, it is restored as a block of literal text. A math
  range inside an item is restored as its own block of literal lines, so
  that the round trip stays a fixed point.
- Continuation lines are restored by stripping the item's depth + 1 levels
  of indentation.
- Raw root lines (kept lines) are preserved in place, with consecutive ones
  forming one block.
- Blocks are joined by exactly one blank line (canonical form).
- **Text is never split into sentences.** The unit is the paragraph and the
  list item.

## Kept (structures preserved as text)

Structures that cannot be mapped are not dropped. They are kept as literal
text and reported by kind and count with fixed words:

- `kept_as_text_fold_state` — `collapsed:: true` lines.
- `kept_as_text_block_id` — a trailing `^id` and `id:: <value>` lines.
- `kept_as_text_properties` — other `key:: value` lines.
- `kept_as_text_frontmatter` — the frontmatter block.
- `kept_as_text_unsupported` — comments (`%%…%%` and HTML comments), rules and
  callouts. **Comments are counted here.**

Lines kept as raw lines (frontmatter, properties, comments, rules) are not
wrapped into items; they stay in place at column 0. As a result, observing
the output again can change the dialect detection when kept lines are
present (see the detection rule in `docs/vocabulary.md`). Callouts alone are
placed inside an item in the same form as a quote (the text does not change).

## Properties

- **P1**: A canonical document (LF line endings, ATX headings, `-` lists, one
  blank line between blocks) made only of headings, paragraphs, nested lists
  with an introductory paragraph, code, math, tables and quotes is
  byte-identical after document → outline → document.
- **P2**: For any input, every round trip after the first matches the
  output of the first (a fixed point).
- A structure whose shape changes on a round trip is never changed silently;
  it is reported with a fixed word and a count. The words are exactly
  `list_became_paragraphs`, `ordered_list_became_bullets` and
  `lists_merged`.
- The characters of the text do not change. Only the marker of a numbered item
  (such as `1.`) is dropped as structure and reported in
  `ordered_list_became_bullets`.

## The round-trip check (`--check`)

`convert FILE --to DIALECT --check` converts the file to the target dialect
and back and reports whether the block structure survives the round trip.
It writes nothing (`-o` and `--strict` together with `--check` are
`invalid_option`, exit code 2).

The block structure is the sequence of block kind and depth that `blocks`
reports. The check compares that sequence of the original with the sequence
of the round-trip result and answers:

- `round_trip same` — every block kept its kind and depth (exit code 0).
- `round_trip differs` — at least one block changed kind or depth, or the
  block count changed; the `blocks_shifted` count names the blocks that do
  not line up (exit code 1).

A file that is already in the target dialect stops with
`already_in_target` (exit code 2), like the conversion itself. The check is
an observation: it does not say which side of the round trip moved a block,
and it does not change the conversion behavior. The known `differs` case is
an outline whose items carry `collapsed::` / `id::` / other `key:: value`
properties: the property lines are kept as text in the document form and
come back as different blocks.

```console
$ sieve-notes convert examples/vault_mixed/overview.md --to outline --check
round_trip same
blocks_shifted 0
```

```console
$ sieve-notes convert examples/vault_outline/meeting.md --to document --check
round_trip differs
blocks_shifted 3
```

## Exit codes

- 0 = converted (the output was written) / with `--check`: the round trip
  kept the block structure (`same`).
- 1 = with `--strict`, something was reported under `kept_as_text_*` or a
  shape change (in this case the output is **not** written) / with
  `--check`: the round trip moved blocks (`differs`).
- 2 = cannot run (no input, the output exists, the encoding is not accepted,
  the dialect is already the target: `already_in_target`, or an invalid
  option combination).
