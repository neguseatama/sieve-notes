# The export themes (`theme='default'|'dark'|'print'`)

`export_html`, `export_vault` and `export_slides` accept `theme`
(CLI `--theme`) to pick the look of the exported HTML from three fixed
themes: `default` (the fixed minimal style, byte-identical with the
output of the versions before 0.18.0), `dark` and `print`. An unknown
value is refused with `invalid_arguments`. `export_epub` carries no
theme (passing one is `invalid_arguments`).

The base CSS inside the `<style>` element is never changed; the theme
adds one fixed override string right after it, in the same `<style>`
element. No external font is loaded and no script is added. `default`
adds nothing.

## `dark`

```
body{background:#1e1e1e;color:#ddd}a{color:#8ab4f8}pre{background:#2a2a2a}th,td{border-color:#444}blockquote{border-left-color:#555;color:#aaa}.callout{border-left-color:#4a7ab0;background:#1f2a38}hr{border-top-color:#444}
```

The page background is `rgb(30, 30, 30)`, the text `rgb(221, 221, 221)`,
the links `rgb(138, 180, 248)` (underlined), the code background
`rgb(42, 42, 42)` and the callout background `rgb(31, 42, 56)`.

## `print`

```
body{max-width:none;margin:0;padding:0;background:#fff;color:#000;font-family:"Hiragino Mincho ProN","Yu Mincho","Noto Serif CJK JP",serif;line-height:1.7}a{color:#000;text-decoration:underline}pre{background:none;border:1px solid #999;white-space:pre-wrap}blockquote{color:#000;border-left-color:#999}.callout{background:none;border:1px solid #999;border-left-width:4px}th,td{border-color:#999}h1,h2,h3,h4,h5,h6{break-after:avoid}pre,table,blockquote,.callout{break-inside:avoid}@page{margin:18mm}
```

The body is white on black in a serif stack that starts with
`"Hiragino Mincho ProN"`, the code blocks keep their line breaks with a
1px frame, and headings avoid a break right after them while code,
tables, quotes and callouts avoid being split across pages.

`export_slides` composes the style as base CSS, then the theme override,
then the slide rules (`body{max-width:none;...}` and after), so a theme
cannot break the slide layout. For `print`, the trailing
`@page{margin:18mm}` of the override is left out (the slides keep their
`@page{size:A4 landscape;margin:0}`).

With `highlight='syntax'` (see `docs/highlight.md`) one more fixed
string follows the theme override: the token colors of the highlighted
code, one set per theme (the `print` set adds the bold keyword and the
italic comment).

## Where the theme applies

The theme override is added to every document an export writes: the
pages of `export_html`, every page, the sitemap, the tag pages and the
date pages of `export_vault`, and the deck and the speaker-notes file of
`export_slides` (the notes file carries the base CSS and the theme
override, without the slide rules).
