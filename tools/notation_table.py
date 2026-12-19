"""Generate ``docs/notation.md``: the notation forms the exports
render.

One row per fixture note (one minimal input per notation, one file
under ``tests/fixtures/notation/``); the table carries the forms the
default exports render as their HTML appearance.  Run:
``python3 tools/notation_table.py`` (writes the page in place).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "notation"
PAGE = ROOT / "docs" / "notation.md"

# (fixture id, row label) of the rendered forms, in the order the
# help's sections carry them
ROWS = [
    ("wl-note", "Link to a note"),
    ("wl-alias", "Link with a display name"),
    ("wl-heading", "Link to a heading"),
    ("wl-block", "Link to a block"),
    ("wl-same-heading", "Link to a heading in the same note"),
    ("wl-same-block", "Link to a block in the same note"),
    ("block-id-line", "Block identifier on a paragraph"),
    ("md-link", "Markdown link"),
    ("angle-url", "Bare URL in angle brackets"),
    ("em-note", "Note embed"),
    ("em-note-heading", "Embed of a heading section"),
    ("em-note-block", "Embed of a block"),
    ("em-image-w", "Image embed with a width"),
    ("em-image-xy", "Image embed with width and height"),
    ("em-pdf-page", "PDF embed with a page"),
    ("em-audio", "Audio embed"),
    ("em-video", "Video embed"),
    ("emph-highlight", "Highlight"),
    ("emph-strike", "Strikethrough"),
    ("emph-bold-italic", "Bold, italic, and both"),
    ("cm-inline", "Inline comment (renders away)"),
    ("cm-multiline", "Multi-line comment (renders away)"),
    ("co-note", "Callout"),
    ("co-fold-minus", "Foldable callout (collapsed)"),
    ("co-fold-plus", "Foldable callout (open)"),
    ("co-nested", "Nested callouts"),
    ("co-custom", "Callout of an unlisted type (renders as note)"),
    ("task-basic", "Tasks (open and complete)"),
    ("task-custom", "Custom task marks (any mark completes)"),
    ("list-nested", "Nested bullet list"),
    ("list-ordered-nested", "Nested numbered list"),
    ("quote-nested", "Nested blockquote"),
    ("hr", "Horizontal rule"),
    ("table-align", "Table with aligned columns"),
    ("table-pipe", "Pipe inside a table cell"),
    ("table-link", "Links inside a table cell"),
    ("fn-def", "Footnote with a definition"),
    ("fn-inline", "Inline footnote"),
    ("math-inline", "Inline math (the source stays)"),
    ("math-block", "Display math block (the source stays)"),
    ("math-inline-display", "Inline display math (the source stays)"),
    ("code-fence", "Code block"),
    ("code-lang", "Code block with a language"),
    ("code-inline", "Inline code"),
    ("mermaid", "Mermaid source block (kept)"),
    ("tag-basic", "Tag"),
    ("tag-nested", "Nested tag"),
    ("esc-html", "HTML escaping"),
    ("esc-backslash", "Backslash escape"),
    ("emoji", "Emoji"),
    ("br-2space", "Hard line break (two trailing blanks)"),
    ("br-backslash", "Hard line break (trailing backslash)"),
    ("wl-folder", "Link to a note in a folder"),
    ("wl-extension", "Link to a note with the extension"),
    ("wl-case", "Link to a note (a different letter case)"),
    ("wl-non-md", "Link to an attachment"),
    ("wl-nested-heading", "Link to a nested heading"),
    ("wl-alias-highlight", "Link alias with a highlight"),
    ("wl-heading-link", "Link inside a heading"),
    ("em-alias-note", "Note embed with an alias"),
    ("em-image-alt", "Image embed with an alt text"),
    ("em-image-alt-size", "Image embed with an alt text and a size"),
    ("em-nest", "Note embed inside an embed"),
    ("list-star", "Bullet list with asterisks"),
    ("list-plus", "Bullet list with plus signs"),
    ("list-start3", "Numbered list starting at 3"),
    ("list-item-code", "Code block inside a list item"),
    ("list-item-quote", "Quote inside a list item"),
    ("list-loose", "Loose list item (a paragraph continues)"),
    ("task-nested", "Nested tasks"),
    ("task-link", "Link inside a task"),
    ("co-no-title", "Callout without a title"),
    ("co-list", "Callout with a list"),
    ("co-code", "Callout with a code block"),
    ("co-type-list", "Callout types"),
    ("co-type-alias", "Callout type aliases"),
    ("hd-setext-eq", "Setext heading (equals)"),
    ("hd-setext-dash", "Setext heading (dashes)"),
    ("hd-inline", "Formatting inside a heading"),
    ("hd-jump", "Heading level jump"),
    ("code-tilde", "Code block with tildes"),
    ("code-indent", "Indented code block"),
    ("code-fence-inner", "Notation inside a code block"),
    ("html-comment", "HTML comment (renders away)"),
    ("math-escape", "Escaped dollar sign"),
    ("math-currency", "Dollar amounts (not math)"),
    ("math-multiline", "Display math with several lines"),
    ("tb-code", "Code inside a table cell"),
    ("tb-emph", "Formatting inside a table cell"),
    ("tb-image", "Image inside a table cell"),
    ("tb-br", "Line break inside a table cell"),
    ("tb-header-only", "Table with a header only"),
    ("fn-multi", "Footnote with several paragraphs"),
    ("fn-twice", "Footnote referenced twice"),
    ("fn-def-only", "Footnote definition without a reference"),
    ("fn-ref-only", "Footnote reference without a definition"),
    ("fm-basic", "Front matter (stays out of the body)"),
    ("fm-nested", "Front matter with a nested value"),
    ("fm-types", "Front matter with typed values"),
    ("fm-unclosed", "Unclosed front matter (renders as a rule and text)"),
    ("meta-dash-later", "Dashes later in the note"),
    ("ch-fullwidth", "Full-width space"),
    ("ch-zero-width", "Zero-width characters"),
    ("ch-bare-url", "Bare URL (links)"),
    ("ch-blank-line", "Blank line with spaces"),
]


def written_form(stem):
    """One fixture's minimal input as a table cell.

    The cell wraps the written form in backticks; a form whose text
    carries a backtick run wraps in a run one longer than the longest
    one the text carries, so the code fences and the inline code of
    the written form stay visible in the rendered page."""
    text = (FIXTURES / (stem + ".md")).read_text(encoding="utf-8")
    text = text.replace("|", "\\|").rstrip("\n")
    longest = 0
    run = 0
    for ch in text:
        if ch == "`":
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    wrap = "`" * (longest + 1)
    body = "<br>".join(text.split("\n"))
    if text.startswith("`") or text.endswith("`"):
        # the wrap run and a backtick run of the text must not fuse
        return wrap + " " + body + " " + wrap
    return wrap + body + wrap


def build_page():
    lines = [
        "# The notation forms the exports render",
        "",
        "The default exports turn the notation forms the Obsidian help",
        "documents document into their HTML appearance. One fixture note",
        "carries one minimal input per form (`tests/fixtures/notation/`),",
        "and the table (this page, `docs/notation.md`) is generated from",
        "them by `tools/notation_table.py`.",
        "",
        "| Notation | Written form |",
        "| --- | --- |",
    ]
    for stem, label in ROWS:
        lines.append("| %s | %s |" % (label, written_form(stem)))
    lines.append("")
    return "\n".join(lines)


def main():
    PAGE.write_text(build_page(), encoding="utf-8")
    print("wrote", PAGE.relative_to(ROOT), "(%d rows)" % len(ROWS))


if __name__ == "__main__":
    main()
