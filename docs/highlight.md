# The code highlighting (`highlight none|syntax`)

`export_html`, `export_vault`, `export_slides` and `export_epub` accept
`highlight='none'|'syntax'` (CLI `--highlight none|syntax`). The default
`none` keeps the bytes the 0.20.0 exports produce: the fenced code keeps
the plain escaped body. An invalid value is refused with
`invalid_arguments`.

With `highlight='syntax'`, a fenced code block whose fence carries a
language wraps its tokens in fixed `<span>` forms. The language is the
first word of the fence info string, read case-insensitively (`Python`
names `python` too). A block of a language outside the list (a `ruby`
block), a block whose first word is not in the list, and a block with no
language stay unhighlighted, and so does the code outside the fenced
blocks (the inline code spans keep their plain form).

## The languages

The list is the constant `HIGHLIGHT_LANGUAGES` (the word, then the
aliases that name the same language):

| word | aliases |
|---|---|
| `python` | `py` |
| `json` | (none) |
| `javascript` | `js` |
| `shell` | `sh`, `bash`, `zsh` |
| `yaml` | `yml` |
| `css` | (none) |
| `typescript` | `ts` |
| `sql` | (none) |
| `html` | `xml`, `svg` |
| `toml` | (none) |
| `rust` | `rs` |
| `go` | (none) |
| `java` | (none) |
| `c` | `h` |

## The tokens

Four classes ride the fixed class names:

- `tok-k` — the keyword (the word list of the language, and the `true`,
  `false`, `null` words)
- `tok-s` — the string
- `tok-c` — the comment
- `tok-n` — the number

Everything else (the names, the symbols, the whitespace) stays unwrapped.
The scan is a plain regular expression pass and nothing runs; a wrapped
token carries only escaped text, so stripping the tags and decoding the
entities gives the original code back: every space, newline and symbol
stays as written. The HTML escaping follows the code body form (`&`, `<`,
`>`, `"`).

The rules per language (a string ends at the closing quote of its own
line, so an unterminated string ends at the line end; a block comment
without its close runs to the end of the text):

