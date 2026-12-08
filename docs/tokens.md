# Tokens, the body measurement and the diet

The 0.8.1 helpers `estimate_tokens`, `text_metrics` and `diet_text` are public
names of the `sieve_notes` module. This document states the formulas they
implement and the words they use; the implementation lives in
`sieve_notes.py`. The token estimate is the same value `index` reports as
`math_inline` and the editor engine uses for its display.

## The token estimate (`estimate_tokens`)

`estimate_tokens(text)` returns a non-negative integer. The formula:

```
T = ceil((ASCII_count + 6 * non_ASCII_count) / 4)
```

- `ASCII_count` is the number of code points of `text` with an ordinal below
  128 (each costs 1).
- `non_ASCII_count` is the number of remaining code points (each costs 6).
- The sum is divided by 4 and rounded up (the ceiling of the integer
  division). An empty text is 0.
- Counting is per code point, not per grapheme cluster; a combining sequence
  counts as one code point per character.

The value is a rough guide, not a measurement of any specific model; the
wording around it belongs to the display. The three factors (1, 6, 4) live
in one place in the module.

## The body measurement (`text_metrics`)

`text_metrics(text, *, encoding="utf-8", bom=False, newline="lf")` returns
a dict with exactly four integer keys. The body an editor keeps in its
buffer is the input; no clock, no screen, no rounding beyond the token
estimate.

| Key | Value |
|---|---|
| `chars` | the code points of `text` without the line-break characters (`\n` and `\r`) |
| `lines` | 0 for an empty text; otherwise the number of `\n` plus one, minus one when the text ends with a line break (`"a\n"` is 1, `"a\nb"` is 2, `"\n"` is 1). A lone `\r` is not a line break here — exactly what a buffer shows; the saved bytes normalize it (see `bytes`) |
| `bytes` | what a save of the same text would write with the given `encoding`, `bom` and `newline` — the same encoding path as `save_note`, so the BOM and CRLF count — or `None` when a character cannot be encoded (the same criterion as `unencodable`) |
| `tokens` | the value of `estimate_tokens(text)` |

A misuse — a non-string text, an unknown `encoding`, a non-bool `bom`,
`cp932` with a BOM, or `newline` outside `lf` / `crlf` / `none` — is the
existing word `invalid_option`.

## The diet (`diet_text`)

`diet_text(text)` returns a deterministic, idempotent rewrite that removes a
small set of redundant characters without changing any link. The four rules
of the closed `DIET_RULES` vocabulary are applied in order:

1. `fullwidth_alnum` — fullwidth ASCII letters and digits become their ASCII
   equivalents (a global rule; no protected span is touched).
2. `trailing_space` — trailing spaces and tabs of each line are stripped,
   except a Markdown hard break (two or more trailing spaces when the next
   non-blank line is non-empty).
3. `blank_runs` — runs of two or more blank lines collapse to one blank
   line, except inside protected blocks (code fences, math blocks and the
   like).
4. `space_runs` — runs of two or more ASCII spaces or tabs in the middle of
   a line collapse to one space, except inside protected spans (inline code,
   inline math, link spans).

Each rule is guarded by the link set Φ: if applying the rule would change
the set of `(link_type, target, fragment, alias)` tuples the diet must
preserve, the rule's output is discarded and the rule reports `applied: 0`.
The return value carries the before and after `text_metrics`, the integer
`saved_tokens`, the integer `saved_percent` and an `applied` dict (1 per
rule that actually changed the text, 0 otherwise).

### The diet formulas

Let `T(S) = estimate_tokens(S)` and let `f` be one run of `diet_text`. The
saved token count and the saved percent are:

```
ΔT = max(0, T(S) - T(f(S)))
R = (200 * ΔT + T(S)) // (2 * T(S))    when T(S) > 0
R = 0                                  when T(S) = 0
```

`R` is the integer round-half-up of `100 * ΔT / T(S)` — the rounding that
keeps `R` whole without floating point. When `ΔT` is 0 the percent is 0
whatever `T(S)` is (the empty text included).

### Idempotency

A second run on the output of a first run is a fixed point:

```
f(f(S)) = f(S)
```

This is confirmed by the tests of this version (the `applied` dict of the
second run is all zeros and the text does not change). It is not a theorem:
the rules were tuned so the second run does nothing, and the tests pin the
expectation. A future version that changes a rule must keep the property or
drop the claim.

### What the diet never touches

The link set Φ is preserved rule by rule: a wikilink, an embed, a Markdown
link or a block reference keeps its target, fragment and alias. Protected
blocks (frontmatter, code fences, math blocks, tables, comments, callouts,
quotes, HTML) and protected spans (inline code, inline math, link spans)
keep their bytes verbatim. A Markdown hard break is kept. The line ending
shape of the input (a trailing newline or not) is preserved.

## Not in this version

No floating point, no model-specific token count, no character-level
estimate beyond the ASCII / non-ASCII split, and no performance numbers —
the formulas are what the code does; the cost in time and memory is
measured against a real vault, not stated here.
