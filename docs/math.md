# Math (LaTeX to MathML)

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

| Group | Commands |
|---|---|
| Greek letters | `\Delta`, `\Gamma`, `\Lambda`, `\Omega`, `\Phi`, `\Pi`, `\Psi`, `\Sigma`, `\Theta`, `\Upsilon`, `\Xi`, `\alpha`, `\beta`, `\chi`, `\delta`, `\epsilon`, `\eta`, `\gamma`, `\iota`, `\kappa`, `\lambda`, `\mu`, `\nu`, `\omega`, `\phi`, `\pi`, `\psi`, `\rho`, `\sigma`, `\tau`, `\theta`, `\upsilon`, `\varepsilon`, `\varphi`, `\varpi`, `\varrho`, `\varsigma`, `\vartheta`, `\xi`, `\zeta` |
| Symbols | `\Rightarrow`, `\angle`, `\approx`, `\because`, `\cap`, `\cdot`, `\cdots`, `\circ`, `\cong`, `\cup`, `\ddots`, `\div`, `\emptyset`, `\equiv`, `\exists`, `\forall`, `\ge`, `\geq`, `\gg`, `\iff`, `\implies`, `\in`, `\land`, `\ldots`, `\le`, `\leftarrow`, `\leftrightarrow`, `\leq`, `\ll`, `\lnot`, `\lor`, `\mapsto`, `\mid`, `\mp`, `\ne`, `\neg`, `\neq`, `\notin`, `\parallel`, `\perp`, `\pm`, `\propto`, `\rightarrow`, `\setminus`, `\sim`, `\simeq`, `\subset`, `\subseteq`, `\supseteq`, `\therefore`, `\times`, `\to`, `\varnothing`, `\vdots`, `\vee`, `\wedge` |
| Letter names | `\infty`, `\nabla`, `\partial`, `\Im`, `\Re`, `\aleph`, `\ell`, `\hbar`, `\imath`, `\jmath` |
| Function names | `\arccos`, `\arcsin`, `\arctan`, `\cos`, `\cosh`, `\cot`, `\csc`, `\det`, `\dim`, `\exp`, `\gcd`, `\inf`, `\lim`, `\ln`, `\log`, `\max`, `\min`, `\sec`, `\sin`, `\sinh`, `\sup`, `\tan`, `\tanh` |
| Big operators | `\bigcap`, `\bigcup`, `\int`, `\oint`, `\prod`, `\sum` |
| Accents and lines | `\bar`, `\ddot`, `\dot`, `\hat`, `\overleftarrow`, `\overline`, `\overrightarrow`, `\tilde`, `\underline`, `\vec`, `\widehat`, `\widetilde` |
| Fences | `\lbrace`, `\rbrace`, `\lVert`, `\langle`, `\lceil`, `\lfloor`, `\rVert`, `\rangle`, `\rceil`, `\rfloor` |
| Fonts | `\mathrm`, `\mathbf`, `\mathbb`, `\boldsymbol`, `\mathcal`, `\mathfrak`, `\mathit`, `\mathscr`, `\mathsf`, `\mathtt` |
| Structures | `\atop`, `\binom`, `\bmod`, `\choose`, `\dbinom`, `\dfrac`, `\displaystyle`, `\hspace`, `\limits`, `\mathop`, `\newcommand`, `\nolimits`, `\not`, `\over`, `\overbrace`, `\overset`, `\phantom`, `\pmod`, `\pod`, `\renewcommand`, `\stackrel`, `\substack`, `\tag`, `\tbinom`, `\textstyle`, `\tfrac`, `\underbrace`, `\underset`, `\xleftarrow`, `\xrightarrow` |
| Forms | `\begin`, `\end`, `\frac`, `\left`, `\operatorname`, `\right`, `\sqrt`, `\text` |
| Spaces | `\\ `, `\,`, `\:`, `\;`, `\quad`, `\qquad`, `\!`, `\hspace{..}` |
| Environments | `Bmatrix`, `Vmatrix`, `align`, `align*`, `aligned`, `array`, `bmatrix`, `cases`, `eqnarray`, `eqnarray*`, `equation`, `equation*`, `flalign`, `flalign*`, `gather`, `gather*`, `gathered`, `matrix`, `multline`, `multline*`, `pmatrix`, `smallmatrix`, `split`, `vmatrix` |