- `python` — the `#` comments; the `"…"` and `'…'` strings (a `\` escape
  keeps the quote chase going); the keywords of the language's hard
  keyword list with `True`, `False`, `None` (the soft keywords `match`
  and `case` stay unwrapped, and so does a string prefix letter); the
  decimal, the hex, the octal, the binary and the imaginary numbers.
- `json` — the `"…"` strings; `true`, `false`, `null`; the numbers (a
  leading minus rides the number). No comment form.
- `javascript` — the `//` line comments and the `/* … */` block
  comments; the `"…"` and `'…'` strings (a template literal stays
  unwrapped); the keyword list with `true`, `false`, `null` (`undefined`
  and the other names stay unwrapped); the `0x`/`0o`/`0b` forms and the
  decimal numbers (a BigInt `n` rides the number). A regular expression
  literal stays unwrapped.
- `shell` — the `#` comments (a `#` at the line start or right after a
  blank; a `#` inside a word stays); the `"…"` strings and the `'…'`
  strings (no escapes inside the single quotes); the control keywords
  (`case`, `coproc`, `do`, `done`, `elif`, `else`, `esac`, `fi`, `for`,
  `function`, `if`, `in`, `select`, `then`, `time`, `until`, `while`).
  The command and the built-in names (an `echo`) and the `$variables`
  stay unwrapped, and there is no number form.
- `yaml` — the `#` comments (the same blank rule as the shell); the
  `"…"` and `'…'` strings; `true`, `false`, `null`; the numbers. The
  anchors, the aliases and the tags stay unwrapped.
- `css` — the `/* … */` comments; the `"…"` and `'…'` strings; the
  numbers with their units (`12px`, `1.5em`; a `%` stays outside the
  number). The property and the value names (a `red`) and the hex colors
  stay unwrapped, and there is no keyword form.
- `typescript` — the same scan as the `javascript` one, with the type
  words of the language added to the keyword list (`interface`, `type`,
  `enum`, `implements`, `readonly`, `declare`, `namespace`,
  `abstract`, `as`, `keyof`, `satisfies`, `infer`, `override`,
  `accessor`, `asserts`; the type names a `number` or a `string` stay
  unwrapped).
- `sql` — the `-- …` line comments and the `/* … */` block comments;
  the `'…'` strings (no escapes; a doubled quote is two strings); the
  keywords of the statement vocabulary (`SELECT`, `FROM`, `WHERE`,
  `JOIN`, `GROUP BY`, `ORDER BY`, `INSERT`, `UPDATE`, `DELETE`,
  `CREATE TABLE`, `AND`, `OR`, `NOT`, `NULL` and the rest), read
  case-insensitively (`select` and `SELECT` wrap the same); the
  numbers. The names (a column, a table) and the double-quoted
  identifiers stay unwrapped.
- `html` (`xml`, `svg`) — only the `<!-- … -->` comments and the
  attribute strings inside a tag (the `"…"` and `'…'` between `<` and
  `>`); the tag names, the attribute names and a quote outside a tag
  stay unwrapped, and so does a processing instruction's punctuation.
  One tag region ends at the closing `>` outside the strings, or at
  the end of its line.
- `toml` — the `#` comments; the `"…"` strings (a `\` escape keeps
  the quote chase going) and the `'…'` strings (no escapes); the
  numbers; `true` and `false`. The bare keys, the `[table]` headers
  and the `=` stay unwrapped, and there is no keyword form beyond the
  two booleans.
- `rust` — the `// …` line comments and the `/* … */` block comments;
  the `"…"` strings (a `\` escape keeps the quote chase going); the
  keyword list with `true`, `false`, `self` and `Self`; the `0x`/
  `0o`/`0b` forms and the decimal numbers (the `1_000` underscores
  ride the number). A lifetime (`'a`) and a character literal (`'x`)
  stay unwrapped, and so do the attribute forms (`#[derive(...)]`).
- `go` — the `// …` line comments and the `/* … */` block comments;
  the `"…"` strings and the raw `` `…` `` strings (a raw string runs
  across the lines, an unterminated one runs to the end of the text);
  the keyword list with `nil`, `true`, `false`; the `0x`/`0o`/`0b`
  forms and the decimal numbers.
- `java` — the `// …` line comments and the `/* … */` block comments
  (the `/** … */` form rides the same block scan); the `"…"` strings;
  the keyword list with `null`, `true`, `false`; the `0x` form and the
  decimal numbers (the `L`, `f`, `d` suffix letter rides the number).
  A character literal (`'x'`) stays unwrapped.
- `c` — the `// …` line comments and the `/* … */` block comments; the
  `"…"` strings and the `'…'` character strings; the keyword list
  with `sizeof` and `NULL`; the `0x` form and the decimal numbers. A
  preprocessor line (`#include <stdio.h>`) stays unwrapped, and so
  does the `#` itself.

## The colors

In the syntax mode the exports append one fixed token-color string to
the `<style>` element, right after the theme override (the same place
the footnote rule rides), so the colors follow the theme. The three
strings:

- `default`:
  `.tok-k{color:#cf222e}.tok-s{color:#0a3069}.tok-c{color:#6e7781}.tok-n{color:#0550ae}`
- `dark`:
  `.tok-k{color:#ff7b72}.tok-s{color:#a5d6ff}.tok-c{color:#8b949e}.tok-n{color:#79c0ff}`
- `print` (the shown colors; the string adds the bold form on the
  keyword rule and the italic form on the comment rule):
  `.tok-k{color:#000;font-weight:bold}.tok-s{color:#444}.tok-c{color:#777}.tok-n{color:#222}`

The print theme adds the bold keyword and the italic comment so the
printed page keeps the kinds apart too. `export_epub` carries the
`default` string in the book's stylesheet. The `none` mode keeps the
0.20.0 style bytes.

## The counts

The return value carries `highlight` in the syntax mode (and only
there): `{"blocks": n, "languages": {...}, "plain": n}` — the blocks
that were highlighted, the per-language counts of them (the canonical
names only, the languages that came up only, the ascending order), and
the blocks that stayed unhighlighted (the languages outside the list and
the blocks without a language). `export_vault` sums the counts over
every selected note and `export_epub` over every chapter;
`export_slides` sums over the slides. The code blocks that an
`embeds='expand'` expansion inlines ride the same totals. With
`highlight='none'` the return value carries no `highlight` key.
