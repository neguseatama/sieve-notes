"""Generate ``docs/math.md``: the command tables the math conversion
carries.

The tables come from the closed vocabulary of the engine (the same
dicts and tuples the parser reads), so the page cannot drift from the
code.  Run ``python3 tools/math_tables.py`` (writes the page in place).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import sieve_notes as sn  # noqa: E402

PAGE = ROOT / "docs" / "math.md"


def names(*sources):
    out = []
    for src in sources:
        out.extend(src)
    return ", ".join("`\\" + n + "`" if not n.startswith("\\") else "`" + n + "`"
                     for n in out)


def build():
    greek = ", ".join("`\\%s`" % n for n in sorted(sn._LATEX_GREEK))
    symbols = ", ".join("`\\%s`" % n for n in sorted(sn._LATEX_SYMBOLS))
    letters = ", ".join("`\\%s`" % n for n in
                        tuple(sorted(sn._LATEX_MI_SYMBOLS)) +
                        tuple(sorted(sn._LATEX_MI_MORE)))
    funcs = ", ".join("`\\%s`" % n for n in sorted(sn._LATEX_FUNCS))
    bigops = ", ".join("`\\%s`" % n for n in sorted(sn._LATEX_BIGOPS))
    accent_names = tuple(sorted(set(sn._LATEX_ACCENTS) |
                                 set(sn.MATH_ACCENT_COMMANDS)))
    accents = ", ".join("`\\%s`" % n for n in accent_names)
    fences = ", ".join("`\\%s`" % n for n in
                       tuple(sorted(sn._LATEX_BRACE_CMDS)) +
                       tuple(sorted(sn.MATH_FENCE_COMMANDS)))
    fonts = ", ".join("`\\%s`" % n for n in
                      ("mathrm", "mathbf", "mathbb") +
                      tuple(sorted(sn.MATH_FONT_COMMANDS)))
    structures = ", ".join("`\\%s`" % n for n in
                           tuple(sorted(sn.MATH_STRUCTURE_COMMANDS)))
    forms = ", ".join("`\\%s`" % n for n in
                      tuple(sorted(sn.MATH_FORM_COMMANDS)))
    spaces = ", ".join("`\\%s`" % n for n in
                       ("\\ ", ",", ":", ";", "quad", "qquad", "!"))
    spaces += ", `\\hspace{..}`"
    envs = ", ".join("`%s`" % n for n in
                     tuple(sorted(sn._LATEX_ENVS)))
    equation_envs = ", ".join("`%s`" % n for n in sn.MATH_EQUATION_ENVS)
    refused = ", ".join("`\\%s`" % n for n in sorted(sn.MATH_REFUSED_COMMANDS))
    refused_envs = ", ".join("`%s`" % n for n in sn.MATH_REFUSED_ENVS)
    reasons = ", ".join("`%s`" % n for n in sn.MATHML_REASON_WORDS)
    checks = ", ".join("`%s`" % n for n in sn.DIAGNOSE_CHECKS)

    rows = [
        ("Greek letters", greek),
        ("Symbols", symbols),
        ("Letter names", letters),
        ("Function names", funcs),
        ("Big operators", bigops),
        ("Accents and lines", accents),
        ("Fences", fences),
        ("Fonts", fonts),
        ("Structures", structures),
        ("Forms", forms),
        ("Spaces", spaces),
        ("Environments", envs),
    ]
    table = ["| Group | Commands |", "|---|---|"]
    for group, cmds in rows:
        table.append("| %s | %s |" % (group, cmds))

    text = f"""# Math (LaTeX to MathML)

`latex_to_mathml(latex)` converts one LaTeX math expression to MathML with
the standard library alone (deterministic, a pure function). `export_html`,
`export_vault`, `export_slides` and `export_epub` accept `math='mathml'`
(CLI `--math mathml`) to replace rendered `$...$` and `$$...$$` expressions
with `<math>` elements; an expression that is not rendered keeps the raw
form. The original LaTeX is preserved in an `<annotation>` inside the
MathML.

## The commands

The conversion accepts the closed set below and nothing else (one row
per group, the names the engine reads):

{chr(10).join(table)}

