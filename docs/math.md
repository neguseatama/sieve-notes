# Math (LaTeX to MathML)

`latex_to_mathml(latex)` converts one LaTeX math expression to MathML with
the standard library alone (deterministic, a pure function). `export_html`,
`export_vault`, `export_slides` and `export_epub` accept `math='mathml'`
(CLI `--math mathml`) to replace rendered `$...$` and `$$...$$` expressions
with `<math>` elements; an expression that is not rendered keeps the raw
form. The original LaTeX is preserved in an `<annotation>` inside the
MathML.

## Supported notation

The closed notation set covers:

- letters, digits and the single characters `+ - = < > / | ! ' * ( ) [ ] ,
  ;` and the ones the parser passes through
- Greek letters (`\alpha` through `\Omega`, including the `var` forms)
- symbols: `\times \cdot \div \pm \mp \le \leq \ge \geq \ne \neq \approx
  \equiv \sim \to \rightarrow \Rightarrow \leftarrow \leftrightarrow
  \implies \iff \in \notin \subset \subseteq \supseteq \cup \cap
  \setminus \mid \land \wedge \lor \vee \neg \lnot \emptyset
  \varnothing \forall \exists \ldots \cdots \infty \partial \nabla`
- function names: `\sin \cos \tan \cot \sec \csc \arcsin \arccos \arctan
  \sinh \cosh \tanh \log \ln \exp \lim \max \min \sup \inf \det \gcd`
- big operators: `\sum \prod \int \oint \bigcup \bigcap` (the operators
  that take limits carry them as `munder`/`mover`)
- fractions `\frac{a}{b}`, roots `\sqrt{x}` and `\sqrt[n]{x}`
- subscripts and superscripts (`x^2`, `\alpha_1`, `x_i^2` on one base)
- fences `\left( ... \right)` with `(`, `[`, `\{`, `|`, `\|`, `\langle`,
  `\rangle` and `.` (the invisible fence)
- the brace commands `\{ \} \lbrace \rbrace`, each one as a
  non-stretching `<mo>` fence
- font variants `\mathrm{...}`, `\mathbf{...}`, `\mathbb{...}` (uppercase
  letters and `\mathbb`'s letter set)
- text `\text{...}` (escaped, emitted as `mtext`) and the upright
  operator name `\operatorname{...}` (escaped, emitted as
  `<mi mathvariant="normal">`, the same form the function names take)
- accents `\hat \bar \overline \vec \tilde`
- spaces `\,` `\:` `\;` `\ ` (the control space, `0.25em`)
  `\quad` `\qquad`
- environments `matrix`, `pmatrix`, `bmatrix`, `vmatrix`, `cases` and
  `aligned` inside `\begin{...} ... \end{...}` (rows split on `\\`, cells
  split on `&`, emitted as an `mtable`)

Anything outside the set is not rendered.

## The four reason words

An expression that is not rendered is counted under one of four reason
words:

- `empty` — the expression is empty or blank
- `unbalanced` — a brace, a fence or an environment is left open, or an
  argument is missing
- `unsupported_command` — a command outside the set above
- `unsupported_environment` — an environment outside the set above

## The `math` summary

With `math='mathml'`, `export_html`, `export_vault`, `export_slides` and
`export_epub` return a `math` summary alongside the rest of the result:

```
{"rendered": n, "not_rendered": n,
 "reasons": {"empty": n, "unbalanced": n,
             "unsupported_command": n, "unsupported_environment": n}}
```

`export_vault` and `export_epub` sum the counts over all pages and
chapters. With `math='raw'` (the default) the return value carries no
`math` key. The CLI prints the summary with `--json`.

## The annotation

Every rendered `<math xmlns="http://www.w3.org/1998/Math/MathML">` element
wraps its elements in `<semantics>` and keeps the exact input text in
`<annotation encoding="application/x-tex">...</annotation>` (with `&`, `<`
and `>` escaped). The annotation lets a reader recover the source of the
expression; the MathML elements are what the display shows.