The font commands (`\mathit` through `\mathfrak`) rewrite their letters
onto the fixed tables of the Unicode mathematical alphanumerics; the
script and the fraktur capitals the letterlike forms carry (`\mathcal{L}`
is `ℒ`) and the italic small `h` ride the same tables. The refused
commands below render nothing (the raw form stays, the report names the
command): `\bcancel`, `\boxed`, `\cancel`, `\color`, `\colorbox`, `\fbox`, `\href`, `\includegraphics`, `\require`, `\sout`, `\textcolor`, `\url`, `\verb`, any command whose name starts with `html`, the
environments `CD`, `alignat`, `alignat*`, `subequations`, `displaymath`, `math` and every command outside the two tables.

Anything outside the set is not rendered.

## The equation environments

The equation environments of `align`, `align*`, `flalign`, `flalign*`, `eqnarray`, `eqnarray*`, `equation`, `equation*`, `multline`, `multline*`, `gather*`, `Vmatrix`, `smallmatrix` draw now. The render rides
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

The environments `CD`, `alignat`, `alignat*`, `subequations`, `displaymath`, `math` stay outside the drawn set and answer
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
- `macro_recursion` — a `\newcommand` body that expands itself

## The result

`latex_to_mathml(latex)` returns a dict with the keys `command`, `mathml`,
`reason` and `state`: `command` names the first command or environment
that stopped the render (`None` for the other reasons), `mathml` is the
element (empty when not rendered), `reason` carries one of the five words
above (or `None`) and `state` is `rendered` or `not_rendered`. The macro
definitions (`\newcommand`, `\renewcommand`) of one formula ride that
formula only; a body that expands itself stops with `macro_recursion`.

## The `math` summary

With `math='mathml'`, `export_html`, `export_vault`, `export_slides` and
`export_epub` return a `math` summary alongside the rest of the result:

```
{"rendered": n, "not_rendered": n,
 "reasons": {"empty": n, "unbalanced": n,
             "unsupported_command": n, "unsupported_environment": n}}
```

A formula that stops under `macro_recursion` rides the same summary (the
reason count appears when it occurs). `export_vault` and `export_epub`
sum the counts over all pages and chapters. With `math='raw'` (the
default) the return value carries no `math` key. The CLI prints the
summary with `--json`.

## The math check

`diagnose --checks math` (with `markdown`, `attachments`, `duplicates`, `mermaid`, `math`, `chart`, `canvas` as the full list) adds one
`math_not_rendered` finding per expression the conversion cannot render:
the note, the note line, the `reason` and the `command`. The body of the
expression is not reported. The counts and the findings ride the report
only when the check runs; without the check the output is byte-identical
to the report without it.

## The unicode fallback

`latex_to_unicode(latex)` turns a simple expression into the Unicode
text (the surfaces without MathML): the Greek letters, the symbols, the
superscript and subscript digits and letters (`x^2` is `x²`, `a_i` is
`aᵢ`), `\sqrt{..}` as `√(..)` and the fractions whose numerator
and denominator reduce to one character (`\frac{1}{2}` is `1/2`). The
whole expression converts or nothing does; the return value is
`{"text", "state"}` with `state` `"converted"` or `"not_converted"`.

## The annotation

Every rendered `<math xmlns="http://www.w3.org/1998/Math/MathML">` element
wraps its elements in `<semantics>` and keeps the exact input text in
`<annotation encoding="application/x-tex">...</annotation>` (with `&`, `<`
and `>` escaped). The annotation lets a reader recover the source of the
expression; the MathML elements are what the display shows.