The font commands (`\\mathit` through `\\mathfrak`) rewrite their letters
onto the fixed tables of the Unicode mathematical alphanumerics; the
script and the fraktur capitals the letterlike forms carry (`\\mathcal{{L}}`
is `ℒ`) and the italic small `h` ride the same tables. The refused
commands below render nothing (the raw form stays, the report names the
command): {refused}, any command whose name starts with `html`, the
environments {refused_envs} and every command outside the two tables.

Anything outside the set is not rendered.

## The equation environments

The equation environments of {equation_envs} draw now. The render rides
the same forms the table environments carry, so the MathML of one
environment matches the MathML of the environment it rides (the
annotation keeps the input as it was written):

| Environment | Draws as |
|---|---|
| `align`, `align*`, `flalign`, `flalign*`, `eqnarray`, `eqnarray*` | the `aligned` table (`columnalign="right left"`) |
| `equation`, `equation*` | the body as one expression (no table) |
| `multline`, `multline*`, `gather*` | the `gather` table (one centered column) |
| `Vmatrix` | the `vmatrix` form with the double bars (`‖`) |
| `smallmatrix` | the plain `matrix` table |

The environments {refused_envs} stay outside the drawn set and answer
`unsupported_environment` (the `alignat` pair keeps its argument
outside the closed set too).

## The reason words

An expression that is not rendered is counted under one of five reason
words:

- `empty` — the expression is empty or blank
- `unbalanced` — a brace, a fence or an environment is left open, or an
  argument is missing
- `unsupported_command` — a command outside the set above
- `unsupported_environment` — an environment outside the set above
- `macro_recursion` — a `\\newcommand` body that expands itself

## The result

`latex_to_mathml(latex)` returns a dict with the keys `command`, `mathml`,
`reason` and `state`: `command` names the first command or environment
that stopped the render (`None` for the other reasons), `mathml` is the
element (empty when not rendered), `reason` carries one of the five words
above (or `None`) and `state` is `rendered` or `not_rendered`. The macro
definitions (`\\newcommand`, `\\renewcommand`) of one formula ride that
formula only; a body that expands itself stops with `macro_recursion`.

## The `math` summary

With `math='mathml'`, `export_html`, `export_vault`, `export_slides` and
`export_epub` return a `math` summary alongside the rest of the result:

```
{{"rendered": n, "not_rendered": n,
 "reasons": {{"empty": n, "unbalanced": n,
             "unsupported_command": n, "unsupported_environment": n}}}}
```

A formula that stops under `macro_recursion` rides the same summary (the
reason count appears when it occurs). `export_vault` and `export_epub`
sum the counts over all pages and chapters. With `math='raw'` (the
default) the return value carries no `math` key. The CLI prints the
summary with `--json`.

## The math check

`diagnose --checks math` (with {checks} as the full list) adds one
`math_not_rendered` finding per expression the conversion cannot render:
the note, the note line, the `reason` and the `command`. The body of the
expression is not reported. The counts and the findings ride the report
only when the check runs; without the check the output is byte-identical
to the report without it.

## The unicode fallback

`latex_to_unicode(latex)` turns a simple expression into the Unicode
text (the surfaces without MathML): the Greek letters, the symbols, the
superscript and subscript digits and letters (`x^2` is `x²`, `a_i` is
`aᵢ`), `\\sqrt{{..}}` as `√(..)` and the fractions whose numerator
and denominator reduce to one character (`\\frac{{1}}{{2}}` is `1/2`). The
whole expression converts or nothing does; the return value is
`{{"text", "state"}}` with `state` `"converted"` or `"not_converted"`.

## The annotation

Every rendered `<math xmlns="http://www.w3.org/1998/Math/MathML">` element
wraps its elements in `<semantics>` and keeps the exact input text in
`<annotation encoding="application/x-tex">...</annotation>` (with `&`, `<`
and `>` escaped). The annotation lets a reader recover the source of the
expression; the MathML elements are what the display shows.
"""
    return text


def main():
    PAGE.write_text(build(), encoding="utf-8")
    print("wrote", PAGE)


if __name__ == "__main__":
    main()
