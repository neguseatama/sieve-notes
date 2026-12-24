#!/usr/bin/env python3
"""sieve_notes.py — Sieve Notes 0.32.0 (stage 1: observation, conversion,
the safe execution of plans, the editor engine, and packing materials).

Command-line tool and library for Markdown note vaults.

- `index PATH`   : observes the relations of a vault (notes, links, backlinks,
                                      broken links, orphans) and the counts of
                                      math ranges. `--explain` adds the reason
                                      of every broken link; `--scope` reports
                                      one folder out of the whole-vault
                                      resolution; `--aliases` resolves a
                                      name-only link that no file name matches
                                      through the `aliases` frontmatter values.
- `diagnose PATH`: the health findings of a vault (the count per finding
                                      kind first, then one line per finding;
                                      nothing is written). `--checks` adds the
                                      optional kinds (`markdown`,
                                      `attachments`, `duplicates`),
                                      `--require-key` adds `missing_front_key`,
                                      `--properties` adds the property
                                      findings of the definition file
                                      (`.sieve-notes/properties.json` or
                                      `--schema FILE`).
- `find PATH`    : the notes that match predicates (the same predicates as
                                      `plan`; nothing is written). `--search NAME`
                                      rides the predicates of one saved search
                                      (`.sieve-notes/searches.json`).
- `searches PATH`: the saved searches of the vault (the name and the
                                      predicate count of every search; nothing is
                                      written). `--counts` adds the note count of
                                      every search in the current vault, and
                                      `--searches FILE` reads another file.
- `search-run PATH NAME`: runs one saved search (the `find` output shape;
                                      the name matches exactly; nothing is written).
- `search-save PATH NAME --where PRED ...`: saves one search (a search of the
                                      same name is replaced in place, a new one
                                      appends at the end). `--description TEXT`,
                                      `--searches FILE` and `--execute` are
                                      optional; the default is a dry run.
- `search-remove PATH NAME` / `search-rename PATH NAME NEW_NAME`: removes or
                                      renames one saved search (the dry run is
                                      the default; `--execute` writes the
                                      definition file only).
- `diff PATH_A PATH_B`: the difference between two vault observations
                                      (not a line diff of the bodies).
- `blocks FILE`  : the block tree (closed vocabulary; note bodies are not emitted).
- `convert FILE` : document <-> outline conversion (writes a new file;
                                      the original file is never modified).
                                      `--check` only reports whether the
                                      round trip keeps the block structure.
- `graph PATH`   : the link graph of a vault as svg, dot, mermaid or json
                                      (a new file with `-o`; nothing else is written).
- `plan PATH`    : a placement plan from rules, or a per-folder order plan
                                      (plans only; nothing is moved). `--explain`
                                      adds the per-rule match counts.
- `tags PATH`    : the tags of a vault (the `#tag` marks in bodies and the
                                      `tags` frontmatter lists, with notes and
                                      occurrence counts; nothing is written).
- `props FILE`   : the properties of one note (the leading `---` YAML or
                                      `+++` TOML region: the type and the
                                      editable flag of every key; nothing is
                                      written). `--values` adds the value
                                      texts.
- `props-inventory PATH`: the keys of a vault in aggregate (the note count
                                      per key, the found types, the top values
                                      and the spelling variants; nothing is
                                      written). `--values` adds the value
                                      texts, `--top N` caps the value rows
                                      (the default is 20).
- `props-apply PATH --ops FILE`: applies property ops to the selected notes.
                                      The default is a dry run that shows the
                                      changed lines of the property region
                                      (the body is never emitted); `--execute`
                                      writes and requires `--undo-log FILE`
                                      outside the vault. `--note REL` and
                                      `--where PRED` select the targets, and
                                      `--format yaml|toml` names the region
                                      a note without properties gets.
- `apply PATH`   : executes a `plan --rules` placement safely: the links that
                                      would break are rewritten so that every
                                      link keeps pointing at the same note.
                                      The default is a dry run; `--execute` writes
                                      and requires `--undo-log FILE` outside the
                                      vault.
- `undo LOG`     : reverses an executed `apply` from its undo log (the vault
                                      must be untouched since the execution).
- `pack PATH`    : packs a selection of notes into one materials file with a
                                      receipt (writes a new file outside the
                                      vault; the receipt lets `pack --verify`
                                      reproduce the output byte for byte).
                                      `--verify RECEIPT PATH` re-runs a receipt.
- `templates`    : lists the pack templates (name and description).
- `diet FILE`    : writes a dieted copy of one note (writes a new file;
                                      the link set is unchanged).
- `chunks FILE`  : splits one note body into token-budgeted chunk files in a
                                      new directory.
- `reply-check PATH REPLY_FILE`: checks a reply against a vault's notes for
                                      quotes, math blocks and wikilinks (the
                                      quote and math strings never leave the
                                      vault; only their hashes and matches).
- `rename PATH REL NEW_NAME`: renames one note or attachment and rewrites the
                                      links of every other note so they keep
                                      pointing at the same target. The default
                                      is a dry run; `--execute` writes and
                                      requires `--undo-log FILE` outside the
                                      vault.
- `tasks PATH`   : the task items of a vault (counts only by default; the task
                                      text is never emitted).
- `export-html PATH NOTE --out DIR`: writes one self-contained HTML file per
                                      note call (a fixed minimal style, no
                                      scripts, no external resources, no
                                      timestamps; the original `.md` file is
                                      never touched).
- `export-site VAULT OUT_DIR`: writes an entire vault (or a selection) as
                                      interlinked static HTML (one `X.html`
                                      per `X.md`, a `sitemap.html`, and a copy
                                      of every referenced attachment; the
                                      original `.md` files are never touched).
- `export-epub VAULT --out FILE.epub`: writes a selection of notes as an
                                      EPUB 3 book (one XHTML chapter per
                                      note, a nav, an OPF package and the
                                      referenced images; the original `.md`
                                      files are never touched).
- `--self-check` : verifies the bundled small sample.

Principles: standard library only, deterministic, observation rather than judgment,
only `apply --execute`, `rename --execute`, `props-apply --execute`,
`search-save --execute`, `search-remove --execute`, `search-rename --execute`
and `undo` modify the vault, closed vocabulary, exit codes 0 / 1 / 2.
Text decoding: UTF-8 with BOM, then strict UTF-8, then strict CP932, then reject;
implemented with the standard library alone.
"""

import datetime
import errno
import fnmatch
import hashlib
import io
import json
import os
import posixpath
import re
import sys
import tempfile
import unicodedata
import zipfile
from fractions import Fraction
from math import ceil, cos, floor, isqrt, radians, sin
from pathlib import Path

__version__ = "0.32.0"
NOTES_VERSION = 1

# ---------------------------------------------------------------- vocabulary
LINK_TYPES = ("wikilink", "embed", "markdown_link", "block_ref")
LINK_STATES = ("resolved", "broken", "ambiguous", "fragment_missing")
BLOCK_TYPES = ("heading", "paragraph", "list_item", "code", "math", "quote",
               "callout", "table", "html", "rule", "frontmatter",
               "comment", "properties")
DIALECTS = ("document", "outline")
SKIP_REASONS = ("symlink_skipped", "too_large", "unreadable",
                "unsupported_encoding", "file_limit")
KEPT_WORDS = ("kept_as_text_fold_state", "kept_as_text_block_id",
              "kept_as_text_properties", "kept_as_text_frontmatter",
              "kept_as_text_unsupported")
SHAPE_WORDS = ("list_became_paragraphs", "ordered_list_became_bullets",
               "lists_merged")
FINDING_KINDS = ("broken_link", "ambiguous_link", "fragment_missing",
                 "orphan_note", "duplicate_name", "empty_note",
                 "skipped_file", "heading_jump", "fence_no_language",
                 "missing_front_key", "unreferenced_attachment",
                 "duplicate_note_content", "property_missing_required",
                 "property_type_mismatch", "property_value_not_allowed",
                 "property_key_variant", "mermaid_syntax_error",
                 "mermaid_unsupported", "math_not_rendered",
                 "chart_syntax_error", "chart_unsupported",
                 "search_invalid", "search_empty")
LINK_REASONS = ("no_such_note", "no_such_attachment", "empty_target",
                "no_such_block_id", "heading_missing", "block_id_missing",
                "several_notes", "several_attachments",
                "several_block_owners")
NOTE_DIFF_STATES = ("added", "removed", "changed", "same")
ROUND_TRIP_RESULTS = ("same", "differs")

# ---- 0.8.0: the diet and chunks vocabulary (closed sets)
DIET_RULES = ("fullwidth_alnum", "trailing_space", "blank_runs", "space_runs")
PACK_GRANULARITIES = ("full", "sections", "outline", "info")
PACK_DIRECTIONS = ("out", "in", "both")
PACK_INSPECTION_WORDS = ("outside_reference", "broken_link", "placeholder_unfilled",
                         "over_budget")
PACK_VERIFY_WORDS = ("reproduced", "changed")
PACK_VERIFY_CAUSES = ("note_changed", "note_missing", "template_changed",
                      "buffer_not_verifiable")
PACK_ERROR_WORDS = ("no_sections", "unknown_template", "unknown_placeholder",
                    "ask_missing", "bad_selection", "output_exists",
                    "output_inside_vault")
PACK_PLACEHOLDER_WORDS = ("materials", "note.count", "note.paths",
                          "context.diagnostics", "context.changes", "goal",
                          "constraints")
PACK_TEMPLATE_NAMES = ("basic", "check", "transform", "rewrite", "research",
                       "design", "triage", "summarize", "document",
                       "math_verify", "fix_from_diff")

DEFAULT_EXCLUDED_DIR_NAMES = frozenset({".obsidian", ".trash", "logseq",
                                        ".git"})
DEFAULT_MAX_FILE_BYTES = 5_000_000
DEFAULT_MAX_FILES = 20_000

ERROR_WORDS = ("input_not_found", "not_a_directory", "output_exists",
               "dialect_mismatch", "already_in_target", "read_failed")
ACTION_WORDS = ("dry_run", "executed", "undone", "already_undone", "blocked")
REWRITE_RESULTS = ("rewritten", "kept")
APPLY_STOP_REASONS = ("verification_failed", "source_changed",
                      "unsupported_link", "unsupported_encoding",
                      "target_outside_vault", "undo_state_changed",
                      "write_failed")

# ---- 0.7.0: the editor vocabulary (closed sets, see docs/editor.md)
NOTE_MODES = ("editable", "read_only")
NEWLINE_KINDS = ("lf", "crlf", "none", "mixed")
READ_ONLY_REASONS = ("symlink", "outside_vault", "too_large",
                     "unsupported_encoding", "mixed_newline", "unreadable")
SAVE_RESULTS = ("saved", "external_change", "unencodable", "write_failed",
                "read_only")
WRITE_FAILED_REASONS = ("permission", "locked", "no_space", "other")
CREATE_RESULTS = ("exists", "invalid_name")
NAME_ERRORS = ("empty", "reserved_char", "reserved_name",
               "trailing_dot_or_space", "too_long")
RECOVERY_REJECTS = ("recovery_inside_vault",)

# ---- 0.9.0: the rename vocabulary (closed sets)
RENAME_ERROR_WORDS = ("not_found", "case_only", "target_exists")

# ---- 0.10.0: the markdown-checks, tasks and export-html vocabulary
DIAGNOSE_CHECKS = ("markdown", "attachments", "duplicates", "mermaid",
                   "math", "chart")
TASK_KINDS = ("open", "done", "other")
EXPORT_HTML_ON_EXISTS = ("error", "overwrite", "alias")
EXPORT_HTML_ERROR_WORDS = ("input_not_found", "not_a_directory",
                           "output_exists", "output_inside_vault",
                           "invalid_option")

# ---- 0.11.0: the vault export vocabulary
EXPORT_SITE_ON_EXISTS = ("error", "overwrite")
EXPORT_SITE_LINK_STATES = ("resolved", "outside", "broken", "ambiguous",
                           "fragment_missing")
EXPORT_SITE_EMBED_STATES = ("attached", "unresolved")
EXPORT_SITE_EMBED_EXPAND_STATES = ("expanded", "cycle", "depth_limit",
                                   "fragment_missing")
_EMBED_EXPAND_DEPTH = 3
EXPORT_SITE_EMBEDS = ("keep", "expand")
EXPORT_SITE_ERROR_WORDS = ("input_not_found", "not_a_directory",
                           "output_exists", "output_inside_vault",
                           "output_collision", "invalid_arguments",
                           "invalid_option")
EXPORT_SITE_IMAGE_EXTS = frozenset(("png", "jpg", "jpeg", "gif", "svg",
                                    "webp"))
EXPORT_SITE_BACKLINK_HEADINGS = {"ja": "リンク元", "en": "Linked from"}
EXPORT_SITE_SITEMAP_TITLES = {"ja": "サイトマップ", "en": "Sitemap"}
EXPORT_SITE_TAG_HEADINGS = {"ja": "タグ", "en": "Tags"}
EXPORT_SITE_DATE_HEADINGS = {"ja": "日付", "en": "Dates"}
EXPORT_SITE_DATE_NAV_HEADINGS = {"ja": "日付", "en": "Date"}

# ---- 0.18.0: the export themes (a fixed override right after the base CSS)
EXPORT_THEMES = ("default", "dark", "print")
_THEME_DARK = (
    "body{background:#1e1e1e;color:#ddd}a{color:#8ab4f8}"
    "pre{background:#2a2a2a}th,td{border-color:#444}"
    "blockquote{border-left-color:#555;color:#aaa}"
    ".callout{border-left-color:#4a7ab0;background:#1f2a38}"
    "hr{border-top-color:#444}")
_THEME_PRINT = (
    'body{max-width:none;margin:0;padding:0;background:#fff;color:#000;'
    'font-family:"Hiragino Mincho ProN","Yu Mincho","Noto Serif CJK JP",'
    'serif;line-height:1.7}a{color:#000;text-decoration:underline}'
    "pre{background:none;border:1px solid #999;white-space:pre-wrap}"
    "blockquote{color:#000;border-left-color:#999}.callout{background:none;"
    "border:1px solid #999;border-left-width:4px}th,td{border-color:#999}"
    "h1,h2,h3,h4,h5,h6{break-after:avoid}"
    "pre,table,blockquote,.callout{break-inside:avoid}@page{margin:18mm}")
_THEME_PRINT_SLIDES = _THEME_PRINT[:-len("@page{margin:18mm}")]
_THEME_OVERRIDES = {"default": "", "dark": _THEME_DARK, "print": _THEME_PRINT}
_THEME_OVERRIDES_SLIDES = {"default": "", "dark": _THEME_DARK,
                           "print": _THEME_PRINT_SLIDES}

# ---- 0.19.0: the footnote rendering (footnotes='render'; 'raw' keeps
# the 0.18.0 bytes).  One fixed CSS string appended right after the
# theme override in the same <style> element, only in the render mode:
# the smaller text and the thin rule above the section use the current
# color, so the dark and the print themes keep working unchanged.
EXPORT_FOOTNOTES = ("raw", "render")
_FOOTNOTES_CSS = (
    "section.footnotes{margin-top:24px;padding-top:8px;"
    "border-top:1px solid currentColor;font-size:.9em}")

# ---- 0.20.0: the foldable callouts.  One fixed CSS string appended
# right after the theme override in the same <style> element, only in
# the output of the notes that carry a foldable callout (the `-`/`+`
# form): the box itself already rides the `.callout` rules, so the
# extra rules only align the summary title with the plain callout
# title and draw the fold state.  currentColor keeps the dark and the
# print themes working unchanged.
_CALLOUT_FOLD_CSS = (
    "details.callout>.callout-title{cursor:pointer;display:block}"
    "details.callout>.callout-title::-webkit-details-marker{display:none}"
    "details.callout>.callout-title::before{content:\"\\25B8\\ \"}"
    "details.callout[open]>.callout-title::before{content:\"\\25BE\\ \"}")

# ---- the media embeds: a PDF embed renders the viewer element, an
# audio or video embed renders the player element (the extension lists
# are closed; the other attachments keep the link form, and the book
# keeps the span form for the attachments it does not carry)
_EMBED_AUDIO_EXTS = ("mp3", "ogg", "wav", "flac", "m4a", "aac", "opus",
                     "weba")
_EMBED_VIDEO_EXTS = ("mp4", "webm", "mkv", "mov", "avi", "ogv")

# ---- 0.21.0: the code highlighting (highlight='syntax'; 'none' keeps
# the 0.20.0 bytes).  The fence language is the first word of the fence
# info string (case-insensitive; an alias rides the same canonical
# name).  The tokenizer is a plain regular expression scan (nothing
# runs), and a wrapped token carries only escaped text, so stripping
# the tags and decoding the entities gives the original code back with
# every space, newline and symbol unchanged.
EXPORT_HIGHLIGHT = ("none", "syntax")
HIGHLIGHT_LANGUAGES = {"python": ("py",), "json": (),
                       "javascript": ("js",),
                       "shell": ("sh", "bash", "zsh"),
                       "yaml": ("yml",), "css": (),
                       "typescript": ("ts",), "sql": (),
                       "html": ("xml", "svg"), "toml": (),
                       "rust": ("rs",), "go": (),
                       "java": (), "c": ("h",)}
_HIGHLIGHT_CANONICAL = {}
for _lang, _aliases in HIGHLIGHT_LANGUAGES.items():
    _HIGHLIGHT_CANONICAL[_lang] = _lang
    for _alias in _aliases:
        _HIGHLIGHT_CANONICAL[_alias] = _lang
del _lang, _aliases, _alias

# ---- 0.22.0: the print paper and orientation.  When a value is given
# the export appends one `@page` rule at the very end of the page's
# <style> element (after the theme override and the other fixed
# strings), so the browser print and the PDF export pick the sheet.  The
# rule names the size only; the margins stay untouched (the print
# theme's own `@page{margin:18mm}` rule stays and both rules apply).
# `export_slides` and `export_epub` take no sheet (the slide paper is
# fixed; a book has none) and refuse both values with
# `invalid_arguments`.
EXPORT_PAPER = ("a4", "a5", "b5", "letter")
EXPORT_ORIENTATION = ("portrait", "landscape")
_EXPORT_PAPER_LABEL = {"a4": "A4", "a5": "A5", "b5": "B5",
                       "letter": "letter"}

# ---- 0.23.0: the print margins.  When a value is given the export
# appends one `@page` margin rule at the very end of the page's <style>
# element, behind the sheet rule (the order is the size rule, then the
# margin rule), so the print margins ride the same cascade as the
# paper's `@page{size}`.  The print theme's own `@page{margin:18mm}`
# rule stays and the later rule wins.  `export_slides` and
# `export_epub` take no sheet and refuse the value with
# `invalid_arguments`.
EXPORT_MARGIN = ("narrow", "normal", "wide")
_EXPORT_MARGIN_MM = {"narrow": 10, "normal": 18, "wide": 25}

# the token classes (the fixed names): k = the keyword (and the
# true/false/null words), s = the string, c = the comment, n = the
# number.  The names, the symbols and the whitespace stay unwrapped.
# A string ends at the closing quote of its line (an unterminated one
# ends at the line end), and a block comment without its close runs to
# the end of the text.  The word patterns are case-sensitive; only the
# shell and the yaml `#` need a blank before it.
_HIGHLIGHT_STRING_DQ = r'"(?:\\.|[^"\\\n])*"?'
_HIGHLIGHT_STRING_SQ = r"'(?:\\.|[^'\\\n])*'?"
_HIGHLIGHT_STRING_PLAIN = r"'(?:[^'\n])*'?"
_HIGHLIGHT_BLOCK_COMMENT = r"/\*(?:[^*]|\*(?!/))*(?:\*/|\Z)"
_HIGHLIGHT_SCANNERS = {
    "python": (
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_SQ, "s"),
        (r"#[^\n]*", "c"),
        (r"\b(?:False|None|True|and|as|assert|async|await|break|class|"
         r"continue|def|del|elif|else|except|finally|for|from|global|"
         r"if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|"
         r"try|while|with|yield)\b", "k"),
        (r"\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|"
         r"\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?[jJ]?)\b", "n"),
    ),
    "json": (
        (_HIGHLIGHT_STRING_DQ, "s"),
        (r"\b(?:false|null|true)\b", "k"),
        (r"-?\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?\b", "n"),
    ),
    "javascript": (
        (r"//[^\n]*", "c"), (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_SQ, "s"),
        (r"\b(?:async|await|break|case|catch|class|const|continue|"
         r"debugger|default|delete|do|else|enum|export|extends|false|"
         r"finally|for|function|if|implements|import|in|instanceof|"
         r"interface|let|new|null|package|private|protected|public|"
         r"return|static|super|switch|this|throw|true|try|typeof|var|"
         r"void|while|with|yield)\b", "k"),
        (r"\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|"
         r"\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?)n?\b", "n"),
    ),
    "shell": (
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_PLAIN, "s"),
        (r"(?<![^\s])#[^\n]*", "c"),
        (r"\b(?:case|coproc|do|done|elif|else|esac|fi|for|function|if|"
         r"in|select|then|time|until|while)\b", "k"),
    ),
    "yaml": (
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_PLAIN, "s"),
        (r"(?<![^\s])#[^\n]*", "c"),
        (r"\b(?:false|null|true)\b", "k"),
        (r"\b\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?\b", "n"),
    ),
    "css": (
        (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_SQ, "s"),
        (r"\b\d[\d_]*(?:\.[\d_]*)?(?:[a-zA-Z]+)?\b", "n"),
    ),
    "typescript": (
        (r"//[^\n]*", "c"), (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_SQ, "s"),
        (r"\b(?:abstract|accessor|as|asserts|async|await|break|case|"
         r"catch|class|const|continue|debugger|declare|default|delete|"
         r"do|else|enum|export|extends|false|finally|for|function|if|"
         r"implements|import|in|infer|instanceof|interface|keyof|let|"
         r"namespace|new|null|override|package|private|protected|"
         r"public|readonly|return|satisfies|static|super|switch|this|"
         r"throw|true|try|type|typeof|var|void|while|with|yield)\b",
         "k"),
        (r"\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|"
         r"\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?)n?\b", "n"),
    ),
    "sql": (
        (r"--[^\n]*", "c"), (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (_HIGHLIGHT_STRING_PLAIN, "s"),
        (r"(?i)\b(?:add|all|alter|and|as|asc|between|by|case|column|"
         r"create|cross|delete|desc|distinct|drop|else|end|exists|from|"
         r"full|group|having|in|index|inner|insert|into|is|join|key|"
         r"left|like|limit|not|null|offset|on|or|order|outer|primary|"
         r"references|right|select|set|table|then|union|unique|update|"
         r"values|view|when|where)\b", "k"),
        (r"\b\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?\b", "n"),
    ),
    "toml": (
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_PLAIN, "s"),
        (r"#[^\n]*", "c"),
        (r"\b(?:false|true)\b", "k"),
        (r"\b\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?\b", "n"),
    ),
    "rust": (
        (_HIGHLIGHT_STRING_DQ, "s"),
        (r"//[^\n]*", "c"), (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (r"\b(?:as|break|const|continue|crate|dyn|else|enum|extern|"
         r"false|fn|for|if|impl|in|let|loop|match|mod|move|mut|pub|"
         r"ref|return|self|Self|static|struct|super|trait|true|type|"
         r"unsafe|use|where|while)\b", "k"),
        (r"\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|"
         r"\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?)\b", "n"),
    ),
    "go": (
        (_HIGHLIGHT_STRING_DQ, "s"),
        (r"`[^`]*`?", "s"),
        (r"//[^\n]*", "c"), (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (r"\b(?:break|case|chan|const|continue|default|defer|else|"
         r"fallthrough|false|for|func|go|goto|if|import|interface|map|"
         r"nil|package|range|return|select|struct|switch|true|type|"
         r"var)\b", "k"),
        (r"\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|"
         r"\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d+)?)\b", "n"),
    ),
    "java": (
        (r"//[^\n]*", "c"), (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (_HIGHLIGHT_STRING_DQ, "s"),
        (r"\b(?:abstract|assert|boolean|break|byte|case|catch|char|"
         r"class|const|continue|default|do|double|else|enum|extends|"
         r"final|finally|float|for|goto|if|implements|import|"
         r"instanceof|int|interface|long|native|new|package|private|"
         r"protected|public|return|short|static|strictfp|super|"
         r"switch|synchronized|this|throw|throws|transient|try|void|"
         r"volatile|while|null|true|false)\b", "k"),
        (r"\b(?:0[xX][0-9a-fA-F_]+|\d[\d_]*(?:\.[\d_]*)?"
         r"(?:[eE][+-]?\d+)?)[lLfFdD]?\b", "n"),
    ),
    "c": (
        (r"//[^\n]*", "c"), (_HIGHLIGHT_BLOCK_COMMENT, "c"),
        (_HIGHLIGHT_STRING_DQ, "s"), (_HIGHLIGHT_STRING_SQ, "s"),
        (r"\b(?:auto|break|case|char|const|continue|default|do|"
         r"double|else|enum|extern|float|for|goto|if|inline|int|long|"
         r"register|restrict|return|short|signed|sizeof|static|"
         r"struct|switch|typedef|union|unsigned|void|volatile|while|"
         r"NULL)\b", "k"),
        (r"\b(?:0[xX][0-9a-fA-F_]+|\d[\d_]*(?:\.[\d_]*)?"
         r"(?:[eE][+-]?\d+)?)\b", "n"),
    ),
}

# the html scanner (xml and svg ride it) wraps only the comments and
# the attribute strings (the tag and the attribute names stay
# unwrapped), so a string counts only inside a tag and the tag interior
# needs its own pass; it rides the dedicated tokenizer below, not this
# table.
_HIGHLIGHT_HTML_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
_HIGHLIGHT_HTML_TAG_HEAD = re.compile(r"<[A-Za-z!?/]")
_HIGHLIGHT_HTML_STRING_DQ = re.compile(_HIGHLIGHT_STRING_DQ)
_HIGHLIGHT_HTML_STRING_SQ = re.compile(_HIGHLIGHT_STRING_SQ)
_HIGHLIGHT_SCANNERS = {
    name: tuple((re.compile(pattern), kind) for pattern, kind in rules)
    for name, rules in _HIGHLIGHT_SCANNERS.items()}

# the token colors: one fixed string per theme, appended right after
# the theme override in the same <style> element (only in the syntax
# mode).  The print theme adds the bold keyword and the italic comment
# so the printed page keeps the kinds apart too.
_HIGHLIGHT_CSS_DEFAULT = (
    ".tok-k{color:#cf222e}.tok-s{color:#0a3069}.tok-c{color:#6e7781}"
    ".tok-n{color:#0550ae}")
_HIGHLIGHT_CSS_DARK = (
    ".tok-k{color:#ff7b72}.tok-s{color:#a5d6ff}.tok-c{color:#8b949e}"
    ".tok-n{color:#79c0ff}")
_HIGHLIGHT_CSS_PRINT = (
    ".tok-k{color:#000;font-weight:bold}.tok-s{color:#444}"
    ".tok-c{color:#777;font-"
    "style:italic}.tok-n{color:#222}")
_HIGHLIGHT_CSS = {"default": _HIGHLIGHT_CSS_DEFAULT,
                  "dark": _HIGHLIGHT_CSS_DARK,
                  "print": _HIGHLIGHT_CSS_PRINT}

# ---------------------------------------------------------------- reading


def _decode_policy(data: bytes):
    """Text decoding policy.

    UTF-8 with BOM, then strict UTF-8, then strict CP932, then rejection.
    A UTF-16/32 BOM is rejected immediately. errors="replace" / "ignore" are
    never used. Returns (text, None) or (None, "unsupported_encoding").
    """
    if data[:4] in (b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff") or \
            data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return None, "unsupported_encoding"
    for encoding in ("utf-8-sig", "utf-8", "cp932"):
        try:
            return data.decode(encoding), None
        except UnicodeDecodeError:
            continue
    return None, "unsupported_encoding"


def _read_note_bytes(path: Path, max_bytes: int):
    """Read a note up to max_bytes+1 bytes; returns (data|None, reason|None)."""
    try:
        with open(path, "rb") as fh:
            chunk = fh.read(max_bytes + 1)
    except OSError:
        return None, "unreadable"
    if len(chunk) > max_bytes:
        return None, "too_large"
    return chunk, None


# ---------------------------------------------------------------- line basics

_PROP_RE = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9_.*+\-!?$%&=<>]*)::([ ].*)?$")
_HEADING_RE = re.compile(r"^(#{1,6}) (.*)$")
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_MATH_OPEN_RE = re.compile(r"^ {0,3}\$\$(.*)$")
_RULE_RE = re.compile(r"^ {0,3}(-{3,}|\*{3,}|_{3,})\s*$")
_BULLET_RE = re.compile(r"^(\s*)([-*+])( .*)?$")
_ORDERED_RE = re.compile(r"^(\s*)(\d{1,9}[.)]) (.*)$")
# 0.24.0: the Setext underline of the paragraph right above (an `=` run
# for level 1, a `-` run for level 2; the horizontal rule keeps the blank
# line before it)
_SETEXT_RE = re.compile(r"^ {0,3}(={1,}|-{2,})\s*$")
# 0.24.0: the closing `#` run of an ATX heading (removed only when a
# blank sits right before it)
_HEADING_TAIL_HASH_RE = re.compile(r"\s+#+\s*$")
# 0.24.0: an indented code line (four spaces or one tab; a list marker
# after the indent never opens a code block)
_INDENT_CODE_RE = re.compile(r"^( {4,}|\t)(.*)$")
_BLOCK_ID_TAIL_RE = re.compile(r"\^([A-Za-z0-9][A-Za-z0-9-]*)\s*$")
# 0.20.0: the export-side block marker.  The written marker rides one
# or more spaces before the `^` (the observation scan does not require
# them; the removal rule of the request does), so the space run is
# carried away with the marker and the text before it stays verbatim.
_BLOCK_MARK_RE = re.compile(r"\s+\^([A-Za-z0-9][A-Za-z0-9-]*)\s*$")
_CALLOUT_RE = re.compile(r"^>\s*\[!([A-Za-z][A-Za-z0-9-]*)\]([+-]?)")
# 0.26.0: the default title of a callout without a written one is the
# name of the type (the alias of a type names the same title); a type
# outside the table capitalizes the written type
_CALLOUT_DEFAULT_TITLES = {
    "note": "Note", "abstract": "Abstract", "summary": "Abstract",
    "tldr": "Abstract", "info": "Info", "todo": "Todo", "hint": "Hint",
    "important": "Hint", "success": "Success", "check": "Success",
    "done": "Success", "question": "Question", "help": "Question",
    "faq": "Question", "warning": "Warning", "caution": "Warning",
    "attention": "Warning", "failure": "Failure", "fail": "Failure",
    "missing": "Failure", "danger": "Danger", "error": "Danger",
    "bug": "Bug", "example": "Example", "quote": "Quote",
    "cite": "Quote",
}
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
_TASK_MARKER_RE = re.compile(r"^\[(.)\] ")


def _indent_units(line: str) -> int:
    """One indentation level is one tab or two spaces."""
    units = 0
    spaces = 0
    for ch in line:
        if ch == " ":
            spaces += 1
        elif ch == "\t":
            units += 1
            spaces = 0
        else:
            break
    units += spaces // 2
    return units


def _strip_units(line: str, units: int) -> str:
    """Strip exactly `units` indentation levels from the line start (all of them if fewer)."""
    i = 0
    got = 0
    spaces = 0
    while i < len(line) and got < units:
        ch = line[i]
        if ch == " ":
            spaces += 1
            i += 1
            if spaces == 2:
                got += 1
                spaces = 0
        elif ch == "\t":
            got += 1
            spaces = 0
            i += 1
        else:
            break
    if spaces:
        i -= spaces
    return line[i:]


# ---------------------------------------------------------------- 0.24.0 helpers

_ASCII_PUNCTUATION = frozenset(
    "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")


def _setext_level(line):
    """The heading level of a Setext underline line, or None.

    A `=` run is level 1, a `-` run (two or more) is level 2. The rule
    never fires inside frontmatter or after a blank line (the callers
    check that), so a `---` after a blank stays a horizontal rule."""
    m = _SETEXT_RE.match(line)
    if m is None:
        return None
    return 1 if m.group(1)[0] == "=" else 2


def _strip_heading_tail_hash(text):
    """Remove the closing `#` run of an ATX heading text.

    The run only counts as the closing mark when a blank sits right
    before it (`## C#` keeps its `C#`)."""
    return _HEADING_TAIL_HASH_RE.sub("", text)


def _dedent_code_line(line):
    """Remove one indentation unit (four spaces or one tab) of an
    indented code line; the extra indent stays."""
    if line.startswith("\t"):
        return line[1:]
    k = 0
    while k < len(line) and k < 4 and line[k] == " ":
        k += 1
    return line[k:]


def _split_table_row(row):
    """Split one table row into its cells.

    A `\\|` (a pipe with an odd number of backslashes right before it)
    does not split the row and renders as a single `|` in the cell; the
    plain pipes inside a code span keep splitting the row as before."""
    cells = []
    cur = []
    i = 0
    n = len(row)
    while i < n:
        c = row[i]
        if c == "\\":
            j = i
            while j < n and row[j] == "\\":
                j += 1
            run = j - i
            if j < n and row[j] == "|":
                cur.append("\\" * (run // 2))
                if run % 2 == 1:
                    cur.append("|")
                else:
                    cells.append("".join(cur))
                    cur = []
                i = j + 1
                continue
            cur.append(row[i:j])
            i = j
            continue
        if c == "|":
            cells.append("".join(cur))
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    cells.append("".join(cur))
    return cells


_LINK_TITLE_RE = re.compile(
    r'^(.*?)\s+("([^"]*)"|\'([^\']*)\'|\(([^)]*)\))\s*$', re.S)


def _title_content(title_text):
    """The inner text of one title form (`"…"`, `'…'` or `(…)`): the
    delimiters (one character on each side) go away."""
    return title_text[1:-1]


def _split_link_target(inner):
    """Split the text between the parentheses of a markdown link or
    image into ``(url, title)``.

    The `<...>` form keeps its blanks (the angle brackets go away). A
    title is `"…"`, `'…'` or `(…)` after one blank run, with only
    blanks after it. When no title form is present the inner text stays
    verbatim (the 0.23.0 bytes)."""
    m = re.match(r"^<([^>]*)>(.*)$", inner, re.S)
    if m is not None:
        rest = m.group(2)
        if rest.strip() == "":
            return m.group(1), None
        tm = re.match(r'^\s+("([^"]*)"|\'([^\']*)\'|\(([^)]*)\))\s*$',
                      rest, re.S)
        if tm is not None:
            return m.group(1), _title_content(tm.group(1))
        return inner, None
    m = _LINK_TITLE_RE.match(inner)
    if m is not None and not re.search(r"\s", m.group(1)):
        return m.group(1), _title_content(m.group(2))
    return inner, None


def _normalize_text(text: str) -> str:
    """Normalize CRLF to LF at the reading entry point. The original file is not modified."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _fold_key(s: str) -> str:
    """Common key for name matching: NFC-normalized and case-insensitive."""
    return unicodedata.normalize("NFC", s).casefold()


def _is_property(line: str):
    m = _PROP_RE.match(line)
    if not m:
        return None
    return m.group(1), (m.group(2) or "")[1:]


def _property_kept_word(key: str) -> str:
    k = key.casefold()
    if k == "collapsed":
        return "kept_as_text_fold_state"
    if k == "id":
        return "kept_as_text_block_id"
    return "kept_as_text_properties"


# ---------------------------------------------------------------- block parsing
#
# Node: {"type", "depth", "start", "end" (1-based, inclusive),
#         "lines": [line strings], ... auxiliary fields for conversion}


def _new_node(node_type, depth, start, lines):
    return {"type": node_type, "depth": depth, "start": start,
            "end": start + len(lines) - 1, "lines": list(lines)}


def _math_open_splits(lines, idx, dollar_after):
    """Whether the display-math open at idx (0-based) forms a math block:
    the one-line form, or a `$$` on one of the later lines as the closer.
    An open without a closer never forms a math block and never splits a
    paragraph (the lines stay what they were)."""
    m = _MATH_OPEN_RE.match(lines[idx])
    if m is None:
        return False
    if m.group(1).find("$$") != -1:
        return True
    return dollar_after[idx + 1]


def _parse_document(text: str):
    """Line parsing for the document dialect. Returns a flat list of nodes with depth."""
    lines = _normalize_text(text).split("\n")
    n = len(lines)
    if n and lines[-1] == "":
        lines = lines[:-1]
        n -= 1
    nodes = []
    heading_stack = []   # (level, depth)
    item_stack = []      # (nesting, depth)
    para_depth = None    # previous paragraph (within the same section)
    prev_was_para = False
    last_item_parent_children = None
    i = 0

    # dollar_after[k] is True when a line at or after k contains `$$`
    # (used to decide whether a display-math open would actually close)
    dollar_after = [False] * (n + 1)
    for k in range(n - 1, -1, -1):
        dollar_after[k] = dollar_after[k + 1] or ("$$" in lines[k])

    # frontmatter: starts with --- and has a closing --- before any blank line
    if n and lines[0] == "---":
        j = 1
        while j < n and lines[j] != "---" and lines[j].strip() != "":
            j += 1
        if j < n and lines[j] == "---":
            nodes.append(_new_node("frontmatter", 0, 1, lines[0:j + 1]))
            i = j + 1

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if stripped == "":
            i += 1
            prev_was_para = False
            continue
        m = _FENCE_OPEN_RE.match(line)
        if m:
            fence_char = m.group(1)[0]
            fence_len = len(m.group(1))
            block = [line]
            j = i + 1
            close_re = re.compile(
                r"^ {0,3}" + re.escape(fence_char) + r"{%d,}\s*$" % fence_len)
            while j < n and not close_re.match(lines[j]):
                block.append(lines[j])
                j += 1
            if j < n:
                block.append(lines[j])
                j += 1
            depth = len(heading_stack)
            nodes.append(_new_node("code", depth, i + 1, block))
            i = j
            prev_was_para = False
            para_depth = None
            continue
        m = _MATH_OPEN_RE.match(line)
        if m:
            rest = m.group(1)
            close = rest.find("$$")
            if close != -1:
                # one-line display math: the whole line is one math block
                nodes.append(_new_node("math", len(heading_stack), i + 1,
                                       [line]))
                i += 1
                prev_was_para = False
                para_depth = None
                continue
            j = i + 1
            while j < n and "$$" not in lines[j]:
                j += 1
            if j < n:
                # multi-line display math: blank lines may be inside
                nodes.append(_new_node("math", len(heading_stack), i + 1,
                                       lines[i:j + 1]))
                i = j + 1
                prev_was_para = False
                para_depth = None
                continue
            # unclosed: not math, falls through to the paragraph handling
        m = _HEADING_RE.match(line)
        if m:
            level = len(m.group(1))
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            depth = len(heading_stack)
            heading_stack.append((level, depth))
            nodes.append(_new_node("heading", depth, i + 1, [line]))
            nodes[-1]["level"] = level
            nodes[-1]["heading_text"] = line
            i += 1
            item_stack = []
            prev_was_para = False
            para_depth = None
            continue
        # 0.24.0: an indented code block. The run starts after a blank
        # line (or at the top of the document) with four spaces or a
        # tab; a list marker after the indent keeps the list behavior,
        # and so does a line that continues a list item.
        if _INDENT_CODE_RE.match(line) is not None and \
                _BULLET_RE.match(line) is None and \
                _ORDERED_RE.match(line) is None and \
                (i == 0 or lines[i - 1].strip() == ""):
            prev = i - 1
            while prev >= 0 and lines[prev].strip() == "":
                prev -= 1
            after_list = prev >= 0 and (
                _BULLET_RE.match(lines[prev]) is not None or
                _ORDERED_RE.match(lines[prev]) is not None)
            if not after_list:
                block = [_dedent_code_line(line)]
                last = i
                j = i + 1
                while j < n:
                    nxt = lines[j]
                    if _INDENT_CODE_RE.match(nxt) is not None and \
                            _BULLET_RE.match(nxt) is None and \
                            _ORDERED_RE.match(nxt) is None:
                        block.append(_dedent_code_line(nxt))
                        last = j
                        j += 1
                    elif nxt.strip() == "":
                        k = j + 1
                        while k < n and lines[k].strip() == "":
                            k += 1
                        if k < n and _INDENT_CODE_RE.match(lines[k]) \
                                is not None and \
                                _BULLET_RE.match(lines[k]) is None and \
                                _ORDERED_RE.match(lines[k]) is None:
                            block.append("")
                            j += 1
                        else:
                            break
                    else:
                        break
                nodes.append(_new_node("code", len(heading_stack),
                                       i + 1, block))
                nodes[-1]["indented"] = True
                i = last + 1
                prev_was_para = False
                para_depth = None
                continue
        if line.startswith("%%"):
            block = [line]
            j = i + 1
            if not (line.rstrip().endswith("%%") and len(line.rstrip()) > 2):
                while j < n and not lines[j].rstrip().endswith("%%"):
                    block.append(lines[j])
                    j += 1
                if j < n:
                    block.append(lines[j])
                    j += 1
            nodes.append(_new_node("comment", len(heading_stack), i + 1,
                                   block))
            i = j
            prev_was_para = False
            para_depth = None
            continue
        if line.startswith("<!--"):
            block = [line]
            j = i + 1
            if "-->" not in line:
                while j < n and "-->" not in lines[j]:
                    block.append(lines[j])
                    j += 1
                if j < n:
                    block.append(lines[j])
                    j += 1
            nodes.append(_new_node("comment", len(heading_stack), i + 1,
                                   block))
            i = j
            prev_was_para = False
            para_depth = None
            continue
        if line.startswith(">"):
            block = [line]
            j = i + 1
            while j < n and lines[j].startswith(">"):
                block.append(lines[j])
                j += 1
            is_callout = bool(_CALLOUT_RE.match(line))
            node_type = "callout" if is_callout else "quote"
            node = _new_node(node_type, len(heading_stack), i + 1, block)
            if is_callout:
                cm = _CALLOUT_RE.match(line)
                node["folded"] = cm.group(2) == "-"
            nodes.append(node)
            i = j
            prev_was_para = False
            para_depth = None
            continue
        if line.startswith("|"):
            block = [line]
            j = i + 1
            while j < n and lines[j].startswith("|"):
                block.append(lines[j])
                j += 1
            nodes.append(_new_node("table", len(heading_stack), i + 1, block))
            i = j
            prev_was_para = False
            para_depth = None
            continue
        if line[0] == "<" and len(line) > 1 and \
                (line[1].isascii() and line[1].isalpha()):
            block = [line]
            j = i + 1
            while j < n and lines[j].strip() != "":
                block.append(lines[j])
                j += 1
            nodes.append(_new_node("html", len(heading_stack), i + 1, block))
            i = j
            prev_was_para = False
            para_depth = None
            continue
        if _RULE_RE.match(line):
            nodes.append(_new_node("rule", len(heading_stack), i + 1, [line]))
            i += 1
            prev_was_para = False
            para_depth = None
            continue
        prop = _is_property(line)
        if prop:
            nodes.append(_new_node("properties", len(heading_stack), i + 1,
                                   [line]))
            nodes[-1]["prop_key"] = prop[0]
            i += 1
            prev_was_para = False
            para_depth = None
            continue
        ob = _BULLET_RE.match(line)
        od = _ORDERED_RE.match(line)
        if ob or od:
            if od:
                indent_raw, marker, content = od.group(1), od.group(2), \
                    od.group(3)
                ordered = True
                start_num = int(marker[:-1])
                marker_sep = marker[-1]
            else:
                indent_raw = ob.group(1)
                content = (ob.group(3)[1:] if ob.group(3) else "")
                ordered = False
                start_num = None
                marker_sep = ob.group(2)
            nesting = _indent_units(indent_raw)
            while item_stack and item_stack[-1][0] >= nesting:
                item_stack.pop()
            after_blank = i > 0 and lines[i - 1].strip() == ""
            if item_stack:
                depth = item_stack[-1][1] + 1
            elif prev_was_para:
                depth = para_depth + 1
            else:
                depth = len(heading_stack)
            item_stack.append((nesting, depth))
            node = _new_node("list_item", depth, i + 1, [line])
            node["nesting"] = nesting
            node["ordered"] = ordered
            node["content"] = content
            node["indent_raw"] = indent_raw
            node["after_blank"] = bool(after_blank)
            node["marker_len"] = len(indent_raw) + 1  # "- " or "1. "
            node["start_num"] = start_num
            node["marker_sep"] = marker_sep
            nodes.append(node)
            i += 1
            prev_was_para = False
            continue
        # paragraph (up to a blank line or another block). A display-math
        # open that actually closes splits the paragraph like a code fence
        # does; an unclosed `$$` stays inside the paragraph. The Setext
        # underline of the paragraph splits it too.
        block = [line]
        j = i + 1
        while j < n:
            nxt = lines[j]
            if nxt.strip() == "" or _FENCE_OPEN_RE.match(nxt) or \
                    _math_open_splits(lines, j, dollar_after) or \
                    _HEADING_RE.match(nxt) or _SETEXT_RE.match(nxt) or \
                    nxt.startswith(">") or \
                    nxt.startswith("|") or nxt.startswith("%%") or \
                    nxt.startswith("<!--") or _RULE_RE.match(nxt) or \
                    _is_property(nxt) or _BULLET_RE.match(nxt) or \
                    _ORDERED_RE.match(nxt) or \
                    (nxt[0] == "<" and len(nxt) > 1 and nxt[1].isalpha()):
                break
            block.append(nxt)
            j += 1
        depth = len(heading_stack)
        node = _new_node("paragraph", depth, i + 1, block)
        node["prev_was_para"] = True
        # 0.24.0: the Setext underline right after the paragraph turns
        # the whole paragraph into the heading (`=` run is level 1, a
        # `-` run of two or more is level 2; the blank line before a
        # `---` keeps the horizontal rule)
        level = _setext_level(lines[j]) if j < n else None
        if level is not None:
            node["type"] = "heading"
            node["level"] = level
            node["end"] = j + 1
            node["setext"] = True
            node["heading_text"] = "%s %s" % (
                "#" * level, " ".join(l.strip() for l in block))
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            node["depth"] = len(heading_stack)
            heading_stack.append((level, node["depth"]))
            nodes.append(node)
            i = j + 1
            item_stack = []
            prev_was_para = False
            para_depth = None
            continue
        nodes.append(node)
        i = j
        prev_was_para = True
        para_depth = depth
        continue
    return nodes, lines


def _blank_before(lines, idx):
    """Whether the line before idx (0-based) is blank (the line before line 0 counts as non-blank)."""
    while idx >= 0:
        if lines[idx].strip() == "":
            return True
        return False
    return False


def _parse_outline(text: str):
    """Line parsing for the outline dialect. Returns a flat list of nodes."""
    lines = _normalize_text(text).split("\n")
    n = len(lines)
    if n and lines[-1] == "":
        lines = lines[:-1]
        n -= 1
    nodes = []
    stack = []      # open item nodes
    fence = None    # (item_node, fence_char, fence_len, close_re)
    math_item = None  # item node holding an open display math range
    i = 0
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if math_item is not None:
            # a display math range inside an item keeps blank lines too
            math_item["lines"].append(line)
            math_item["end"] = i + 1
            if "$$" in line:
                math_item = None
            i += 1
            continue
        if stripped == "":
            i += 1
            continue
        units = _indent_units(line)
        if fence is not None:
            item_node, close_re = fence
            if close_re.match(stripped):
                item_node["lines"].append(line)
                item_node["end"] = i + 1
                fence = None
            else:
                item_node["lines"].append(line)
                item_node["end"] = i + 1
            i += 1
            continue
        is_marker = line.lstrip(" \t").startswith("- ") or \
            line.lstrip(" \t") == "-"
        if units == 0 and not is_marker:
            # raw root line (such as a kept line): passed through unchanged
            nodes.append({"type": "bare", "depth": 0, "start": i + 1,
                          "end": i + 1, "lines": [line]})
            i += 1
            continue
        if is_marker:
            prefix = _indent_prefix_len(line)
            content = line[prefix + 2:]
            node = {"type": "list_item", "depth": units, "start": i + 1,
                    "end": i + 1, "lines": [line], "content": content,
                    "depth_val": units}
            m = _HEADING_RE.match(content)
            if m:
                node["type"] = "heading"
                node["heading_text"] = content
            elif content.startswith("%%") or content.startswith("<!--"):
                node["type"] = "comment"
            elif _CALLOUT_RE.match(content):
                node["type"] = "callout"
                node["folded"] = _CALLOUT_RE.match(content).group(2) == "-"
            elif content.startswith(">"):
                node["type"] = "quote"
            elif content.startswith("|"):
                node["type"] = "table"
            elif content[:1] == "<" and len(content) > 1 and \
                    content[1].isascii() and content[1].isalpha():
                node["type"] = "html"
            elif _RULE_RE.match(content):
                node["type"] = "rule"
            else:
                fm = _FENCE_OPEN_RE.match(content)
                if fm:
                    node["type"] = "code"
                    fence = (node,
                             re.compile(r"^" + re.escape(fm.group(1)[0]) +
                                        r"{%d,}\s*$" % len(fm.group(1))))
                else:
                    if content.startswith("$$"):
                        # display math inside an item: the type stays
                        # list_item (a math row is not emitted in blocks)
                        if content.find("$$", 2) != -1:
                            node["math_display"] = True
                        else:
                            j = i + 1
                            while j < n and "$$" not in lines[j]:
                                j += 1
                            if j < n:
                                node["math_display"] = True
                                math_item = node
                    prop = _is_property(content)
                    if prop:
                        node["type"] = "properties"
                        node["prop_key"] = prop[0]
            while stack and stack[-1]["depth_val"] >= units:
                stack.pop()
            if stack:
                stack[-1].setdefault("children", []).append(node)
            else:
                nodes.append(node)
            stack.append(node)
            i += 1
            continue
        # not a marker line: a property, a continuation line, or a raw root line
        target = None
        for cand in reversed(stack):
            if units > cand["depth_val"]:
                target = cand
                break
        if target is not None:
            prop = _is_property(stripped)
            if prop:
                pnode = {"type": "properties", "depth": units,
                         "start": i + 1, "end": i + 1, "lines": [line],
                         "prop_key": prop[0], "depth_val": units}
                target.setdefault("children", []).append(pnode)
            else:
                target["lines"].append(line)
                target["end"] = i + 1
        else:
            nodes.append({"type": "bare", "depth": units, "start": i + 1,
                          "end": i + 1, "lines": [line]})
        i += 1
    return nodes, lines


def _indent_prefix_len(line: str) -> int:
    for k, ch in enumerate(line):
        if ch not in (" ", "\t"):
            return k
    return len(line)


def _flatten_outline(nodes):
    """Flatten the outline tree into a list of (node, parent)."""
    out = []

    def rec(node, parent):
        out.append((node, parent))
        for child in node.get("children", []):
            rec(child, node)

    for node in nodes:
        rec(node, None)
    return out


def detect_dialect(text: str) -> str:
    """Dialect detection (see docs/vocabulary.md).

    After removing a leading frontmatter block, the input is outline when every
    non-blank top-level (indent 0) line is a `- ` item or a kept line (property,
    `%%` / `<!--` comment, or rule); otherwise it is document.
    """
    lines = _normalize_text(text).split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    n = len(lines)
    i = 0
    if n and lines[0] == "---":
        j = 1
        while j < n and lines[j] != "---" and lines[j].strip() != "":
            j += 1
        if j < n and lines[j] == "---":
            i = j + 1
    in_comment = None  # "%%" or "<!--"
    for k in range(i, n):
        line = lines[k]
        if not line.strip():
            continue
        units = _indent_units(line)
        if in_comment is not None:
            if in_comment == "%%" and line.rstrip().endswith("%%"):
                in_comment = None
            elif in_comment == "<!--" and "-->" in line:
                in_comment = None
            continue
        if units == 0:
            if line.startswith("- "):
                continue
            if line.startswith("%%"):
                if not (line.rstrip().endswith("%%") and
                        len(line.rstrip()) > 2):
                    in_comment = "%%"
                continue
            if line.startswith("<!--"):
                if "-->" not in line:
                    in_comment = "<!--"
                continue
            if _RULE_RE.match(line) or _is_property(line):
                continue
            return "document"
        # an indented line may be an item or a continuation line
        continue
    return "outline"


def parse_blocks(text: str, dialect: str):
    """For blocks output: (dialect, [flat list of nodes])."""
    if dialect == "outline":
        nodes, _ = _parse_outline(text)
        flat = _flatten_outline(nodes)
        return [(node["type"], node["depth"], node["start"], node["end"])
                for node, _parent in flat]
    nodes, _ = _parse_document(text)
    return [(node["type"], node["depth"], node["start"], node["end"])
            for node in nodes]


# ---------------------------------------------------------------- links

_LINK_RE = re.compile(
    r"(!\[\[[^\[\]]*\]\])"                      # 1 embed
    r"|\[\[([^\[\]]*)\]\]"                      # 2 wikilink target
    r"|!\[([^\]]*)\]\(([^)\s]*)\)"              # 3,4 image markdown
    r"|\[([^\]]*)\]\(([^)\s]*)\)"               # 5,6 markdown link
    r"|\(\(([^()]+)\)\)"                        # 7 block ref
)
_INLINE_COMMENT_RE = re.compile(r"%%[^%].*?%%|%%%%|<!--.*?-->")


def _math_spans_in(text):
    """Character spans of inline math in one line (inline code is already
    blanked out). A span covers the delimiters.

    Rules: a `$` with `\\` right before it is a character; an opening `$`
    is not followed by a blank; a closing `$` is not preceded by a blank
    and not followed by a digit; a `$$...$$` pair on one line counts as one
    inline math range. An unmatched `$` is a character.
    """
    spans = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] != "$":
            i += 1
            continue
        if i > 0 and text[i - 1] == "\\":
            i += 1
            continue
        j = i
        while j < n and text[j] == "$":
            j += 1
        if j - i >= 2:
            close = text.find("$$", i + 2)
            if close != -1:
                spans.append((i, close + 2))
                i = close + 2
            else:
                i = j
            continue
        if i + 1 < n and text[i + 1] not in " \t":
            close = -1
            k = i + 2
            while k < n:
                if text[k] == "$" and text[k - 1] != "\\" and \
                        text[k - 1] not in " \t" and \
                        (k + 1 >= n or not text[k + 1].isdigit()):
                    close = k
                    break
                k += 1
            if close != -1:
                spans.append((i, close + 1))
                i = close + 1
                continue
        i += 1
    return spans


def _math_spans(line, in_table=False):
    """Spans of inline math on one line.

    In a table row the cells are split on `|`, so math never spans a cell
    boundary (`$x|y$` is two cell fragments, not one math range).
    """
    if not in_table:
        return _math_spans_in(line)
    spans = []
    pos = 0
    for cell in line.split("|"):
        spans.extend((pos + s, pos + e) for s, e in _math_spans_in(cell))
        pos += len(cell) + 1
    return spans


def _mask_spans(text, spans):
    """Blank out the given character spans (positions are kept)."""
    out = list(text)
    for start, end in spans:
        for k in range(start, end):
            out[k] = " "
    return "".join(out)


def _mask_inline_code(line: str) -> str:
    out = list(line)
    i = 0
    while i < len(line):
        if line[i] == "`":
            j = line.find("`", i + 1)
            if j == -1:
                break
            for k in range(i, j + 1):
                out[k] = " "
            i = j + 1
        else:
            i += 1
    return "".join(out)


def _scan_lines(lines, math_lines=frozenset(), table_lines=frozenset()):
    """Collect (link candidates, comment count, block IDs, inline math count)
    line by line.

    Text inside code blocks and inline code is not counted, and `$` / `$$`
    inside code never start math. Lines of a display math range are
    protected: nothing inside is counted. Inline math ranges are blanked
    out before the link scan, so symbols inside math are not links.
    """
    links = []       # (line_no, type, target)
    comments = 0
    block_ids = set()
    math_inline = 0
    fence = None
    close_re = None
    for idx, line in enumerate(lines, 1):
        if idx in math_lines:
            continue
        if fence is None:
            m = _FENCE_OPEN_RE.match(line)
            if m:
                fence = m.group(1)[0]
                close_re = re.compile(
                    r"^ {0,3}" + re.escape(m.group(1)[0]) +
                    r"{%d,}\s*$" % len(m.group(1)))
                continue
        else:
            if close_re.match(line):
                fence = None
            continue
        masked = _mask_inline_code(line)
        spans = _math_spans(masked, idx in table_lines)
        math_inline += len(spans)
        masked = _mask_spans(masked, spans)
        for m in _LINK_RE.finditer(masked):
            if m.group(1) is not None:
                links.append((idx, "embed", m.group(1)[3:-2]))
            elif m.group(2) is not None:
                links.append((idx, "wikilink", m.group(2)))
            elif m.group(4) is not None:
                links.append((idx, "markdown_link", m.group(4)))
            elif m.group(6) is not None:
                links.append((idx, "markdown_link", m.group(6)))
            elif m.group(7) is not None:
                links.append((idx, "block_ref", m.group(7)))
        # comment count: inline pairs (%%…%% and <!--…-->)
        comments += len(_INLINE_COMMENT_RE.findall(masked))
        # block ID: a trailing ^id
        bm = _BLOCK_ID_TAIL_RE.search(masked.rstrip())
        if bm:
            block_ids.add(bm.group(1))
        # an `id:: <value>` line is a block property (used to resolve ((id)))
        prop = _is_property(line.strip())
        if prop and prop[0].casefold() == "id":
            value = prop[1].strip()
            if value:
                block_ids.add(value)
    return links, comments, block_ids, math_inline


def _scan_occurrences(lines, math_lines=frozenset(), table_lines=frozenset()):
    """Link occurrences with their character spans (for `apply`).

    The filter is the one `_scan_lines` applies (code fences, inline code,
    display and inline math are excluded), but every match also carries the
    character span of the link target inside the line, so a rewrite can
    replace exactly those characters. Returns (line_no, link_type, start,
    end, raw_target) with end exclusive; the raw target comes from the
    original line, never from the masked copy.
    """
    occurrences = []
    fence = None
    close_re = None
    for idx, line in enumerate(lines, 1):
        if idx in math_lines:
            continue
        if fence is None:
            m = _FENCE_OPEN_RE.match(line)
            if m:
                fence = m.group(1)[0]
                close_re = re.compile(
                    r"^ {0,3}" + re.escape(m.group(1)[0]) +
                    r"{%d,}\s*$" % len(m.group(1)))
                continue
        else:
            if close_re.match(line):
                fence = None
            continue
        masked = _mask_inline_code(line)
        spans = _math_spans(masked, idx in table_lines)
        masked = _mask_spans(masked, spans)
        for m in _LINK_RE.finditer(masked):
            if m.group(1) is not None:
                occurrences.append((idx, "embed", m.start(1) + 3,
                                    m.end(1) - 2, line[m.start(1) + 3:
                                                       m.end(1) - 2]))
            elif m.group(2) is not None:
                occurrences.append((idx, "wikilink", m.start(2), m.end(2),
                                    line[m.start(2):m.end(2)]))
            elif m.group(4) is not None:
                occurrences.append((idx, "markdown_link", m.start(4),
                                    m.end(4), line[m.start(4):m.end(4)]))
            elif m.group(6) is not None:
                occurrences.append((idx, "markdown_link", m.start(6),
                                    m.end(6), line[m.start(6):m.end(6)]))
            elif m.group(7) is not None:
                occurrences.append((idx, "block_ref", m.start(7), m.end(7),
                                    line[m.start(7):m.end(7)]))
    return occurrences


def _decode_note_data(data):
    """The decode policy with the winning codec made explicit.

    Returns (text, codec, prefix) where prefix is the byte length of the
    BOM the codec consumed (3 for a UTF-8 BOM, else 0), or (None, None, 0)
    when the bytes are not decodable.
    """
    if data[:4] in (b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff") or \
            data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return None, None, 0
    for codec in ("utf-8-sig", "utf-8", "cp932"):
        try:
            text = data.decode(codec)
        except UnicodeDecodeError:
            continue
        prefix = 3 if codec == "utf-8-sig" and \
            data.startswith(b"\xef\xbb\xbf") else 0
        return text, codec, prefix
    return None, None, 0


def _body_codec(codec):
    """The encoding of the bytes after the BOM (utf-8-sig re-adds a BOM to
    every encoded chunk, so the offsets use the bare codec)."""
    return "utf-8" if codec == "utf-8-sig" else codec


def _norm_byte_offsets(raw, codec):
    """Per normalized character: the byte offset inside the body bytes.

    `_normalize_text` folds CRLF and CR to LF, so a character of the
    normalized text can stand for two raw bytes; the offsets are computed
    by walking the raw text once. The offsets are needed to splice new link
    bytes into the original file without touching any other byte.
    """
    body = _body_codec(codec)
    offsets = []
    out = []
    byte_pos = 0
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "\r":
            out.append("\n")
            offsets.append(byte_pos)
            if i + 1 < n and raw[i + 1] == "\n":
                byte_pos += 2
                i += 2
            else:
                byte_pos += 1
                i += 1
            continue
        out.append(ch)
        offsets.append(byte_pos)
        byte_pos += len(ch.encode(body))
        i += 1
    return "".join(out), offsets


def _splice_bytes(data, edits):
    """Apply (byte_start, byte_end, replacement) edits, highest first; every
    byte outside the edits stays as it is."""
    buf = data
    for start, end, rep in sorted(edits, key=lambda e: e[0], reverse=True):
        buf = buf[:start] + rep + buf[end:]
    return buf


# ---------------------------------------------------------------- tags

TAG_KINDS = ("inline", "frontmatter")
_PERCENT_PAIR_RE = re.compile(r"%%[^%].*?%%|%%%%")


def _tag_allowed_char(ch):
    """A character that may appear inside a tag name: letters, marks and
    numbers (Unicode `L*`, `M*`, `N*`), the symbol category of emoji (`So`),
    and `_`, `-`, `/`. Any other character ends the tag."""
    cat = unicodedata.category(ch)
    return cat[0] in ("L", "M", "N") or cat == "So" or ch in "_-/"


def _tag_key(raw):
    """The normalized tag name: NFC, then casefold."""
    return unicodedata.normalize("NFC", raw).casefold()


def _tag_variant_fold(raw):
    """The variant key the tag spelling groups compare: one leading `#`
    dropped, then NFKC, casefold, and every `-`, `_` and blank character
    removed (the same fold the `key_variants` groups compare; the tag
    scan already drops the leading `#`, so the strip is a safety
    net)."""
    if raw.startswith("#"):
        raw = raw[1:]
    return _props_key_variant_fold(raw)


def _valid_tag_name(name):
    """The name rules: not empty, not digits only, allowed characters."""
    if not name:
        return False
    if all(unicodedata.category(ch) == "Nd" for ch in name):
        return False
    return all(_tag_allowed_char(ch) for ch in name)


def _scan_tag_names_in_line(line):
    """The raw tag names of one (already masked) line: a `#` at the line
    start or right after a blank, followed by allowed characters. The
    trailing `/` is dropped; an empty or digits-only name is not a tag."""
    names = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] != "#" or (i > 0 and not line[i - 1].isspace()):
            i += 1
            continue
        j = i + 1
        while j < n and _tag_allowed_char(line[j]):
            j += 1
        name = line[i + 1:j]
        while name.endswith("/"):
            name = name[:-1]
        if name and not all(unicodedata.category(c) == "Nd" for c in name):
            names.append(name)
        i = j
    return names


def _frontmatter_region(lines):
    """The (first, last) 0-based line indexes of the leading `---` block:
    `lines[0] == "---"`, closed by another `---` before any blank line.
    None when there is no such block."""
    if not lines or lines[0] != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "":
            return None
        if lines[i] == "---":
            return (0, i)
    return None


def _clean_tag_item(item):
    """Strip the surrounding whitespace, one pair of quotes and one
    leading `#`, then the trailing `/`; returns the raw name or None."""
    item = item.strip()
    if len(item) >= 2 and item[0] == item[-1] and item[0] in "\"'":
        item = item[1:-1].strip()
    if item.startswith("#"):
        item = item[1:]
    while item.endswith("/"):
        item = item[:-1]
    return item or None


def _frontmatter_tag_entries(lines):
    """The `tags` lists of the leading `---` block (document notes only):
    the `- name` block list and the `[a, b]` one-line list. Returns
    (raw names, ignored count); the other spellings (`tags: a, b`,
    nested or differently spelled keys) contribute nothing."""
    region = _frontmatter_region(lines)
    if region is None:
        return [], 0
    _start, end = region
    names = []
    ignored = 0

    def take(item):
        nonlocal ignored
        raw = _clean_tag_item(item)
        if raw is None or not _valid_tag_name(raw):
            ignored += 1
        else:
            names.append(raw)

    i = 1
    while i < end:
        line = lines[i]
        key, sep, value = line.partition(":")
        if not sep or key.strip() != "tags" or line[:1] in (" ", "\t"):
            i += 1
            continue
        value = value.strip()
        if value:
            if value[0] == "[" and value[-1] == "]":
                inner = value[1:-1]
                for item in (inner.split(",") if inner.strip() else []):
                    take(item)
            # `tags: a` and `tags: a, b` are not read
            i += 1
            continue
        i += 1
        while i < end:
            m = _BULLET_RE.match(lines[i])
            if not m:
                break
            take(m.group(3) or "")
            i += 1
    return names, ignored


def _clean_alias_item(item):
    """Strip the surrounding whitespace and one pair of quotes; None when
    the result is empty or a flow collection (not a string)."""
    item = item.strip()
    if len(item) >= 2 and item[0] == item[-1] and item[0] in "\"'":
        item = item[1:-1].strip()
    if not item or item[0] in "[{":
        return None
    return item


def _frontmatter_alias_names(lines):
    """The `aliases` values of the leading `---` block: the `[a, b]`
    one-line list, the `- name` block list and the single `name` form.
    One pair of surrounding quotes is stripped; empty values and
    non-string values are ignored. Returns the values in written order
    (the same reading parts the `tags` lists use)."""
    region = _frontmatter_region(lines)
    if region is None:
        return []
    _start, end = region
    names = []
    i = 1
    while i < end:
        line = lines[i]
        key, sep, value = line.partition(":")
        if not sep or key.strip() != "aliases" or line[:1] in (" ", "\t"):
            i += 1
            continue
        value = value.strip()
        if value:
            if value[0] == "[" and value[-1] == "]":
                inner = value[1:-1]
                for item in (inner.split(",") if inner.strip() else []):
                    raw = _clean_alias_item(item)
                    if raw:
                        names.append(raw)
            else:
                raw = _clean_alias_item(value)
                if raw:
                    names.append(raw)
            i += 1
            continue
        i += 1
        while i < end:
            m = _BULLET_RE.match(lines[i])
            if not m:
                break
            raw = _clean_alias_item(m.group(3) or "")
            if raw:
                names.append(raw)
            i += 1
    return names


def _note_tag_data(lines, dialect, node_view):
    """The tag observations of one note:
    {"inline": {key: [occurrences, first raw]}, "frontmatter": {...},
    "ignored": N, "names": (keys...), "raw_occ": {raw: occurrences}}.
    The body scan covers the lines outside the leading `---` block and
    the code, display-math and `%%` comment ranges; inline code, inline
    math and `%%…%%` pairs are blanked first, like the link scan. The
    `raw_occ` map keeps every spelling as written (the row keys are
    folded, the raw spellings feed the variant groups)."""
    inline = {}
    frontmatter = {}
    raw_occ = {}
    ignored = 0
    protected = set()
    table_lines = set()
    region = _frontmatter_region(lines)
    if region is not None:
        start, end = region
        protected.update(range(start, end + 1))
        if dialect == "document":
            raw_names, ignored = _frontmatter_tag_entries(lines)
            for raw in raw_names:
                key = _tag_key(raw)
                slot = frontmatter.setdefault(key, [0, raw])
                slot[0] += 1
                raw_occ[raw] = raw_occ.get(raw, 0) + 1
    for node in node_view:
        ntype = node["type"]
        if ntype == "table":
            table_lines.update(range(node["start"], node["end"] + 1))
        if ntype == "code" or ntype == "math" or node.get("math_display"):
            protected.update(range(node["start"], node["end"] + 1))
        elif ntype == "comment":
            head = node["lines"][0].lstrip(" \t").removeprefix("- ").lstrip()
            # a line that opens with a complete `%%…%%` pair is masked
            # inline (its tail is body text); only true block comments
            # protect their whole range
            if not _PERCENT_PAIR_RE.search(head):
                protected.update(range(node["start"], node["end"] + 1))
    for idx, line in enumerate(lines, 1):
        if idx in protected:
            continue
        masked = _mask_inline_code(line)
        spans = _math_spans(masked, idx in table_lines)
        masked = _mask_spans(masked, spans)
        masked = _mask_spans(masked, [m.span() for m in
                                      _PERCENT_PAIR_RE.finditer(masked)])
        for raw in _scan_tag_names_in_line(masked):
            key = _tag_key(raw)
            slot = inline.setdefault(key, [0, raw])
            slot[0] += 1
            raw_occ[raw] = raw_occ.get(raw, 0) + 1
    names = tuple(sorted(set(inline) | set(frontmatter)))
    return {"inline": inline, "frontmatter": frontmatter,
            "ignored": ignored, "names": names, "raw_occ": raw_occ}


def _url_decode(path: str) -> str:
    def repl(m):
        try:
            return bytes([int(m.group(1), 16)]).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return m.group(0)
    return re.sub(r"%([0-9A-Fa-f]{2})", repl, path)


_URL_ENCODE_CHARS = ' %#?"<>\\^`{|}'
_URL_HEX_DIGITS = '0123456789ABCDEFabcdef'


def _url_encode_path(path: str) -> str:
    """Percent-encode the characters a URL path cannot carry.

    The encoded set is the blank, the control characters and the ASCII
    marks ``% # ? " < > ^ `` { | }`` plus the backslash; ``/`` stays the
    separator and every other character (non-ASCII included) stays as
    written. A ``%`` that already opens a two-digit hexadecimal escape is
    kept, so a written ``my%20note`` does not encode twice.
    """
    out = []
    for i, ch in enumerate(path):
        if ch == "%" and i + 2 < len(path) \
                and path[i + 1] in _URL_HEX_DIGITS \
                and path[i + 2] in _URL_HEX_DIGITS:
            out.append(ch)
        elif ch in _URL_ENCODE_CHARS or ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append("%%%02X" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def _url_encode_href(target: str) -> str:
    """The URL form of one link target: the path part before the first
    ``#`` is percent-encoded, the fragment stays as written, and a target
    with a URL scheme (an external link) or a bare fragment stays as
    written."""
    if target.startswith("#") or _SCHEME_RE.match(target):
        return target
    path, sep, fragment = target.partition("#")
    return _url_encode_path(path) + sep + fragment


def _normalize_link_path(path: str, source_rel: str):
    """Normalize the path part of a link to a vault-relative form.

    In Markdown-form links, `./` and `../` resolve relative to the note's folder.
    Wikilink-form targets are matched by path suffix from the vault root.
    """
    path = path.strip()
    if path.startswith("<") and path.endswith(">") and len(path) >= 2:
        path = path[1:-1]
    path = _url_decode(path)
    return path


def _path_segments(path: str):
    return [seg for seg in path.split("/") if seg not in ("", ".")]


def _resolve_segments(segs, source_folder_segs):
    """Resolve ./ and ../ relative to the note folder."""
    out = list(source_folder_segs)
    for seg in segs:
        if seg == "..":
            if out:
                out.pop()
        else:
            out.append(seg)
    return out


def _match_keys(entry, strip_md):
    """(exact key, basename key) of a note or attachment, cached on the
    dict together with the path and the strip flag they were computed
    from, so a moved copy re-computes instead of reusing a stale key."""
    rel = entry["rel"]
    cached = entry.get("_match_keys")
    if cached is not None and cached[0] == rel and cached[1] == strip_md:
        return cached[2], cached[3]
    base = rel.rsplit("/", 1)[-1]
    if strip_md and rel.lower().endswith(".md"):
        exact_rel = rel[:-3]
        base = base[:-3]
    else:
        exact_rel = rel
    exact = _fold_key(exact_rel)
    base_key = _fold_key(base)
    entry["_match_keys"] = (rel, strip_md, exact, base_key)
    return exact, base_key


def _link_lookup_key(link_type, raw_target, source_rel):
    """The static lookup key of one link: the key whose match set can
    contain the note the link resolves to. None when the link looks
    nothing up (external URLs, empty targets, attachments and the self
    form never contribute to a note's backlinks)."""
    if link_type == "block_ref":
        target = raw_target.strip()
        return "^" + target if target else None
    kind, path_part, _fragment = _classify_link_target(raw_target)
    if kind != "note":
        return None
    path_part = _normalize_link_path(path_part, source_rel)
    if _SCHEME_RE.match(path_part):
        return None
    segs = _path_segments(path_part)
    if path_part.startswith(("./", "../")) or path_part in (".", ".."):
        source_folder = source_rel.rsplit("/", 1)[0] if "/" in source_rel \
            else ""
        joined = "/".join(_resolve_segments(segs,
                                            _path_segments(source_folder)))
    else:
        joined = "/".join(segs)
    if not joined:
        return None
    return _fold_key(joined)


def _note_lookup_keys(relpath, block_ids):
    """The lookup keys that can match one note: the folded vault path and
    every suffix at a component boundary (the two forms the name matching
    compares), plus one key per block ID."""
    rel_no_ext = relpath[:-3] if relpath.lower().endswith(".md") else relpath
    full = _fold_key(rel_no_ext)
    keys = {full}
    pos = full.find("/")
    while pos != -1:
        keys.add(full[pos + 1:])
        pos = full.find("/", pos + 1)
    for bid in block_ids:
        keys.add("^" + bid)
    return keys


class _VaultIndex:
    """Result of scanning a vault (notes, attachments, and resolution inputs)."""

    def __init__(self):
        self.notes = []        # {"rel", "lines", "nodes", ...}
        self.attachments = []  # {"rel"}
        self.block_ids = {}    # id value -> [note rel]
        self.aliases = {}      # folded alias -> [note rel, ...]

    def note_keys(self):
        for note in self.notes:
            yield note

    def resolve_note_target(self, path_part, source_rel):
        """Match a note name (NFC, case-insensitive, path matched by suffix)."""
        if not path_part:
            return []
        key = _fold_key(path_part)
        hits = []
        for note in self.notes:
            if _match_keys(note, True)[0] == key:
                hits.append(note)
        if hits:
            return hits
        # match at the end of the path (on component boundaries)
        for note in self.notes:
            if _match_keys(note, True)[0].endswith("/" + key):
                hits.append(note)
        return hits

    def resolve_attachment_target(self, path_part):
        if not path_part:
            return []
        key = _fold_key(path_part)
        hits = []
        for att in self.attachments:
            if _match_keys(att, False)[0] == key:
                hits.append(att)
        if hits:
            return hits
        for att in self.attachments:
            if _match_keys(att, False)[0].endswith("/" + key):
                hits.append(att)
        return hits

    def resolve_attachment_basename(self, base):
        key = _fold_key(base)
        return [a for a in self.attachments
                if _match_keys(a, False)[1] == key]

    def resolve_note_basename(self, base):
        key = _fold_key(base)
        return [n for n in self.notes if _match_keys(n, True)[1] == key]


def _build_alias_map(vault: _VaultIndex):
    """Fold the frontmatter `aliases` values of every readable note into
    `vault.aliases` (folded alias -> the owning note paths in vault order).
    Notes that could not be read own nothing."""
    aliases = {}
    for note in vault.notes:
        if "lines" not in note:
            continue
        for raw in _frontmatter_alias_names(note["lines"]):
            aliases.setdefault(_fold_key(raw), []).append(note["rel"])
    vault.aliases = aliases


def _classify_link_target(target: str):
    """Return (kind, path_part, fragment). kind: note|attach|none.

    Text after `|` is an alias (display name) and is ignored. Text after `#` is the fragment.
    Fragments on attachments (such as #page=3) are not checked.
    """
    t = target.split("|", 1)[0].strip()
    if not t:
        return "none", "", ""
    if "#" in t:
        path_part, fragment = t.split("#", 1)
    else:
        path_part, fragment = t, ""
    base = path_part.rsplit("/", 1)[-1]
    if base.lower().endswith(".md"):
        return "note", path_part[:-3], fragment
    if "." in base:
        return "attach", path_part, fragment
    return "note", path_part, fragment


def _resolve_detailed(link_type, raw_target, source_rel, vault: _VaultIndex,
                      aliases=False, record=None):
    """Resolve one link; returns (state, target_rel, reason, candidates).

    state and target_rel are the same values `_resolve_one` returns. reason
    is a word of the closed link-reason vocabulary for every row `index`
    reports (None when the link resolves); candidates is the ascending tuple
    of the candidate paths of a `several_*` reason (empty otherwise).

    With `aliases`, a name-only link to a note that no file name matches
    falls back to the frontmatter `aliases` values: one owner resolves the
    link to that note (the fragment rules apply to it as usual), two or
    more owners give `ambiguous`. A link that carries a path never uses an
    alias. When `record` is a list, every alias-resolved link appends its
    (source, type, raw target) identity to it.
    """
    if link_type == "block_ref":
        target = raw_target.strip()
        if not target:
            return "broken", None, "empty_target", ()
        owners = vault.block_ids.get(target, [])
        if len(owners) == 1:
            return "resolved", owners[0], None, ()
        if not owners:
            return "broken", None, "no_such_block_id", ()
        return "ambiguous", None, "several_block_owners", \
            tuple(sorted(owners))

    kind, path_part, fragment = _classify_link_target(raw_target)
    if kind == "none":
        return "broken", None, "empty_target", ()
    path_part = _normalize_link_path(path_part, source_rel)
    if _SCHEME_RE.match(path_part):
        # external URLs are not counted (a safeguard; callers exclude them)
        word = "no_such_attachment" if kind == "attach" else "no_such_note"
        return "broken", None, word, ()
    source_folder = source_rel.rsplit("/", 1)[0] if "/" in source_rel else ""
    segs = _path_segments(path_part)
    if path_part.startswith(("./", "../")) or path_part in (".", ".."):
        segs = _resolve_segments(segs, _path_segments(source_folder))
        joined = "/".join(segs)
    else:
        joined = "/".join(segs)

    if kind == "attach":
        if "/" in joined:
            hits = vault.resolve_attachment_target(joined)
        else:
            hits = vault.resolve_attachment_basename(joined)
        if len(hits) == 1:
            return "resolved", None, None, ()   # fragment not checked
        if not hits:
            return "broken", None, "no_such_attachment", ()
        return "ambiguous", None, "several_attachments", \
            tuple(sorted(a["rel"] for a in hits))

    # note
    if not joined:
        # the [[#section]] form: a fragment within the same note
        hits = [n for n in vault.notes if n["rel"] == source_rel]
    elif "/" in joined:
        hits = vault.resolve_note_target(joined, source_rel)
    else:
        hits = vault.resolve_note_basename(joined)
    if not hits and aliases and kind == "note" and joined \
            and "/" not in joined:
        # the file names match nothing: the frontmatter aliases of the
        # readable notes are tried with the same name-matching rules
        owners = vault.aliases.get(_fold_key(joined), [])
        if len(owners) == 1:
            if record is not None:
                record.append((source_rel, link_type, raw_target))
            hits = [n for n in vault.notes if n["rel"] == owners[0]]
        elif owners:
            return "ambiguous", None, "several_notes", \
                tuple(sorted(owners))
    if len(hits) > 1 and "/" not in joined:
        # 0.26.0: a name-only match with several file hits picks the
        # note of the shortest vault path (a depth tie keeps the
        # ambiguous state, as before)
        depth = min(h["rel"].count("/") for h in hits)
        shortest = [h for h in hits if h["rel"].count("/") == depth]
        if len(shortest) == 1:
            hits = shortest
    if len(hits) == 1:
        note = hits[0]
        if fragment:
            if fragment.startswith("^"):
                bid = fragment[1:]
                if bid in note["block_ids"]:
                    return "resolved", note["rel"], None, ()
                return "fragment_missing", note["rel"], "block_id_missing", ()
            parts = [p for p in fragment.split("#") if p]
            headings = {_fold_key(h) for h in note["headings"]}
            if parts and all(_fold_key(p) in headings for p in parts):
                return "resolved", note["rel"], None, ()
            return "fragment_missing", note["rel"], "heading_missing", ()
        return "resolved", note["rel"], None, ()
    if not hits:
        return "broken", None, "no_such_note", ()
    return "ambiguous", None, "several_notes", \
        tuple(sorted(n["rel"] for n in hits))


def _resolve_one(link_type, raw_target, source_rel, vault: _VaultIndex,
                 aliases=False):
    """Resolve one link and return (state, target_note_rel|None)."""
    state, target, _reason, _candidates = _resolve_detailed(
        link_type, raw_target, source_rel, vault, aliases=aliases)
    return state, target


# ---------------------------------------------------------------- index


def _walk_vault(root: Path, include_hidden_dirs: bool):
    """Return (files, excluded_dirs, symlink_skipped, symlink_rels).

    files are relative paths (POSIX form) in Unicode code point order.
    By default only the four folders in DEFAULT_EXCLUDED_DIR_NAMES are excluded.
    When include_hidden_dirs=True, those four folders are
    included as well. symlink_rels lists the relative paths of the skipped
    symbolic links (the same files symlink_skipped counts).
    """
    excluded_dirs = 0
    symlink_skipped = 0
    files = []
    symlink_rels = []

    def rec(dirpath: Path, rel_parts):
        nonlocal excluded_dirs, symlink_skipped
        try:
            entries = list(os.scandir(dirpath))
        except OSError:
            return
        entries.sort(key=lambda e: e.name)
        for entry in entries:
            name = entry.name
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
                is_link = entry.is_symlink()
            except OSError:
                continue
            if is_link:
                symlink_skipped += 1
                symlink_rels.append("/".join(rel_parts + [name]))
                continue
            excluded = (not include_hidden_dirs) and \
                (name in DEFAULT_EXCLUDED_DIR_NAMES)
            if is_dir:
                if excluded:
                    excluded_dirs += 1
                    continue
                rec(Path(entry.path), rel_parts + [name])
            else:
                if excluded:
                    continue
                files.append("/".join(rel_parts + [name]))

    rec(root, [])
    files.sort()
    return files, excluded_dirs, symlink_skipped, symlink_rels


def _heading_texts(nodes):
    out = []
    for node in nodes:
        if node["type"] == "heading":
            text = node.get("heading_text") or ""
            m = _HEADING_RE.match(text)
            if m:
                # 0.24.0: the heading text drops the closing `#` run,
                # the same form the body renders and the anchors use
                out.append(_strip_heading_tail_hash(m.group(2)))
    return out


def _observe_notes(root, vault, max_file_bytes):
    """Read and parse every note listed in vault.notes (in list order).

    Fills each note dict with lines, headings, block_ids, links, collapsed,
    comments, math_blocks and math_inline, then builds vault.block_ids.
    Returns {rel: reason} for the notes that could not be observed (the same
    reasons the `skipped` totals count). The computation is shared by
    `index` and `diagnose`; nothing is written.
    """
    skip_map = {}
    for note in vault.notes:
        rel_path = note["rel"]
        p = root.joinpath(*rel_path.split("/"))
        data, reason = _read_note_bytes(p, max_file_bytes)
        if reason == "too_large":
            skip_map[rel_path] = "too_large"
            continue
        if reason == "unreadable":
            skip_map[rel_path] = "unreadable"
            continue
        text, decode_reason = _decode_policy(data)
        if decode_reason is not None:
            skip_map[rel_path] = "unsupported_encoding"
            continue
        text = _normalize_text(text)
        note.update(_parse_note_text(text))
    vault.block_ids = {}
    for note in vault.notes:
        for bid in note.get("block_ids", set()):
            vault.block_ids.setdefault(bid, []).append(note["rel"])
    _build_alias_map(vault)
    return skip_map


def _resolve_vault_links(vault, no_names, detailed=False, aliases=False):
    """Resolve every link of every readable note of the vault.

    Returns (link_rows, notes_sorted): link_rows holds the rows of the
    `broken_links` output (one row per link whose state is not resolved) and
    each readable note carries its `backlinks` count (self links excluded).
    With `detailed`, every row also carries `reason` (a word of the closed
    link-reason vocabulary) and, for a `several_*` reason, the ascending
    `candidates` path list. Shared by `index` and `diagnose`. With
    `aliases`, broken name-only links fall back to the frontmatter `aliases`
    values (see `_resolve_detailed`).
    """
    notes_sorted = {n["rel"]: n for n in vault.notes}
    link_rows = []
    for note in vault.notes:
        if "links" not in note:
            continue
        for line_no, link_type, raw_target in note["links"]:
            state, target_rel, reason, candidates = _resolve_detailed(
                link_type, raw_target, note["rel"], vault, aliases=aliases)
            if state != "resolved":
                name = raw_target.split("|", 1)[0].strip()
                row = {"note": note["rel"], "line": line_no,
                       "link_type": link_type, "state": state}
                if not no_names and name:
                    row["name"] = name
                if detailed:
                    row["reason"] = reason
                    if candidates:
                        row["candidates"] = list(candidates)
                link_rows.append(row)
            elif target_rel and target_rel != note["rel"]:
                target = notes_sorted.get(target_rel)
                if target is not None:
                    target["backlinks"] = target.get("backlinks", 0) + 1
    link_rows.sort(key=lambda r: (r["note"], r["line"], r["link_type"],
                                  r["state"], r.get("name", "")))
    return link_rows, notes_sorted


def index_vault(path, *, include_hidden_dirs=False,
                max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                max_files=DEFAULT_MAX_FILES, no_names=False, scope=None,
                explain=False, aliases=False):
    """Observe a vault and return a dict in the same shape as the CLI (notes_version: 1).

    With `scope`, the whole vault is resolved and only the notes inside the
    scope folder are reported (the note rows are the same rows a full `index`
    prints, including the backlinks from outside the scope); the totals are
    the sums over the reported rows. With `explain`, every row of
    `broken_links` carries `reason` and, for a `several_*` reason,
    `candidates`; without it the rows are the 0.4.0 rows. With `aliases`, a
    name-only link that no file name matches falls back to the frontmatter
    `aliases` values (one owner resolves the link, two or more give
    `ambiguous`); the totals then also carry `alias_resolved`, the number of
    reported links whose target was found through an alias (the fragment
    state does not matter).
    """
    root = Path(path)
    if not root.exists():
        return _error_dict("index", "input_not_found")
    if not root.is_dir():
        return _error_dict("index", "not_a_directory")
    scope_segs = _scope_segments(scope)
    if scope_segs is None:
        return _error_dict("index", "invalid_option")
    if scope_segs:
        scope_dir = root.joinpath(*scope_segs)
        if not scope_dir.exists():
            return _error_dict("index", "input_not_found")
        if not scope_dir.is_dir():
            return _error_dict("index", "not_a_directory")

    files, excluded_dirs, symlink_skipped, _symlink_rels = _walk_vault(
        root, include_hidden_dirs)
    skipped = {reason: 0 for reason in SKIP_REASONS}
    skipped["symlink_skipped"] = symlink_skipped
    if len(files) > max_files:
        skipped["file_limit"] = len(files) - max_files
        files = files[:max_files]

    vault = _VaultIndex()
    for rel_path in files:
        if rel_path.lower().endswith(".md"):
            vault.notes.append({"rel": rel_path})
        else:
            vault.attachments.append({"rel": rel_path})

    skip_map = _observe_notes(root, vault, max_file_bytes)
    for reason in ("too_large", "unreadable", "unsupported_encoding"):
        skipped[reason] = sum(1 for r in skip_map.values() if r == reason)

    link_rows, _notes_sorted = _resolve_vault_links(vault, no_names,
                                                    detailed=explain,
                                                    aliases=aliases)

    alias_record = [] if aliases else None
    per_note = {}
    for note in vault.notes:
        if "links" not in note:
            continue
        counts = {state: 0 for state in LINK_STATES}
        by_type = {lt: 0 for lt in LINK_TYPES}
        for line_no, link_type, raw_target in note["links"]:
            state, _target_rel, _reason, _candidates = _resolve_detailed(
                link_type, raw_target, note["rel"], vault,
                aliases=aliases, record=alias_record)
            counts[state] += 1
            by_type[link_type] += 1
        per_note[note["rel"]] = (counts, by_type)

    notes_out = []
    for note in vault.notes:
        if "links" not in note:
            continue
        counts, by_type = per_note[note["rel"]]
        notes_out.append({
            "path": note["rel"],
            "links": counts,
            "links_by_type": by_type,
            "backlinks": note.get("backlinks", 0),
            "collapsed_blocks": note.get("collapsed", 0),
            "comments": note.get("comments", 0),
            "math_blocks": note.get("math_blocks", 0),
            "math_inline": note.get("math_inline", 0),
        })

    if scope_segs:
        notes_out = [n for n in notes_out
                     if _in_scope(n["path"], scope_segs)]
        link_rows = [r for r in link_rows
                     if _in_scope(r["note"], scope_segs)]

    totals_links = {lt: 0 for lt in LINK_TYPES}
    totals_states = {st: 0 for st in LINK_STATES}
    totals_math_blocks = 0
    totals_math_inline = 0
    for row in notes_out:
        for lt, c in row["links_by_type"].items():
            totals_links[lt] += c
        for st, c in row["links"].items():
            totals_states[st] += c
        totals_math_blocks += row["math_blocks"]
        totals_math_inline += row["math_inline"]

    orphan_count = sum(1 for n in notes_out if n["backlinks"] == 0)

    totals = {
        "notes": len(notes_out),
        "links": totals_links,
        "link_states": totals_states,
        "orphan_notes": orphan_count,
        "excluded_dirs": excluded_dirs,
        "skipped": skipped,
        "math_blocks": totals_math_blocks,
        "math_inline": totals_math_inline,
    }
    if aliases:
        reported = {row["path"] for row in notes_out}
        totals["alias_resolved"] = sum(1 for src, _lt, _raw in alias_record
                                       if src in reported)

    return {
        "notes_version": NOTES_VERSION,
        "command": "index",
        "totals": totals,
        "notes": notes_out,
        "broken_links": link_rows,
        "exit_code": 0,
    }


# ---------------------------------------------------------------- blocks


def block_tree(text=None, *, path=None, dialect="auto"):
    """Return the block tree in the same shape as the CLI (notes_version: 1).

    Exit codes are 0 / 2. Note bodies are not emitted.
    """
    if text is None:
        if path is None:
            return _error_dict("blocks", "input_not_found")
        p = Path(path)
        if not p.exists():
            return _error_dict("blocks", "input_not_found")
        data, reason = _read_note_bytes(p, DEFAULT_MAX_FILE_BYTES)
        if reason is not None:
            return _error_dict("blocks", reason if reason != "too_large"
                               else "too_large")
        text, decode_reason = _decode_policy(data)
        if decode_reason is not None:
            return _error_dict("blocks", "unsupported_encoding")
    if dialect not in ("auto", "document", "outline"):
        return _error_dict("blocks", "invalid_option")
    if dialect == "auto":
        dialect = detect_dialect(text)
    else:
        detected = detect_dialect(text)
        if detected != dialect:
            return _error_dict("blocks", "dialect_mismatch")
    rows = parse_blocks(text, dialect)
    blocks = [{"type": t, "depth": d, "lines": [s, e]}
              for t, d, s, e in rows]
    return {
        "notes_version": NOTES_VERSION,
        "command": "blocks",
        "dialect": dialect,
        "blocks": blocks,
        "exit_code": 0,
    }


# ---------------------------------------------------------------- convert


def _doc_to_outline_rows(text: str, indent_unit: str):
    """Build the line sequence for document -> outline.

    rows: (kind, depth, text) where kind is "item" / "cont" / "bare".
    Also returns the counts of kept items and shape changes.
    """
    nodes, lines = _parse_document(text)
    rows = []
    kept = {word: 0 for word in KEPT_WORDS}
    shape = {word: 0 for word in SHAPE_WORDS}
    heading_stack = []          # (level, item_depth, row_id)
    heading_row_id = -1         # row number of the current heading item (-1 for the root)
    item_stack = []             # (nesting, item_depth, parent_node)
    parents_with_items = set()  # identities of parents that already received an item
    para_node = None            # previous paragraph (within the same section)
    prev_was_para = False
    para_depth = None

    for node in nodes:
        ntype = node["type"]
        if ntype == "frontmatter":
            kept["kept_as_text_frontmatter"] += 1
            for ln in node["lines"]:
                rows.append(("bare", 0, ln))
            prev_was_para = False
            para_depth = None
            para_node = None
            item_stack = []
            continue
        if ntype == "heading":
            m = _HEADING_RE.match(node["heading_text"])
            level = len(m.group(1))
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            item_depth = len(heading_stack)
            heading_row_id = len(rows)
            heading_stack.append((level, item_depth, heading_row_id))
            rows.append(("item", item_depth, node["heading_text"]))
            item_stack = []
            prev_was_para = False
            para_depth = None
            para_node = None
            continue
        if ntype == "properties":
            key = node.get("prop_key", "")
            kept[_property_kept_word(key)] += 1
            rows.append(("bare", 0, node["lines"][0]))
            prev_was_para = False
            para_depth = None
            para_node = None
            continue
        if ntype == "comment":
            kept["kept_as_text_unsupported"] += 1
            for ln in node["lines"]:
                rows.append(("bare", 0, ln))
            prev_was_para = False
            para_depth = None
            para_node = None
            continue
        if ntype == "rule":
            kept["kept_as_text_unsupported"] += 1
            rows.append(("bare", 0, node["lines"][0]))
            prev_was_para = False
            para_depth = None
            para_node = None
            continue
        if ntype in ("code", "math", "quote", "table", "html", "callout"):
            if ntype == "callout":
                kept["kept_as_text_unsupported"] += 1
            d = len(heading_stack)
            rows.append(("item", d, node["lines"][0]))
            for ln in node["lines"][1:]:
                rows.append(("cont", d + 1, ln))
            prev_was_para = False
            para_depth = None
            para_node = None
            item_stack = []
            continue
        if ntype == "paragraph":
            content = node["lines"][0]
            if _BLOCK_ID_TAIL_RE.search(content.rstrip()):
                kept["kept_as_text_block_id"] += 1
            d = len(heading_stack)
            rows.append(("item", d, content))
            for ln in node["lines"][1:]:
                rows.append(("cont", d + 1, ln))
            prev_was_para = True
            para_depth = d
            para_node = node
            item_stack = []
            continue
        if ntype == "list_item":
            nesting = node["nesting"]
            while item_stack and item_stack[-1][0] >= nesting:
                item_stack.pop()
            content = node["content"]
            if node.get("ordered"):
                shape["ordered_list_became_bullets"] += 1
            if _BLOCK_ID_TAIL_RE.search(content.rstrip()):
                kept["kept_as_text_block_id"] += 1
            if item_stack:
                my_depth = item_stack[-1][1] + 1
                parent_id = ("item", id(item_stack[-1][2]))
            elif prev_was_para:
                my_depth = para_depth + 1
                parent_id = ("para", id(para_node))
            else:
                # a list directly under a heading (or the root): becomes a paragraph on return
                my_depth = len(heading_stack)
                parent_id = ("heading", heading_row_id)
                shape["list_became_paragraphs"] += 1
            if node.get("after_blank") and \
                    parent_id in parents_with_items:
                shape["lists_merged"] += 1
            parents_with_items.add(parent_id)
            rows.append(("item", my_depth, content))
            item_stack.append((nesting, my_depth, node))
            # paragraph context persists across list items (another run separated by
            # blank lines also attaches to the same paragraph -> counted in lists_merged)
            continue
    return rows, kept, shape


def _rows_to_text(rows, indent_unit: str) -> str:
    out = []
    for kind, depth, text in rows:
        if kind == "item":
            out.append(indent_unit * depth + "- " + text)
        elif kind == "cont":
            out.append(indent_unit * depth + text)
        else:
            out.append(text)
    if not out:
        return ""
    return "\n".join(out) + "\n"


def _outline_to_document_rows(text: str):
    """Build the block sequence for outline -> document.

    blocks: [list of lines] (blocks are joined by one blank line).
    """
    nodes, lines = _parse_outline(text)
    blocks = []
    kept = {word: 0 for word in KEPT_WORDS}
    shape = {word: 0 for word in SHAPE_WORDS}

    def item_continuation_lines(node):
        """Return the continuation lines of an item (raw lines that are not child nodes)."""
        child_starts = set()
        for child in node.get("children", []):
            child_starts.add(child["start"])
        out = []
        for k, ln in enumerate(node["lines"][1:], node["start"] + 1):
            if k in child_starts:
                continue
            out.append(ln)
        return out

    def item_text(node):
        """Return the item text (the string after the marker). Raw lines pass through."""
        if node.get("heading_text") is not None:
            return node["heading_text"]
        if "content" in node:
            return node["content"]
        return node["lines"][0]

    _VERBATIM_PREFIXES = ("```", "~~~", ">", "|", "%%", "<!--", "$$")

    def is_verbatim_text(t):
        if t.startswith(_VERBATIM_PREFIXES):
            return True
        return t[:1] == "<" and len(t) > 1 and t[1].isascii() and \
            t[1].isalpha()

    def emit_item(node):
        """Emit one item in content context into the block sequence."""
        prop_children = [c for c in node.get("children", [])
                         if c["type"] == "properties"]
        item_children = [c for c in node.get("children", [])
                         if c["type"] != "properties"]

        def flush_own_block():
            conts = [item_continuation_lines(node)]
            block = [item_text(node)]
            for ln in conts[0]:
                block.append(_strip_units(ln, node["depth"] + 1))
            if _BLOCK_ID_TAIL_RE.search(block[-1].rstrip()) or \
                    any(_BLOCK_ID_TAIL_RE.search(
                        _strip_units(ln, node["depth"] + 1).rstrip())
                        for ln in conts[0]):
                kept["kept_as_text_block_id"] += 1
            return block

        def literal_child_block(child):
            """A math range or a fenced code block inside an item is
            restored as its own block of literal lines (the lines are kept
            as they are), so that the round trip reaches a fixed point."""
            block = [item_text(child)]
            for ln in item_continuation_lines(child):
                block.append(_strip_units(ln, child["depth"] + 1))
            return block

        def emit_list_lines(children, indent):
            lines_out = []
            for child in children:
                if child.get("math_display") or child["type"] == "code":
                    if lines_out:
                        blocks.append(lines_out)
                        lines_out = []
                    blocks.append(literal_child_block(child))
                    continue
                lines_out.append(indent + "- " + item_text(child))
                for ln in item_continuation_lines(child):
                    lines_out.append(indent + "  " +
                                     _strip_units(ln, child["depth"] + 1))
                sub_items = [c for c in child.get("children", [])
                             if c["type"] != "properties"]
                if sub_items:
                    lines_out.extend(emit_list_lines(
                        sub_items, indent + "  "))
                for pc in [c for c in child.get("children", [])
                           if c["type"] == "properties"]:
                    for ln in pc["lines"]:
                        lines_out.append(ln)
            return lines_out

        if node["type"] == "properties":
            blocks.append(list(node["lines"]))
            kept[_property_kept_word(node.get("prop_key", ""))] += 1
            return

        if node["type"] == "heading":
            blocks.append([node["heading_text"]])
            for child in item_children:
                emit_item(child)
            for pc in prop_children:
                for ln in pc["lines"]:
                    blocks.append([ln])
            return

        text0 = item_text(node)
        if is_verbatim_text(text0):
            blocks.append(flush_own_block())
            for pc in prop_children:
                for ln in pc["lines"]:
                    blocks.append([ln])
            return

        if item_children:
            blocks.append(flush_own_block())
            last = emit_list_lines(item_children, "")
            if last:
                blocks.append(last)
        else:
            blocks.append(flush_own_block())
        for pc in prop_children:
            for ln in pc["lines"]:
                blocks.append([ln])

    i = 0
    while i < len(nodes):
        node = nodes[i]
        if node["type"] == "bare":
            rows_ = list(node["lines"])
            while i + 1 < len(nodes) and nodes[i + 1]["type"] == "bare":
                i += 1
                rows_.extend(nodes[i]["lines"])
            blocks.append(rows_)
            if rows_[0].strip() == "---" and any(
                    ln.strip() == "---" for ln in rows_[1:]):
                kept["kept_as_text_frontmatter"] += 1
            elif rows_[0].startswith("%%") or rows_[0].startswith("<!--"):
                kept["kept_as_text_unsupported"] += 1
            elif _RULE_RE.match(rows_[0]):
                kept["kept_as_text_unsupported"] += 1
            elif _is_property(rows_[0].strip()):
                kept[_property_kept_word(
                    _is_property(rows_[0].strip())[0])] += 1
        else:
            emit_item(node)
        i += 1
    return blocks, kept, shape


def _blocks_to_text(blocks) -> str:
    if not blocks:
        return ""
    return "\n\n".join("\n".join(b) for b in blocks) + "\n"


def convert_text(text, to, *, indent="2", strict=False):
    """Convert text (a pure function; the result is written to a new file).

    Returns the same shape as the CLI (notes_version: 1) plus output_text.
    Exit codes: 0 = converted / 1 = kept or shape change under --strict /
    2 = cannot run.
    """
    if to not in ("outline", "document"):
        return _error_dict("convert", "invalid_option")
    if indent not in ("tab", "2", "4"):
        return _error_dict("convert", "invalid_option")
    indent_unit = {"tab": "\t", "2": "  ", "4": "    "}[indent]
    input_dialect = detect_dialect(text)
    if input_dialect == to:
        return _error_dict("convert", "already_in_target")
    if to == "outline":
        rows, kept, shape = _doc_to_outline_rows(text, indent_unit)
        output_text = _rows_to_text(rows, indent_unit)
    else:
        blocks, kept, shape = _outline_to_document_rows(text)
        output_text = _blocks_to_text(blocks)
    exit_code = 0
    if strict and (any(kept.values()) or any(shape.values())):
        exit_code = 1
    result = {
        "notes_version": NOTES_VERSION,
        "command": "convert",
        "input_dialect": input_dialect,
        "to": to,
        "indent": indent if to == "outline" else "2",
        "kept": kept,
        "shape_changes": shape,
        "output_text": output_text,
        "exit_code": exit_code,
    }
    return result


def convert_file(path, to, out_path, *, indent="2", strict=False):
    """Convert a file and write the result to a new file. The original is not modified."""
    src = Path(path)
    if not src.exists():
        return _error_dict("convert", "input_not_found")
    out = Path(out_path)
    if out.exists():
        return _error_dict("convert", "output_exists")
    data, reason = _read_note_bytes(src, DEFAULT_MAX_FILE_BYTES)
    if reason == "too_large":
        return _error_dict("convert", "too_large")
    if reason == "unreadable":
        return _error_dict("convert", "unreadable")
    text, decode_reason = _decode_policy(data)
    if decode_reason is not None:
        return _error_dict("convert", "unsupported_encoding")
    result = convert_text(_normalize_text(text), to, indent=indent,
                          strict=strict)
    if result.get("error"):
        return result
    if result["exit_code"] == 0:
        out.write_bytes(result["output_text"].encode("utf-8"))
        if not os.path.isabs(str(out_path)):
            # no absolute path in the output (shown only when given as relative)
            result["output"] = str(out_path)
    return result


def convert_check(path, to, *, indent="2"):
    """The round-trip check of one file (the same shape as the CLI).

    Converts the file to `to` and back, and reports whether the block
    structure (the sequence of block kind and depth) survives the round
    trip. Nothing is written; `-o` is rejected before the check runs.
    """
    if to not in DIALECTS:
        return _error_dict("convert", "invalid_option")
    if indent not in ("tab", "2", "4"):
        return _error_dict("convert", "invalid_option")
    src = Path(path)
    if not src.exists():
        return _error_dict("convert", "input_not_found")
    data, reason = _read_note_bytes(src, DEFAULT_MAX_FILE_BYTES)
    if reason == "too_large":
        return _error_dict("convert", "too_large")
    if reason == "unreadable":
        return _error_dict("convert", "unreadable")
    text, decode_reason = _decode_policy(data)
    if decode_reason is not None:
        return _error_dict("convert", "unsupported_encoding")
    text = _normalize_text(text)
    input_dialect = detect_dialect(text)
    if input_dialect == to:
        return _error_dict("convert", "already_in_target")
    forward = convert_text(text, to, indent=indent)
    if forward.get("error"):
        return forward
    back = convert_text(forward["output_text"],
                        "document" if to == "outline" else "outline")
    if back.get("error"):
        return back
    struct_a = parse_blocks(text, input_dialect)
    struct_b = parse_blocks(back["output_text"], input_dialect)
    shifted = 0
    for i in range(max(len(struct_a), len(struct_b))):
        if i >= len(struct_a) or i >= len(struct_b) \
                or struct_a[i][:2] != struct_b[i][:2]:
            shifted += 1
    word = "same" if shifted == 0 else "differs"
    return {"notes_version": NOTES_VERSION, "command": "convert",
            "mode": "check", "input_dialect": input_dialect, "to": to,
            "round_trip": word, "blocks_shifted": shifted,
            "exit_code": 0 if word == "same" else 1}


# ---------------------------------------------------------------- self-check

_SELF_CHECK_VAULT = {
    "a.md": (
        "# a\n"
        "- [[b]]\n"
        "- [[ghost]]\n"
        "- ![[fig.png]]\n"
        "本文 %%コメント%% 付き\n"
    ),
    "b.md": (
        "# b\n"
        "id:: bid-1\n"
        "((bid-1)) への自己参照\n"
        "^bid-1\n"
    ),
}
_SELF_CHECK_ATTACHMENT = {"fig.png": b"\x89PNG self-check"}

_SELF_CHECK_CANONICAL = (
    "# 題\n"
    "\n"
    "導入の段落です。\n"
    "\n"
    "- 項目 A\n"
    "  - 子 A1\n"
    "- 項目 B\n"
    "\n"
    "```py\n"
    "code = 1\n"
    "```\n"
    "\n"
    "| 列 A | 列 B |\n"
    "| --- | --- |\n"
    "| 1 | 2 |\n"
    "\n"
    "> 引用 1 行目\n"
)


def _self_check():
    """Verify the bundled small sample against expectations (0 / 1 / 2)."""
    try:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_vault_files(root, _SELF_CHECK_VAULT,
                              _SELF_CHECK_ATTACHMENT)
            idx = index_vault(root)
            if idx["exit_code"] != 0:
                return 1, "index failed"
            t = idx["totals"]
            if t["notes"] != 2:
                return 1, f"notes {t['notes']} != 2"
            if t["links"] != {"wikilink": 2, "embed": 1, "markdown_link": 0,
                              "block_ref": 1}:
                return 1, f"links {t['links']}"
            if t["link_states"] != {"resolved": 3, "broken": 1,
                                    "ambiguous": 0, "fragment_missing": 0}:
                return 1, f"link_states {t['link_states']}"
            if t["excluded_dirs"] != 0:
                return 1, "excluded_dirs"
            a_note = [n for n in idx["notes"] if n["path"] == "a.md"][0]
            if a_note["comments"] != 1:
                return 1, f"comments {a_note['comments']}"
            if idx["broken_links"][0]["state"] != "broken":
                return 1, "broken row"
            blocks = block_tree(_SELF_CHECK_OUTLINE_SAMPLE)
            if blocks["exit_code"] != 0 or blocks["dialect"] != "outline":
                return 1, "blocks dialect"
            types = [b["type"] for b in blocks["blocks"]]
            if types != ["list_item", "list_item", "properties",
                         "list_item", "properties", "list_item"]:
                return 1, f"blocks types {types}"
            conv1 = convert_text(_SELF_CHECK_CANONICAL, "outline")
            if conv1["exit_code"] != 0:
                return 1, "convert outline failed"
            back = convert_text(conv1["output_text"], "document")
            if back["exit_code"] != 0:
                return 1, "convert document failed"
            if back["output_text"].encode("utf-8") != \
                    _SELF_CHECK_CANONICAL.encode("utf-8"):
                return 1, "P1 round trip mismatch"
            again = convert_text(back["output_text"], "outline")
            again_back = convert_text(again["output_text"], "document")
            if again_back["output_text"].encode("utf-8") != \
                    back["output_text"].encode("utf-8"):
                return 1, "P2 fixed point mismatch"
            for words, expected in ((FINDING_KINDS, 23), (LINK_REASONS, 9),
                                    (NOTE_DIFF_STATES, 4),
                                    (ROUND_TRIP_RESULTS, 2),
                                    (ACTION_WORDS, 5),
                                    (REWRITE_RESULTS, 2),
                                    (APPLY_STOP_REASONS, 7)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            # the apply / undo round trip on a small vault (the counts are
            # part of the check)
            root2 = root / "apply-vault"
            root2.mkdir()
            write_vault_files(root2, _SELF_CHECK_APPLY_VAULT)
            apply_rules = "path:notes/a.md => sub\n".encode("utf-8")
            dry = apply_vault(root2, rules_text=apply_rules)
            if dry.get("error") or dry["action"] != "dry_run" or \
                    dry["exit_code"] != 0:
                return 1, "apply dry run"
            if dry["totals"] != {"moves": 1, "rewritten_links": 1,
                                 "rewritten_notes": 1}:
                return 1, f"apply dry counts {dry['totals']}"
            log_path = root.parent / "undo-log.json"
            done = apply_vault(root2, rules_text=apply_rules, execute=True,
                               undo_log_path=str(log_path))
            if done.get("error") or done["action"] != "executed" or \
                    done["exit_code"] != 0:
                return 1, "apply execute"
            if not (root2 / "sub" / "a.md").exists() or \
                    (root2 / "a.md").exists():
                return 1, "apply move layout"
            undo1 = undo_apply_log(log_path)
            if undo1["exit_code"] != 0 or undo1["action"] != "undone":
                return 1, "undo"
            for rel in ("notes/a.md", "notes/b.md"):
                if (root2 / rel).read_bytes() != \
                        _SELF_CHECK_APPLY_VAULT[rel].encode("utf-8"):
                    return 1, f"undo bytes {rel}"
            undo2 = undo_apply_log(log_path)
            if undo2["exit_code"] != 0 or \
                    undo2["action"] != "already_undone":
                return 1, "undo twice"
            # ---- 0.27.0: the property vocabularies, the plan of the
            # bundled note, and one props-apply / undo round trip
            for words, expected in ((PROP_FORMATS, 3), (PROP_TYPES, 7),
                                    (PROP_DEF_TYPES, 5), (PROP_OPS, 5),
                                    (PROP_REJECTS, 5),
                                    (PROP_FINDING_KINDS, 4),
                                    (PROP_DEF_ERROR_REASONS, 8)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            parsed_note = parse_properties(_SELF_CHECK_PROPS_NOTE)
            got_types = [(e["key"], e["type"]) for e in
                         parsed_note["entries"]]
            if got_types != [("title", "string"), ("tags", "list"),
                             ("draft", "boolean"), ("priority", "number"),
                             ("due", "date"), ("aliases", "list"),
                             ("meta", "other"), ("note", "other")]:
                return 1, f"props types {got_types}"
            if parsed_note["format"] != "yaml":
                return 1, "props format"
            set_priority = apply_property_ops(
                _SELF_CHECK_PROPS_NOTE,
                [{"op": "set", "key": "priority", "type": "number",
                  "value": 4}])
            if "priority: 4\n" not in set_priority or \
                    'title: "Plan: 2027"   # keep' not in set_priority:
                return 1, "props set"
            root3 = root / "props-vault"
            root3.mkdir()
            write_vault_files(root3, _SELF_CHECK_PROPS_VAULT)
            before_bytes = {rel: (root3 / rel).read_bytes()
                            for rel in _SELF_CHECK_PROPS_VAULT}
            idx_before = index_vault(root3)
            props_ops = [{"op": "set", "key": "status", "type": "string",
                          "value": "draft"},
                         {"op": "list_add", "key": "tags", "value": "z"}]
            apply_log = root.parent / "props-undo-log.json"
            done_props = props_apply_vault(
                root3, ops=props_ops, notes=("a.md",), execute=True,
                undo_log_path=str(apply_log))
            if done_props.get("error") or \
                    done_props["action"] != "executed" or \
                    done_props["exit_code"] != 0 or \
                    done_props["totals"] != {"notes": 1, "changed": 1,
                                             "rejected": 0}:
                return 1, "props-apply execute"
            a_now = (root3 / "a.md").read_text(encoding="utf-8")
            if a_now != ("---\nstatus: draft\ntags: [x, z]\n---\nBody a\n"):
                return 1, f"props-apply bytes {a_now!r}"
            for rel in _SELF_CHECK_PROPS_VAULT:
                if rel == "a.md":
                    continue
                if (root3 / rel).read_bytes() != before_bytes[rel]:
                    return 1, f"props-apply untouched {rel}"
            if index_vault(root3)["totals"]["links"] != \
                    idx_before["totals"]["links"]:
                return 1, "props-apply links moved"
            undo_props = undo_apply_log(apply_log)
            if undo_props["exit_code"] != 0 or \
                    undo_props["action"] != "undone":
                return 1, "props undo"
            if (root3 / "a.md").read_bytes() != before_bytes["a.md"]:
                return 1, "props undo bytes"
            # ---- 0.7.0: the editor vocabulary counts, the token estimate
            # and the recovery decision, and one safe save round trip
            for words, expected in ((NOTE_MODES, 2), (NEWLINE_KINDS, 4),
                                    (READ_ONLY_REASONS, 6),
                                    (SAVE_RESULTS, 5),
                                    (WRITE_FAILED_REASONS, 4),
                                    (CREATE_RESULTS, 2),
                                    (NAME_ERRORS, 5),
                                    (RECOVERY_REJECTS, 1)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            for got, expected in ((estimate_tokens(""), 0),
                                  (estimate_tokens("a"), 1),
                                  (estimate_tokens("hello world"), 3),
                                  (estimate_tokens("こんにちは"), 8),
                                  (estimate_tokens("日本語 text"), 6)):
                if got != expected:
                    return 1, f"estimate_tokens {got} != {expected}"
            for got, expected in (
                    (text_metrics(""), (0, 0, 0, 0)),
                    (text_metrics("a\n"), (1, 1, 2, 1)),
                    (text_metrics("あ\n"), (1, 1, 4, 2)),
                    (text_metrics("あ\n", encoding="cp932",
                                  newline="crlf"), (1, 1, 4, 2)),
                    (text_metrics("あ\n", encoding="utf-8", bom=True,
                                  newline="crlf"), (1, 1, 8, 2)),
                    (text_metrics("あ😀", encoding="cp932"),
                     (2, 1, None, 3))):
                if got != dict(zip(("chars", "lines", "bytes", "tokens"),
                                   expected)):
                    return 1, "text_metrics"
            for changes, idle, cl, il, expected in (
                    (20, 0, 20, 120, True), (19, 119, 20, 120, False),
                    (1, 120, 20, 120, True), (0, 999, 20, 120, False),
                    (21, 0, 20, 120, True), (19, 120, 20, 120, True)):
                if should_write_recovery(changes, idle, change_limit=cl,
                                         idle_limit=il) != expected:
                    return 1, "should_write_recovery"
            made = create_note(root, "editor-target.md", "# target\n")
            if made.get("error") or made["result"] != "saved":
                return 1, "create_note"
            made = create_note(root, "editor-check.md", "# editor\n\n- [[editor-target]]\n")
            if made.get("error") or made["result"] != "saved":
                return 1, "create_note"
            opened = open_note(root, "editor-check.md")
            if opened["mode"] != "editable" or \
                    opened["encoding"] != "utf-8" or opened["bom"] or \
                    opened["newline"] != "lf":
                return 1, "open_note"
            saved = save_note(root, "editor-check.md", opened["text"],
                              expected_sha256=opened["sha256"],
                              encoding=opened["encoding"],
                              bom=opened["bom"], newline=opened["newline"])
            if saved["result"] != "saved" or \
                    saved["sha256"] != opened["sha256"]:
                return 1, "save_note"
            stale = save_note(root, "editor-check.md", opened["text"],
                              expected_sha256="0" * 64, encoding="utf-8",
                              bom=False, newline="lf")
            if stale["result"] != "external_change":
                return 1, "external_change"
            inside = write_recovery(root, root, "editor-check.md",
                                    opened["text"],
                                    base_sha256=opened["sha256"])
            if inside.get("error") != "recovery_inside_vault":
                return 1, "recovery_inside_vault"
            with tempfile.TemporaryDirectory() as rec_td:
                rec = Path(rec_td) / "recovery"
                wrote = write_recovery(rec, root, "editor-check.md",
                                       opened["text"],
                                       base_sha256=opened["sha256"])
                if wrote["result"] != "saved":
                    return 1, "write_recovery"
                listed = list_recovery(rec, vault=root)
                if len(listed["recovery"]) != 1 or \
                        listed["recovery"][0]["base_unchanged"] is not True:
                    return 1, "list_recovery"
                dropped = discard_recovery(rec, root, "editor-check.md")
                if dropped.get("discarded") is not True:
                    return 1, "discard_recovery"
                if list_recovery(rec)["recovery"]:
                    return 1, "discard_recovery"
            fresh = build_vault_index(root)
            row = fresh.resolve_note("editor-check.md", opened["text"])
            if row["links"]["resolved"] != 1 or row["backlinks"] != 0:
                return 1, "resolve_note"
            if fresh.backlinks("editor-target.md") != 1:
                return 1, "backlinks"
            listed = fresh.note_paths()
            if listed != sorted(listed) or "editor-check.md" not in listed \
                    or "editor-target.md" not in listed:
                return 1, "note_paths"
            if fresh.attachment_paths() != ["fig.png"]:
                return 1, "attachment_paths"
            made = create_note(root, "case/n.md")
            if made["result"] != "saved":
                return 1, "create_note case folder"
            if create_note(root, "CASE/other.md")["result"] != "exists":
                return 1, "folder case collision"
            # the listing keeps the spelling that was created, so the check
            # is right on case-insensitive file systems too
            if "CASE" in os.listdir(root):
                return 1, "CASE folder created"
            made = create_note(root, "a:b.md")
            if made["result"] != "invalid_name" or \
                    made["reason"] != "reserved_char":
                return 1, "colon name"
            if create_note(root, "../x.md").get("reason") != "outside_vault":
                return 1, "dotdot outside"
            # ---- 0.8.0: the diet, chunks and pack vocabulary counts, the
            # token estimate of one mixed text, one diet round trip, one
            # chunks split, one pack round trip, and the template list
            for words, expected in ((DIET_RULES, 4),
                                    (PACK_GRANULARITIES, 4),
                                    (PACK_DIRECTIONS, 3),
                                    (PACK_INSPECTION_WORDS, 4),
                                    (PACK_VERIFY_WORDS, 2),
                                    (PACK_VERIFY_CAUSES, 4),
                                    (PACK_ERROR_WORDS, 7),
                                    (PACK_PLACEHOLDER_WORDS, 7),
                                    (PACK_TEMPLATE_NAMES, 11)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            for got, expected in (
                    (estimate_tokens("ＡＢＣ test"), 6),
                    (estimate_tokens("hello  world"), 3),
                    (text_metrics("ＡＢＣ\n")["tokens"], 5)):
                if got != expected:
                    return 1, f"estimate_tokens {got} != {expected}"
            dieted = diet_text("ＡＢＣ test  \n")
            if dieted["text"] != "ABC test\n":
                return 1, "diet_text result"
            if dieted["saved_tokens"] <= 0:
                return 1, "diet_text saved_tokens"
            again = diet_text(dieted["text"])
            if again["saved_tokens"] != 0 or again["text"] != dieted["text"]:
                return 1, "diet_text idempotent"
            packed = pack_vault(str(root), roots=["editor-check.md"],
                                hops=0)
            if packed.get("error"):
                return 1, "pack_vault"
            if "text" not in packed or "receipt" not in packed:
                return 1, "pack_vault shape"
            verified = pack_verify(str(root), packed["receipt"])
            if verified["result"] != "reproduced":
                return 1, "pack_verify reproduced"
            templates = list_templates()
            if len(templates) != 11:
                return 1, "list_templates"
            for name in PACK_TEMPLATE_NAMES:
                body = load_template(name)
                if isinstance(body, dict) and "error" in body:
                    return 1, f"load_template {name}"
            # ---- 0.9.0: the rename and reply-check vocabulary counts
            for words, expected in ((RENAME_ERROR_WORDS, 3),
                                    (_REPLY_QUOTE_LEVELS, 4),
                                    (_REPLY_MATH_LEVELS, 3)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            # the reply-check quote types are the two values of the `type`
            # field of a quote row (a small reply with both shapes proves
            # the engine emits exactly these two words)
            rc = reply_check(str(root),
                             "> blockquote line\n\n「bracket line」\n",
                             paths=["a.md"])
            qtypes = sorted({q["type"] for q in rc["quotes"]})
            if qtypes != ["blockquote", "bracket"]:
                return 1, f"reply quote types {qtypes}"
            # ---- 0.10.0: the markdown-checks, tasks and export-html
            # vocabulary counts, plus one tasks count and one html render
            for words, expected in ((DIAGNOSE_CHECKS, 6),
                                    (TASK_KINDS, 3),
                                    (EXPORT_HTML_ON_EXISTS, 3),
                                    (EXPORT_HTML_ERROR_WORDS, 5)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            write_vault_files(root, {
                "tasks-check.md": (
                    "# tasks\n"
                    "- [ ] open\n"
                    "- [x] done\n"
                    "- [X] done 2\n"
                    "- [-] other\n"
                ),
            })
            tdata = tasks_vault(str(root))
            if tdata["totals"]["open"] < 1 or tdata["totals"]["done"] < 2 \
                    or tdata["totals"]["other"] < 1:
                return 1, "tasks_vault counts"
            html = render_html_body(
                "# heading\n\nparagraph `code` **bold**.\n")
            if "<code>code</code>" not in html or \
                    "<strong>bold</strong>" not in html or \
                    "<h1 " not in html:
                return 1, "render_html_body"
            with tempfile.TemporaryDirectory() as hd:
                out_root = Path(hd)
                exp = export_html(str(root), "tasks-check.md", str(out_root))
                if exp.get("error") or exp["exit_code"] != 0:
                    return 1, "export_html"
                html_bytes = (out_root / "tasks-check.html").read_bytes()
                if b"<script" in html_bytes or b"<!doctype" not in html_bytes:
                    return 1, "export_html content"
                # the original note is untouched
                if (root / "tasks-check.md").read_bytes() != \
                        b"# tasks\n- [ ] open\n- [x] done\n- [X] done 2\n" \
                        b"- [-] other\n":
                    return 1, "export_html modified source"
            # ---- 0.11.0: the image fix and the export-site vocabulary
            img = render_html_body("![alt](fig/a.png)\n")
            if '<img src="fig/a.png" alt="alt">' not in img:
                return 1, "image fix allowed"
            img2 = render_html_body("![alt](https://x/y.png)\n")
            if "<img" in img2 or "alt" not in img2:
                return 1, "image fix disallowed"
            img3 = render_html_body("![alt](../a.png)\n")
            if "<img" in img3 or "alt" not in img3:
                return 1, "image fix dotdot"
            for words, expected in (
                    (EXPORT_SITE_ON_EXISTS, 2),
                    (EXPORT_SITE_LINK_STATES, 5),
                    (EXPORT_SITE_EMBED_STATES, 2),
                    (EXPORT_SITE_ERROR_WORDS, 7),
                    (EXPORT_SITE_IMAGE_EXTS, 6)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            with tempfile.TemporaryDirectory() as ed:
                ev = export_vault(str(root), str(Path(ed) / "site"))
                if ev.get("error") or ev["exit_code"] != 0:
                    return 1, "export_vault"
                if "manifest_sha256" not in ev or ev["pages"] < 1:
                    return 1, "export_vault shape"
            # ---- 0.28.0: the mermaid subset (the closed words, the
            # deterministic SVG and the export switch)
            for words, expected in (
                    (MERMAID_DIRECTIONS, 5),
                    (MERMAID_NODE_SHAPES, 5),
                    (MERMAID_LINK_STYLES, 3),
                    (MERMAID_ERROR_WORDS, 9),
                    (MERMAID_NOTICE_WORDS, 8),
                    (MERMAID_FINDING_KINDS, 2),
                    (DIAGRAM_INPUT_WORDS, 8),
                    (MERMAID_LANGS, 2),
                    (MERMAID_DIAGRAM_TYPE_WORDS, 15)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            for word_key, words in MERMAID_WORDS.items():
                if sorted(words) != ["en", "ja"] or \
                        not all(words.values()):
                    return 1, f"mermaid words {word_key}"
            figure_code = ("flowchart LR\n"
                           "A[Start] --> B{Ok?}\n"
                           "B -->|yes| C(Done)\n"
                           "B -->|no| D[Retry]\n"
                           "D --> A\n")
            first = render_mermaid(figure_code)
            second = render_mermaid(figure_code)
            if first["errors"] or first["notices"] or \
                    first["nodes"] != 4 or first["edges"] != 4 or \
                    first["svg"] != second["svg"]:
                return 1, "mermaid figure"
            svg = first["svg"]
            if svg.count('class="node"') != 4 or \
                    svg.count('class="edge"') != 4 or \
                    svg.count('class="edge-label"') != 2 or \
                    svg.count("<polygon") != 1:
                return 1, "mermaid svg classes"
            english = render_mermaid(figure_code, lang="en")
            if 'aria-label="diagram with 4 nodes and 4 edges"' \
                    not in english["svg"]:
                return 1, "mermaid aria"
            flat = render_mermaid("graph TD\nA --> B\nsubgraph S\n"
                                  "B --> C\nend\nstyle A fill:#f00\n")
            if flat["errors"] or flat["nodes"] != 3 or \
                    flat["edges"] != 2 or \
                    [(n["kind"], n["line"]) for n in flat["notices"]] != \
                    [("unsupported_subgraph", 3),
                     ("unsupported_style", 6)]:
                return 1, "mermaid notices"
            for broken_code, word in (
                    ("flowchart LR\nA -->\n", "bad_edge"),
                    ("A --> B\n", "missing_header"),
                    ("sequenceDiagram\nA->>B: hi\n",
                     "unsupported_diagram_type"),
                    ("flowchart LR\nA[開く\n", "unclosed_label")):
                failed = render_mermaid(broken_code)
                if failed["svg"] is not None or \
                        failed["errors"][0]["word"] != word:
                    return 1, f"mermaid {word}"
            note_text = ("# page\n\n```mermaid\nflowchart TD\n"
                         "A --> B\n```\n\nmore\n\n~~~mermaid\n"
                         "graph TD\nX --> Y\n~~~\n")
            blocks = find_mermaid_blocks(note_text)
            if [b["index"] for b in blocks] != [1, 2] or \
                    blocks[0]["start"] != 3 or blocks[1]["start"] != 10:
                return 1, "mermaid blocks"
            write_vault_files(root, {
                "diagram-check.md": ("```mermaid\nflowchart TD\n"
                                     "A --> B\n```\n"),
            })
            with tempfile.TemporaryDirectory() as hd:
                out_root = Path(hd)
                exp = export_html(str(root), "diagram-check.md",
                                  str(out_root), diagrams=True)
                if exp.get("error"):
                    return 1, "export diagrams"
                page = (out_root / "diagram-check.html").read_bytes()
                if b'<figure class="diagram">' not in page or \
                        b"<svg" not in page:
                    return 1, "export diagrams figure"
                plain_root = Path(str(out_root) + "-plain")
                exp2 = export_html(str(root), "diagram-check.md",
                                   str(plain_root))
                if exp2.get("error"):
                    return 1, "export diagrams plain"
                plain = (plain_root / "diagram-check.html").read_bytes()
                if b'<figure class="diagram">' in plain or \
                        b'language-mermaid' not in plain:
                    return 1, "export diagrams off"
            # ---- 0.29.0: the wider math set (the closed words, the
            # design values and the per-document diagram marker ids)
            for words, expected in (
                    (MATHML_REASON_WORDS, 5),
                    (MATH_FINDING_KINDS, 1),
                    (MATH_FONT_COMMANDS, 7),
                    (MATH_ACCENT_COMMANDS, 7),
                    (MATH_STRUCTURE_COMMANDS, 30),
                    (MATH_SYMBOL_COMMANDS, 21),
                    (MATH_FORM_COMMANDS, 8),
                    (MATH_FENCE_COMMANDS, 8),
                    (MATH_REFUSED_COMMANDS, 13),
                    (MATH_REFUSED_ENVS, 1),
                    (MATH_EXTRA_ENVS, 5),
                    (DIAGNOSE_CHECKS, 6)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            for style, table in MATH_ALNUM_TABLES.items():
                if len(set(table.values())) != len(table):
                    return 1, f"math table {style}"
            for latex, char in (
                    ("\\boldsymbol{\\alpha}", "\U0001d736"),
                    ("\\mathcal{L}", "\u2112"),
                    ("\\mathcal{A}", "\U0001d49c"),
                    ("\\mathfrak{g}", "\U0001d524"),
                    ("\\mathit{x}", "\U0001d465"),
                    ("\\mathsf{A}", "\U0001d5a0"),
                    ("\\mathtt{x}", "\U0001d6a1")):
                drawn = latex_to_mathml(latex)
                if drawn["state"] != "rendered" or \
                        char not in drawn["mathml"]:
                    return 1, f"math font {latex}"
            refused = latex_to_mathml("\\foobar{x}")
            if refused["reason"] != "unsupported_command" or \
                    refused["command"] != "foobar":
                return 1, "math command name"
            env_fail = latex_to_mathml("\\begin{CD}\\A\\to\\B\\end{CD}")
            if env_fail["reason"] != "unsupported_environment" or \
                    env_fail["command"] != "CD":
                return 1, "math environment name"
            loop = latex_to_mathml("\\newcommand{\\a}{\\a} \\a")
            if loop["reason"] != "macro_recursion":
                return 1, "math macro_recursion"
            defined = latex_to_mathml("\\newcommand{\\R}{\\mathbb{R}} \\R")
            if defined["state"] != "rendered" or \
                    "\u211d" not in defined["mathml"]:
                return 1, "math newcommand"
            unic = latex_to_unicode("\\alpha+\\beta")
            if unic != {"text": "\u03b1+\u03b2", "state": "converted"}:
                return 1, "latex_to_unicode"
            if latex_to_unicode("\\frac{a+b}{c}")["state"] != "not_converted":
                return 1, "latex_to_unicode partial"
            first_svg = render_mermaid("flowchart LR\nA --> B\n",
                                       marker_id="arrow-1")["svg"]
            second_svg = render_mermaid("flowchart LR\nA --> B\n",
                                        marker_id="arrow-2")["svg"]
            if 'id="arrow-1"' not in first_svg or \
                    'url(#arrow-1)' not in first_svg or \
                    'id="arrow-2"' not in second_svg or \
                    'id="arrow"' in first_svg:
                return 1, "diagram marker ids"
            write_vault_files(root, {
                "two-diagrams.md": (
                    "```mermaid\nflowchart TD\nA --> B\n```\n"
                    "\nmore\n\n```mermaid\nflowchart LR\nC --> D\n```\n"),
            })
            with tempfile.TemporaryDirectory() as hd:
                out_root = Path(hd)
                exp3 = export_html(str(root), "two-diagrams.md",
                                   str(out_root), diagrams=True)
                if exp3.get("error"):
                    return 1, "export two diagrams"
                page2 = (out_root / "two-diagrams.html").read_bytes()
                if page2.count(b'id="arrow-1"') != 1 or \
                        page2.count(b'id="arrow-2"') != 1 or \
                        b'url(#arrow)' in page2:
                    return 1, "diagram marker ids export"
            # ---- 0.30.0: the chart fence, the state diagrams and the
            # mermaid pie (the closed words, the design values)
            for words, expected in (
                    (CHART_TYPES, 3),
                    (CHART_ERROR_WORDS, 11),
                    (CHART_NOTICE_WORDS, 2),
                    (CHART_FINDING_KINDS, 2),
                    (CHART_COLORS, 8),
                    (CHART_POINT_SHAPES, 6),
                    (CHART_LANGS, 2)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            for word_key, words in CHART_WORDS.items():
                if sorted(words) != ["en", "ja"] or \
                        not all(words.values()):
                    return 1, f"chart words {word_key}"
            bar = render_chart("type: bar\nlabels: [1月, 2月, 3月]\n"
                               "values: [12, 18, 9]\n")
            if bar["errors"] or bar["notices"] or bar["series"] != 1 or \
                    bar["points"] != 3:
                return 1, "chart bar design"
            barsvg = bar["svg"]
            if barsvg.count('class="chart-bar"') != 3 or \
                    barsvg.count('class="chart-value"') != 3 or \
                    barsvg.count('class="chart-grid"') != 5 or \
                    'width="33.6"' not in barsvg or \
                    'height="120.0"' not in barsvg or \
                    'height="180.0"' not in barsvg or \
                    'height="90.0"' not in barsvg or \
                    ">20<" not in barsvg or ">15<" not in barsvg:
                return 1, "chart bar geometry"
            if 'aria-label="棒グラフ"' not in barsvg:
                return 1, "chart aria"
            line_chart = render_chart("type: line\nlabels: [1月, 2月, 3月]\n"
                                      "series:\n  - 東京: [10, 20, 15]\n"
                                      "  - 大阪: [5, 10, 30]\n")
            if line_chart["errors"] or line_chart["series"] != 2 or \
                    line_chart["points"] != 6:
                return 1, "chart line design"
            linesvg = line_chart["svg"]
            if linesvg.count('class="chart-line"') != 2 or \
                    linesvg.count('class="chart-point"') != 8 or \
                    'class="chart-legend"' not in linesvg or \
                    'class="chart-value"' in linesvg:
                return 1, "chart line geometry"
            pie = render_chart("type: pie\nlabels: [a, b]\nvalues: [3, 1]\n")
            if pie["errors"] or pie["series"] != 1 or pie["points"] != 2:
                return 1, "chart pie design"
            piesvg = pie["svg"]
            if "a  3 (75.0%)" not in piesvg or \
                    "b  1 (25.0%)" not in piesvg or \
                    piesvg.count('class="chart-slice"') != 2:
                return 1, "chart pie legend"
            state_code = ("stateDiagram-v2\n[*] --> Idle\n"
                          "Idle --> Running : start\n"
                          "Running --> Idle : stop\nRunning --> [*]\n")
            state = render_mermaid(state_code)
            if state["errors"] or state["notices"] or \
                    state["nodes"] != 4 or state["edges"] != 4:
                return 1, "state design"
            statesvg = state["svg"]
            if statesvg.count('class="state-start"') != 1 or \
                    statesvg.count('class="state-end"') != 1 or \
                    statesvg.count('class="edge-label"') != 2 or \
                    statesvg != render_mermaid(state_code)["svg"]:
                return 1, "state geometry"
            state_st = _state_parse(state_code)
            flow_st = _mermaid_parse("flowchart TD\nS --> I\n"
                                     "I -->|start| R\nR -->|stop| I\n"
                                     "R --> E\n")
            layer = _mermaid_layers(state_st, _mermaid_back_edges(state_st))
            layer_f = _mermaid_layers(flow_st, _mermaid_back_edges(flow_st))
            if [layer[nid] for nid in state_st.node_order] != \
                    [layer_f[nid] for nid in flow_st.node_order]:
                return 1, "state layers"
            rows = _mermaid_order(state_st, _mermaid_back_edges(state_st),
                                  layer,
                                  max(layer.values()) if layer else 0)
            rows_f = _mermaid_order(flow_st, _mermaid_back_edges(flow_st),
                                    layer_f,
                                    max(layer_f.values()) if layer_f else 0)
            if [len(row) for row in rows] != \
                    [len(row) for row in rows_f] or \
                    [row for _r, row in enumerate(rows) if len(row) > 1]:
                return 1, "state rows"
            state_boxes = _mermaid_layout(state_st, False)[0]
            if state_boxes["Idle"][2] != 64.0 or \
                    state_boxes["Running"][2] != 88.0:
                return 1, "state box widths"
            if _state_parse(state_code).direction != "td":
                return 1, "state direction"
            state_lr = _state_parse("stateDiagram-v2\ndirection LR\n"
                                    "A --> B\n")
            if state_lr.direction != "lr":
                return 1, "state direction lr"
            flat = render_mermaid("stateDiagram-v2\nstate X {\n"
                                  "A --> B\n}\nnote right of A : hi\n")
            if flat["errors"] or \
                    [(n["kind"], n["line"]) for n in flat["notices"]] != \
                    [("unsupported_subgraph", 2),
                     ("unsupported_directive", 5)]:
                return 1, "state notices"
            mermaid_pie = render_mermaid('pie title X\n"a" : 3\n"b" : 1\n')
            chart_pie = render_chart("type: pie\ntitle: X\n"
                                     "labels: [a, b]\nvalues: [3, 1]\n")
            if mermaid_pie["errors"] or \
                    mermaid_pie["svg"] != chart_pie["svg"]:
                return 1, "mermaid pie"
            for broken_code, word in (
                    ("type: bar\nlabels: [a, b]\nvalues: [1]\n",
                     "length_mismatch"),
                    ("type: pie\nlabels: [a]\nvalues: [-1]\n", "bad_value"),
                    ("type: area\nlabels: [a]\nvalues: [1]\n", "bad_type"),
                    ("labels: [a, b\n", "unclosed_list"),
                    ("stateDiagram-v2\nA -> B\n", "bad_edge"),
                    ("pie\n\"a\" one\n", "bad_slice")):
                failed_chart = render_chart(broken_code) \
                    if not broken_code.startswith(("state", "pie")) \
                    else render_mermaid(broken_code)
                if failed_chart["svg"] is not None or \
                        failed_chart["errors"][0]["word"] != word:
                    return 1, f"chart {word}"
            mixed_note = ("# page\n\n```chart\ntype: bar\nlabels: [a]\n"
                          "values: [1]\n```\n\nmore\n\n```mermaid\n"
                          "flowchart TD\nA --> B\n```\n")
            chart_blocks = find_chart_blocks(mixed_note)
            mer_blocks = find_mermaid_blocks(mixed_note)
            if [b["start"] for b in chart_blocks] != [3] or \
                    [b["start"] for b in mer_blocks] != [11]:
                return 1, "chart blocks"
            write_vault_files(root, {
                "chart-check.md": ("# page\n\n```chart\ntype: bar\n"
                                   "labels: [a]\nvalues: [1]\n```\n"),
            })
            with tempfile.TemporaryDirectory() as hd:
                out_root = Path(hd)
                exp4 = export_html(str(root), "chart-check.md",
                                   str(out_root), diagrams=True)
                if exp4.get("error"):
                    return 1, "export chart"
                page3 = (out_root / "chart-check.html").read_bytes()
                if b'<figure class="diagram">' not in page3 or \
                        b'chart-bar' not in page3:
                    return 1, "export chart figure"
                plain3 = Path(str(out_root) + "-plain3")
                exp5 = export_html(str(root), "chart-check.md",
                                   str(plain3))
                if exp5.get("error"):
                    return 1, "export chart plain"
                plain_body = (plain3 / "chart-check.html").read_bytes()
                if b'language-chart' not in plain_body or \
                        b'<figure class="diagram">' in plain_body:
                    return 1, "export chart off"
            # ---- 0.31.0: the gantt charts and the ER diagrams (the
            # closed words, the design values)
            for words, expected in (
                    (GANTT_TAGS, 3),
                    (GANTT_UNSUPPORTED_TAGS, 2),
                    (GANTT_DIRECTIVE_HEADS, 9),
                    (GANTT_ERROR_WORDS, 9),
                    (GANTT_NOTICE_WORDS, 3),
                    (ER_DIRECTIONS, 5),
                    (ER_KEY_WORDS, 3),
                    (ER_ERROR_WORDS, 8),
                    (ER_NOTICE_WORDS, 5)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            gantt_code = ("gantt\n"
                          "title Plan\n"
                          "dateFormat YYYY-MM-DD\n"
                          "section A\n"
                          "Design :a1, 2026-01-05, 5d\n"
                          "Build :after a1, 7d\n"
                          "section B\n"
                          "Test :crit, 2026-01-20, 3d\n")
            gantt = render_mermaid(gantt_code)
            if gantt["errors"] or gantt["notices"] or \
                    gantt["sections"] != 2 or gantt["tasks"] != 3:
                return 1, "gantt design"
            gsvg = gantt["svg"]
            if gsvg.count('class="task"') != 2 or \
                    gsvg.count('class="task task-crit"') != 1 or \
                    gsvg.count('class="gantt-grid"') != 6 or \
                    gsvg.count('class="gantt-section"') != 2 or \
                    gsvg.count('class="gantt-label"') != 3 or \
                    'width="80.0"' not in gsvg or \
                    'width="112.0"' not in gsvg or \
                    'width="48.0"' not in gsvg or \
                    ">2026-01-05<" not in gsvg or \
                    ">2026-01-12<" not in gsvg or \
                    ">2026-01-19<" not in gsvg or \
                    'aria-label="ガントチャート Plan"' not in gsvg:
                return 1, "gantt geometry"
            if gsvg != render_mermaid(gantt_code)["svg"]:
                return 1, "gantt bytes"
            er_code = ("erDiagram\n"
                       "CUSTOMER ||--o{ ORDER : places\n"
                       "ORDER ||--|{ ITEM : contains\n"
                       "CUSTOMER {\n"
                       "string name\n"
                       "int id PK\n"
                       "}\n")
            er = render_mermaid(er_code)
            if er["errors"] or er["notices"] or \
                    er["entities"] != 3 or er["relations"] != 2:
                return 1, "er design"
            esvg = er["svg"]
            if esvg.count('<path class="edge"') != 2 or \
                    esvg.count('class="node entity"') != 3 or \
                    esvg.count('class="entity-name"') != 3 or \
                    esvg.count('class="entity-attr"') != 5 or \
                    esvg.count("<line") != 11 or \
                    esvg.count("<circle") != 1 or \
                    "stroke-dasharray" in esvg or \
                    'width="160.0"' not in esvg or \
                    'height="72.0"' not in esvg or \
                    'width="72.0"' not in esvg or \
                    'height="32.0"' not in esvg or \
                    'width="64.0"' not in esvg:
                return 1, "er geometry"
            if esvg != render_mermaid(er_code)["svg"]:
                return 1, "er bytes"
            er_st = _er_parse(er_code)
            er_layers = _mermaid_layers(er_st,
                                        _mermaid_back_edges(er_st))
            if [er_layers[nid] for nid in er_st.node_order] != [0, 1, 2]:
                return 1, "er layers"
            # ---- 0.32.0: the saved searches (the definition file, the
            # counts, the find equality and the write round trip)
            for words, expected in ((SEARCH_ERROR_WORDS, 8),
                                    (SEARCH_PREDICATE_REASONS, 3),
                                    (SEARCH_FINDING_KINDS, 2),
                                    (SEARCH_LANGS, 2)):
                if len(words) != expected or len(set(words)) != expected:
                    return 1, f"vocabulary {words[0]}"
            for word_key, words in SEARCH_WORDS.items():
                if sorted(words) != ["en", "ja"] or \
                        not all(words.values()):
                    return 1, f"search words {word_key}"
            root4 = root / "searches-vault"
            root4.mkdir()
            write_vault_files(root4, _SELF_CHECK_SEARCHES_VAULT)
            (root4 / ".sieve-notes").mkdir()
            searches_path = root4 / ".sieve-notes" / "searches.json"
            original = _dump_searches_doc(_SELF_CHECK_SEARCHES_DOC) \
                .encode("utf-8")
            searches_path.write_bytes(original)
            counts_row = searches_vault(str(root4), counts=True)
            if counts_row["exit_code"] != 1 or \
                    [row.get("matches")
                     for row in counts_row["searches"][:4]] != [2, 1, 4, 0]:
                return 1, "searches counts"
            last = counts_row["searches"][4]
            if not last.get("invalid") or \
                    last.get("reason") != "unknown_predicate" or \
                    "matches" in last:
                return 1, "searches invalid"
            run_row = run_search(str(root4), "下書き")
            find_row = find_vault(str(root4),
                                  predicates=["property:status=draft"])
            if {k: v for k, v in run_row.items() if k != "command"} != \
                    {k: v for k, v in find_row.items() if k != "command"}:
                return 1, "search-run equals find"
            diag = diagnose_vault(str(root4), searches=True)
            if diag["counts"]["search_invalid"] != 1 or \
                    diag["counts"]["search_empty"] != 1:
                return 1, "diagnose searches"
            before = {rel: (root4 / rel).read_bytes()
                      for rel in _SELF_CHECK_SEARCHES_VAULT}
            dry = save_search(str(root4), "下書き",
                              where=["property:status=draft", "tag:x"])
            if dry["action"] != "dry_run" or \
                    dry["totals"]["changed"] != 1 or \
                    searches_path.read_bytes() != original:
                return 1, "search-save dry run"
            for rel, data in before.items():
                if (root4 / rel).read_bytes() != data:
                    return 1, "search-save dry writes"
            save_search(str(root4), "下書き",
                        where=["property:status=draft", "tag:x"],
                        execute=True)
            if searches_vault(str(root4))["searches"][0]["predicates"] != 2:
                return 1, "search-save execute"
            save_search(str(root4), "下書き",
                        where=["property:status=draft"], execute=True)
            if searches_path.read_bytes() != original:
                return 1, "search-save restores the bytes"
            renamed = rename_search(str(root4), "下書き", "草稿")
            if renamed["action"] != "dry_run" or \
                    renamed["changed"] != ["草稿"]:
                return 1, "search-rename dry run"
            rename_search(str(root4), "下書き", "草稿", execute=True)
            rename_search(str(root4), "草稿", "下書き", execute=True)
            if searches_path.read_bytes() != original:
                return 1, "search-rename restores the bytes"
            removed = remove_search(str(root4), "誤り")
            if removed["action"] != "dry_run" or \
                    removed["removed"] != ["誤り"]:
                return 1, "search-remove dry run"
            remove_search(str(root4), "誤り", execute=True)
            save_search(str(root4), "誤り", where=["bogus"], execute=True)
            if searches_path.read_bytes() != original:
                return 1, "search-remove restores the bytes"
    except Exception as exc:  # noqa: BLE001 — the self-check also reports unexpected defects
        return 1, f"unexpected: {exc.__class__.__name__}"
    return 0, "self-check ok"


_SELF_CHECK_OUTLINE_SAMPLE = (
    "- 項目 1\n"
    "\t- 子ブロック\n"
    "\t  collapsed:: true\n"
    "\t- 項目 2\n"
    "\t  id:: abc-123\n"
    "- 項目 3\n"
)


_SELF_CHECK_APPLY_VAULT = {
    "notes/a.md": "# a\n",
    "notes/b.md": "# b\n- [[a]] name-only\n- [[./a]] dot form\n",
}

_SELF_CHECK_PROPS_NOTE = (
    "---\n"
    "title: \"Plan: 2027\"   # keep\n"
    "tags: [a, b]\n"
    "draft: true\n"
    "priority: 3\n"
    "due: 2027-01-15\n"
    "aliases:\n"
    "  - alpha\n"
    "  - beta\n"
    "meta:\n"
    "  owner: x\n"
    "note: |\n"
    "  multi\n"
    "  line\n"
    "---\n"
    "Body\n"
)

_SELF_CHECK_PROPS_VAULT = {
    "a.md": "---\nstatus: draft\ntags: [x]\n---\nBody a\n",
    "b.md": "---\nstatus: published\nTags: [y]\n---\nBody b\n",
    "c.md": "---\nstatus: draft\n---\nBody c\n",
}

_SELF_CHECK_SEARCHES_VAULT = {
    "a.md": "---\nstatus: draft\ntags: [x]\n---\nBody a\n",
    "b.md": "---\nstatus: published\nTags: [y]\n---\nBody b\n",
    "c.md": "---\nstatus: draft\n---\nBody c\n",
    "n1.md": "no status\n",
}

_SELF_CHECK_SEARCHES_DOC = {
    "schema": 1,
    "searches": [
        {"name": "下書き", "where": ["property:status=draft"]},
        {"name": "下書きの x タグ",
         "where": ["property:status=draft", "tag:x"]},
        {"name": "孤立", "where": ["orphan"]},
        {"name": "空", "where": ["property:status=archived"]},
        {"name": "誤り", "where": ["bogus"]},
    ],
}


def write_vault_files(root: Path, files, binaries=None):
    for rel_key, text in files.items():
        p = root.joinpath(*rel_key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    for rel_key, data in (binaries or {}).items():
        p = root.joinpath(*rel_key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


# ---------------------------------------------------------------- graph and plan

GRAPH_VIEWS = ("links", "folders", "tree")
GRAPH_FORMATS = ("svg", "dot", "mermaid", "json")
NODE_KINDS = ("note", "folder")
PLAN_PREDICATES = ("name", "path", "property", "links-to", "linked-from",
                   "tag", "orphan", "any")
PLAN_ORDER_KEYS = ("name", "links", "backlinks", "heading", "size")
PLAN_STATES = ("move", "stay", "unmatched", "blocked_collision")
RULE_ERROR_REASONS = ("bad_syntax", "unknown_predicate", "bad_glob",
                      "bad_destination", "too_many_rules")
GRAPH_MAX_NODES_DEFAULT = 200
MAX_RULE_LINES = 200
_WINDOWS_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"} |
    {f"COM{i}" for i in range(1, 10)} |
    {f"LPT{i}" for i in range(1, 10)})
_GRAPH_MARGIN = 16
_GRAPH_CHAR_W = 8        # px per width unit (ASCII counts 1, wide letters 2)
_GRAPH_ROW_H = 30
_GRAPH_NODE_H = 28
_GRAPH_NODE_HALF_H = 14
_GRAPH_GAP_X = 32        # gutter between two tree columns
_GRAPH_LABEL_PAD = 16    # horizontal padding inside a node box
_GRAPH_BASE_RADIUS = 90
_GRAPH_LABEL_RADIUS = 26  # label distance outside the circle radius
_GRAPH_CORNER_R = 6       # corner radius of the folder rectangles


def _shape_boundary(kind, cx, cy, half_w, dx, dy):
    """The point on the node shape boundary along the direction (dx, dy)
    from the shape center, in integer arithmetic (rounding keeps the point
    within a pixel of the exact boundary).

    Notes are ellipses (half_w x half height); folders are rectangles with
    rounded corners (corner radius _GRAPH_CORNER_R). The direction is the
    tangent of the edge at the endpoint, so the edge touches the shape
    where it actually arrives."""
    if dx == 0 and dy == 0:
        return cx, cy
    if kind != "folder":
        qx = dx * _SCALE // half_w
        qy = dy * _SCALE // _GRAPH_NODE_HALF_H
        q = isqrt(qx * qx + qy * qy)
        bx = cx + (dx * _SCALE + q // 2) // q
        by = cy + (dy * _SCALE + q // 2) // q
        return bx, by
    hw = half_w
    hh = _GRAPH_NODE_HALF_H
    cr = _GRAPH_CORNER_R
    # intersection with the plain rectangle (scaled parameter)
    cand = []
    if dx:
        edge = cx + hw if dx > 0 else cx - hw
        cand.append((edge - cx) * _SCALE // dx)
    if dy:
        edge = cy + hh if dy > 0 else cy - hh
        cand.append((edge - cy) * _SCALE // dy)
    t_rect = min(t for t in cand if t > 0)
    bx = cx + (t_rect * dx + _SCALE // 2) // _SCALE
    by = cy + (t_rect * dy + _SCALE // 2) // _SCALE
    if abs(bx - cx) < hw - cr or abs(by - cy) < hh - cr:
        return bx, by                      # a straight edge, not a corner
    # the hit falls in a corner square: the boundary there is the arc
    kx = cx + (hw - cr if dx > 0 else -(hw - cr))
    ky = cy + (hh - cr if dy > 0 else -(hh - cr))
    fx = cx - kx
    fy = cy - ky
    a = dx * dx + dy * dy
    b = 2 * (fx * dx + fy * dy)
    c0 = fx * fx + fy * fy - cr * cr
    disc = b * b - 4 * a * c0
    if disc < 0:
        return bx, by
    sd = isqrt(disc)
    roots = [r for r in (((-b - sd) * _SCALE) // (2 * a),
                         ((-b + sd) * _SCALE) // (2 * a)) if r > 0]
    if not roots:
        return bx, by
    t_arc = min(roots)
    ax = cx + (t_arc * dx + _SCALE // 2) // _SCALE
    ay = cy + (t_arc * dy + _SCALE // 2) // _SCALE
    return ax, ay
_SCALE = 1_000_000_000


def _note_name(rel):
    """The note name: the last path component without the .md extension."""
    base = rel.rsplit("/", 1)[-1]
    return base[:-3] if base.lower().endswith(".md") else base


def _load_vault(path, *, include_hidden_dirs=False,
                max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                max_files=DEFAULT_MAX_FILES):
    """Scan a vault for the `graph` and `plan` commands.

    Returns a dict with root, files (all relative paths, code point order),
    excluded_dirs, skipped, attachments, notes (sorted by path) and index
    (a _VaultIndex for link resolution). Each note carries rel, lines,
    headings, block_ids, links, dialect, size and frontmatter. The scan
    never modifies a file.
    """
    root = Path(path)
    files, excluded_dirs, symlink_skipped, _symlink_rels = _walk_vault(
        root, include_hidden_dirs)
    skipped = {reason: 0 for reason in SKIP_REASONS}
    skipped["symlink_skipped"] = symlink_skipped
    if len(files) > max_files:
        skipped["file_limit"] = len(files) - max_files
        files = files[:max_files]
    vault = _VaultIndex()
    for rel in files:
        if rel.lower().endswith(".md"):
            vault.notes.append({"rel": rel})
        else:
            vault.attachments.append({"rel": rel})
    readable = []
    for note in vault.notes:
        p = root.joinpath(*note["rel"].split("/"))
        data, reason = _read_note_bytes(p, max_file_bytes)
        if reason is None:
            text, decode_reason = _decode_policy(data)
        else:
            text, decode_reason = None, "unsupported_encoding"
        if decode_reason is not None:
            skipped[reason or "unsupported_encoding"] += 1
            continue
        note["size"] = len(data)
        text = _normalize_text(text)
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines = lines[:-1]
        note["lines"] = lines
        links, _comments, block_ids, _math = _scan_lines(lines)
        note["links"] = links
        note["block_ids"] = block_ids
        note["dialect"] = detect_dialect(text)
        if note["dialect"] == "outline":
            nodes, _ = _parse_outline(text)
            flat = _flatten_outline(nodes)
            node_view = [node for node, _parent in flat]
            headings = []
            for node, _parent in flat:
                if node["type"] == "heading":
                    m = _HEADING_RE.match(node.get("heading_text") or "")
                    if m:
                        headings.append(m.group(2))
        else:
            nodes, _ = _parse_document(text)
            node_view = nodes
            headings = _heading_texts(nodes)
        note["headings"] = headings
        note["frontmatter"] = _frontmatter_values(lines)
        note["tag_data"] = _note_tag_data(lines, note["dialect"], node_view)
        readable.append(note)
    vault.notes = readable
    vault.block_ids = {}
    for note in vault.notes:
        for bid in note["block_ids"]:
            vault.block_ids.setdefault(bid, []).append(note["rel"])
    _build_alias_map(vault)
    return {"root": root, "files": files, "excluded_dirs": excluded_dirs,
            "skipped": skipped, "notes": vault.notes,
            "attachments": vault.attachments, "index": vault}


def tags_vault(path, *, include_hidden_dirs=False, no_names=False,
               with_notes=False):
    """Observe the tags of a vault and return a dict in the same shape as
    the CLI (notes_version: 1). `tag_variants` lists the groups of two
    or more spellings that the variant fold makes equal (the counts and
    the note paths of each group). The vault is only read."""
    root = Path(path)
    if not root.exists():
        return _error_dict("tags", "input_not_found")
    if not root.is_dir():
        return _error_dict("tags", "not_a_directory")
    loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs)
    agg = {}
    for note in loaded["notes"]:
        data = note["tag_data"]
        for kind in ("frontmatter", "inline"):
            for key, (occ, first) in data[kind].items():
                slot = agg.get(key)
                if slot is None:
                    slot = agg[key] = {"notes": set(), "occurrences": 0,
                                       "inline": 0, "frontmatter": 0,
                                       "first": first}
                slot["notes"].add(note["rel"])
                slot["occurrences"] += occ
                slot[kind] += occ
    entries = sorted(
        agg.items(),
        key=lambda kv: (-kv[1]["occurrences"], kv[0], kv[1]["first"]))
    display = {}
    tags_out = []
    for i, (key, slot) in enumerate(entries, 1):
        name = f"t{i}" if no_names else key
        display[key] = name
        tags_out.append({"name": name, "notes": len(slot["notes"]),
                         "occurrences": slot["occurrences"],
                         "inline": slot["inline"],
                         "frontmatter": slot["frontmatter"]})
    raw_agg = {}
    for note in loaded["notes"]:
        for raw, occ in note["tag_data"]["raw_occ"].items():
            slot = raw_agg.setdefault(raw, {"occ": 0, "notes": set()})
            slot["occ"] += occ
            slot["notes"].add(note["rel"])
    groups = {}
    for raw in raw_agg:
        groups.setdefault(_tag_variant_fold(raw), set()).add(raw)
    variants = []
    for names in groups.values():
        if len(names) < 2:
            continue
        notes = set()
        occ = 0
        for raw in names:
            notes |= raw_agg[raw]["notes"]
            occ += raw_agg[raw]["occ"]
        variants.append({"names": sorted(names), "notes": len(notes),
                         "occurrences": occ, "paths": sorted(notes)})
    variants.sort(key=lambda g: g["names"][0])
    result = {
        "notes_version": NOTES_VERSION,
        "command": "tags",
        "totals": {
            "notes": len(loaded["notes"]),
            "notes_with_tags": sum(1 for note in loaded["notes"]
                                   if note["tag_data"]["names"]),
            "tags_distinct": len(tags_out),
            "tag_occurrences": sum(t["occurrences"] for t in tags_out),
            "frontmatter_ignored": sum(note["tag_data"]["ignored"]
                                       for note in loaded["notes"]),
            "excluded_dirs": loaded["excluded_dirs"],
            "skipped": loaded["skipped"],
            "tag_variants": len(variants),
        },
        "tags": tags_out,
        "tag_variants": variants,
        "exit_code": 0,
    }
    if with_notes:
        note_tags = []
        for note in sorted(loaded["notes"], key=lambda n: n["rel"]):
            data = note["tag_data"]
            tags = []
            for key in sorted(set(data["inline"]) | set(data["frontmatter"])):
                occ = data["inline"].get(key, (0, ""))[0] + \
                    data["frontmatter"].get(key, (0, ""))[0]
                tags.append({"name": display[key], "occurrences": occ})
            note_tags.append({"path": note["rel"], "tags": tags})
        result["note_tags"] = note_tags
    return result


def _task_items_of(note):
    """(line_no, kind) for each task item of one note, in scan order.

    A task item is a list item whose content starts with ``[c] `` where
    ``c`` is a single character; ``[ ]`` is `open`, ``[x]``/``[X]`` is
    `done`, anything else is `other`. List items inside code fences,
    comments and math blocks are excluded by the block parser; the
    dialect of the note decides which parser is used.
    """
    if "lines" not in note:
        return []
    text = "\n".join(note["lines"])
    dialect = note.get("dialect") or detect_dialect(text)
    if dialect == "outline":
        nodes, _ = _parse_outline(text)
        node_view = [nd for nd, _parent in _flatten_outline(nodes)]
    else:
        nodes, _ = _parse_document(text)
        node_view = nodes
    out = []
    for node in node_view:
        if node["type"] != "list_item":
            continue
        content = node.get("content") or ""
        m = _TASK_MARKER_RE.match(content)
        if not m:
            continue
        char = m.group(1)
        if char == " ":
            kind = "open"
        elif char in ("x", "X"):
            kind = "done"
        else:
            kind = "other"
        out.append((node["start"], kind))
    return out


def tasks_vault(path, *, include_hidden_dirs=False,
                max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                max_files=DEFAULT_MAX_FILES, no_names=False):
    """Observe the task items of a vault (the same shape as the CLI).

    A task item is a list item whose first character after the list
    marker is ``[ ]`` (open), ``[x]``/``[X]`` (done) or ``[c]`` with any
    other single character (other), followed by a space. The task text
    is never emitted; only the counts and the line numbers per note are.
    The vault is only read.
    """
    root = Path(path)
    if not root.exists():
        return _error_dict("tasks", "input_not_found")
    if not root.is_dir():
        return _error_dict("tasks", "not_a_directory")
    loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs,
                        max_file_bytes=max_file_bytes, max_files=max_files)
    notes_out = []
    open_total = done_total = other_total = 0
    for note in sorted(loaded["notes"], key=lambda n: n["rel"]):
        open_c = done_c = other_c = 0
        lines_out = []
        for line_no, kind in _task_items_of(note):
            if kind == "open":
                open_c += 1
            elif kind == "done":
                done_c += 1
            else:
                other_c += 1
            lines_out.append(line_no)
        if open_c or done_c or other_c:
            notes_out.append({"note": note["rel"], "open": open_c,
                              "done": done_c, "other": other_c,
                              "lines": lines_out})
        open_total += open_c
        done_total += done_c
        other_total += other_c
    return {"notes_version": NOTES_VERSION, "command": "tasks",
            "totals": {"notes": len(loaded["notes"]),
                       "notes_with_tasks": len(notes_out),
                       "open": open_total, "done": done_total,
                       "other": other_total},
            "notes": notes_out, "exit_code": 0}


def _frontmatter_values(lines):
    """The `KEY: VALUE` pairs of the leading `---` block.

    Only single string values are kept (whitespace and one pair of
    surrounding quotes stripped; keys and values folded). Lists, flow
    collections and empty values count as no value. {} when no frontmatter.
    """
    if not lines or lines[0] != "---":
        return {}
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "":
            break
        if lines[i] == "---":
            end = i
            break
    if end is None:
        return {}
    values = {}
    for line in lines[1:end]:
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.strip()
        value = value.strip()
        if not key or not value or value[0] in "[{":
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
            if not value:
                continue
        values.setdefault(_fold_key(key), _fold_key(value))
    return values


# ---------------------------------------------------------- attachments
ATTACHMENT_IMAGE_EXTS = frozenset(
    ("png", "jpg", "jpeg", "gif", "svg", "webp"))


def _referenced_attachments(vault: _VaultIndex):
    """{attachment path: set of referencing note paths} over the whole vault.

    The reference judgment of `attachments_vault`: a resolved wikilink,
    embed or markdown link that points at an existing attachment. Block
    references never target an attachment; code fences, inline code and
    math are excluded by the link scan, so a reference inside a `%%...%%`
    comment still counts."""
    refs = {a["rel"]: set() for a in vault.attachments}
    for note in vault.notes:
        note_rel = note["rel"]
        for _line_no, link_type, raw_target in note.get("links", []):
            if link_type == "block_ref":
                continue
            kind, path_part, _frag = _classify_link_target(raw_target)
            if kind != "attach":
                continue
            path_part = _normalize_link_path(path_part, note_rel)
            if _SCHEME_RE.match(path_part):
                continue
            source_folder = note_rel.rsplit("/", 1)[0] \
                if "/" in note_rel else ""
            segs = _path_segments(path_part)
            if path_part.startswith(("./", "../")) or \
                    path_part in (".", ".."):
                segs = _resolve_segments(segs, _path_segments(source_folder))
            joined = "/".join(segs)
            if "/" in joined:
                hits = vault.resolve_attachment_target(joined)
            else:
                hits = vault.resolve_attachment_basename(joined)
            if len(hits) == 1:
                refs[hits[0]["rel"]].add(note_rel)
    return refs


def attachments_vault(path, *, include_hidden_dirs=False,
                      max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                      max_files=DEFAULT_MAX_FILES, no_names=False):
    """Observe the attachments of a vault: which are referenced, which are
    unreferenced, and which share the same bytes.

    References are resolved links (``![[att]]``, ``[[att]]``,
    ``[text](path)`` and ``![alt](path)``) that point at an existing
    attachment. Code fences, inline code and math are excluded (the
    same rules as the rest of the observation); a reference inside a
    ``%%...%%`` comment still counts. Nothing is written,
    moved or deleted."""
    root = Path(path)
    if not root.exists():
        return _error_dict("attachments", "input_not_found")
    if not root.is_dir():
        return _error_dict("attachments", "not_a_directory")
    vault = _load_vault(path, include_hidden_dirs=include_hidden_dirs,
                        max_file_bytes=max_file_bytes, max_files=max_files)
    attachments = vault["attachments"]
    index = vault["index"]
    att_set = {a["rel"] for a in attachments}

    # Compute bytes and sha256 for each attachment.
    att_info = {}
    for att in attachments:
        rel = att["rel"]
        p = root.joinpath(*rel.split("/"))
        try:
            data = p.read_bytes()
        except OSError:
            data = b""
        att_info[rel] = {
            "path": rel,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest() if data else "",
            "referenced_by": set(),
        }

    # Scan notes for references to attachments.
    for rel, note_rels in _referenced_attachments(index).items():
        att_info[rel]["referenced_by"] = note_rels

    # Build sorted output.
    att_list = []
    for rel in sorted(att_info):
        info = att_info[rel]
        ref_by = len(info["referenced_by"])
        entry = {
            "path": info["path"],
            "bytes": info["bytes"],
            "sha256": info["sha256"],
            "referenced_by": ref_by,
            "state": "referenced" if ref_by > 0 else "unreferenced",
        }
        att_list.append(entry)

    # Find duplicates (same sha256, 2+ files).
    by_hash = {}
    for entry in att_list:
        if entry["sha256"]:
            by_hash.setdefault(entry["sha256"], []).append(entry["path"])
    duplicates = []
    for sha in sorted(by_hash):
        paths = sorted(by_hash[sha])
        if len(paths) >= 2:
            duplicates.append(paths)

    ref_count = sum(1 for e in att_list if e["state"] == "referenced")
    unref_count = len(att_list) - ref_count
    total_bytes = sum(e["bytes"] for e in att_list)
    dup_files = sum(len(g) for g in duplicates)

    return {
        "notes_version": NOTES_VERSION,
        "command": "attachments",
        "totals": {
            "attachments": len(att_list),
            "referenced": ref_count,
            "unreferenced": unref_count,
            "bytes": total_bytes,
            "duplicate_groups": len(duplicates),
            "duplicate_files": dup_files,
        },
        "attachments": att_list,
        "duplicates": duplicates,
        "exit_code": 0,
    }


def _resolved_rows(vault, aliases=False):
    """All resolved note-to-note links: (source, line, type, target) in scan
    order. Self links are included; links that resolve to attachments are
    not (their resolution carries no target note). With `aliases`, broken
    name-only links fall back to the frontmatter `aliases` values."""
    rows = []
    for note in vault["notes"]:
        for line_no, link_type, raw_target in note["links"]:
            state, target = _resolve_one(link_type, raw_target,
                                         note["rel"], vault["index"],
                                         aliases=aliases)
            if state == "resolved" and target is not None:
                rows.append((note["rel"], line_no, link_type, target))
    return rows


def _all_link_rows(vault):
    """Every link of every note: (source, line, type, raw target) in scan
    order — the same order _vault_link_states resolves them in."""
    rows = []
    for note in vault["notes"]:
        for line_no, link_type, raw_target in note["links"]:
            rows.append((note["rel"], line_no, link_type, raw_target))
    return rows


def _link_maps(rows):
    """Outgoing and incoming resolved-link counts, self links excluded (the
    same counting `index` uses for backlinks)."""
    outgoing = {}
    incoming = {}
    for src, _line, _lt, dst in rows:
        if src == dst:
            continue
        outgoing[src] = outgoing.get(src, 0) + 1
        incoming[dst] = incoming.get(dst, 0) + 1
    return outgoing, incoming


def _scope_segments(scope):
    """Validate a --scope value; returns the segment list or None."""
    if scope is None:
        return []
    scope = scope.strip()
    if not scope or scope.startswith("/") or "\\" in scope:
        return None
    if scope == ".":
        return []
    segs = scope.split("/")
    if any(seg in ("", ".", "..") for seg in segs):
        return None
    return segs


def _in_scope(rel, scope_segs):
    if not scope_segs:
        return True
    parts = rel.split("/")
    if len(parts) <= len(scope_segs):
        return False
    return parts[:len(scope_segs)] == scope_segs


def _fold_sorted(values):
    return sorted(values, key=lambda s: (_fold_key(s), s))


def _note_folder(rel):
    """The folder that holds the note ('.' at the vault root)."""
    return rel.rsplit("/", 1)[0] if "/" in rel else "."


def _truncated_folder(rel, depth):
    parts = rel.split("/")[:-1]
    if not parts:
        return "."
    return "/".join(parts[:depth])


def _weak_components(paths, adjacency):
    """The weakly connected components of the undirected graph.

    Returns one member list per component; every member list is ascending
    (fold order). The discovery order follows `paths`.
    """
    seen = set()
    out = []
    for start in paths:
        if start in seen:
            continue
        members = [start]
        seen.add(start)
        queue = [start]
        while queue:
            node = queue.pop()
            for nb in adjacency.get(node, ()):
                if nb not in seen:
                    seen.add(nb)
                    members.append(nb)
                    queue.append(nb)
        out.append(_fold_sorted(members))
    return out


def _strong_components(paths, out_map):
    """The strongly connected components of size 2 or more (iterative
    Tarjan). Returns one member list per component, each ascending (fold
    order); the discovery order follows `paths`."""
    index_of = {}
    low = {}
    on_stack = set()
    stack = []
    result = []
    counter = 0
    for start in paths:
        if start in index_of:
            continue
        index_of[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on_stack.add(start)
        work = [(start, iter(out_map.get(start, ()) ))]
        while work:
            node, it = work[-1]
            advanced = False
            for nb in it:
                if nb not in index_of:
                    index_of[nb] = low[nb] = counter
                    counter += 1
                    stack.append(nb)
                    on_stack.add(nb)
                    work.append((nb, iter(out_map.get(nb, ()))))
                    advanced = True
                    break
                if nb in on_stack and index_of[nb] < low[node]:
                    low[node] = index_of[nb]
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                if low[node] < low[parent]:
                    low[parent] = low[node]
            if low[node] == index_of[node]:
                members = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    members.append(w)
                    if w == node:
                        break
                if len(members) >= 2:
                    result.append(_fold_sorted(members))
    return result


def _graph_structure(nodes, inner_pairs):
    """Components, cycles and isolated notes of the links view.

    The edges are the displayed edges (resolved note-to-note links inside
    the scope, self links excluded). Components cover every node (a note
    without an edge is a component of size 1); cycles are the strongly
    connected components of size 2 or more. Both lists are ordered by size
    descending, then by the first path ascending (fold order); the paths
    inside one component are ascending. `isolated` lists the notes without
    any edge, ascending.
    """
    paths = [n["path"] for n in nodes]
    adjacency = {}
    out_map = {}
    for src, dst in inner_pairs:
        adjacency.setdefault(src, set()).add(dst)
        adjacency.setdefault(dst, set()).add(src)
        out_map.setdefault(src, set()).add(dst)
    adjacency = {k: sorted(v) for k, v in adjacency.items()}
    out_map = {k: sorted(v) for k, v in out_map.items()}
    components = _weak_components(paths, adjacency)
    components.sort(key=lambda members: (-len(members),
                                         _fold_key(members[0]),
                                         members[0]))
    comp_out = [{"id": f"c{i}", "size": len(members), "paths": members}
                for i, members in enumerate(components, 1)]
    cycles = _strong_components(paths, out_map)
    cycles.sort(key=lambda members: (-len(members),
                                     _fold_key(members[0]),
                                     members[0]))
    cyc_out = [{"id": f"s{i}", "size": len(members), "paths": members}
               for i, members in enumerate(cycles, 1)]
    edge_nodes = set(adjacency)
    isolated = _fold_sorted(p for p in paths if p not in edge_nodes)
    return comp_out, cyc_out, isolated


def _graph_data(vault, view, scope_segs, depth, aliases=False):
    """Build the node/edge lists of one view (paths, not ids yet)."""
    notes_in = [n for n in vault["notes"]
                if _in_scope(n["rel"], scope_segs)]
    rows = _resolved_rows(vault, aliases=aliases)
    outside = sum(1 for src, _l, _lt, dst in rows
                  if _in_scope(src, scope_segs) != _in_scope(dst, scope_segs))
    inner = [r for r in rows
             if _in_scope(r[0], scope_segs) and _in_scope(r[3], scope_segs)
             and r[0] != r[3]]
    nodes = []
    edges = []
    if view == "links":
        counts = {}
        inner_pairs = []
        for src, _l, _lt, dst in inner:
            counts[(src, dst)] = counts.get((src, dst), 0) + 1
            inner_pairs.append((src, dst))
        nodes = [{"path": n["rel"], "kind": "note"} for n in notes_in]
        nodes.sort(key=lambda n: (_fold_key(n["path"]), n["path"]))
        edges = [{"from": s, "to": d, "links": c}
                 for (s, d), c in counts.items()]
        edges.sort(key=lambda e: (_fold_key(e["from"]), e["from"],
                                  _fold_key(e["to"]), e["to"]))
        components, cycles, isolated = _graph_structure(
            nodes, sorted(set(inner_pairs)))
    elif view == "folders":
        present = set()
        for n in notes_in:
            present.add(_truncated_folder(n["rel"], depth))
        counts = {}
        internal = {}
        for src, _l, _lt, dst in inner:
            fs = _truncated_folder(src, depth)
            fd = _truncated_folder(dst, depth)
            if fs == fd:
                internal[fs] = internal.get(fs, 0) + 1
            else:
                counts[(fs, fd)] = counts.get((fs, fd), 0) + 1
        nodes = [{"path": f, "kind": "folder", "internal_links":
                  internal.get(f, 0)} for f in _fold_sorted(present)]
        edges = [{"from": s, "to": d, "links": c}
                 for (s, d), c in counts.items()]
        edges.sort(key=lambda e: (_fold_key(e["from"]), e["from"],
                                  _fold_key(e["to"]), e["to"]))
    else:  # tree
        folder_set = set()
        for n in notes_in:
            parts = n["rel"].split("/")[:-1]
            for i in range(1, len(parts) + 1):
                folder_set.add("/".join(parts[:i]))
        sub = {f: [] for f in folder_set}
        sub[""] = []
        direct = {f: [] for f in folder_set}
        direct[""] = []
        for f in folder_set:
            parent = f.rsplit("/", 1)[0] if "/" in f else ""
            sub[parent].append(f)
        for n in notes_in:
            parent = n["rel"].rsplit("/", 1)[0] if "/" in n["rel"] else ""
            direct[parent].append(n["rel"])

        def kids_of(folder_path):
            listed = [("folder", f) for f in _fold_sorted(sub[folder_path])]
            listed += [("note", r) for r in _fold_sorted(direct[folder_path])]
            return listed

        def walk(folder_path, display):
            nodes.append({"path": display, "kind": "folder"})
            for kind, child in kids_of(folder_path):
                edges.append({"from": display, "to": child, "links": 1})
                if kind == "folder":
                    walk(child, child)
                else:
                    nodes.append({"path": child, "kind": "note"})

        if notes_in:
            walk("", ".")
    totals = {"nodes": len(nodes), "edges": len(edges),
              "links_outside_scope": outside}
    if view == "links":
        totals["components"] = len(components)
        totals["cycles"] = len(cycles)
        totals["isolated"] = len(isolated)
        return {"notes_version": NOTES_VERSION, "command": "graph",
                "view": view, "nodes": nodes, "edges": edges,
                "components": components, "cycles": cycles,
                "isolated": isolated, "totals": totals, "exit_code": 0}
    return {"notes_version": NOTES_VERSION, "command": "graph",
            "view": view, "nodes": nodes, "edges": edges,
            "totals": totals, "exit_code": 0}


def _assign_ids(data, no_names):
    """Replace from/to/path values by the shared identifiers n1, n2, ..."""
    ids = {n["path"]: f"n{i}" for i, n in enumerate(data["nodes"], 1)}
    out = {"notes_version": data["notes_version"], "command": "graph",
           "view": data["view"],
           "nodes": [{"id": ids[n["path"]],
                      "path": ids[n["path"]] if no_names else n["path"],
                      "kind": n["kind"],
                      **({"internal_links": n["internal_links"]}
                         if "internal_links" in n else {})}
                     for n in data["nodes"]],
           "edges": [{"from": ids[e["from"]], "to": ids[e["to"]],
                      "links": e["links"]} for e in data["edges"]],
           "totals": data["totals"], "exit_code": data["exit_code"]}
    if "components" in data:
        out["components"] = [
            {"id": c["id"], "size": c["size"],
             "paths": [ids[p] if no_names else p for p in c["paths"]]}
            for c in data["components"]]
        out["cycles"] = [
            {"id": c["id"], "size": c["size"],
             "paths": [ids[p] if no_names else p for p in c["paths"]]}
            for c in data["cycles"]]
        out["isolated"] = [ids[p] if no_names else p
                           for p in data["isolated"]]
    return out, ids


def _dot_escape(text):
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _top_folders(out, data):
    """Top-level folders of the note nodes, in fold order (links view)."""
    groups = {}
    for original, shown in zip(data["nodes"], out["nodes"]):
        if original["kind"] != "note" or "/" not in original["path"]:
            continue
        top = original["path"].split("/")[0]
        groups.setdefault(top, []).append(shown["id"])
    return _fold_sorted(groups), groups


def _graph_dot(out, data, view):
    """Render the graph in the Graphviz DOT language."""
    lines = ["digraph sieve_notes {"]
    for n in out["nodes"]:
        lines.append(f'  "{n["id"]}" [label="{_dot_escape(n["path"])}"];')
    for e in out["edges"]:
        line = f'  "{e["from"]}" -> "{e["to"]}"'
        if e["links"] >= 2:
            line += f' [label="{e["links"]}"]'
        lines.append(line + ";")
    if view == "links":
        order, groups = _top_folders(out, data)
        for i, folder in enumerate(order):
            lines.append(f"  subgraph cluster_{i} {{")
            lines.append(f'    label="{_dot_escape(folder)}";')
            for nid in groups[folder]:
                lines.append(f'    "{nid}";')
            lines.append("  }")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _mermaid_escape(text):
    for ch, word in (("\\", "#92;"), ('"', "#quot;"), ("]", "#93;"),
                     ("|", "#124;")):
        text = text.replace(ch, word)
    return text


def _graph_mermaid(out, data, view):
    """Render the graph in the Mermaid flowchart language (body only)."""
    lines = ["flowchart LR"]
    for n in out["nodes"]:
        lines.append(f'  {n["id"]}["{_mermaid_escape(n["path"])}"]')
    if view == "links":
        order, groups = _top_folders(out, data)
        for i, folder in enumerate(order):
            lines.append(f'  subgraph sg{i}["{_mermaid_escape(folder)}"]')
            for nid in groups[folder]:
                lines.append(f"    {nid}")
            lines.append("  end")
    for e in out["edges"]:
        if e["links"] >= 2:
            lines.append(f'  {e["from"]} -->|"{e["links"]}"| {e["to"]}')
        else:
            lines.append(f'  {e["from"]} --> {e["to"]}')
    return "\n".join(lines) + "\n"


def _svg_escape(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;")
            .replace("'", "&#39;"))


def _width_units(text):
    """Display width in units: ASCII counts 1, wide letters count 2."""
    total = 0
    for ch in text:
        total += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return total


def _scaled_to_int(value):
    """Round a 1e9-scaled number to the nearest integer (half up)."""
    return int((value + _SCALE // 2) // _SCALE)


def _circle_cos_sin(n, i):
    """(cos, sin) of the angle 2*pi*i/n on a 1e9 grid.

    The series is evaluated with positive integer arithmetic only (the sign
    of the angle is applied at the end), so the node positions never depend
    on the platform math library.
    """
    scale = _SCALE
    pi_scaled = 3_141_592_653  # floor(pi * 1e9)
    ang = (2 * pi_scaled * i) // n
    if ang > pi_scaled:
        ang -= 2 * pi_scaled
    mag = abs(ang)
    cos_acc = 0
    sin_acc = 0
    num_c = scale          # mag^(2k) * scale
    num_s = mag            # mag^(2k+1)
    den_c = 1              # (2k)! * scale^(2k)
    den_s = 1              # (2k+1)! * scale^(2k)
    fact_c = 1             # (2k)!
    fact_s = 1             # (2k+1)!
    k = 0
    sign = 1
    while True:
        term_c = sign * (num_c // den_c)
        term_s = sign * (num_s // den_s)
        if term_c == 0 and term_s == 0 and k >= 2:
            break
        cos_acc += term_c
        sin_acc += term_s
        k += 1
        sign = -sign
        fact_c *= (2 * k - 1) * (2 * k)     # (2k)!
        fact_s *= (2 * k) * (2 * k + 1)     # (2k+1)!
        den_c = fact_c * scale ** (2 * k)
        den_s = fact_s * scale ** (2 * k)
        num_c *= mag * mag
        num_s *= mag * mag
    return cos_acc, sin_acc * (-1 if ang < 0 else 1)


_TITLES = {
    "links": ("Note links",
              "Resolved links between notes, drawn as a static picture."),
    "folders": ("Folder links",
                "Resolved links between folders, drawn as a static picture."),
    "tree": ("Folder tree",
             "Folders and notes with their containment edges, drawn as a "
             "static picture."),
}


def _svg_open(width, height, title, desc):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}" '
        'font-family="sans-serif" font-size="12">\n'
        f'  <title>{_svg_escape(title)}</title>\n'
        f'  <desc>{_svg_escape(desc)}</desc>\n'
        '  <defs>\n'
        '    <marker id="arrow" viewBox="0 0 10 10" refX="10" refY="5" '
        'markerWidth="9" markerHeight="9" orient="auto" '
        'markerUnits="userSpaceOnUse">\n'
        '      <path d="M0 0 L10 5 L0 10 z" fill="black"/>\n'
        '    </marker>\n'
        '  </defs>\n'
        f'  <rect x="0" y="0" width="{width}" height="{height}" '
        'fill="white"/>\n')


def _svg_node_shape(kind, cx, cy, half_w):
    if kind == "folder":
        return (f'    <rect x="{cx - half_w}" y="{cy - _GRAPH_NODE_HALF_H}" '
                f'width="{2 * half_w}" height="{_GRAPH_NODE_H}" '
                f'rx="{_GRAPH_CORNER_R}" fill="white" stroke="black"/>\n')
    return (f'    <ellipse cx="{cx}" cy="{cy}" rx="{half_w}" '
            f'ry="{_GRAPH_NODE_HALF_H}" fill="white" stroke="black"/>\n')


def _svg_circular(out, view):
    """Circle layout for the links and folders views."""
    n = len(out["nodes"])
    title, desc = _TITLES[view]
    if n == 0:
        return _svg_open(40, 40, title, desc) + "</svg>\n"
    units = [_width_units(n["path"]) for n in out["nodes"]]
    half_ws = [u * _GRAPH_CHAR_W // 2 + 10 for u in units]
    max_label_w = max(units) * _GRAPH_CHAR_W
    max_half_w = max(half_ws)
    if n == 1:
        radius = 0
    else:
        # keep the chord between neighbouring nodes at or above the widest
        # label, so the labels never overlap each other or the circle
        sin_pi_n = _circle_cos_sin(2 * n, 1)[1]
        need = max_label_w + max_half_w
        radius = -(-need * _SCALE // (2 * sin_pi_n))
        radius = max(radius, _GRAPH_BASE_RADIUS)
    # labels reach the node boundary + gap + the label width from the
    # center; the outward-bent control points reach about 1.35 R; the
    # canvas covers both
    pad = max(radius + max_half_w + 10 + max_label_w,
              (27 * radius) // 20) + 16
    cx = cy = pad
    width = height = 2 * pad
    parts = [_svg_open(width, height, title, desc)]
    pos = {}
    label_pos = {}
    shape_by_id = {}
    for i, node in enumerate(out["nodes"]):
        cos_v, sin_v = _circle_cos_sin(n, i)
        x = cx + _scaled_to_int(radius * cos_v)
        y = cy + _scaled_to_int(radius * sin_v)
        pos[node["id"]] = (x, y)
        shape_by_id[node["id"]] = (node["kind"], x, y, half_ws[i])
        # distance from the node center to its shape boundary along the
        # radial direction (support of the ellipse / rounded rect), plus a
        # small gap, keeps the label just outside its own node
        if node["kind"] == "folder":
            dist = (half_ws[i] * abs(cos_v) +
                    _GRAPH_NODE_HALF_H * abs(sin_v)) // _SCALE
        else:
            dist = isqrt((half_ws[i] * cos_v) ** 2 +
                         (_GRAPH_NODE_HALF_H * sin_v) ** 2) // _SCALE
        off = dist + 10
        label_pos[node["id"]] = (
            x + off * cos_v // _SCALE, y + off * sin_v // _SCALE,
            "start" if cos_v > 350_000_000
            else "end" if cos_v < -350_000_000 else "middle")
    for e in out["edges"]:
        x1, y1 = pos[e["from"]]
        x2, y2 = pos[e["to"]]
        forward = int(e["from"][1:]) < int(e["to"][1:])
        mx, my = (x1 + x2) // 2, (y1 + y2) // 2
        if forward:
            tx, ty = cx, cy                      # bend toward the center
        else:
            tx, ty = 2 * mx - cx, 2 * my - cy    # bend away from the center
        c1x = x1 + (tx - x1) * 35 // 100
        c1y = y1 + (ty - y1) * 35 // 100
        c2x = x2 + (tx - x2) * 35 // 100
        c2y = y2 + (ty - y2) * 35 // 100
        # the edge starts on the source boundary along its departure
        # tangent and ends on the target boundary along its arrival
        # tangent, so the arrowhead touches the target node
        skind, sx0, sy0, shw = shape_by_id[e["from"]]
        start_x, start_y = _shape_boundary(skind, sx0, sy0, shw,
                                           c1x - x1, c1y - y1)
        tkind, tx0, ty0, thw = shape_by_id[e["to"]]
        end_x, end_y = _shape_boundary(tkind, tx0, ty0, thw,
                                       c2x - x2, c2y - y2)
        parts.append(
            f'  <path d="M{start_x} {start_y} C{c1x} {c1y} {c2x} {c2y} '
            f'{end_x} {end_y}" fill="none" stroke="black" '
            f'stroke-width="{1 + min(e["links"] - 1, 3)}" '
            'marker-end="url(#arrow)"/>\n')
    for i, node in enumerate(out["nodes"]):
        x, y = pos[node["id"]]
        parts.append(f'  <g id="{node["id"]}">\n')
        parts.append(_svg_node_shape(node["kind"], x, y, half_ws[i]))
        lx, ly, anchor = label_pos[node["id"]]
        parts.append(
            f'    <text x="{lx}" y="{ly + 4}" text-anchor="{anchor}" '
            f'fill="black">{_svg_escape(node["path"])}</text>\n')
        parts.append("  </g>\n")
    parts.append("</svg>\n")
    return "".join(parts)


def _svg_tree(out, data):
    """Left-to-right tree: leaves in rows, parents centered on children.

    The structure (parent, depth) comes from the original paths, the label
    text from the display paths (so `--no-names` keeps the layout)."""
    title, desc = _TITLES["tree"]
    nodes = data["nodes"]
    labels = [n["path"] for n in out["nodes"]]
    ids = [n["id"] for n in out["nodes"]]
    if not nodes:
        return _svg_open(40, 40, title, desc) + "</svg>\n"
    children = {}
    for n in nodes:
        path = n["path"]
        if path == ".":
            parent = None
        elif "/" in path:
            parent = path.rsplit("/", 1)[0]
        else:
            parent = "."
        children.setdefault(parent, []).append(n)
    depth_of = {}
    max_depth = 0
    for n in nodes:
        d = 0 if n["path"] == "." else 1 + n["path"].count("/")
        depth_of[n["path"]] = d
        max_depth = max(max_depth, d)
    leaves = [n for n in nodes if not children.get(n["path"])]
    y_centers = {}
    for i, leaf in enumerate(leaves):
        y_centers[leaf["path"]] = (_GRAPH_MARGIN + _GRAPH_NODE_HALF_H +
                                   i * _GRAPH_ROW_H)
    parent_y = {}
    for n in reversed(nodes):
        if n["path"] in y_centers:
            continue
        kids = children.get(n["path"], [])
        if not kids:
            continue
        ys = [y_centers.get(k["path"], parent_y.get(k["path"]))
              for k in kids]
        ys = [y for y in ys if y is not None]
        if ys:
            parent_y[n["path"]] = (ys[0] + ys[-1]) // 2
    col_w = {}
    for n in nodes:
        d = depth_of[n["path"]]
        col_w[d] = max(col_w.get(d, 0),
                       _width_units(n["path"]) * _GRAPH_CHAR_W +
                       _GRAPH_LABEL_PAD)
    col_x = {}
    x = _GRAPH_MARGIN
    for d in range(max_depth + 1):
        col_x[d] = x
        x += col_w[d] + _GRAPH_GAP_X
    total_w = x - _GRAPH_GAP_X + _GRAPH_MARGIN
    total_h = max(_GRAPH_MARGIN * 2 + max(len(leaves) - 1, 0) *
                  _GRAPH_ROW_H + _GRAPH_NODE_H, 40)
    parts = [_svg_open(total_w, total_h, title, desc)]
    center = {}
    for n in nodes:
        d = depth_of[n["path"]]
        cy = y_centers.get(n["path"], parent_y.get(
            n["path"], _GRAPH_MARGIN + _GRAPH_NODE_HALF_H))
        center[n["path"]] = (col_x[d] + col_w[d] // 2, cy)
    for i, n in enumerate(nodes):
        cx, cy = center[n["path"]]
        parts.append(f'  <g id="{ids[i]}">\n')
        parts.append(_svg_node_shape(n["kind"], cx, cy, col_w[
            depth_of[n["path"]]] // 2))
        parts.append(
            f'    <text x="{cx}" y="{cy + 4}" text-anchor="middle" '
            f'fill="black">{_svg_escape(labels[i])}</text>\n')
        parts.append("  </g>\n")
    for n in nodes:
        kids = children.get(n["path"], [])
        if not kids:
            continue
        d = depth_of[n["path"]]
        right = col_x[d] + col_w[d]
        _cx, py = center[n["path"]]
        mid = right + _GRAPH_GAP_X // 2
        for k in kids:
            kd = depth_of[k["path"]]
            kx, ky = center[k["path"]]
            left = kx - col_w[kd] // 2
            parts.append(
                f'  <polyline points="{right},{py} {mid},{py} {mid},{ky} '
                f'{left},{ky}" fill="none" stroke="black"/>\n')
    parts.append("</svg>\n")
    return "".join(parts)


def graph_vault(path, *, view="links", fmt="svg", scope=None, depth=None,
                max_nodes=GRAPH_MAX_NODES_DEFAULT, no_names=False,
                include_hidden_dirs=False, out_path=None, aliases=False):
    """Build the link graph of a vault (the same shape as the CLI).

    Returns the contract dict; the rendered figure rides in `output_text`.
    With `out_path`, the figure is written to that new file (an existing
    file is never overwritten) and nothing is printed. With `aliases`,
    broken name-only links fall back to the frontmatter `aliases` values
    (see `_resolve_detailed`), so an alias link becomes an edge to the
    owning note.
    """
    root = Path(path)
    if not root.exists():
        return _error_dict("graph", "input_not_found")
    if not root.is_dir():
        return _error_dict("graph", "not_a_directory")
    if view not in GRAPH_VIEWS:
        return _error_dict("graph", "invalid_option")
    if fmt not in GRAPH_FORMATS:
        return _error_dict("graph", "invalid_option")
    if depth is None:
        depth = 1
    if not isinstance(depth, int) or isinstance(depth, bool) or depth < 1:
        return _error_dict("graph", "invalid_option")
    if view != "folders" and depth != 1:
        return _error_dict("graph", "invalid_option")
    if (not isinstance(max_nodes, int) or isinstance(max_nodes, bool)
            or max_nodes < 1):
        return _error_dict("graph", "invalid_option")
    scope_segs = _scope_segments(scope)
    if scope_segs is None:
        return _error_dict("graph", "invalid_option")
    if scope_segs:
        scope_dir = root.joinpath(*scope_segs)
        if not scope_dir.exists():
            return _error_dict("graph", "input_not_found")
        if not scope_dir.is_dir():
            return _error_dict("graph", "not_a_directory")
    if out_path is not None and Path(out_path).exists():
        return _error_dict("graph", "output_exists")
    vault = _load_vault(root, include_hidden_dirs=include_hidden_dirs)
    data = _graph_data(vault, view, scope_segs, depth, aliases=aliases)
    if data["totals"]["nodes"] > max_nodes:
        return _error_dict("graph", "too_many_nodes")
    out, _ids = _assign_ids(data, no_names)
    if fmt == "json":
        rendered = _dump_json(out).decode("utf-8")
    elif fmt == "dot":
        rendered = _graph_dot(out, data, view)
    elif fmt == "mermaid":
        rendered = _graph_mermaid(out, data, view)
    elif view == "tree":
        rendered = _svg_tree(out, data)
    else:
        rendered = _svg_circular(out, view)
    if out_path is not None:
        Path(out_path).write_bytes(rendered.encode("utf-8"))
        out["output_text"] = ""
    else:
        out["output_text"] = rendered
    return out


# ---------------------------------------------- 0.28.0: the mermaid subset
#
# The ` ```mermaid ` fence of a note (or a bare text of mermaid code)
# carries a closed subset of the flowchart grammar: one header line, the
# five node shapes, the six link forms with their labels, chains, `&`
# groups, `%%` comment lines and `;` separators.  The subset renders to a
# deterministic inline SVG: no script, no foreignObject, no external
# reference, no timestamp, no randomness, and every coordinate carries
# one decimal.  A form outside the subset is a closed word: the error
# words stop the render (no SVG), the notice words skip one line (or
# fall back to a plainer form) and the render continues.  See
# docs/diagrams.md.

MERMAID_DIRECTIONS = ("td", "tb", "bt", "lr", "rl")
MERMAID_NODE_SHAPES = ("square", "round", "stadium", "diamond", "circle")
MERMAID_LINK_STYLES = ("solid", "dotted", "thick")
# the diagram type words the subset does not carry (the header check;
# the state diagrams and the pie charts ride their own subsets since
# 0.30.0)
MERMAID_DIAGRAM_TYPE_WORDS = (
    "sequenceDiagram", "classDiagram",
    "journey", "mindmap", "timeline",
    "zenuml", "sankey", "xychart", "quadrantChart", "requirementDiagram",
    "gitGraph", "block-beta", "flowchart-v2", "C4Context", "C4Container",
)
MERMAID_ERROR_WORDS = ("missing_header", "bad_direction", "unclosed_label",
                       "bad_edge", "bad_node", "too_large",
                       "unsupported_diagram_type", "bad_slice",
                       "bad_value")
MERMAID_NOTICE_WORDS = ("unsupported_subgraph", "unsupported_style",
                        "unsupported_click", "unsupported_shape",
                        "unsupported_link_type", "unsupported_directive",
                        "unsupported_label_markup", "self_loop_skipped")
MERMAID_LIMIT_NODES = 200
MERMAID_LIMIT_EDGES = 400
MERMAID_LIMIT_TEXT = 200
MERMAID_TEXT_HALF = 8        # the width of one halfwidth character
MERMAID_TEXT_FULL = 14       # the width of one fullwidth character
MERMAID_TEXT_LINE = 20       # the height of one label line
MERMAID_BOX_PAD_X = 16       # one side of a box
MERMAID_BOX_PAD_Y = 12       # one side of a box
MERMAID_LAYER_GAP = 72       # the room between two layers
MERMAID_NODE_GAP = 40        # the room between the boxes of one layer
MERMAID_CANVAS_MARGIN = 8    # the free border of the SVG canvas
MERMAID_FINDING_KINDS = ("mermaid_syntax_error", "mermaid_unsupported")
# the fixed human words (the `--lang` vocabulary, closed)
MERMAID_WORDS = {
    "aria": {"ja": "ノード %d、線 %d の図", "en": "diagram with %d nodes "
             "and %d edges"},
    "aria-gantt": {"ja": "ガントチャート", "en": "Gantt chart"},
    "aria-er": {"ja": "ER図", "en": "ER diagram"},
    "note": {"ja": "%d 行は描いていません", "en": "%d line(s) are not drawn"},
}
MERMAID_LANGS = ("ja", "en")

# the fullwidth ranges of the fixed width table (the table does not read
# `unicodedata`, so the widths never move with the Python build)
_MERMAID_FULLWIDTH_RANGES = (
    (0x1100, 0x115F), (0x2E80, 0x303E), (0x3041, 0x33FF), (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF), (0xA000, 0xA4CF), (0xAC00, 0xD7A3), (0xF900, 0xFAFF),
    (0xFE30, 0xFE4F), (0xFF00, 0xFF60), (0xFFE0, 0xFFE6),
    (0x1B000, 0x1B2FF), (0x20000, 0x2FFFD),
)

_MERMAID_HEADER_RE = re.compile(r"^(flowchart|graph)(?:\s+(\S+))?\s*$")
_MERMAID_ID_RE = re.compile(r"[A-Za-z0-9_]+")
_MERMAID_OPENERS = {"[": "]", "(": ")", "{": "}",
                    "[[": "]]", "([": "])", "((": "))", "{{": "}}",
                    "[/": "/]", "[\\": "\\]", "[(": ")]", ">": "]"}
_MERMAID_UNSUPPORTED_OPENERS = {"[[", "{{", "[/", "[\\", "[("}
_MERMAID_OPENER_CHARS = "[({>"

_MERMAID_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_MERMAID_TAG_RE = re.compile(r"<[^<>]*>")


def _mermaid_char_width(ch):
    """The fixed width of one character: 14 for the fullwidth table, 8
    for everything else."""
    point = ord(ch)
    for low, high in _MERMAID_FULLWIDTH_RANGES:
        if low <= point <= high:
            return MERMAID_TEXT_FULL
    return MERMAID_TEXT_HALF


def _mermaid_text_width(lines):
    """The widest label line in pixels (the fixed table, never a font)."""
    width = 0
    for line in lines:
        width = max(width, sum(_mermaid_char_width(ch) for ch in line))
    return width


def find_mermaid_blocks(text):
    """The ` ```mermaid ` fenced blocks of one note (the `~~~` fences
    ride the same rule through the block parser).

    Returns one dict per block in order: `index` (1-based), `start` and
    `end` (the 1-based note lines of the opening and the closing fence)
    and `body` (the lines between the fences).  The line numbers of the
    notices and the errors are 1-based inside `body`; the note line of
    one code line is `start + line`."""
    out = []
    nodes, _ = _parse_document(_normalize_text(text))
    for node in nodes:
        if node["type"] != "code" or node.get("indented"):
            continue
        m = _FENCE_OPEN_RE.match(node["lines"][0])
        if not m:
            continue
        info = m.group(2).strip().split()
        if not info or info[0] != "mermaid":
            continue
        body = "\n".join(node["lines"][1:-1])
        out.append({"index": len(out) + 1, "start": node["start"],
                    "end": node["end"], "body": body})
    return out


class _MermaidParse:
    """The mutable state of one mermaid parse."""

    def __init__(self):
        self.node_order = []          # the ids in the order they appear
        self.nodes = {}               # id -> {"lines", "shape"}
        self.edges = []               # {"src", "dst", "style", "arrow",
                                      #  "label"}
        self.notices = []             # {"kind", "line"}
        self.errors = []              # {"word", "line"}
        self.noticed = set()          # (kind, line) already carried
        self.direction = "td"

    def notice(self, kind, line):
        if (kind, line) not in self.noticed:
            self.noticed.add((kind, line))
            self.notices.append({"kind": kind, "line": line})

    def error(self, word, line):
        if not self.errors:
            self.errors.append({"word": word, "line": line})

    def node(self, node_id, lines, shape, line):
        """Define (or redefine) one node; the later explicit definition
        wins, a bare reappearance keeps the old one."""
        if node_id not in self.nodes:
            self.node_order.append(node_id)
            self.nodes[node_id] = {"lines": lines, "shape": shape}
            if len(self.nodes) > MERMAID_LIMIT_NODES:
                self.error("too_large", line)
                return False
        elif lines is not None:
            self.nodes[node_id] = {"lines": lines, "shape": shape}
        return True

    def edge(self, src, dst, style, arrow, label, line):
        if src == dst:
            self.notice("self_loop_skipped", line)
            return True
        if len(self.edges) >= MERMAID_LIMIT_EDGES:
            self.error("too_large", line)
            return False
        self.edges.append({"src": src, "dst": dst, "style": style,
                           "arrow": arrow, "label": label})
        return True


def _mermaid_label_lines(text, st, line):
    """The label lines of one text: `<br>` splits, the other markup
    stays as characters (one `unsupported_label_markup` notice per
    line).  None when the text is over the limit."""
    if len(text) > MERMAID_LIMIT_TEXT:
        st.error("too_large", line)
        return None
    for m in _MERMAID_TAG_RE.finditer(text):
        if _MERMAID_BR_RE.fullmatch(m.group(0)):
            continue
        st.notice("unsupported_label_markup", line)
        break
    if "`" in text:
        st.notice("unsupported_label_markup", line)
    # the split carries the text between the `<br>` forms; the other
    # markup stays as characters
    return _MERMAID_BR_RE.split(text)


def _mermaid_scan_text(s, pos, closer, quoted):
    """Scan one label text to its closer.  Returns (text, end, error):
    the error word is set when the label never closes."""
    n = len(s)
    if quoted:
        end = s.find('"', pos)
        if end == -1:
            return None, n, "unclosed_label"
        return s[pos:end], end + 1, None
    end = s.find(closer, pos)
    if end == -1:
        return None, n, "unclosed_label"
    return s[pos:end], end + len(closer), None


def _mermaid_node_spec(s, pos, st, line):
    """Parse one node specification at `pos`.

    Returns (node_id, end, error).  The shape opens carry the closed
    forms; any other opener is `unsupported_shape` and the node draws
    as a square.  A `bad_node` result only names the defect: the caller
    records it (an id where a link belongs is `bad_edge`)."""
    n = len(s)
    m = _MERMAID_ID_RE.match(s, pos)
    if m is None or m.start() != pos:
        return None, pos, "bad_node"
    node_id = m.group(0)
    pos = m.end()
    if pos >= n or s[pos] not in _MERMAID_OPENER_CHARS:
        # a bare id: the reappearance keeps the existing definition
        if not st.node(node_id, None, None, line):
            return None, pos, "too_large"
        if s.startswith(":::", pos):
            # the inline class assignment rides the style words
            st.notice("unsupported_style", line)
            m2 = re.match(r"[A-Za-z0-9_-]+", s[pos + 3:])
            pos += 3 + (m2.end() if m2 else 0)
        return node_id, pos, None
    ch = s[pos]
    two = s[pos:pos + 2]
    if ch == ">":
        # the arrow shape `>text]` draws as a square
        st.notice("unsupported_shape", line)
        closer, shape, step = "]", "square", 1
    elif two in _MERMAID_UNSUPPORTED_OPENERS:
        st.notice("unsupported_shape", line)
        closer, shape, step = _MERMAID_OPENERS[two], "square", 2
    elif two in ("([", "(("):
        closer = _MERMAID_OPENERS[two]
        shape = "stadium" if two == "([" else "circle"
        step = 2
    else:
        closer = _MERMAID_OPENERS[ch]
        shape = {"[": "square", "(": "round", "{": "diamond"}[ch]
        step = 1
    pos += step
    quoted = pos < n and s[pos] == '"'
    if quoted:
        pos += 1
    text, pos, err = _mermaid_scan_text(s, pos, closer, quoted)
    if err is not None:
        st.error(err, line)
        return None, pos, err
    if quoted:
        if s[pos:pos + len(closer)] != closer:
            st.error("bad_node", line)
            return None, pos, "bad_node"
        pos += len(closer)
    lines = _mermaid_label_lines(text, st, line)
    if lines is None:
        return None, pos, "too_large"
    if not st.node(node_id, lines, shape, line):
        return None, pos, "too_large"
    if s.startswith(":::", pos):
        # the inline class assignment rides the style words
        st.notice("unsupported_style", line)
        m2 = re.match(r"[A-Za-z0-9_-]+", s[pos + 3:])
        pos += 3 + (m2.end() if m2 else 0)
    return node_id, pos, None


_MERMAID_LINK_CHARS = "->=~|"


def _mermaid_link_token(s, pos, st, line):
    """Parse one link form at `pos`.

    Returns (link, end, error) where the link carries `style`, `arrow`
    and `label` (the label lines or None).  The four forms outside the
    subset (`<-->`, `o--o`, `x--x`, `~~~`) draw as the solid arrow and
    carry `unsupported_link_type`."""
    n = len(s)
    if s.startswith("<-->", pos):
        st.notice("unsupported_link_type", line)
        return {"style": "solid", "arrow": True, "label": None}, pos + 4, None
    if s.startswith("o--o", pos) or s.startswith("x--x", pos) or \
            s.startswith("~~~", pos):
        st.notice("unsupported_link_type", line)
        end = pos + (4 if s[pos] in "ox" else 3)
        return {"style": "solid", "arrow": True, "label": None}, end, None
    if s.startswith("-.->", pos):
        return {"style": "dotted", "arrow": True, "label": None}, pos + 4, None
    if s.startswith("-.-", pos):
        return {"style": "dotted", "arrow": False, "label": None}, pos + 3, None
    if s.startswith("-.", pos):
        idx = s.find(".->", pos + 2)
        if idx == -1:
            st.error("bad_edge", line)
            return None, pos, "bad_edge"
        lines = _mermaid_label_lines(s[pos + 2:idx].strip(), st, line)
        if lines is None:
            return None, idx + 3, "too_large"
        return {"style": "dotted", "arrow": True, "label": lines}, \
            idx + 3, None
    m = re.match(r"={2,}>", s[pos:])
    if m:
        return {"style": "thick", "arrow": True, "label": None}, \
            pos + m.end(), None
    if s.startswith("==", pos) and pos + 2 < n and s[pos + 2] not in "=>":
        idx = s.find("==>", pos + 2)
        if idx == -1:
            st.error("bad_edge", line)
            return None, pos, "bad_edge"
        lines = _mermaid_label_lines(s[pos + 2:idx].strip(), st, line)
        if lines is None:
            return None, idx + 3, "too_large"
        return {"style": "thick", "arrow": True, "label": lines}, \
            idx + 3, None
    m = re.match(r"={2,}", s[pos:])
    if m:
        return {"style": "thick", "arrow": False, "label": None}, \
            pos + m.end(), None
    m = re.match(r"-{2,}>", s[pos:])
    if m:
        return {"style": "solid", "arrow": True, "label": None}, \
            pos + m.end(), None
    if s.startswith("--", pos) and pos + 2 < n and s[pos + 2] not in "->":
        idx = s.find("-->", pos + 2)
        if idx == -1:
            st.error("bad_edge", line)
            return None, pos, "bad_edge"
        lines = _mermaid_label_lines(s[pos + 2:idx].strip(), st, line)
        if lines is None:
            return None, idx + 3, "too_large"
        return {"style": "solid", "arrow": True, "label": lines}, \
            idx + 3, None
    m = re.match(r"-{2,}", s[pos:])
    if m:
        return {"style": "solid", "arrow": False, "label": None}, \
            pos + m.end(), None
    st.error("bad_edge", line)
    return None, pos, "bad_edge"


def _mermaid_pipe_label(s, pos, st, line):
    """The `|text|` label after one link token.  Returns (lines, end,
    error)."""
    if pos < len(s) and s[pos] == '"':
        end = s.find('"', pos + 1)
        if end == -1:
            st.error("unclosed_label", line)
            return None, len(s), "unclosed_label"
        text = s[pos + 1:end]
        pos = end + 1
        if pos >= len(s) or s[pos] != "|":
            st.error("unclosed_label", line)
            return None, pos, "unclosed_label"
        pos += 1
        lines = _mermaid_label_lines(text, st, line)
    else:
        end = s.find("|", pos)
        if end == -1:
            st.error("unclosed_label", line)
            return None, len(s), "unclosed_label"
        lines = _mermaid_label_lines(s[pos:end].strip(), st, line)
        pos = end + 1
    if lines is None:
        return None, pos, "too_large"
    return lines, pos, None


def _mermaid_chain(s, pos, st, line):
    """Parse one statement as a chain: node groups joined by links.

    Returns (error, end): the error word or None.  The `&` joins the
    node group on one side of a link, so `A & B --> C & D` carries four
    edges."""
    n = len(s)
    left = None
    link = None
    while True:
        ids = []
        while True:
            while pos < n and s[pos] in " \t":
                pos += 1
            if link is not None and pos >= n:
                st.error("bad_edge", line)
                return "bad_edge", pos
            node_id, pos, err = _mermaid_node_spec(s, pos, st, line)
            if err is not None:
                if err == "bad_node" and pos < n and \
                        s[pos] in _MERMAID_LINK_CHARS:
                    err = "bad_edge"
                st.error(err, line)
                return err, pos
            ids.append(node_id)
            while pos < n and s[pos] in " \t":
                pos += 1
            if pos < n and s[pos] == "&":
                pos += 1
                continue
            break
        if link is not None and left is not None:
            for a in left:
                for b in ids:
                    if not st.edge(a, b, link["style"], link["arrow"],
                                   link["label"], line):
                        return "too_large", pos
        left = ids
        while pos < n and s[pos] in " \t":
            pos += 1
        if pos >= n:
            return None, pos
        link, pos, err = _mermaid_link_token(s, pos, st, line)
        if err is not None:
            return err, pos
        while pos < n and s[pos] in " \t":
            pos += 1
        if pos < n and s[pos] == "|":
            lines, pos, err = _mermaid_pipe_label(s, pos + 1, st, line)
            if err is not None:
                return err, pos
            link = dict(link)
            link["label"] = lines


def _mermaid_statement(stmt, st, line):
    """Parse one statement (the piece between two `;`).  Returns the
    error word or None; the unsupported lines carry their notice and
    ride on."""
    s = stmt.strip()
    if not s:
        return None
    head = s.split(None, 1)[0]
    if head == "end":
        return None
    if head == "subgraph":
        st.notice("unsupported_subgraph", line)
        return None
    if head in ("style", "classDef", "class", "linkStyle"):
        st.notice("unsupported_style", line)
        return None
    if head == "click":
        st.notice("unsupported_click", line)
        return None
    if head == "direction":
        # a direction line only means something inside a subgraph, and
        # the flatten keeps nothing of it
        return None
    err, _pos = _mermaid_chain(s, 0, st, line)
    return err


def _mermaid_split_statements(line):
    """Split one code line on `;` (the `;` inside quotes or a shape
    stays in the text)."""
    parts = []
    buf = []
    depth = 0
    quoted = False
    for ch in line:
        if quoted:
            buf.append(ch)
            if ch == '"':
                quoted = False
            continue
        if ch == '"':
            quoted = True
            buf.append(ch)
            continue
        if ch in "[({":
            depth += 1
        elif ch in "])}":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    parts.append("".join(buf))
    return parts


def _mermaid_parse(text):
    """Parse one mermaid code text under the closed subset.

    Returns the state: `nodes` (id -> {"lines", "shape"}), `node_order`
    (the ids in the order they appear), `edges`, `notices`, `errors`
    (the first fatal error only) and `direction`.  The fatal error stops
    the walk; the notices ride."""
    st = _MermaidParse()
    lines = _normalize_text(text).split("\n")
    started = False
    for idx, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("%%"):
            if line.startswith("%%{"):
                st.notice("unsupported_directive", idx)
            continue
        if not started:
            m = _MERMAID_HEADER_RE.match(line)
            if m is None:
                head = line.split(None, 1)[0]
                if head in MERMAID_DIAGRAM_TYPE_WORDS:
                    st.error("unsupported_diagram_type", idx)
                else:
                    st.error("missing_header", idx)
                return st
            direction = (m.group(2) or "td").lower()
            if direction == "tb":
                direction = "td"
            if direction not in MERMAID_DIRECTIONS:
                st.error("bad_direction", idx)
                return st
            st.direction = direction
            started = True
            continue
        for stmt in _mermaid_split_statements(line):
            err = _mermaid_statement(stmt, st, idx)
            if err is not None:
                return st
    if not started:
        st.error("missing_header", 1)
    return st


def render_mermaid(text, lang="ja", marker_id="arrow"):
    """Render one mermaid code text under the closed subset.

    The flowcharts keep the subset of 0.28.0; since 0.30.0 the state
    diagrams (`stateDiagram`, `stateDiagram-v2`) and the pie charts
    (`pie`) ride their own subsets through the same engine, and since
    0.31.0 the gantt charts (`gantt`) and the ER diagrams (`erDiagram`)
    do too.

    Returns {"svg", "notices", "errors", "nodes", "edges"} for the
    flowcharts and the state diagrams, {"svg", "notices", "errors",
    "series", "points"} for the pie charts, {"svg", "notices", "errors",
    "sections", "tasks"} for the gantt charts and {"svg", "notices",
    "errors", "entities", "relations"} for the ER diagrams: the `svg` is
    None when an error word stopped the render, `notices` and `errors`
    carry the closed words with the 1-based line inside the code, and
    the counts ride the keys of the shape.  `lang` is `ja` or `en` and
    picks the fixed words of the SVG label.  `marker_id` names the arrow
    marker the SVG defines and references (the exports pass the
    per-document number, the standalone SVG keeps the default; the
    gantt and the ER diagrams carry no marker, so the SVG keeps no
    `id`)."""
    if lang not in MERMAID_LANGS:
        raise ValueError("unknown language")
    word, word_line, word_notices = _mermaid_first_word(text)
    if word == "pie":
        return _render_pie(text, lang)
    if word in ("stateDiagram", "stateDiagram-v2"):
        st = _state_parse(text)
        result = {"svg": None, "notices": st.notices,
                  "errors": st.errors, "nodes": len(st.nodes),
                  "edges": len(st.edges)}
        if not st.errors:
            result["svg"] = _state_svg(st, lang, marker_id)
        return result
    if word == "gantt":
        st = _gantt_parse(text)
        result = {"svg": None, "notices": st.notices,
                  "errors": st.errors, "sections": len(st.sections),
                  "tasks": len(st.tasks)}
        if not st.errors:
            result["svg"] = _gantt_svg(st, lang)
        return result
    if word == "erDiagram":
        st = _er_parse(text)
        result = {"svg": None, "notices": st.notices,
                  "errors": st.errors, "entities": len(st.nodes),
                  "relations": len(st.edges)}
        if not st.errors:
            result["svg"] = _er_svg(st, lang, marker_id)
        return result
    if word not in ("flowchart", "graph"):
        reason = ("unsupported_diagram_type"
                  if word in MERMAID_DIAGRAM_TYPE_WORDS else "missing_header")
        return {"svg": None, "notices": word_notices,
                "errors": [{"word": reason, "line": word_line}],
                "nodes": 0, "edges": 0}
    st = _mermaid_parse(text)
    result = {"svg": None, "notices": st.notices, "errors": st.errors,
              "nodes": len(st.nodes), "edges": len(st.edges)}
    if st.errors:
        return result
    result["svg"] = _mermaid_svg(st, lang, marker_id)
    return result


def _mermaid_back_edges(st):
    """The edges the layering runs against: the depth-first back edges.

    The walk starts at the nodes without an incoming edge (in the order
    they appear) and then visits every unvisited node in that order; an
    edge that runs back into the current walk is a back edge, and the
    layering runs it the other way (the SVG still draws the original
    direction)."""
    outgoing = {nid: [] for nid in st.node_order}
    for i, edge in enumerate(st.edges):
        outgoing[edge["src"]].append(i)
    color = {}
    back = set()

    def walk(nid):
        color[nid] = 1
        for i in outgoing[nid]:
            dst = st.edges[i]["dst"]
            state = color.get(dst)
            if state == 1:
                back.add(i)
            elif state is None:
                walk(dst)
        color[nid] = 2

    roots = [nid for nid in st.node_order
             if not any(e["dst"] == nid for e in st.edges)]
    for nid in roots + [nid for nid in st.node_order if nid not in color]:
        if nid not in color:
            walk(nid)
    return back


def _mermaid_layers(st, back):
    """The layer of every node: the sources sit in layer 0 and a node
    sits one under the deepest of its incoming non-back edges."""
    preds = {nid: [] for nid in st.node_order}
    for i, edge in enumerate(st.edges):
        if i not in back:
            preds[edge["dst"]].append(edge["src"])
    memo = {}

    def lay(nid):
        if nid not in memo:
            best = 0
            for src in preds[nid]:
                best = max(best, lay(src) + 1)
            memo[nid] = best
        return memo[nid]

    for nid in st.node_order:
        lay(nid)
    return memo


def _mermaid_order(st, back, layer, max_layer):
    """The order of the nodes inside one layer: the appearance order is
    the starting value, and four round trips of the top-down and the
    bottom-up barycenter method reorder it (ties stay in the appearance
    order)."""
    from fractions import Fraction
    appearance = {nid: i for i, nid in enumerate(st.node_order)}
    rows = [[nid for nid in st.node_order if layer[nid] == l]
            for l in range(max_layer + 1)]
    neighbours = {nid: [] for nid in st.node_order}
    for i, edge in enumerate(st.edges):
        neighbours[edge["src"]].append(edge["dst"])
        neighbours[edge["dst"]].append(edge["src"])

    def sweep(rows, order, offset):
        """One pass over the layers in `order`, ordering every layer
        against the positions of its neighbours in the layer `offset`
        steps away."""
        for l in order:
            positions = {nid: i for i, nid in enumerate(rows[l + offset])}
            keyed = []
            for i, nid in enumerate(rows[l]):
                spots = [positions[n] for n in neighbours[nid]
                         if n in positions]
                if spots:
                    bary = Fraction(sum(spots), len(spots))
                else:
                    bary = Fraction(i)
                keyed.append((bary, appearance[nid], nid))
            keyed.sort()
            rows[l] = [nid for _b, _a, nid in keyed]
        return rows

    for _round in range(4):
        rows = sweep(rows, range(1, max_layer + 1), -1)
        rows = sweep(rows, range(max_layer - 1, -1, -1), 1)
    return rows


def _mermaid_free_channels(boxes, extent):
    """The centers of the horizontal gaps the boxes of one layer leave
    free (inside the layer, left of the first box and right of the
    last)."""
    spans = sorted((b[0], b[0] + b[2]) for b in boxes)
    spots = []
    if not spans:
        return [extent / 2.0]
    if spans[0][0] > 0:
        spots.append(spans[0][0] / 2.0)
    for prev, nxt in zip(spans, spans[1:]):
        spots.append((prev[1] + nxt[0]) / 2.0)
    if spans[-1][1] < extent:
        spots.append((spans[-1][1] + extent) / 2.0)
    return spots


def _mermaid_route(edge, boxes_by_id, layer_of, band_bottom, mid, rows,
                   extent):
    """The polyline of one edge in the TD space (before the transform).

    Adjacent layers run through the gap between the two bands; the
    layers farther apart cross every band between at a free channel, so
    no run goes over a box.  An edge inside one layer runs through the
    gap under the band (under the last band the canvas grows).  A band
    one full-width box carries leaves no channel free; the run then
    takes the straight line between the two centers (0.30.0: the case
    raised before)."""
    src = boxes_by_id[edge["src"]]
    dst = boxes_by_id[edge["dst"]]
    ls = layer_of[src[4]]
    ld = layer_of[dst[4]]
    scx = src[0] + src[2] / 2.0
    dcx = dst[0] + dst[2] / 2.0
    if ls == ld:
        run_y = band_bottom[ls] + MERMAID_LAYER_GAP / 2.0
        return [(scx, src[1] + src[3]), (scx, run_y),
                (dcx, run_y), (dcx, dst[1] + dst[3])], run_y
    if ld > ls:
        points = [(scx, src[1] + src[3]), (scx, mid[ls])]
        for b in range(ls + 1, ld):
            spots = _mermaid_free_channels(
                [boxes_by_id[nid] for nid in rows[b]], extent)
            want = (scx + dcx) / 2.0
            if spots:
                chan = min(spots, key=lambda c: (abs(c - want), c))
            else:
                chan = want
            points.append((chan, mid[b - 1]))
            points.append((chan, mid[b]))
        points.append((dcx, mid[ld - 1]))
        points.append((dcx, dst[1]))
        return points, None
    points = [(scx, src[1]), (scx, mid[ls - 1])]
    for b in range(ls - 1, ld, -1):
        spots = _mermaid_free_channels(
            [boxes_by_id[nid] for nid in rows[b]], extent)
        want = (scx + dcx) / 2.0
        if spots:
            chan = min(spots, key=lambda c: (abs(c - want), c))
        else:
            chan = want
        points.append((chan, mid[b]))
        points.append((chan, mid[b - 1]))
    points.append((dcx, mid[ld]))
    points.append((dcx, dst[1] + dst[3]))
    return points, None


def _mermaid_layout(st, swap):
    """The abstract layout of one parsed diagram: the `within` axis
    carries the boxes of one layer and the `layer` axis carries the
    layers (the TD space).  With `swap` (the `lr` and the `rl`) the
    box extents ride the other way: the layer axis then carries the
    text width.

    Returns (boxes_by_id, layer_of, rows, band_bottom, mid,
    extent_within, extent_layer, points, grow) where the boxes carry
    (within, layer, du, dv, node_id) and `points` carries the edge
    polylines in the edge order."""
    back = _mermaid_back_edges(st)
    layer = _mermaid_layers(st, back)
    max_layer = max(layer.values()) if layer else 0
    rows = _mermaid_order(st, back, layer, max_layer)
    boxes_by_id = {}
    for nid in st.node_order:
        spec = st.nodes[nid]
        lines = spec["lines"] if spec["lines"] is not None else [nid]
        shape = spec["shape"] or "square"
        if spec.get("fixed"):
            # the fixed size of one state diagram circle (the width
            # table never measures it)
            du, dv = float(spec["fixed"][0]), float(spec["fixed"][1])
            if swap:
                du, dv = dv, du
        else:
            width = _mermaid_text_width(lines) + 2 * MERMAID_BOX_PAD_X
            height = len(lines) * MERMAID_TEXT_LINE + 2 * MERMAID_BOX_PAD_Y
            if swap:
                du, dv = float(height), float(width)
            else:
                du, dv = float(width), float(height)
        boxes_by_id[nid] = [0.0, 0.0, du, dv, nid, lines, shape]
    layer_of = {}
    band_h = []
    for l in range(max_layer + 1):
        # 0.30.0: a diagram without any node has no band height (the
        # empty canvas draws instead of raising)
        band_h.append(max(boxes_by_id[nid][3] for nid in rows[l])
                      if rows[l] else 0.0)
        for nid in rows[l]:
            layer_of[nid] = l
    band_top = []
    band_bottom = []
    v = 0.0
    for l in range(max_layer + 1):
        band_top.append(v)
        band_bottom.append(v + band_h[l])
        v = band_bottom[l] + MERMAID_LAYER_GAP
    extent_layer = band_bottom[-1] if band_bottom else 0.0
    mid = {}
    for l in range(max_layer):
        mid[l] = band_bottom[l] + MERMAID_LAYER_GAP / 2.0
    for l in range(max_layer + 1):
        u = 0.0
        for nid in rows[l]:
            box = boxes_by_id[nid]
            box[0] = u
            box[1] = band_top[l] + (band_h[l] - box[3]) / 2.0
            u += box[2] + MERMAID_NODE_GAP
    extent_within = 0.0
    for l in range(max_layer + 1):
        width = sum(boxes_by_id[nid][2] for nid in rows[l]) \
            + MERMAID_NODE_GAP * max(0, len(rows[l]) - 1)
        extent_within = max(extent_within, width)
    points = []
    grow = 0.0
    for edge in st.edges:
        run, run_y = _mermaid_route(edge, boxes_by_id, layer_of,
                                    band_bottom, mid, rows, extent_within)
        points.append(run)
        if run_y is not None:
            grow = max(grow, run_y + MERMAID_LAYER_GAP / 2.0 - extent_layer)
    return (boxes_by_id, layer_of, rows, band_bottom, mid, extent_within,
            extent_layer, points, grow)


def _mermaid_transform(direction, boxes, points, extent_within,
                       extent_layer):
    """The abstract layout in the direction of the diagram: `lr` swaps
    the axes, `rl` swaps them and mirrors, `bt` mirrors vertically
    (`td` and `tb` keep the layout).  The box stays a text box in every
    direction (the width of the label keeps its side).

    Returns (boxes, points, canvas_w, canvas_h)."""
    if direction in ("td", "tb"):
        return boxes, points, extent_within, extent_layer
    if direction == "bt":
        moved = [list(box) for box in boxes]
        for box in moved:
            box[1] = extent_layer - box[1] - box[3]
        turned = [[(p[0], extent_layer - p[1]) for p in run]
                  for run in points]
        return moved, turned, extent_within, extent_layer
    moved = []
    for box in boxes:
        # the layer axis rides x, the within axis rides y; the box keeps
        # the label width on the screen width
        x, y, w, h = box[1], box[0], box[3], box[2]
        if direction == "rl":
            x = extent_layer - x - w
        moved.append([x, y, w, h] + list(box[4:]))
    turned = []
    for run in points:
        row = []
        for p in run:
            x, y = p[1], p[0]
            if direction == "rl":
                x = extent_layer - x
            row.append((x, y))
        turned.append(row)
    return moved, turned, extent_layer, extent_within


def _m1(x):
    """One coordinate as the fixed one-decimal text (never exponential)."""
    x = float(x)
    if x == 0:
        x = 0.0
    return "%.1f" % x


def _mermaid_polyline_mid(points):
    """The point at half of the total length of one polyline."""
    lengths = []
    total = 0.0
    for a, b in zip(points, points[1:]):
        run = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        lengths.append(run)
        total += run
    want = total / 2.0
    for (a, b), run in zip(zip(points, points[1:]), lengths):
        if run <= 0:
            continue
        if want <= run:
            t = want / run
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        want -= run
    return points[-1]


def _mermaid_node_shape(box):
    """The SVG element of one node box (the `unsupported_shape` forms
    ride as squares)."""
    x, y, w, h = box[0], box[1], box[2], box[3]
    cx = x + w / 2.0
    cy = y + h / 2.0
    shape = box[6]
    if shape == "diamond":
        points = "%s,%s %s,%s %s,%s %s,%s" % (
            _m1(cx), _m1(y), _m1(x + w), _m1(cy), _m1(cx), _m1(y + h),
            _m1(x), _m1(cy))
        return ('<polygon points="%s" fill="none" '
                'stroke="currentColor"/>' % points)
    if shape == "circle":
        radius = max(w, h) / 2.0
        return ('<circle cx="%s" cy="%s" r="%s" '
                'fill="none" stroke="currentColor"/>'
                % (_m1(cx), _m1(cy), _m1(radius)))
    extra = ""
    if shape == "round":
        extra = ' rx="%s" ry="%s"' % (_m1(12.0), _m1(12.0))
    elif shape == "stadium":
        extra = ' rx="%s" ry="%s"' % (_m1(h / 2.0), _m1(h / 2.0))
    return ('<rect x="%s" y="%s" width="%s" height="%s"%s '
            'fill="none" stroke="currentColor"/>'
            % (_m1(x), _m1(y), _m1(w), _m1(h), extra))


def _mermaid_text_element(lines, cx, cy, cls=None):
    """One `<text>` element with one `<tspan>` per label line."""
    count = len(lines)
    first_y = cy - (count - 1) * MERMAID_TEXT_LINE / 2.0 + 5.0
    opened = "<text"
    if cls:
        opened += ' class="%s"' % cls
    opened += (' x="%s" y="%s" text-anchor="middle" fill="currentColor" '
               'font-size="14">' % (_m1(cx), _m1(first_y)))
    if count == 1:
        return opened + _html_escape(lines[0]) + "</text>"
    spans = ['<tspan x="%s">%s</tspan>' % (_m1(cx), _html_escape(lines[0]))]
    for line in lines[1:]:
        spans.append('<tspan x="%s" dy="%s">%s</tspan>'
                     % (_m1(cx), _m1(float(MERMAID_TEXT_LINE)),
                        _html_escape(line)))
    return opened + "".join(spans) + "</text>"


def _mermaid_svg(st, lang, marker_id="arrow"):
    """The deterministic SVG of one parsed diagram (the classes stay
    fixed: `node`, `edge`, `edge-label`; the colors ride `currentColor`
    and the coordinates carry one decimal)."""
    layout = _mermaid_layout(st, st.direction in ("lr", "rl"))
    (boxes_by_id, _layer_of, _rows, _band_bottom, _mid, extent_within,
     extent_layer, points, grow) = layout
    extent_layer = extent_layer + grow
    boxes, points, canvas_w, canvas_h = _mermaid_transform(
        st.direction, [boxes_by_id[nid] for nid in st.node_order],
        points, extent_within, extent_layer)
    canvas_w = canvas_w + 2 * MERMAID_CANVAS_MARGIN
    canvas_h = canvas_h + 2 * MERMAID_CANVAS_MARGIN
    for box in boxes:
        box[0] = box[0] + MERMAID_CANVAS_MARGIN
        box[1] = box[1] + MERMAID_CANVAS_MARGIN
    points = [[(p[0] + MERMAID_CANVAS_MARGIN, p[1] + MERMAID_CANVAS_MARGIN)
               for p in run] for run in points]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" '
           'viewBox="0.0 0.0 %s %s" width="%s" height="%s" role="img" '
           'aria-label="%s">'
           % (_m1(canvas_w), _m1(canvas_h), _m1(canvas_w), _m1(canvas_h),
              _html_escape(MERMAID_WORDS["aria"][lang]
                           % (len(st.nodes), len(st.edges)),
                           with_quote=True))]
    out.append("<defs>")
    out.append('<marker id="%s" viewBox="0.0 0.0 8.0 8.0" refX="8.0" '
               'refY="4.0" markerWidth="8.0" markerHeight="8.0" '
               'orient="auto">'
               '<path d="M0.0 0.0 L8.0 4.0 L0.0 8.0 Z" '
               'fill="currentColor"/></marker>'
               % _html_escape(marker_id, with_quote=True))
    out.append("</defs>")
    for edge, run in zip(st.edges, points):
        d = "M%s %s" % (_m1(run[0][0]), _m1(run[0][1]))
        for p in run[1:]:
            d += " L%s %s" % (_m1(p[0]), _m1(p[1]))
        attrs = ['<path class="edge" d="%s" fill="none" '
                 'stroke="currentColor"' % d]
        if edge["style"] == "thick":
            attrs.append(' stroke-width="2"')
        if edge["style"] == "dotted":
            attrs.append(' stroke-dasharray="4 3"')
        if edge["arrow"]:
            attrs.append(' marker-end="url(#%s)"'
                         % _html_escape(marker_id, with_quote=True))
        out.append("".join(attrs) + "/>")
        if edge["label"]:
            mid = _mermaid_polyline_mid(run)
            out.append(_mermaid_text_element(edge["label"], mid[0],
                                             mid[1] + 5.0, "edge-label"))
    for box in boxes:
        cx = box[0] + box[2] / 2.0
        cy = box[1] + box[3] / 2.0
        out.append('<g class="node">')
        out.append(_mermaid_node_shape(box))
        lines = box[5] if box[5] else [box[4]]
        out.append(_mermaid_text_element(lines, cx, cy))
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _fence_info_word(first_line):
    """The first word of the fence opening line (the language), or the
    empty text."""
    m = _FENCE_OPEN_RE.match(first_line)
    if not m:
        return ""
    info = m.group(2).strip().split()
    return info[0] if info else ""


def _diagram_figure(node, lang, marker_id="arrow"):
    """One ` ```mermaid ` or ` ```chart ` fence as the `<figure
    class="diagram">` that carries the inline SVG (and, with notices,
    the one fixed line under it).  The fence word picks the renderer
    (the state diagrams and the pie charts ride the mermaid word).
    Returns None when an error word stops the render, so the caller
    keeps the plain code form."""
    word = _fence_info_word(node["lines"][0]) if node["lines"] else ""
    inner = node["lines"][1:-1] if len(node["lines"]) >= 2 else []
    if word == "chart":
        result = render_chart("\n".join(inner),
                              "en" if lang == "en" else "ja")
    else:
        result = render_mermaid("\n".join(inner),
                                "en" if lang == "en" else "ja", marker_id)
    if result["errors"]:
        return None
    figure = ['<figure class="diagram">', result["svg"].rstrip("\n")]
    if result["notices"]:
        count = len({n["line"] for n in result["notices"]})
        figure.append('<p class="diagram-note">%s</p>' % _html_escape(
            MERMAID_WORDS["note"]["en" if lang == "en" else "ja"] % count))
    figure.append("</figure>")
    return "\n".join(figure)


# ------------------------------------ 0.30.0: the chart fence, the state
# diagrams and the pie charts of the mermaid fence

CHART_TYPES = ("bar", "line", "pie")
CHART_ERROR_WORDS = ("missing_type", "bad_type", "missing_labels",
                     "missing_values", "length_mismatch", "bad_number",
                     "bad_value", "bad_line", "unclosed_list",
                     "mixed_values_and_series", "too_large")
CHART_NOTICE_WORDS = ("unsupported_key", "duplicate_key")
CHART_FINDING_KINDS = ("chart_syntax_error", "chart_unsupported")
CHART_LIMIT_LABELS = 24      # the labels of one chart
CHART_LIMIT_SERIES = 6       # the series of one bar or line chart
CHART_LIMIT_SLICES = 12      # the elements of one pie chart
CHART_LIMIT_TEXT = 60        # one label, title, unit or series name
CHART_PLOT_HEIGHT = 200.0    # the fixed height of the bar and line plots
CHART_ROW = 20.0             # one title, unit, legend or label line
CHART_RADIUS = 80.0          # the radius of one pie
CHART_LEGEND_GAP = 16.0      # the room between the pie and its legend
CHART_COLORS = ("#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7",
                "#56B4E9", "#F0E442", "#999999")
CHART_POINT_SHAPES = ("circle", "square", "triangle", "diamond", "plus",
                      "cross")
CHART_LANGS = ("ja", "en")
# the fixed human words (the `--lang` vocabulary, closed; the note line
# of the figure shares the mermaid word)
CHART_WORDS = {
    "aria-bar": {"ja": "棒グラフ", "en": "bar chart"},
    "aria-line": {"ja": "折れ線グラフ", "en": "line chart"},
    "aria-pie": {"ja": "円グラフ", "en": "pie chart"},
}

_CHART_NUMBER_RE = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")


def _chart_color(index):
    """The color of one series or slice: the fixed eight cycle from the
    first again after the eighth."""
    return CHART_COLORS[index % len(CHART_COLORS)]


def _chart_aria(kind, title, lang):
    """The fixed `aria-label` text: the chart word, then the title."""
    word = CHART_WORDS["aria-" + kind][lang]
    return word + " " + title if title else word


def _chart_number(value):
    """One value as the fixed decimal text (never exponential, the
    trailing zeros stripped)."""
    text = ("%.6f" % float(value)).rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _chart_percent(value, total):
    """One share as the fixed one-decimal percentage text (the half-up
    rounding of the exact fraction, so the parts may not sum to
    100.0)."""
    tenths = (value * 2000 + total) // (2 * total)
    return "%d.%d" % (tenths // 10, tenths % 10)


def _chart_tick_step(want):
    """The smallest 1, 2 or 5 times a power of ten that covers `want`,
    with the decimals its tick texts need."""
    if want <= 0:
        return 1.0, 0
    scaled = want
    e = 0
    while scaled >= 10.0:
        scaled /= 10.0
        e += 1
    while scaled < 1.0:
        scaled *= 10.0
        e -= 1
    for m in (1, 2, 5, 10):
        if m >= scaled - scaled * 1e-9:
            return (m * 10.0 ** e,
                    max(0, -e - 1) if m == 10 else max(0, -e))
    return 10.0 ** (e + 1), max(0, -e - 1)


def _chart_text(text, x, y, cls, anchor="middle"):
    """One `<text>` element of a chart (the fixed font size, the fixed
    class, `currentColor`)."""
    return ('<text class="%s" x="%s" y="%s" text-anchor="%s" '
            'fill="currentColor" font-size="14">%s</text>'
            % (cls, _m1(x), _m1(y), anchor, _html_escape(text)))


def _chart_split_items(text):
    """The items of one list body: the commas that no quote carries
    split them.  Returns the (form, text) pairs — the form is `q` for a
    quoted item and `r` for the plain text — or (None, error) with the
    closed word `unclosed_list` (a quote never closes) or `bad_line`
    (characters an item does not close with)."""
    items = []
    pos = 0
    n = len(text)
    while pos < n:
        if text[pos] == '"':
            end = text.find('"', pos + 1)
            if end == -1:
                return None, "unclosed_list"
            items.append(("q", text[pos + 1:end]))
            pos = end + 1
            if pos >= n:
                break
            if text[pos] != ",":
                return None, "bad_line"
            pos += 1
            continue
        comma = text.find(",", pos)
        chunk = text[pos:] if comma == -1 else text[pos:comma]
        if '"' in chunk:
            return None, "bad_line"
        items.append(("r", chunk.strip()))
        if comma == -1:
            break
        pos = comma + 1
    return items, None


def _chart_scalar_text(rest):
    """One scalar value: the quoted form or the plain text.  Returns
    (text, error) with the closed word `bad_line` when a quote never
    closes or a plain text carries one."""
    if rest.startswith('"'):
        if len(rest) < 2 or not rest.endswith('"'):
            return None, "bad_line"
        return rest[1:-1], None
    if '"' in rest:
        return None, "bad_line"
    return rest, None


class _ChartParse:
    """The mutable state of one chart parse (the pie parse shares it)."""

    def __init__(self):
        self.kind = None
        self.title = ""
        self.unit = ""
        self.labels = None           # the label texts
        self.values = None           # the exact Fractions of one series
        self.series = []             # the (name, Fractions, line) triples
        self.series_open = False
        self.seen = set()
        self.type_line = 1
        self.labels_line = 1
        self.values_line = 1
        self.notices = []            # {"kind", "line"}
        self.errors = []             # the first fatal error only
        self.noticed = set()

    def notice(self, kind, line):
        if (kind, line) not in self.noticed:
            self.noticed.add((kind, line))
            self.notices.append({"kind": kind, "line": line})

    def error(self, word, line):
        if not self.errors:
            self.errors.append({"word": word, "line": line})


def _chart_series_entry(st, inner, idx):
    """One `- name: [values]` line of the `series` block (the list form
    only; a quoted name may carry the commas)."""
    if not st.series_open:
        st.error("bad_line", idx)
        return
    name, colon, rest = inner.partition(":")
    if not colon:
        st.error("bad_line", idx)
        return
    text, err = _chart_scalar_text(name.strip())
    if err is not None or not text:
        st.error("bad_line", idx)
        return
    if len(text) > CHART_LIMIT_TEXT:
        st.error("too_large", idx)
        return
    rest = rest.strip()
    if rest.startswith("["):
        if not rest.endswith("]"):
            st.error("unclosed_list", idx)
            return
        body = rest[1:-1]
    else:
        st.error("bad_line", idx)
        return
    items, err = _chart_split_items(body)
    if err is not None:
        st.error(err, idx)
        return
    numbers = []
    for form, item in items:
        if form != "r" or not _CHART_NUMBER_RE.fullmatch(item):
            st.error("bad_number", idx)
            return
        numbers.append(Fraction(item))
    if st.values is not None:
        st.error("mixed_values_and_series", idx)
        return
    st.series.append((text, numbers, idx))
    if len(st.series) > CHART_LIMIT_SERIES:
        st.error("too_large", idx)


def _chart_parse(text):
    """Parse one ` ```chart ` code text under the closed notation.

    Returns the state: the kind, the title, the unit, the labels, the
    one value list or the series triples, the notices and the first
    fatal error.  The walk stops at the first fatal error; a noticed
    line rides with its notice and stays out of the drawing (the later
    line of one key wins).  The checks that need the whole block (the
    type may ride the last line) run after the walk in this order:
    `missing_type`, `missing_labels`, `missing_values`, the pie size
    and value words, `length_mismatch`."""
    st = _ChartParse()
    lines = _normalize_text(text).split("\n")
    for idx, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("-"):
            _chart_series_entry(st, line[1:].strip(), idx)
            if st.errors:
                return st
            continue
        key, colon, rest = line.partition(":")
        if not colon:
            st.error("bad_line", idx)
            return st
        key = key.strip()
        rest = rest.strip()
        st.series_open = False
        if key not in ("type", "title", "unit", "labels", "values",
                       "series"):
            st.notice("unsupported_key", idx)
            continue
        duplicate = key in st.seen
        st.seen.add(key)
        if duplicate:
            st.notice("duplicate_key", idx)
        if key == "type":
            if rest not in CHART_TYPES:
                st.error("bad_type", idx)
                return st
            st.kind = rest
            st.type_line = idx
        elif key in ("title", "unit"):
            text, err = _chart_scalar_text(rest)
            if err is not None:
                st.error("bad_line", idx)
                return st
            if len(text) > CHART_LIMIT_TEXT:
                st.error("too_large", idx)
                return st
            if key == "title":
                st.title = text
            else:
                st.unit = text
        elif key == "labels":
            if rest.startswith("["):
                if not rest.endswith("]"):
                    st.error("unclosed_list", idx)
                    return st
                body = rest[1:-1]
            else:
                st.error("bad_line", idx)
                return st
            items, err = _chart_split_items(body)
            if err is not None:
                st.error(err, idx)
                return st
            labels = [text for _form, text in items]
            if len(labels) > CHART_LIMIT_LABELS:
                st.error("too_large", idx)
                return st
            for text in labels:
                if len(text) > CHART_LIMIT_TEXT:
                    st.error("too_large", idx)
                    return st
            st.labels = labels
            st.labels_line = idx
        elif key == "values":
            if st.series:
                st.error("mixed_values_and_series", idx)
                return st
            if rest.startswith("["):
                if not rest.endswith("]"):
                    st.error("unclosed_list", idx)
                    return st
                body = rest[1:-1]
            else:
                st.error("bad_line", idx)
                return st
            items, err = _chart_split_items(body)
            if err is not None:
                st.error(err, idx)
                return st
            numbers = []
            for form, item in items:
                if form != "r" or not _CHART_NUMBER_RE.fullmatch(item):
                    st.error("bad_number", idx)
                    return st
                numbers.append(Fraction(item))
            st.values = numbers
            st.values_line = idx
        else:  # series
            if rest:
                st.error("bad_line", idx)
                return st
            st.series_open = True
            if duplicate:
                st.series = []
    if st.errors:
        return st
    if st.kind is None:
        st.error("missing_type", 1)
        return st
    if st.labels is None:
        st.error("missing_labels", st.type_line)
        return st
    if st.values is None and not st.series:
        st.error("missing_values", st.type_line)
        return st
    if st.kind == "pie":
        if st.series:
            st.error("missing_values", st.type_line)
            return st
        if len(st.labels) > CHART_LIMIT_SLICES:
            st.error("too_large", st.labels_line)
            return st
        if any(v < 0 for v in st.values):
            st.error("bad_value", st.values_line)
            return st
        if sum(st.values) == 0:
            st.error("bad_value", st.values_line)
            return st
    if st.values is not None and len(st.values) != len(st.labels):
        st.error("length_mismatch", st.values_line)
        return st
    for _name, numbers, line in st.series:
        if len(numbers) != len(st.labels):
            st.error("length_mismatch", line)
            return st
    return st


def find_chart_blocks(text):
    """The ` ```chart ` fenced blocks of one note (the `~~~chart`
    fences ride the same rule through the block parser).

    Returns one dict per block in order: `index` (1-based), `start` and
    `end` (the 1-based note lines of the opening and the closing fence)
    and `body` (the lines between the fences).  The line numbers of the
    notices and the errors are 1-based inside `body`; the note line of
    one code line is `start + line`."""
    out = []
    nodes, _ = _parse_document(_normalize_text(text))
    for node in nodes:
        if node["type"] != "code" or node.get("indented"):
            continue
        m = _FENCE_OPEN_RE.match(node["lines"][0])
        if not m:
            continue
        info = m.group(2).strip().split()
        if not info or info[0] != "chart":
            continue
        body = "\n".join(node["lines"][1:-1])
        out.append({"index": len(out) + 1, "start": node["start"],
                    "end": node["end"], "body": body})
    return out


def _chart_axes(series_lists):
    """The tick plan of one bar or line chart: the bottom is the
    smallest value or zero, the top the largest value or zero (one when
    every value is zero), the step the smallest 1, 2 or 5 times a power
    of ten that covers one fifth of the span, and the axis range runs
    to the step multiples around it.  Returns the axis bottom and top,
    the step and the decimals of the tick texts."""
    floats = [float(v) for nums in series_lists for v in nums]
    bottom = min([0.0] + floats)
    top = max([0.0] + floats)
    if top == bottom:
        top = bottom + 1.0
    step, decimals = _chart_tick_step((top - bottom) / 5.0)
    axis_bottom = floor(bottom / step + 1e-9) * step
    axis_top = ceil(top / step - 1e-9) * step
    return axis_bottom, axis_top, step, decimals


def _chart_y(value, axis_top, axis_bottom):
    """The distance of one value from the plot top (the plot height
    carries the whole axis range)."""
    return CHART_PLOT_HEIGHT * (axis_top - value) / (axis_top - axis_bottom)


def _chart_ticks(axis_bottom, axis_top, step, decimals):
    """The tick values and their fixed texts from one axis range."""
    count = int(round((axis_top - axis_bottom) / step)) + 1
    out = []
    for i in range(count):
        value = round(axis_bottom + i * step, 12)
        out.append((value, "%.*f" % (decimals, value)))
    return out


def _chart_point_marker(shape, cx, cy, color):
    """One point of a line series (the shape varies with the series, so
    the colors never ride alone)."""
    if shape == "circle":
        return ('<circle class="chart-point" cx="%s" cy="%s" r="3.0" '
                'fill="%s"/>' % (_m1(cx), _m1(cy), color))
    if shape == "square":
        return ('<rect class="chart-point" x="%s" y="%s" width="6.0" '
                'height="6.0" fill="%s"/>'
                % (_m1(cx - 3.0), _m1(cy - 3.0), color))
    if shape == "triangle":
        return ('<polygon class="chart-point" points="%s,%s %s,%s %s,%s" '
                'fill="%s"/>'
                % (_m1(cx), _m1(cy - 3.5), _m1(cx + 3.5), _m1(cy + 2.5),
                   _m1(cx - 3.5), _m1(cy + 2.5), color))
    if shape == "diamond":
        return ('<polygon class="chart-point" points="%s,%s %s,%s %s,%s '
                '%s,%s" fill="%s"/>'
                % (_m1(cx), _m1(cy - 4.0), _m1(cx + 3.0), _m1(cy),
                   _m1(cx), _m1(cy + 4.0), _m1(cx - 3.0), _m1(cy), color))
    if shape == "plus":
        return ('<path class="chart-point" d="M%s %s L%s %s M%s %s L%s %s" '
                'stroke="%s" stroke-width="2.0" fill="none"/>'
                % (_m1(cx - 3.0), _m1(cy), _m1(cx + 3.0), _m1(cy),
                   _m1(cx), _m1(cy - 3.0), _m1(cx), _m1(cy + 3.0), color))
    return ('<path class="chart-point" d="M%s %s L%s %s M%s %s L%s %s" '
            'stroke="%s" stroke-width="2.0" fill="none"/>'
            % (_m1(cx - 2.5), _m1(cy - 2.5), _m1(cx + 2.5), _m1(cy + 2.5),
               _m1(cx - 2.5), _m1(cy + 2.5), _m1(cx + 2.5), _m1(cy - 2.5),
               color))


def _chart_legend_rows(series, plot_w):
    """The legend rows of a multi-series line: the entries ride left to
    right and wrap at the plot width.  One entry is (x, series index,
    name)."""
    rows = []
    row = []
    x = 0.0
    for i, (name, _nums, _line) in enumerate(series):
        width = 10.0 + 4.0 + _mermaid_text_width([name])
        if row and x + width > plot_w:
            rows.append(row)
            row = []
            x = 0.0
        row.append((x, i, name))
        x += width + 12.0
    if row:
        rows.append(row)
    return rows


def _chart_xy_svg(st, lang):
    """The deterministic SVG of one bar or line chart (the fixed width
    table, the fixed classes, the color cycle of eight, the one-decimal
    coordinates, `currentColor` on the axes, the grid, the texts and
    the pie borders)."""
    series = st.series if st.series else [("", st.values, 0)]
    multi = len(series) >= 2
    axis_bottom, axis_top, step, decimals = _chart_axes(
        [nums for _n, nums, _l in series])
    ticks = _chart_ticks(axis_bottom, axis_top, step, decimals)
    left = max(_mermaid_text_width([t]) for _v, t in ticks) + 8.0
    label_w = max((_mermaid_text_width([label]) for label in st.labels),
                  default=0)
    item_w = max(56.0, label_w + 8.0)
    plot_w = item_w * len(st.labels)
    margin = MERMAID_CANVAS_MARGIN
    plot_left = margin + left
    legend_rows = (_chart_legend_rows(series, plot_w)
                   if st.kind == "line" and multi else [])
    legend_extent = 0.0
    for row in legend_rows:
        x, i, name = row[-1]
        legend_extent = max(legend_extent,
                            x + 10.0 + 4.0 + _mermaid_text_width([name]))
    content_w = max(plot_w, legend_extent)
    canvas_w = margin + left + content_w + margin
    y = float(margin)
    title_top = None
    unit_top = None
    if st.title:
        title_top = y
        y += CHART_ROW
    if st.unit:
        unit_top = y
        y += CHART_ROW
    legend_top = y
    y += CHART_ROW * len(legend_rows)
    plot_top = y
    plot_bottom = plot_top + CHART_PLOT_HEIGHT
    zero_abs = plot_top + _chart_y(0.0, axis_top, axis_bottom)
    label_top = plot_bottom
    canvas_h = label_top + CHART_ROW + margin
    parts = []
    for value, _text in ticks:
        ty = plot_top + _chart_y(value, axis_top, axis_bottom)
        parts.append('<line class="chart-grid" x1="%s" y1="%s" x2="%s" '
                     'y2="%s" stroke="currentColor"/>'
                     % (_m1(plot_left), _m1(ty), _m1(plot_left + plot_w),
                        _m1(ty)))
    parts.append('<line class="chart-axis" x1="%s" y1="%s" x2="%s" '
                 'y2="%s" stroke="currentColor"/>'
                 % (_m1(plot_left), _m1(plot_top), _m1(plot_left),
                    _m1(plot_bottom)))
    values_text = []
    if st.kind == "bar":
        group_w = item_w * 0.8
        bar_w = group_w / len(series) if multi else item_w * 0.6
        for j, (_name, nums, _line) in enumerate(series):
            color = _chart_color(j)
            for i, v in enumerate(nums):
                yv = plot_top + _chart_y(float(v), axis_top, axis_bottom)
                top_y = min(yv, zero_abs)
                height = abs(yv - zero_abs)
                if multi:
                    bx = plot_left + i * item_w + (item_w - group_w) / 2.0 \
                        + j * bar_w
                else:
                    bx = plot_left + i * item_w + (item_w - bar_w) / 2.0
                if height > 0:
                    parts.append('<rect class="chart-bar" x="%s" y="%s" '
                                 'width="%s" height="%s" fill="%s"/>'
                                 % (_m1(bx), _m1(top_y), _m1(bar_w),
                                    _m1(height), color))
                if not multi:
                    values_text.append(_chart_text(_chart_number(v),
                                                   bx + bar_w / 2.0,
                                                   top_y - 5.0, "chart-value"))
    else:
        for j, (_name, nums, _line) in enumerate(series):
            color = _chart_color(j)
            points = []
            for i, v in enumerate(nums):
                points.append((plot_left + i * item_w + item_w / 2.0,
                               plot_top + _chart_y(float(v), axis_top,
                                                   axis_bottom)))
            parts.append('<polyline class="chart-line" fill="none" '
                         'stroke="%s" points="%s"/>'
                         % (color, " ".join("%s,%s" % (_m1(x), _m1(y))
                                            for x, y in points)))
            shape = CHART_POINT_SHAPES[j % len(CHART_POINT_SHAPES)]
            for cx, cy in points:
                parts.append(_chart_point_marker(shape, cx, cy, color))
            if not multi:
                for (cx, cy), v in zip(points, nums):
                    values_text.append(_chart_text(_chart_number(v), cx,
                                                   cy - 6.0, "chart-value"))
    parts.extend(values_text)
    for value, text in ticks:
        ty = plot_top + _chart_y(value, axis_top, axis_bottom)
        parts.append(_chart_text(text, plot_left - 4.0, ty + 5.0,
                                 "chart-axis", "end"))
    for i, label in enumerate(st.labels):
        parts.append(_chart_text(label,
                                 plot_left + i * item_w + item_w / 2.0,
                                 label_top + 15.0, "chart-label"))
    for row_index, row in enumerate(legend_rows):
        row_y = legend_top + row_index * CHART_ROW
        for x, j, name in row:
            shape = CHART_POINT_SHAPES[j % len(CHART_POINT_SHAPES)]
            parts.append(_chart_point_marker(shape, plot_left + x + 5.0,
                                             row_y + 10.0, _chart_color(j)))
            parts.append(_chart_text(name, plot_left + x + 14.0,
                                     row_y + 15.0, "chart-legend", "start"))
    if title_top is not None:
        parts.append(_chart_text(st.title, margin + canvas_w / 2.0,
                                 title_top + 15.0, "chart-title"))
    if unit_top is not None:
        parts.append(_chart_text(st.unit, plot_left, unit_top + 15.0,
                                 "chart-axis", "start"))
    aria = _chart_aria(st.kind, st.title, lang)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" '
           'viewBox="0.0 0.0 %s %s" width="%s" height="%s" role="img" '
           'aria-label="%s">'
           % (_m1(canvas_w), _m1(canvas_h), _m1(canvas_w), _m1(canvas_h),
              _html_escape(aria, with_quote=True))]
    out.extend(parts)
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _chart_pie_point(cx, cy, angle):
    """The point of one clockwise angle (the degrees run from the
    twelve o'clock)."""
    rad = radians(float(angle))
    return (cx + CHART_RADIUS * sin(rad), cy - CHART_RADIUS * cos(rad))


def _chart_pie_svg(labels, values, title, lang):
    """The deterministic SVG of one pie chart (the twelve o'clock
    start, the clockwise order of the written labels, the legend on the
    right with the value and the share of every element)."""
    margin = MERMAID_CANVAS_MARGIN
    total = sum(values)
    rows = []
    legend_w = 0.0
    for label, value in zip(labels, values):
        text = "%s  %s (%s%%)" % (label, _chart_number(value),
                                  _chart_percent(value, total))
        rows.append(text)
        legend_w = max(legend_w, _mermaid_text_width([text]))
    title_h = CHART_ROW if title else 0.0
    cx = margin + CHART_RADIUS
    cy = margin + title_h + CHART_RADIUS
    legend_x = margin + 2 * CHART_RADIUS + CHART_LEGEND_GAP
    legend_y = margin + title_h
    canvas_w = legend_x + legend_w + margin
    canvas_h = (margin + title_h
                + max(2 * CHART_RADIUS, CHART_ROW * len(rows)) + margin)
    parts = []
    angle = Fraction(0)
    for i, value in enumerate(values):
        if value == 0:
            continue
        sweep = value * 360 / total
        end = angle + sweep
        if end - angle == 360:
            parts.append('<circle class="chart-slice" cx="%s" cy="%s" '
                         'r="%s" fill="%s" stroke="currentColor"/>'
                         % (_m1(cx), _m1(cy), _m1(CHART_RADIUS),
                            _chart_color(i)))
        else:
            x1, y1 = _chart_pie_point(cx, cy, angle)
            x2, y2 = _chart_pie_point(cx, cy, end)
            large = 1 if end - angle > 180 else 0
            parts.append('<path class="chart-slice" d="M%s %s L%s %s '
                         'A%s %s 0.0 %d 1 %s %s Z" fill="%s" '
                         'stroke="currentColor"/>'
                         % (_m1(cx), _m1(cy), _m1(x1), _m1(y1),
                            _m1(CHART_RADIUS), _m1(CHART_RADIUS), large,
                            _m1(x2), _m1(y2), _chart_color(i)))
        angle = end
    for i, text in enumerate(rows):
        parts.append(_chart_text(text, legend_x,
                                 legend_y + i * CHART_ROW + 15.0,
                                 "chart-legend", "start"))
    if title:
        parts.append(_chart_text(title, margin + canvas_w / 2.0,
                                 margin + 15.0, "chart-title"))
    aria = _chart_aria("pie", title, lang)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" '
           'viewBox="0.0 0.0 %s %s" width="%s" height="%s" role="img" '
           'aria-label="%s">'
           % (_m1(canvas_w), _m1(canvas_h), _m1(canvas_w), _m1(canvas_h),
              _html_escape(aria, with_quote=True))]
    out.extend(parts)
    out.append("</svg>")
    return "\n".join(out) + "\n"


def render_chart(text, lang="ja"):
    """Render one ` ```chart ` code text to the deterministic SVG.

    Returns {"svg", "notices", "errors", "series", "points"}: the `svg`
    is None when an error word stopped the render, `notices` and
    `errors` carry the closed words with the 1-based line inside the
    code, and `series`/`points` are the counts (the series of a bar or
    line chart and the points of every series; one series and one point
    per element for a pie, zero when an error stopped the render).
    `lang` is `ja` or `en` and picks the fixed words of the SVG
    label."""
    if lang not in CHART_LANGS:
        raise ValueError("unknown language")
    st = _chart_parse(text)
    result = {"svg": None, "notices": st.notices, "errors": st.errors,
              "series": 0, "points": 0}
    if st.errors:
        return result
    if st.kind == "pie":
        result["series"] = 1
        result["points"] = len(st.labels)
        result["svg"] = _chart_pie_svg(st.labels, st.values, st.title, lang)
        return result
    series = st.series if st.series else [("", st.values, 0)]
    result["series"] = len(series)
    result["points"] = len(st.labels) * len(series)
    result["svg"] = _chart_xy_svg(st, lang)
    return result


# ---------------------------------------------- 0.30.0: the mermaid state
# diagrams and the mermaid pie charts

_MERMAID_STATE_HEADER_RE = re.compile(r"^stateDiagram(?:-v2)?\s*$")
_MERMAID_STATE_ID_RE = re.compile(r"[A-Za-z0-9_]+")
_MERMAID_PIE_HEADER_RE = re.compile(
    r"^pie(?:\s+showData)?(?:\s+title\s+(\S.*?))?\s*$")
_MERMAID_PIE_SLICE_RE = re.compile(
    r'^"([^"]*)"\s*:\s*(-?[0-9]+(?:\.[0-9]+)?)\s*$')
_STATE_START_ID = "\x00start"
_STATE_END_ID = "\x00end"


def _state_endpoint_node(st, which, idx):
    """The one start or end node of a state diagram: every `[*]` the
    text carries rides the same node."""
    nid = _STATE_START_ID if which == "start" else _STATE_END_ID
    if nid not in st.nodes:
        st.node_order.append(nid)
        size = 16.0 if which == "start" else 20.0
        st.nodes[nid] = {"lines": None, "shape": which,
                         "fixed": (size, size)}
    return nid


def _state_state_line(st, line, idx):
    """One `state` line of a state diagram: the quoted text with the
    alias, the shape words (drawn as the plain state), the unquoted
    alias, the bare id and the composite opener (flattened with a
    notice).  Returns True when the line opened a composite state."""
    if re.match(r'^state\s+.*\{\s*$', line):
        st.notice("unsupported_subgraph", idx)
        return True
    m = re.match(r'^state\s+"([^"]*)"\s+as\s+([A-Za-z0-9_]+)\s*$', line)
    if m is not None:
        text = m.group(1)
        if len(text) > MERMAID_LIMIT_TEXT:
            st.error("too_large", idx)
            return False
        st.node(m.group(2), [text], None, idx)
        return False
    if re.match(r'^state\s+"', line):
        st.error("unclosed_label", idx)
        return False
    m = re.match(r'^state\s+([A-Za-z0-9_]+)\s+<<[A-Za-z0-9_]+>>\s*$', line)
    if m is not None:
        st.notice("unsupported_shape", idx)
        st.node(m.group(1), None, None, idx)
        return False
    m = re.match(r'^state\s+([A-Za-z0-9_]+)\s+as\s+([A-Za-z0-9_]+)\s*$',
                 line)
    if m is not None:
        st.node(m.group(2), [m.group(1)], None, idx)
        return False
    if re.match(r"^state\s+<<", line):
        st.error("bad_node", idx)
        return False
    m = re.match(r"^state\s+([A-Za-z0-9_]+)\s*$", line)
    if m is not None:
        st.node(m.group(1), None, None, idx)
        return False
    st.error("bad_node", idx)
    return False


def _state_description(st, node_id, text, idx):
    """One `id : text` line: the text rides the state box as one more
    line under the name."""
    if len(text) > MERMAID_LIMIT_TEXT:
        st.error("too_large", idx)
        return
    spec = st.nodes.get(node_id)
    if spec is None:
        st.node(node_id, [node_id, text], None, idx)
        return
    lines = list(spec["lines"]) if spec["lines"] else [node_id]
    lines.append(text)
    st.node(node_id, lines, None, idx)


def _state_endpoint(st, token, which_side, idx):
    """One endpoint token of a transition: `[*]` rides the one start or
    end node, a plain id defines the state.  Returns the node id, or
    None after a `bad_node` error (a malformed side)."""
    if token == "[*]":
        return _state_endpoint_node(st, which_side, idx)
    if _MERMAID_STATE_ID_RE.fullmatch(token):
        if token not in st.nodes:
            st.node(token, None, None, idx)
            if st.errors:
                return None
        return token
    st.error("bad_node", idx)
    return None


def _state_parse(text):
    """Parse one state diagram code text under the closed subset.

    Returns the same state shape the flowchart parse returns (the
    nodes, the order, the edges, the notices, the first fatal error and
    the direction), so the layered placement of 0.28.0 runs unchanged.
    The start and the end ride one node each (every `[*]` collects
    there); a composite state flattens with a notice; the directives,
    the styles and the clicks carry their notices and their lines stay
    out."""
    st = _MermaidParse()
    lines = _normalize_text(text).split("\n")
    started = False
    depth = 0
    in_note = False
    for idx, raw in enumerate(lines, 1):
        line = raw.strip()
        if in_note:
            st.notice("unsupported_directive", idx)
            if line == "end note" or line.startswith("end note "):
                in_note = False
            continue
        if not line:
            continue
        if line.startswith("%%"):
            if line.startswith("%%{"):
                st.notice("unsupported_directive", idx)
            continue
        if not started:
            if _MERMAID_STATE_HEADER_RE.match(line):
                started = True
                continue
            head = line.split(None, 1)[0]
            if head in MERMAID_DIAGRAM_TYPE_WORDS or head in \
                    ("pie", "stateDiagram", "stateDiagram-v2"):
                st.error("unsupported_diagram_type", idx)
            else:
                st.error("missing_header", idx)
            return st
        if depth > 0 and line == "}":
            depth -= 1
            continue
        if line == "--" or line.startswith("-- "):
            st.notice("unsupported_directive", idx)
            continue
        head = line.split(None, 1)[0]
        if head == "state":
            if _state_state_line(st, line, idx):
                depth += 1
            if st.errors:
                return st
            continue
        if head == "direction":
            m = re.match(r"^direction\s+(\S+)\s*$", line)
            word = m.group(1).lower() if m else ""
            if word == "tb":
                word = "td"
            if word not in MERMAID_DIRECTIONS:
                st.error("bad_direction", idx)
                return st
            st.direction = word
            continue
        if head == "note":
            if re.match(r"^note\s+.*:\s*\S", line):
                st.notice("unsupported_directive", idx)
                continue
            st.notice("unsupported_directive", idx)
            in_note = True
            continue
        if head == "end":
            st.notice("unsupported_directive", idx)
            continue
        if head in ("classDef", "class", "style"):
            st.notice("unsupported_style", idx)
            continue
        if head == "hide":
            st.notice("unsupported_directive", idx)
            continue
        if head == "click":
            st.notice("unsupported_click", idx)
            continue
        if ":::" in line:
            st.notice("unsupported_style", idx)
            line = re.sub(r":::[A-Za-z0-9_-]*", "", line).strip()
            if not line:
                continue
        if "-->" in line:
            src, _arrow, rest = line.partition("-->")
            src = src.strip()
            label = None
            colon = rest.find(":")
            if colon != -1:
                text = rest[colon + 1:].strip()
                label = [text] if text else None
                rest = rest[:colon]
            dst = rest.strip()
            if not src or not dst:
                st.error("bad_edge", idx)
                return st
            side = "start" if src == "[*]" else "dst"
            src_id = _state_endpoint(st, src, side, idx)
            if st.errors:
                return st
            side = "end" if dst == "[*]" else "dst"
            dst_id = _state_endpoint(st, dst, side, idx)
            if st.errors:
                return st
            st.edge(src_id, dst_id, "solid", True, label, idx)
            if st.errors:
                return st
            continue
        for token in ("->", "-.-", "===", "---", "=="):
            if token in line:
                st.error("bad_edge", idx)
                return st
        m = _MERMAID_STATE_ID_RE.fullmatch(line)
        if m is not None:
            st.node(line, None, None, idx)
            if st.errors:
                return st
            continue
        m = re.match(r"^([A-Za-z0-9_]+)\s*:\s*(.*)$", line)
        if m is not None:
            _state_description(st, m.group(1), m.group(2).strip(), idx)
            if st.errors:
                return st
            continue
        st.error("bad_node", idx)
        return st
    if not started:
        st.error("missing_header", 1)
    return st


def _state_svg(st, lang, marker_id="arrow"):
    """The deterministic SVG of one parsed state diagram (the layered
    placement of 0.28.0 runs unchanged; the states are the rounded
    boxes, the start the filled circle and the end the double circle,
    the classes stay fixed)."""
    layout = _mermaid_layout(st, st.direction in ("lr", "rl"))
    (boxes_by_id, _layer_of, _rows, _band_bottom, _mid, extent_within,
     extent_layer, points, grow) = layout
    extent_layer = extent_layer + grow
    boxes, points, canvas_w, canvas_h = _mermaid_transform(
        st.direction, [boxes_by_id[nid] for nid in st.node_order],
        points, extent_within, extent_layer)
    canvas_w += 2 * MERMAID_CANVAS_MARGIN
    canvas_h += 2 * MERMAID_CANVAS_MARGIN
    for box in boxes:
        box[0] = box[0] + MERMAID_CANVAS_MARGIN
        box[1] = box[1] + MERMAID_CANVAS_MARGIN
    points = [[(p[0] + MERMAID_CANVAS_MARGIN, p[1] + MERMAID_CANVAS_MARGIN)
               for p in run] for run in points]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" '
           'viewBox="0.0 0.0 %s %s" width="%s" height="%s" role="img" '
           'aria-label="%s">'
           % (_m1(canvas_w), _m1(canvas_h), _m1(canvas_w), _m1(canvas_h),
              _html_escape(MERMAID_WORDS["aria"][lang]
                           % (len(st.nodes), len(st.edges)),
                           with_quote=True))]
    out.append("<defs>")
    out.append('<marker id="%s" viewBox="0.0 0.0 8.0 8.0" refX="8.0" '
               'refY="4.0" markerWidth="8.0" markerHeight="8.0" '
               'orient="auto">'
               '<path d="M0.0 0.0 L8.0 4.0 L0.0 8.0 Z" '
               'fill="currentColor"/></marker>'
               % _html_escape(marker_id, with_quote=True))
    out.append("</defs>")
    for edge, run in zip(st.edges, points):
        d = "M%s %s" % (_m1(run[0][0]), _m1(run[0][1]))
        for p in run[1:]:
            d += " L%s %s" % (_m1(p[0]), _m1(p[1]))
        out.append('<path class="edge" d="%s" fill="none" '
                   'stroke="currentColor" marker-end="url(#%s)"/>'
                   % (d, _html_escape(marker_id, with_quote=True)))
        if edge["label"]:
            mid = _mermaid_polyline_mid(run)
            out.append(_mermaid_text_element(edge["label"], mid[0],
                                             mid[1] + 5.0, "edge-label"))
    for box in boxes:
        spec = st.nodes[box[4]]
        cx = box[0] + box[2] / 2.0
        cy = box[1] + box[3] / 2.0
        if spec["shape"] == "start":
            out.append('<circle class="state-start" cx="%s" cy="%s" '
                       'r="8.0" fill="currentColor"/>' % (_m1(cx), _m1(cy)))
            continue
        if spec["shape"] == "end":
            out.append('<g class="state-end">')
            out.append('<circle cx="%s" cy="%s" r="10.0" fill="none" '
                       'stroke="currentColor"/>' % (_m1(cx), _m1(cy)))
            out.append('<circle cx="%s" cy="%s" r="6.0" '
                       'fill="currentColor"/>' % (_m1(cx), _m1(cy)))
            out.append("</g>")
            continue
        out.append('<rect class="node" x="%s" y="%s" width="%s" '
                   'height="%s" rx="8.0" ry="8.0" fill="none" '
                   'stroke="currentColor"/>'
                   % (_m1(box[0]), _m1(box[1]), _m1(box[2]), _m1(box[3])))
        lines = box[5] if box[5] else [box[4]]
        out.append(_mermaid_text_element(lines, cx, cy))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _pie_parse(text):
    """Parse one mermaid pie text: the `pie` header with the optional
    `showData` and `title`, the `title` lines and the `"label" :
    number` lines.  The labels share the limits of the chart fence."""
    st = _ChartParse()
    st.kind = "pie"
    st.labels = []
    st.values = []
    lines = _normalize_text(text).split("\n")
    started = False
    header_line = 1
    first_slice = None
    for idx, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("%%"):
            continue
        if not started:
            m = _MERMAID_PIE_HEADER_RE.match(line)
            if m is None:
                st.error("missing_header", idx)
                return st
            started = True
            header_line = idx
            title = (m.group(1) or "").strip()
            if len(title) > CHART_LIMIT_TEXT:
                st.error("too_large", idx)
                return st
            st.title = title
            continue
        if line == "title" or line.startswith("title "):
            title = line[5:].strip()
            if len(title) > CHART_LIMIT_TEXT:
                st.error("too_large", idx)
                return st
            st.title = title
            continue
        m = _MERMAID_PIE_SLICE_RE.match(line)
        if m is None:
            st.error("bad_slice", idx)
            return st
        if len(m.group(1)) > CHART_LIMIT_TEXT:
            st.error("too_large", idx)
            return st
        if first_slice is None:
            first_slice = idx
        value = Fraction(m.group(2))
        if value < 0:
            st.error("bad_value", idx)
            return st
        st.labels.append(m.group(1))
        st.values.append(value)
        if len(st.labels) > CHART_LIMIT_SLICES:
            st.error("too_large", idx)
            return st
    if not started:
        st.error("missing_header", 1)
        return st
    if sum(st.values) == 0:
        st.error("bad_value", first_slice if first_slice else header_line)
        return st
    return st


def _render_pie(text, lang):
    """One mermaid pie text through the chart pie renderer (the same
    drawing as the ` ```chart ` pie, the legend always carries the
    values and the shares)."""
    st = _pie_parse(text)
    result = {"svg": None, "notices": st.notices, "errors": st.errors,
              "series": 0, "points": 0}
    if st.errors:
        return result
    result["series"] = 1
    result["points"] = len(st.labels)
    result["svg"] = _chart_pie_svg(st.labels, st.values, st.title, lang)
    return result


def _mermaid_first_word(text):
    """The first word, its 1-based line and the notices of the hidden
    directives of one code text (the first line that is neither blank
    nor a comment)."""
    word, line_no, notices = "", 1, []
    for idx, raw in enumerate(_normalize_text(text).split("\n"), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("%%"):
            if line.startswith("%%{"):
                notices.append({"kind": "unsupported_directive",
                                "line": idx})
            continue
        word = line.split(None, 1)[0]
        line_no = idx
        break
    return word, line_no, notices


# ------------------------------------- 0.31.0: the gantt charts and the
# ER diagrams of the mermaid fence
#
# Two more closed subsets of the ` ```mermaid ` fence ride the same
# engine rules as the flowcharts: the `gantt` header draws the task bars
# of one plan (the day width rides the whole period, the rows carry the
# section and the task names) and the `erDiagram` header draws the
# entity boxes and the relation lines (the layered placement of 0.28.0
# places the boxes, the crow's foot marks close the line ends).  Both
# keep the fixed width table, `currentColor`, the closed words and the
# one-decimal coordinates, and neither SVG carries a script, a
# `foreignObject`, an external reference, a timestamp, randomness or an
# `id`.

GANTT_TAGS = ("done", "active", "crit")
GANTT_UNSUPPORTED_TAGS = ("milestone", "vert")
GANTT_DIRECTIVE_HEADS = ("axisFormat", "tickInterval", "excludes",
                         "includes", "todayMarker", "weekday", "weekend",
                         "inclusiveEndDates", "topAxis")
GANTT_ERROR_WORDS = ("missing_header", "unsupported_date_format",
                     "bad_task", "bad_date", "bad_duration", "unknown_id",
                     "duplicate_id", "no_tasks", "too_large")
GANTT_NOTICE_WORDS = ("unsupported_directive", "unsupported_click",
                      "unsupported_tag")
GANTT_LIMIT_TASKS = 100
GANTT_LIMIT_SECTIONS = 20
GANTT_LIMIT_DAYS = 2000
GANTT_LIMIT_TEXT = 60    # one name: the title, a section, a task, an id
GANTT_ROW = 28.0         # the height of one axis, section or task row
GANTT_BAR_H = 16.0       # the height of one task bar
GANTT_BAR_RX = 3.0       # the corner radius of one task bar
GANTT_DAY_WIDTHS = ((60, 16.0), (120, 8.0), (240, 4.0))
GANTT_DAY_WIDTH_LONG = 2.0   # the day width past 240 days
GANTT_TICK_STEPS = {16.0: 7, 8.0: 14, 4.0: 28, 2.0: 56}
GANTT_LABEL_PAD = 16.0   # the padding of the label column
GANTT_LABEL_MIN = 40.0   # the column keeps the first date text inside
GANTT_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
GANTT_ID_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
GANTT_AFTER_RE = re.compile(r"after\s+(\S+)")
GANTT_DURATION_RE = re.compile(r"([0-9]+)([dw])")
# the items that try to be a length with another unit (the bare number,
# the fraction, the `h`/`m`/`M`/`y` and the rest)
GANTT_BAD_DURATION_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?[A-Za-z]*")


class _GanttParse:
    """The mutable state of one gantt parse."""

    def __init__(self):
        self.title = ""
        self.sections = []    # the section names in order
        self.rows = []        # the ("section", name) and ("task", task) rows
        self.tasks = []       # the task dicts in document order
        self.ends = {}        # the id -> the end coordinate (exclusive)
        self.notices = []     # {"kind", "line"}
        self.errors = []      # the first fatal error only
        self.noticed = set()
        self.header_line = 1

    def notice(self, kind, line):
        if (kind, line) not in self.noticed:
            self.noticed.add((kind, line))
            self.notices.append({"kind": kind, "line": line})

    def error(self, word, line):
        if not self.errors:
            self.errors.append({"word": word, "line": line})


def _gantt_date(text, st, line):
    """One `YYYY-MM-DD` calendar date; a date the calendar does not
    carry is the closed word."""
    try:
        return datetime.date(int(text[0:4]), int(text[5:7]),
                             int(text[8:10]))
    except ValueError:
        st.error("bad_date", line)
        return None


def _gantt_task_line(st, line, idx, section_index):
    """One task line `名前 : 項目, 項目, …`; the items ride the fixed
    order (the tags, the id, the start, the end or the length)."""
    colon = line.find(":")
    if colon == -1:
        st.error("bad_task", idx)
        return
    name = line[:colon].strip()
    if not name:
        st.error("bad_task", idx)
        return
    if len(name) > GANTT_LIMIT_TEXT:
        st.error("too_large", idx)
        return
    items = [item.strip() for item in line[colon + 1:].split(",")]
    kinds = []
    for item in items:
        if not item:
            st.error("bad_task", idx)
            return
        if item in GANTT_TAGS:
            kinds.append(("tag", item))
            continue
        if item in GANTT_UNSUPPORTED_TAGS:
            # an unsupported tag draws as the plain task (the notice
            # rides, the tag itself rides out)
            st.notice("unsupported_tag", idx)
            kinds.append(("tag", None))
            continue
        m = GANTT_DURATION_RE.fullmatch(item)
        if m is not None:
            # the weeks ride seven days each
            kinds.append(("dur", int(m.group(1))
                          * (7 if m.group(2) == "w" else 1)))
            continue
        if GANTT_DATE_RE.fullmatch(item):
            kinds.append(("date", item))
            continue
        m = GANTT_AFTER_RE.fullmatch(item)
        if m is not None:
            kinds.append(("after", m.group(1)))
            continue
        if GANTT_BAD_DURATION_RE.fullmatch(item):
            # the length with another unit (or without one) asks for the
            # length words
            st.error("bad_duration", idx)
            return
        if GANTT_ID_RE.fullmatch(item):
            kinds.append(("id", item))
            continue
        st.error("bad_task", idx)
        return
    tags = []
    pos = 0
    while pos < len(kinds) and kinds[pos][0] == "tag":
        if kinds[pos][1] is not None:
            tags.append(kinds[pos][1])
        pos += 1
    task_id = None
    if pos < len(kinds) and kinds[pos][0] == "id":
        task_id = kinds[pos][1]
        pos += 1
    start = None
    if pos < len(kinds) and kinds[pos][0] in ("date", "after") and \
            any(k[0] in ("date", "dur") for k in kinds[pos + 1:]):
        # the first date is the start when an end form follows it (a
        # single date or a single length is the end, and the start
        # rides the previous task)
        start = kinds[pos]
        pos += 1
    end = None
    if pos < len(kinds) and kinds[pos][0] in ("date", "dur"):
        end = kinds[pos]
        pos += 1
    if end is None or pos != len(kinds):
        st.error("bad_task", idx)
        return
    if task_id is not None and task_id in st.ends:
        st.error("duplicate_id", idx)
        return
    if start is None:
        # the omitted start rides the end of the previous task; the
        # first task cannot omit it (the length alone omits it too)
        if not st.tasks:
            st.error("bad_task", idx)
            return
        start_day = st.tasks[-1]["end"]
    elif start[0] == "after":
        ref = start[1]
        if not GANTT_ID_RE.fullmatch(ref):
            st.error("bad_task", idx)
            return
        if ref not in st.ends:
            st.error("unknown_id", idx)
            return
        start_day = st.ends[ref]
    else:
        start_day = _gantt_date(start[1], st, idx)
        if start_day is None:
            return
    if end[0] == "dur":
        days = end[1]
        if days < 1:
            st.error("bad_duration", idx)
            return
        if days > GANTT_LIMIT_DAYS:
            st.error("too_large", idx)
            return
        if start_day.toordinal() + days > datetime.date.max.toordinal():
            # the end date the length names does not exist
            st.error("bad_date", idx)
            return
        end_day = start_day + datetime.timedelta(days=days)
    else:
        end_day = _gantt_date(end[1], st, idx)
        if end_day is None:
            return
        if end_day <= start_day:
            st.error("bad_task", idx)
            return
    if len(st.tasks) >= GANTT_LIMIT_TASKS:
        st.error("too_large", idx)
        return
    task = {"name": name, "tags": tags, "id": task_id,
            "start": start_day, "end": end_day, "section": section_index}
    st.tasks.append(task)
    st.rows.append(("task", task))
    if task_id is not None:
        st.ends[task_id] = end_day
    first = min(t["start"] for t in st.tasks)
    last = max(t["end"] for t in st.tasks)
    if (last - first).days > GANTT_LIMIT_DAYS:
        st.error("too_large", idx)


def _gantt_parse(text):
    """Parse one gantt code text under the closed subset.

    Returns the state: the `title`, the `sections`, the `rows` (the
    section and the task rows in document order), the `tasks` (each with
    the name, the tags, the id, the start and the exclusive end), the
    notices and the first fatal error.  The fatal error stops the walk;
    the notices ride."""
    st = _GanttParse()
    lines = _normalize_text(text).split("\n")
    started = False
    for idx, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("%%"):
            if line.startswith("%%{"):
                st.notice("unsupported_directive", idx)
            continue
        if not started:
            if line == "gantt":
                started = True
                st.header_line = idx
                continue
            head = line.split(None, 1)[0]
            if head in MERMAID_DIAGRAM_TYPE_WORDS or head in \
                    ("pie", "stateDiagram", "stateDiagram-v2", "erDiagram"):
                st.error("unsupported_diagram_type", idx)
            else:
                st.error("missing_header", idx)
            return st
        head = line.split(None, 1)[0]
        if head == "title":
            st.title = line[5:].strip()
            if len(st.title) > GANTT_LIMIT_TEXT:
                st.error("too_large", idx)
                return st
            continue
        if head == "dateFormat":
            if line[len("dateFormat"):].strip() != "YYYY-MM-DD":
                st.error("unsupported_date_format", idx)
                return st
            continue
        if head == "section":
            name = line[len("section"):].strip()
            if not name:
                st.error("bad_task", idx)
                return st
            if len(name) > GANTT_LIMIT_TEXT:
                st.error("too_large", idx)
                return st
            if len(st.sections) >= GANTT_LIMIT_SECTIONS:
                st.error("too_large", idx)
                return st
            st.sections.append(name)
            st.rows.append(("section", name))
            continue
        if head in GANTT_DIRECTIVE_HEADS:
            st.notice("unsupported_directive", idx)
            continue
        if head == "click":
            st.notice("unsupported_click", idx)
            continue
        _gantt_task_line(st, line, idx,
                         len(st.sections) - 1 if st.sections else None)
        if st.errors:
            return st
    if not started:
        st.error("missing_header", 1)
        return st
    if not st.tasks:
        st.error("no_tasks", st.header_line)
    return st


def _gantt_day_width(days):
    """The width of one day: the fixed step of the whole period."""
    for limit, width in GANTT_DAY_WIDTHS:
        if days <= limit:
            return width
    return GANTT_DAY_WIDTH_LONG


def _gantt_task_fill(st, task):
    """The fill color of one task bar: the color of its section (the
    eight colors ride the sections in order), the first color for the
    tasks before the first section."""
    if task["section"] is None:
        return CHART_COLORS[0]
    return CHART_COLORS[task["section"] % len(CHART_COLORS)]


def _gantt_aria(st, lang):
    """The fixed `aria-label` text: the gantt word, then the title."""
    word = MERMAID_WORDS["aria-gantt"][lang]
    return word + " " + st.title if st.title else word


def _gantt_svg(st, lang):
    """The deterministic SVG of one parsed gantt (the fixed classes
    `gantt-grid`, `gantt-section`, `gantt-label`, `task` and the tag
    classes; `currentColor` on the grid, the strokes and the texts, the
    fixed eight-color cycle on the section fills)."""
    first_day = min(t["start"] for t in st.tasks)
    last_day = max(t["end"] for t in st.tasks)
    days = (last_day - first_day).days
    day_width = _gantt_day_width(days)
    plot_w = days * day_width
    tick_step = GANTT_TICK_STEPS[day_width]
    ticks = list(range(0, days + 1, tick_step))
    margin = MERMAID_CANVAS_MARGIN
    label_w = 0.0
    for kind, row in st.rows:
        text = row if kind == "section" else row["name"]
        label_w = max(label_w, float(_mermaid_text_width([text])))
    label_w = max(label_w + GANTT_LABEL_PAD, GANTT_LABEL_MIN)
    plot_left = margin + label_w
    # the last date text (the dates ride ten fixed characters) stays
    # inside the canvas
    content_w = max(float(plot_w), ticks[-1] * day_width + 40.0)
    canvas_w = margin + label_w + content_w + margin
    canvas_h = margin + GANTT_ROW * (len(st.rows) + 1) + margin
    rows_top = margin + GANTT_ROW
    out = ['<svg xmlns="http://www.w3.org/2000/svg" '
           'viewBox="0.0 0.0 %s %s" width="%s" height="%s" role="img" '
           'aria-label="%s">'
           % (_m1(canvas_w), _m1(canvas_h), _m1(canvas_w), _m1(canvas_h),
              _html_escape(_gantt_aria(st, lang), with_quote=True))]
    for offset in ticks:
        x = plot_left + offset * day_width
        out.append('<line class="gantt-grid" x1="%s" y1="%s" x2="%s" '
                   'y2="%s" stroke="currentColor"/>'
                   % (_m1(x), _m1(rows_top), _m1(x),
                      _m1(rows_top + GANTT_ROW * len(st.rows))))
        out.append('<text class="gantt-grid" x="%s" y="%s" '
                   'text-anchor="middle" fill="currentColor" '
                   'font-size="14">%s</text>'
                   % (_m1(x), _m1(margin + 19.0),
                      _html_escape((first_day
                                    + datetime.timedelta(days=offset))
                                   .isoformat())))
    for row_index, (kind, row) in enumerate(st.rows):
        if kind != "task":
            continue
        y = rows_top + row_index * GANTT_ROW \
            + (GANTT_ROW - GANTT_BAR_H) / 2.0
        classes = "task"
        fill = _gantt_task_fill(st, row)
        extra = ""
        tail = ""
        if "done" in row["tags"]:
            classes += " task-done"
            extra += ' fill-opacity="0.4"'
        if "active" in row["tags"]:
            classes += " task-active"
            tail = ' stroke-width="2"'
        if "crit" in row["tags"]:
            classes += " task-crit"
            fill = "#D55E00"
        out.append('<rect class="%s" x="%s" y="%s" width="%s" '
                   'height="%s" rx="%s" fill="%s"%s '
                   'stroke="currentColor"%s/>'
                   % (classes,
                      _m1(plot_left + (row["start"] - first_day).days
                          * day_width),
                      _m1(y),
                      _m1((row["end"] - row["start"]).days * day_width),
                      _m1(GANTT_BAR_H), _m1(GANTT_BAR_RX), fill, extra,
                      tail))
    for row_index, (kind, row) in enumerate(st.rows):
        y = rows_top + row_index * GANTT_ROW + 19.0
        if kind == "section":
            out.append('<text class="gantt-section" x="%s" y="%s" '
                       'fill="currentColor" font-size="14">%s</text>'
                       % (_m1(margin), _m1(y), _html_escape(row)))
        else:
            out.append('<text class="gantt-label" x="%s" y="%s" '
                       'fill="currentColor" font-size="14">%s</text>'
                       % (_m1(margin), _m1(y), _html_escape(row["name"])))
    out.append("</svg>")
    return "\n".join(out) + "\n"


ER_DIRECTIONS = ("tb", "td", "lr", "rl", "bt")
# the crow's foot ends: the left and the right cards name the same four
# marks (the two ticks, the tick and the open circle, the crow's foot
# with the open circle, the crow's foot with one tick)
ER_LEFT_ENDS = {"||": "one", "|o": "zero_one",
                "}o": "zero_many", "}|": "one_many"}
ER_RIGHT_ENDS = {"||": "one", "o|": "zero_one",
                 "o{": "zero_many", "|{": "one_many"}
ER_ERROR_WORDS = ("missing_header", "bad_direction", "bad_entity",
                  "bad_relation", "bad_cardinality", "unclosed_block",
                  "bad_attribute", "too_large")
ER_NOTICE_WORDS = ("unsupported_style", "unsupported_click",
                   "unsupported_directive", "unsupported_attribute_comment",
                   "self_loop_skipped")
ER_LIMIT_ENTITIES = 100
ER_LIMIT_RELATIONS = 200
ER_LIMIT_ATTRS = 50       # the attributes of one entity
ER_LIMIT_TEXT = 60        # one name, label, type or key text
ER_ENTITY_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
ER_KEY_WORDS = ("PK", "FK", "UK")
ER_ENTITY_HEADER_H = 32.0
ER_ATTR_ROW_H = 20.0
ER_COL_GAP = 16.0         # the room between two columns
ER_BOX_PAD_X = 16.0       # one side of the table padding
ER_FOOT_APEX = 10.0       # the crow's foot apex from the box edge
ER_FOOT_SPREAD = 4.0      # the half spread of the foot at the box edge
ER_TICK_HALF = 4.0        # the half length of one tick
ER_TICK_NEAR = 4.0        # the tick next to the box
ER_TICK_FAR = 8.0         # the second tick of the `||` pair
ER_TICK_ONE = 14.0        # the tick past the foot of `}|` and `|{`
ER_CIRCLE_R = 3.0
ER_CIRCLE_ZERO = 10.0     # the open circle of `|o` and `o|`
ER_CIRCLE_MANY = 16.0     # the open circle of `}o` and `o{`
ER_DASHARRAY = "4 3"      # the dotted line of `..`


class _ERParse(_MermaidParse):
    """The mutable state of one ER parse (the node and the edge limits
    ride the ER numbers; the edges carry the end marks and no arrow)."""

    def __init__(self):
        super().__init__()
        self.attrs = {}          # the entity -> the attribute rows
        self.open_entity = None
        self.open_line = 1

    def node(self, node_id, lines, shape, line):
        if node_id not in self.nodes:
            self.node_order.append(node_id)
            self.nodes[node_id] = {"lines": lines, "shape": shape}
            if len(self.nodes) > ER_LIMIT_ENTITIES:
                self.error("too_large", line)
                return False
        elif lines is not None:
            self.nodes[node_id] = {"lines": lines, "shape": shape}
        return True

    def edge(self, src, dst, style, label, line, end_src, end_dst):
        if src == dst:
            self.notice("self_loop_skipped", line)
            return True
        if len(self.edges) >= ER_LIMIT_RELATIONS:
            self.error("too_large", line)
            return False
        self.edges.append({"src": src, "dst": dst, "style": style,
                           "arrow": False, "label": label,
                           "end_src": end_src, "end_dst": end_dst})
        return True


def _er_scan_entity(s, pos):
    """One entity name at `pos` (the bare form, the quoted form and the
    optional alias bracket).  Returns (name, end, word): the word is the
    closed defect when the token does not read."""
    n = len(s)
    if pos < n and s[pos] == '"':
        end = s.find('"', pos + 1)
        if end == -1:
            return None, n, "bad_entity"
        name = s[pos + 1:end]
        pos = end + 1
        if not name:
            return None, pos, "bad_entity"
    else:
        m = ER_ENTITY_NAME_RE.match(s, pos)
        if m is None:
            return None, pos, "bad_entity"
        name = m.group(0)
        pos = m.end()
    if len(name) > ER_LIMIT_TEXT:
        return None, pos, "too_large"
    if pos < n and s[pos] == "[":
        # the alias bracket (`id[名前]`) rides the directive words; the
        # id itself stays
        close = s.find("]", pos + 1)
        if close == -1:
            return None, pos, "bad_entity"
        pos = close + 1
    return name, pos, None


def _er_entity_token(s, pos, st, line):
    """The recording entity token: the scan, the closed word and the
    alias notice."""
    name, end, word = _er_scan_entity(s, pos)
    if word is not None:
        st.error(word, line)
        return None, end, word
    if end < len(s) and s[end - 1] == "]" and "[" in s[pos:end]:
        st.notice("unsupported_directive", line)
    return name, end, None


def _er_relation_line(s, st, line):
    """One relation line `A 左 線 右 B : ラベル`; returns the error word
    or None.  The layering rides the appearance order (the earlier
    entity carries the edge source)."""
    name_a, pos, err = _er_entity_token(s, 0, st, line)
    if err is not None:
        return err
    n = len(s)
    while pos < n and s[pos] in " \t":
        pos += 1
    if pos >= n or s[pos] not in "|}o":
        st.error("bad_relation", line)
        return "bad_relation"
    two = s[pos:pos + 2]
    if two not in ER_LEFT_ENDS:
        st.error("bad_cardinality", line)
        return "bad_cardinality"
    end_left = ER_LEFT_ENDS[two]
    pos += 2
    while pos < n and s[pos] in " \t":
        pos += 1
    if s[pos:pos + 2] not in ("--", ".."):
        st.error("bad_relation", line)
        return "bad_relation"
    style = "solid" if s[pos:pos + 2] == "--" else "dotted"
    pos += 2
    while pos < n and s[pos] in " \t":
        pos += 1
    if pos >= n or s[pos] not in "|o{}":
        st.error("bad_relation", line)
        return "bad_relation"
    two = s[pos:pos + 2]
    if two not in ER_RIGHT_ENDS:
        st.error("bad_cardinality", line)
        return "bad_cardinality"
    end_right = ER_RIGHT_ENDS[two]
    pos += 2
    while pos < n and s[pos] in " \t":
        pos += 1
    name_b, pos, err = _er_entity_token(s, pos, st, line)
    if err is not None:
        return err
    while pos < n and s[pos] in " \t":
        pos += 1
    if pos >= n or s[pos] != ":":
        st.error("bad_relation", line)
        return "bad_relation"
    pos += 1
    while pos < n and s[pos] in " \t":
        pos += 1
    if pos >= n:
        st.error("bad_relation", line)
        return "bad_relation"
    if s[pos] == '"':
        close = s.find('"', pos + 1)
        if close == -1:
            st.error("bad_relation", line)
            return "bad_relation"
        label = s[pos + 1:close]
        pos = close + 1
    else:
        label = re.match(r"\S+", s[pos:]).group(0)
        pos += len(label)
    if len(label) > ER_LIMIT_TEXT:
        st.error("too_large", line)
        return "too_large"
    if s[pos:].strip():
        st.error("bad_relation", line)
        return "bad_relation"
    if not st.node(name_a, [name_a], None, line):
        return "too_large"
    if not st.node(name_b, [name_b], None, line):
        return "too_large"
    if st.node_order.index(name_a) <= st.node_order.index(name_b):
        src, dst = name_a, name_b
        end_src, end_dst = end_left, end_right
    else:
        src, dst = name_b, name_a
        end_src, end_dst = end_right, end_left
    if not st.edge(src, dst, style, [label], line, end_src, end_dst):
        return "too_large"
    return None


def _er_attribute_line(st, text, idx):
    """One attribute line `型 名前 [PK|FK|UK[, …]] ["コメント"]`; the
    comment draws nothing and rides the notice words."""
    m = re.match(r"^(\S+)\s+(\S+)(?:\s+(.*))?$", text)
    if m is None:
        st.error("bad_attribute", idx)
        return
    ptype = m.group(1)
    pname = m.group(2)
    rest = (m.group(3) or "").strip()
    if not ER_ENTITY_NAME_RE.fullmatch(ptype) or \
            not ER_ENTITY_NAME_RE.fullmatch(pname):
        st.error("bad_attribute", idx)
        return
    if len(ptype) > ER_LIMIT_TEXT or len(pname) > ER_LIMIT_TEXT:
        st.error("too_large", idx)
        return
    keys = []
    while rest:
        m2 = re.match(r"^(PK|FK|UK)(?![A-Za-z0-9_])", rest)
        if m2 is None:
            break
        keys.append(m2.group(1))
        rest = rest[m2.end():].lstrip()
        if rest.startswith(","):
            rest = rest[1:].lstrip()
            if not rest:
                st.error("bad_attribute", idx)
                return
    if rest:
        m3 = re.fullmatch(r'"([^"]*)"', rest)
        if m3 is None:
            st.error("bad_attribute", idx)
            return
        if len(m3.group(1)) > ER_LIMIT_TEXT:
            st.error("too_large", idx)
            return
        st.notice("unsupported_attribute_comment", idx)
    rows = st.attrs.setdefault(st.open_entity, [])
    if len(rows) >= ER_LIMIT_ATTRS:
        st.error("too_large", idx)
        return
    rows.append({"type": ptype, "name": pname, "keys": keys})


def _er_parse(text):
    """Parse one ER diagram code text under the closed subset.

    Returns the state: the `nodes` (the entities in the order they
    appear), the `edges` (the relations; the layering runs from the
    earlier entity to the later one), the attribute rows per entity, the
    notices and the first fatal error.  The fatal error stops the walk;
    the notices ride."""
    st = _ERParse()
    st.direction = "lr"
    lines = _normalize_text(text).split("\n")
    started = False
    for idx, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("%%"):
            if line.startswith("%%{"):
                st.notice("unsupported_directive", idx)
            continue
        if not started:
            if line == "erDiagram":
                started = True
                continue
            head = line.split(None, 1)[0]
            if head in MERMAID_DIAGRAM_TYPE_WORDS or head in \
                    ("pie", "stateDiagram", "stateDiagram-v2", "gantt"):
                st.error("unsupported_diagram_type", idx)
            else:
                st.error("missing_header", idx)
            return st
        if st.open_entity is not None:
            if line == "}":
                st.open_entity = None
                continue
            _er_attribute_line(st, line, idx)
            if st.errors:
                return st
            continue
        if line == "}":
            st.error("bad_attribute", idx)
            return st
        head = line.split(None, 1)[0]
        if head == "direction":
            m = re.match(r"^direction\s+(\S+)\s*$", line)
            word = m.group(1).lower() if m else ""
            if word == "tb":
                word = "td"
            if word not in ER_DIRECTIONS:
                st.error("bad_direction", idx)
                return st
            st.direction = word
            continue
        if head in ("style", "classDef", "class"):
            st.notice("unsupported_style", idx)
            continue
        if head == "click":
            st.notice("unsupported_click", idx)
            continue
        if ":::" in line:
            st.notice("unsupported_style", idx)
            # the class word rides out too (the subject stays)
            line = re.sub(r":::\s*[A-Za-z0-9_-]*", "", line).strip()
            if not line:
                continue
        if line.endswith("{"):
            head_text = line[:-1].rstrip()
            name, end, word = _er_scan_entity(head_text, 0)
            if word is None and end == len(head_text):
                # the attribute block of one entity opens
                if head_text.endswith("]"):
                    st.notice("unsupported_directive", idx)
                if not st.node(name, [name], None, idx):
                    return st
                st.attrs.setdefault(name, [])
                st.open_entity = name
                st.open_line = idx
                continue
        name, end, word = _er_scan_entity(line, 0)
        if word is None and end == len(line):
            # the bare entity definition (no attributes)
            if line.endswith("]"):
                st.notice("unsupported_directive", idx)
            if not st.node(name, [name], None, idx):
                return st
            continue
        err = _er_relation_line(line, st, idx)
        if err is not None:
            return st
    if not started:
        st.error("missing_header", 1)
        return st
    if st.open_entity is not None:
        st.error("unclosed_block", st.open_line)
        return st
    return st


def _er_box_size(st, nid):
    """The box of one entity: the header (the name and its padding)
    against the attribute table (the columns type, name and key, the
    gaps of 16 and the padding of 16 on one side)."""
    rows = st.attrs.get(nid, [])
    header_w = _mermaid_text_width([nid]) + 2 * ER_BOX_PAD_X
    if not rows:
        return float(header_w), ER_ENTITY_HEADER_H
    w_type = max(_mermaid_text_width([r["type"]]) for r in rows)
    w_name = max(_mermaid_text_width([r["name"]]) for r in rows)
    table_w = ER_BOX_PAD_X + w_type + ER_COL_GAP + w_name
    key_rows = [", ".join(r["keys"]) for r in rows if r["keys"]]
    if key_rows:
        table_w += ER_COL_GAP + max(_mermaid_text_width([k])
                                    for k in key_rows)
    table_w += ER_BOX_PAD_X
    return float(max(header_w, table_w)), \
        ER_ENTITY_HEADER_H + ER_ATTR_ROW_H * len(rows)


def _er_end_marks(point, other, kind):
    """The marks of one line end: `point` sits on the box edge and
    `other` is the next point of the line (away from the box).  The two
    ticks, the crow's foot lines and the open circles carry the edge
    class."""
    dx = other[0] - point[0]
    dy = other[1] - point[1]
    length = (dx * dx + dy * dy) ** 0.5
    if length == 0:
        dx, dy, length = 0.0, 1.0, 1.0
    ux, uy = dx / length, dy / length
    px, py = -uy, ux

    def at(t, s):
        return (point[0] + ux * t + px * s, point[1] + uy * t + py * s)

    def line(a, b):
        return ('<line class="edge" x1="%s" y1="%s" x2="%s" y2="%s" '
                'stroke="currentColor"/>'
                % (_m1(a[0]), _m1(a[1]), _m1(b[0]), _m1(b[1])))

    def circle(center):
        return ('<circle class="edge" cx="%s" cy="%s" r="%s" '
                'fill="none" stroke="currentColor"/>'
                % (_m1(center[0]), _m1(center[1]), _m1(ER_CIRCLE_R)))

    out = []
    if kind == "one":
        for t in (ER_TICK_NEAR, ER_TICK_FAR):
            out.append(line(at(t, -ER_TICK_HALF), at(t, ER_TICK_HALF)))
    elif kind == "zero_one":
        out.append(line(at(ER_TICK_NEAR, -ER_TICK_HALF),
                        at(ER_TICK_NEAR, ER_TICK_HALF)))
        out.append(circle(at(ER_CIRCLE_ZERO, 0.0)))
    else:
        apex = at(ER_FOOT_APEX, 0.0)
        out.append(line(apex, at(0.0, -ER_FOOT_SPREAD)))
        out.append(line(apex, at(0.0, 0.0)))
        out.append(line(apex, at(0.0, ER_FOOT_SPREAD)))
        if kind == "zero_many":
            out.append(circle(at(ER_CIRCLE_MANY, 0.0)))
        else:
            out.append(line(at(ER_TICK_ONE, -ER_TICK_HALF),
                            at(ER_TICK_ONE, ER_TICK_HALF)))
    return out


def _er_entity_box(box, st):
    """The SVG elements of one entity box (the name header and the
    attribute rows; the box keeps `currentColor` and no fill)."""
    nid = box[4]
    x, y, w, h = box[0], box[1], box[2], box[3]
    rows = st.attrs.get(nid, [])
    out = ['<g class="node entity">',
           '<rect x="%s" y="%s" width="%s" height="%s" fill="none" '
           'stroke="currentColor"/>'
           % (_m1(x), _m1(y), _m1(w), _m1(h)),
           '<text class="entity-name" x="%s" y="%s" text-anchor="middle" '
           'fill="currentColor" font-size="14">%s</text>'
           % (_m1(x + w / 2.0), _m1(y + ER_ENTITY_HEADER_H / 2.0 + 5.0),
              _html_escape(nid))]
    if rows:
        w_type = max(_mermaid_text_width([r["type"]]) for r in rows)
        w_name = max(_mermaid_text_width([r["name"]]) for r in rows)
        has_keys = any(r["keys"] for r in rows)
        x_type = x + ER_BOX_PAD_X
        x_name = x_type + w_type + ER_COL_GAP
        x_key = x_name + w_name + ER_COL_GAP
        for i, row in enumerate(rows):
            base = y + ER_ENTITY_HEADER_H + i * ER_ATTR_ROW_H \
                + ER_ATTR_ROW_H / 2.0 + 5.0
            out.append('<text class="entity-attr" x="%s" y="%s" '
                       'fill="currentColor" font-size="14">%s</text>'
                       % (_m1(x_type), _m1(base), _html_escape(row["type"])))
            out.append('<text class="entity-attr" x="%s" y="%s" '
                       'fill="currentColor" font-size="14">%s</text>'
                       % (_m1(x_name), _m1(base), _html_escape(row["name"])))
            if has_keys and row["keys"]:
                out.append('<text class="entity-attr" x="%s" y="%s" '
                           'fill="currentColor" font-size="14">%s</text>'
                           % (_m1(x_key), _m1(base),
                              _html_escape(", ".join(row["keys"]))))
    out.append("</g>")
    return out


def _er_svg(st, lang, marker_id="arrow"):
    """The deterministic SVG of one parsed ER diagram (the layered
    placement of 0.28.0 places the entity boxes; the relation lines
    close with the crow's foot marks and no marker, so the SVG carries
    no `id`)."""
    for nid in st.node_order:
        w, h = _er_box_size(st, nid)
        st.nodes[nid]["fixed"] = (w, h)
    layout = _mermaid_layout(st, st.direction in ("lr", "rl"))
    (boxes_by_id, _layer_of, _rows, _band_bottom, _mid, extent_within,
     extent_layer, points, grow) = layout
    extent_layer = extent_layer + grow
    boxes, points, canvas_w, canvas_h = _mermaid_transform(
        st.direction, [boxes_by_id[nid] for nid in st.node_order],
        points, extent_within, extent_layer)
    canvas_w = canvas_w + 2 * MERMAID_CANVAS_MARGIN
    canvas_h = canvas_h + 2 * MERMAID_CANVAS_MARGIN
    for box in boxes:
        box[0] = box[0] + MERMAID_CANVAS_MARGIN
        box[1] = box[1] + MERMAID_CANVAS_MARGIN
    points = [[(p[0] + MERMAID_CANVAS_MARGIN, p[1] + MERMAID_CANVAS_MARGIN)
               for p in run] for run in points]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" '
           'viewBox="0.0 0.0 %s %s" width="%s" height="%s" role="img" '
           'aria-label="%s">'
           % (_m1(canvas_w), _m1(canvas_h), _m1(canvas_w), _m1(canvas_h),
              _html_escape(MERMAID_WORDS["aria-er"][lang],
                           with_quote=True))]
    for edge, run in zip(st.edges, points):
        d = "M%s %s" % (_m1(run[0][0]), _m1(run[0][1]))
        for p in run[1:]:
            d += " L%s %s" % (_m1(p[0]), _m1(p[1]))
        attrs = ['<path class="edge" d="%s" fill="none" '
                 'stroke="currentColor"' % d]
        if edge["style"] == "dotted":
            attrs.append(' stroke-dasharray="%s"' % ER_DASHARRAY)
        out.append("".join(attrs) + "/>")
        out.extend(_er_end_marks(run[0], run[1], edge["end_src"]))
        out.extend(_er_end_marks(run[-1], run[-2], edge["end_dst"]))
        if edge["label"]:
            mid = _mermaid_polyline_mid(run)
            out.append(_mermaid_text_element(edge["label"], mid[0],
                                             mid[1] + 5.0, "edge-label"))
    for box in boxes:
        out.extend(_er_entity_box(box, st))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _chart_check_findings(note):
    """The chart findings of one note.

    One `chart_syntax_error` per fatal error word of every ` ```chart `
    block and one `chart_unsupported` per notice; the finding line is
    the note line of the code line (the block parser keeps the note
    numbering)."""
    out = []
    for block in find_chart_blocks("\n".join(note["lines"])):
        result = render_chart(block["body"])
        for error in result["errors"]:
            out.append({"note": note["rel"],
                        "line": block["start"] + error["line"],
                        "kind": "chart_syntax_error",
                        "name": error["word"]})
        for notice in result["notices"]:
            out.append({"note": note["rel"],
                        "line": block["start"] + notice["line"],
                        "kind": "chart_unsupported",
                        "name": notice["kind"]})
    return out


# ---------------------------------------------------------- diagram command
DIAGRAM_INPUT_WORDS = ("input_not_found", "not_a_directory", "block_not_found",
                       "output_exists", "unsupported_encoding", "too_large",
                       "unreadable", "invalid_option")


def _run_diagram_command(rest, fmt):
    """The `diagram` command: one mermaid block (or one bare code text)
    renders to the deterministic SVG.

    Exit codes: 0 = drawn without notices, 1 = the closed error or
    notice words rode along (the drawable part still drew), 2 = the
    input is wrong (the file, the block, the output path)."""
    source = None
    block = 1
    out_path = None
    lang = "ja"
    missing_value = False
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--block":
            if i + 1 >= len(rest):
                missing_value = True
                break
            block = rest[i + 1]
            i += 2
            continue
        if a in ("-o", "--out"):
            if i + 1 >= len(rest):
                missing_value = True
                break
            out_path = rest[i + 1]
            i += 2
            continue
        if a == "--lang":
            if i + 1 >= len(rest):
                missing_value = True
                break
            lang = rest[i + 1]
            i += 2
            continue
        if a.startswith("--") or a == "-o":
            i += 1
            continue
        source = a
        i += 1
    if missing_value or lang not in MERMAID_LANGS or \
            (block is not None and not str(block).isdigit()) or \
            source is None:
        data = _error_dict("diagram", "invalid_option")
        _write_out(_dump_json(data) if fmt == "json" else
                   b"sieve-notes: error: invalid_option\n")
        return 2
    block = int(block)
    path = Path(source)
    if not path.exists():
        word = "input_not_found"
    elif not path.is_file():
        word = "not_a_directory"
    elif out_path is not None and Path(out_path).exists():
        word = "output_exists"
    else:
        word = None
    if word is None:
        data, reason = _read_note_bytes(path, DEFAULT_MAX_FILE_BYTES)
        if reason is not None:
            word = reason
        else:
            text, decode_reason = _decode_policy(data)
            if decode_reason is not None:
                word = decode_reason
    if word is not None:
        data = _error_dict("diagram", word)
        _write_out(_dump_json(data) if fmt == "json" else
                   ("sieve-notes: error: %s\n" % word).encode("utf-8"))
        return 2
    # 0.30.0: the mermaid and the chart fences share one 1-based count
    # (the order of the note); a note without chart fences keeps the
    # count of 0.29.0
    blocks = [dict(block_row, kind="mermaid")
              for block_row in find_mermaid_blocks(text)]
    blocks += [dict(block_row, kind="chart")
               for block_row in find_chart_blocks(text)]
    blocks.sort(key=lambda block_row: block_row["start"])
    kind = "mermaid"
    if blocks:
        if block < 1 or block > len(blocks):
            word = "block_not_found"
        else:
            code = blocks[block - 1]["body"]
            kind = blocks[block - 1]["kind"]
    else:
        nodes, _ = _parse_document(_normalize_text(text))
        if any(node["type"] == "code" and not node.get("indented")
               for node in nodes):
            word = "block_not_found"
        else:
            # a bare code text: the first line names the notation (the
            # chart notation opens with the `type:` key)
            first = ""
            for raw in text.split("\n"):
                if raw.strip():
                    first = raw.strip()
                    break
            kind = "chart" if first.startswith("type:") else "mermaid"
            code = text
    if word is not None:
        data = _error_dict("diagram", word)
        _write_out(_dump_json(data) if fmt == "json" else
                   ("sieve-notes: error: %s\n" % word).encode("utf-8"))
        return 2
    result = (render_chart(code, lang) if kind == "chart"
              else render_mermaid(code, lang))
    lines = []
    for word_error in result["errors"]:
        lines.append("error %s line %d"
                     % (word_error["word"], word_error["line"]))
    for notice in result["notices"]:
        lines.append("notice %s line %d"
                     % (notice["kind"], notice["line"]))
    if fmt == "json":
        data = {"notes_version": NOTES_VERSION, "command": "diagram",
                "ok": not result["errors"] and not result["notices"],
                "notices": len(result["notices"]),
                "errors": len(result["errors"])}
        if "sections" in result:
            # 0.31.0: the gantt carries the section and the task counts
            data["sections"] = result["sections"]
            data["tasks"] = result["tasks"]
        elif "entities" in result:
            # 0.31.0: the ER diagram carries the entity and the relation
            # counts
            data["entities"] = result["entities"]
            data["relations"] = result["relations"]
        elif "series" in result:
            # 0.30.0: the chart and the pie carry the data counts (the
            # flowcharts and the state diagrams keep the node counts)
            data["series"] = result["series"]
            data["points"] = result["points"]
        else:
            data["nodes"] = result["nodes"]
            data["edges"] = result["edges"]
        # 0.29.0: the output path rides along the JSON form too (the
        # SVG file is written when the block drew, the summary stays on
        # the standard output)
        if out_path is not None and result["svg"] is not None:
            Path(out_path).write_bytes(result["svg"].encode("utf-8"))
        _write_out(_dump_json(data))
    elif result["svg"] is not None:
        if out_path is not None:
            Path(out_path).write_bytes(result["svg"].encode("utf-8"))
        else:
            _write_out(result["svg"].encode("utf-8"))
        if lines:
            _write_out(("\n".join(lines) + "\n").encode("utf-8"))
    else:
        _write_out(("\n".join(lines) + "\n").encode("utf-8"))
    if result["errors"]:
        return 1
    if result["notices"]:
        return 1
    return 0


def _check_destination(dest):
    """None when the destination folder is acceptable, else the reason word."""
    if dest == "":
        return "bad_destination"
    if dest == ".":
        return None
    if dest.startswith("/") or "\\" in dest:
        return "bad_destination"
    for seg in dest.split("/"):
        if seg in ("", ".", ".."):
            return "bad_destination"
        if seg.split(".")[0].upper() in _WINDOWS_RESERVED:
            return "bad_destination"
    return None


def _parse_predicate(pred):
    """Parse one predicate expression (`name:GLOB`, `orphan`, ...).

    Returns (word, arg, reason): reason is None, or a word of the rule-defect
    vocabulary (the same words a defective `plan --rules` line reports).
    Shared by `plan --rules` and `find --where`.
    """
    word, colon, arg = pred.partition(":")
    if not colon:
        if pred in ("orphan", "any"):
            return pred, "", None
        if pred in PLAN_PREDICATES:
            return pred, "", "bad_syntax"
        return pred, "", "unknown_predicate"
    arg = arg.strip()
    if word not in PLAN_PREDICATES or word in ("orphan", "any"):
        return word, arg, "unknown_predicate"
    if word in ("name", "path"):
        if not arg:
            return word, arg, "bad_glob"
    elif word == "property":
        key, eq, value = arg.partition("=")
        if not eq or not key.strip():
            return word, arg, "bad_syntax"
        arg = (key.strip(), value)
    elif word == "tag":
        if arg.startswith("#"):
            arg = arg[1:]
        while arg.endswith("/"):
            arg = arg[:-1]
        arg = _tag_key(arg)
        if not _valid_tag_name(arg):
            return word, arg, "bad_syntax"
    else:  # links-to / linked-from
        if not arg:
            return word, arg, "bad_syntax"
    return word, arg, None


def _parse_rules(text):
    """Parse the rules file text; returns (rules, error).

    rules is a list of (line number, predicate word, argument, destination).
    error is None or {"line": N, "reason": word} (the first defect wins).
    """
    rules = []
    for lineno, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if line == "" or line.startswith("#"):
            continue
        if len(rules) >= MAX_RULE_LINES:
            return rules, {"line": lineno, "reason": "too_many_rules"}
        head, sep, dest = line.partition("=>")
        if not sep:
            return rules, {"line": lineno, "reason": "bad_syntax"}
        pred = head.strip()
        dest = dest.strip()
        reason = _check_destination(dest)
        if reason is not None:
            return rules, {"line": lineno, "reason": reason}
        word, arg, reason = _parse_predicate(pred)
        if reason is not None:
            return rules, {"line": lineno, "reason": reason}
        rules.append((lineno, word, arg, dest))
    return rules, None


def _resolve_note_name(vault_index, name):
    """The single note a wikilink-form NAME resolves to, or None."""
    kind, path_part, _frag = _classify_link_target(name)
    if kind != "note":
        return None
    path_part = _normalize_link_path(path_part, "")
    if not path_part or _SCHEME_RE.match(path_part):
        return None
    if "/" in path_part:
        hits = vault_index.resolve_note_target(path_part, "")
    else:
        hits = vault_index.resolve_note_basename(path_part)
    if len(hits) == 1:
        return hits[0]["rel"]
    return None


def _state_counts(states):
    counts = {state: 0 for state in LINK_STATES}
    for state in states:
        counts[state] += 1
    return counts


def _vault_link_states(vault, moves):
    """Resolve every link of the vault, with the given moves applied.

    Returns one (state, target) pair per row of _resolved_rows, in the same
    order; targets are the paths of the vault that was resolved (pre-move
    for the before-run, post-move for the after-run).
    """
    index = _VaultIndex()
    for note in vault["notes"]:
        rel = moves.get(note["rel"], note["rel"])
        index.notes.append({k: v for k, v in note.items() if k != "rel"} |
                           {"rel": rel})
    index.attachments = vault["attachments"]
    index.block_ids = {}
    for note in index.notes:
        for bid in note["block_ids"]:
            index.block_ids.setdefault(bid, []).append(note["rel"])
    states = []
    for note in vault["notes"]:
        rel = moves.get(note["rel"], note["rel"])
        for line_no, link_type, raw_target in note["links"]:
            states.append(_resolve_one(link_type, raw_target, rel, index))
    return states


def _predicate_matchers(vault, specs, aliases=False, rows=None):
    """One matcher per predicate spec (the same predicate interpretation
    that `plan --rules` and `find --where` share).

    specs is a list of (word, arg) pairs already validated by
    `_parse_predicate`. Returns (matchers, rows): one matcher per spec, in
    the same order, and the resolved note-to-note link rows the matchers
    were built from. With `aliases`, broken name-only links fall back to
    the frontmatter `aliases` values (see `_resolve_detailed`). `rows`
    hands in link rows that another caller already resolved (the saved
    searches build one row set and evaluate every search against it); the
    rows must come from the same vault without `aliases`.
    """
    if rows is None:
        rows = _resolved_rows(vault, aliases=aliases)
    outgoing, incoming = _link_maps(rows)
    outgoing_sets = {}
    for src, _l, _lt, dst in rows:
        outgoing_sets.setdefault(src, set()).add(dst)
    matchers = []
    for word, arg in specs:
        if word == "name":
            glob = _fold_key(arg)
            matchers.append(lambda n, g=glob:
                            fnmatch.fnmatchcase(_fold_key(_note_name(
                                n["rel"])), g))
        elif word == "path":
            glob = _fold_key(arg)
            matchers.append(lambda n, g=glob:
                            fnmatch.fnmatchcase(_fold_key(n["rel"]), g))
        elif word == "property":
            key, value = arg
            matchers.append(lambda n, k=_fold_key(key),
                            v=_fold_key(value):
                            n["dialect"] != "outline" and
                            n["frontmatter"].get(k) == v)
        elif word == "links-to":
            target = _resolve_note_name(vault["index"], arg)
            matchers.append(lambda n, t=target:
                            t is not None and
                            t in outgoing_sets.get(n["rel"], ()))
        elif word == "linked-from":
            target = _resolve_note_name(vault["index"], arg)
            matchers.append(lambda n, t=target:
                            t is not None and
                            n["rel"] in outgoing_sets.get(t, ()))
        elif word == "tag":
            matchers.append(lambda n, t=arg:
                            t in n["tag_data"]["names"] or
                            any(k.startswith(t + "/")
                                for k in n["tag_data"]["names"]))
        elif word == "orphan":
            matchers.append(lambda n: incoming.get(n["rel"], 0) == 0)
        else:  # any
            matchers.append(lambda n: True)
    return matchers, rows


def _plan_rules(vault, rules, scope_segs, strict, explain=False):
    """Plan the placement of the in-scope notes; returns the contract dict.

    With `explain`, the result also carries `rule_matches` (one row per
    rule; `matched` is the number of notes the rule decided, so the sum of
    the matched counts is the notes minus the unmatched ones) and
    `unmatched_notes` (one row per unmatched note, in vault order).
    """
    notes_in = [n for n in vault["notes"]
                if _in_scope(n["rel"], scope_segs)]
    specs = [(word, arg) for _lineno, word, arg, _dest in rules]
    rule_matchers, _rows = _predicate_matchers(vault, specs)
    matchers = [(rules[i][0], rules[i][3], rule_matchers[i])
                for i in range(len(rules))]
    rows = _all_link_rows(vault)

    existing = {_fold_key(rel) for rel in vault["files"]}
    taken = set()
    plans = []
    counts = {state: 0 for state in PLAN_STATES}
    rule_matched = [0] * len(rules)
    unmatched_notes = []
    for note in notes_in:
        dest = None
        rule = None
        for i, (lineno, dest_rule, match) in enumerate(matchers):
            if match(note):
                dest = dest_rule
                rule = lineno
                rule_matched[i] += 1
                break
        if dest is None:
            counts["unmatched"] += 1
            if explain:
                unmatched_notes.append({"path": note["rel"]})
            continue
        current = _note_folder(note["rel"])
        if _fold_key(dest) == _fold_key(current):
            counts["stay"] += 1
            continue
        base = note["rel"].rsplit("/", 1)[-1]
        new_rel = base if dest == "." else dest + "/" + base
        if _fold_key(new_rel) in existing or _fold_key(new_rel) in taken:
            counts["blocked_collision"] += 1
            plans.append({"path": note["rel"],
                          "state": "blocked_collision",
                          "destination": dest, "rule": rule})
        else:
            counts["move"] += 1
            taken.add(_fold_key(new_rel))
            plans.append({"path": note["rel"], "state": "move",
                          "destination": dest, "rule": rule})
    moves = {}
    for plan in plans:
        if plan["state"] == "move":
            base = plan["path"].rsplit("/", 1)[-1]
            dest = plan["destination"]
            moves[plan["path"]] = base if dest == "." else dest + "/" + base
    before = _vault_link_states(vault, {})
    after = _vault_link_states(vault, moves)
    transitions = {}
    changed = []
    for index, (src, line, lt, _raw) in enumerate(rows):
        b_state, b_target = before[index]
        a_state, a_target = after[index]
        if b_state == a_state:
            continue
        key = f"{b_state}→{a_state}"
        transitions[key] = transitions.get(key, 0) + 1
        changed.append({"note": src, "line": line, "link_type": lt,
                        "from": b_target, "to": a_target})
    changed.sort(key=lambda r: (r["note"], r["line"], r["link_type"],
                                r["from"] or "", r["to"] or ""))
    exit_code = 0
    if strict and (counts["move"] or counts["blocked_collision"]):
        exit_code = 1
    result = {"notes_version": NOTES_VERSION, "command": "plan",
              "mode": "rules", "exit_code": exit_code,
              "totals": {"notes": len(notes_in), **counts},
              "plans": plans, "links_before": _state_counts(
                  [s for s, _t in before]),
              "links_after": _state_counts([s for s, _t in after]),
              "transitions": transitions, "changed_links": changed}
    if explain:
        result["rule_matches"] = [
            {"rule": rules[i][0], "matched": rule_matched[i]}
            for i in range(len(rules))]
        result["unmatched_notes"] = unmatched_notes
    return result


def _plan_order(vault, key, ref_text, scope_segs, reverse):
    """Rank the in-scope notes per folder; returns the contract dict."""
    notes_in = [n for n in vault["notes"]
                if _in_scope(n["rel"], scope_segs)]
    rows = _resolved_rows(vault)
    outgoing, incoming = _link_maps(rows)
    rank_by_rel = {}
    unresolved = 0
    if ref_text is not None:
        position = 0
        for raw in ref_text.split("\n"):
            line = raw.strip()
            if line == "":
                continue
            target = _resolve_note_name(vault["index"], line)
            if target is None or target in rank_by_rel:
                unresolved += 1
                continue
            position += 1
            rank_by_rel[target] = position
        unlisted = [n["rel"] for n in notes_in if n["rel"] not in rank_by_rel]
        for rel in _fold_sorted(unlisted):
            position += 1
            rank_by_rel[rel] = position
    folders = {}
    for n in notes_in:
        folders.setdefault(_note_folder(n["rel"]), []).append(n)
    ordered = (["."] if "." in folders else []) + \
        [f for f in _fold_sorted(folders) if f != "."]
    out_folders = []
    for folder in ordered:
        members = folders[folder]
        if ref_text is not None:
            members = sorted(members, key=lambda n: (rank_by_rel[n["rel"]],
                                                     _fold_key(n["rel"])))
            values = None
        else:
            base = sorted(members, key=lambda n: _fold_key(n["rel"]))
            if key == "name":
                members = sorted(base, key=lambda n: _fold_key(
                    _note_name(n["rel"])), reverse=reverse)
            elif key == "links":
                members = sorted(base, key=lambda n: outgoing.get(
                    n["rel"], 0), reverse=not reverse)
            elif key == "backlinks":
                members = sorted(base, key=lambda n: incoming.get(
                    n["rel"], 0), reverse=not reverse)
            elif key == "heading":
                heads = sorted([n for n in base if n["headings"]],
                               key=lambda n: _fold_key(n["headings"][0]),
                               reverse=reverse)
                members = heads + [n for n in base if not n["headings"]]
            else:  # size
                members = sorted(base, key=lambda n: n["size"],
                                 reverse=not reverse)
            values = {
                "name": lambda n: _note_name(n["rel"]),
                "links": lambda n: outgoing.get(n["rel"], 0),
                "backlinks": lambda n: incoming.get(n["rel"], 0),
                "heading": lambda n: n["headings"][0] if n["headings"]
                else None,
                "size": lambda n: n["size"],
            }[key]
        notes_out = []
        for i, m in enumerate(members, 1):
            if ref_text is not None:
                rank = rank_by_rel[m["rel"]]
                value = None
            else:
                rank = i
                value = values(m)
            notes_out.append({"rank": rank, "path": m["rel"],
                              "value": value})
        out_folders.append({"folder": folder, "notes": notes_out})
    return {"notes_version": NOTES_VERSION, "command": "plan",
            "mode": "order",
            "key": None if ref_text is not None else key,
            "folders": out_folders, "unresolved_lines": unresolved,
            "exit_code": 0}


def _plan_text_rules(data):
    lines = [
        f"notes {data['totals']['notes']}",
        f"move {data['totals']['move']}",
        f"stay {data['totals']['stay']}",
        f"unmatched {data['totals']['unmatched']}",
        f"blocked_collision {data['totals']['blocked_collision']}",
        "links_before " + " ".join(
            f"{k}={data['links_before'][k]}" for k in LINK_STATES),
        "links_after " + " ".join(
            f"{k}={data['links_after'][k]}" for k in LINK_STATES),
    ]
    for row in data.get("rule_matches", []):
        lines.append(f"rule {row['rule']} matched={row['matched']}")
    for b in LINK_STATES:
        for a in LINK_STATES:
            key = f"{b}→{a}"
            if key in data["transitions"]:
                lines.append(f"transitions {key}="
                             f"{data['transitions'][key]}")
    for plan in data["plans"]:
        if plan["state"] == "move":
            lines.append(f"move {plan['path']} -> {plan['destination']} "
                         f"rule={plan['rule']}")
    for plan in data["plans"]:
        if plan["state"] == "blocked_collision":
            lines.append(f"blocked_collision {plan['path']} -> "
                         f"{plan['destination']} rule={plan['rule']}")
    for row in data.get("unmatched_notes", []):
        lines.append(f"unmatched {row['path']}")
    for row in data["changed_links"]:
        lines.append(
            f"changed {row['note']}:{row['line']} {row['link_type']} "
            f"from={row['from'] or '-'} to={row['to'] or '-'}")
    return "\n".join(lines) + "\n"


def _plan_text_order(data):
    lines = []
    for folder in data["folders"]:
        lines.append(f"folder {folder['folder']}")
        for note in folder["notes"]:
            if note["value"] is None:
                if data["key"] is None:
                    lines.append(f"  {note['rank']} {note['path']}")
                else:
                    lines.append(f"  {note['rank']} {note['path']} -")
            else:
                lines.append(f"  {note['rank']} {note['path']} "
                             f"{note['value']}")
    return "\n".join(lines) + "\n"


def plan_vault(path, *, rules_text=None, order=None, order_file_text=None,
               scope=None, reverse=False, strict=False, explain=False,
               include_hidden_dirs=False):
    """Plan the placement or the order of the in-scope notes (the same shape
    as the CLI). Nothing is moved and no file is written."""
    root = Path(path)
    if not root.exists():
        return _error_dict("plan", "input_not_found")
    if not root.is_dir():
        return _error_dict("plan", "not_a_directory")
    modes = [m for m, has in (("rules", rules_text is not None),
                              ("order", order is not None),
                              ("order-file", order_file_text is not None))
             if has]
    if len(modes) != 1:
        return _error_dict("plan", "invalid_option")
    if reverse and modes[0] != "order":
        return _error_dict("plan", "invalid_option")
    if strict and modes[0] != "rules":
        return _error_dict("plan", "invalid_option")
    if explain and modes[0] != "rules":
        return _error_dict("plan", "invalid_option")
    scope_segs = _scope_segments(scope)
    if scope_segs is None:
        return _error_dict("plan", "invalid_option")
    if scope_segs:
        scope_dir = root.joinpath(*scope_segs)
        if not scope_dir.exists():
            return _error_dict("plan", "input_not_found")
        if not scope_dir.is_dir():
            return _error_dict("plan", "not_a_directory")
    if modes[0] == "rules":
        data, reason = _decode_policy(rules_text.encode("utf-8")
                                      if isinstance(rules_text, str)
                                      else rules_text)
        if data is None:
            return dict(_error_dict("plan", "unsupported_encoding"),
                        **({"line": 0, "reason": "unsupported_encoding"}
                           if False else {}))
        rules, error = _parse_rules(data)
        if error is not None:
            result = _error_dict("plan", "invalid_rules")
            result["line"] = error["line"]
            result["reason"] = error["reason"]
            return result
        vault = _load_vault(root, include_hidden_dirs=include_hidden_dirs)
        return _plan_rules(vault, rules, scope_segs, strict, explain=explain)
    vault = _load_vault(root, include_hidden_dirs=include_hidden_dirs)
    if modes[0] == "order":
        if order not in PLAN_ORDER_KEYS:
            return _error_dict("plan", "invalid_option")
        return _plan_order(vault, order, None, scope_segs, reverse)
    data, reason = _decode_policy(order_file_text.encode("utf-8")
                                  if isinstance(order_file_text, str)
                                  else order_file_text)
    if data is None:
        return _error_dict("plan", "unsupported_encoding")
    return _plan_order(vault, None, data, scope_segs, False)


def _emit_graph(data, fmt, out_used):
    """Print the graph result (silent when -o wrote the file)."""
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            _write_out((f"sieve-notes: error: {data['error']}\n"
                        ).encode("utf-8"))
        return
    if not out_used:
        _write_out(data["output_text"].encode("utf-8"))


def _run_graph_command(rest):
    view = None
    fmt = None
    out_path = None
    scope = None
    depth = None
    max_nodes = None
    no_names = False
    include_hidden = False
    aliases = False
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--view":
            view = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--format":
            fmt = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "-o":
            out_path = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--scope":
            scope = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--depth":
            depth = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--max-nodes":
            max_nodes = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--no-names":
            no_names = True
            i += 1
        elif a == "--include-hidden-dirs":
            include_hidden = True
            i += 1
        elif a == "--aliases":
            aliases = True
            i += 1
        elif a.startswith("-"):
            i += 1
        else:
            cleaned.append(a)
            i += 1
    if "" in (view, fmt, depth, max_nodes, scope, out_path):
        _emit_graph(_error_dict("graph", "invalid_option"), fmt or "svg",
                    False)
        return 2
    if not cleaned:
        _emit_graph(_error_dict("graph", "invalid_option"), fmt or "svg",
                    False)
        return 2
    depth_val = 1
    if depth is not None:
        try:
            depth_val = int(depth)
        except ValueError:
            _emit_graph(_error_dict("graph", "invalid_option"),
                        fmt or "svg", False)
            return 2
    max_val = GRAPH_MAX_NODES_DEFAULT
    if max_nodes is not None:
        try:
            max_val = int(max_nodes)
        except ValueError:
            _emit_graph(_error_dict("graph", "invalid_option"),
                        fmt or "svg", False)
            return 2
    data = graph_vault(cleaned[0], view=view or "links", fmt=fmt or "svg",
                       scope=scope, depth=depth_val, max_nodes=max_val,
                       no_names=no_names,
                       include_hidden_dirs=include_hidden, out_path=out_path,
                       aliases=aliases)
    _emit_graph(data, fmt or "svg", out_path is not None)
    return data["exit_code"]


def _emit_plan(data, fmt):
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            line = f"sieve-notes: error: {data['error']}"
            if data["error"] == "invalid_rules":
                line += f" line={data['line']} reason={data['reason']}"
            _write_out((line + "\n").encode("utf-8"))
        return
    if fmt == "json":
        _write_out(_dump_json(data))
    else:
        text = _plan_text_rules(data) if data["mode"] == "rules" \
            else _plan_text_order(data)
        _write_out(text.encode("utf-8"))


def _run_plan_command(rest, fmt):
    rules = None
    order = None
    order_file = None
    reverse = False
    strict = False
    explain = False
    scope = None
    include_hidden = False
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--rules":
            rules = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--order":
            order = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--order-file":
            order_file = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--scope":
            scope = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--reverse":
            reverse = True
            i += 1
        elif a == "--strict":
            strict = True
            i += 1
        elif a == "--explain":
            explain = True
            i += 1
        elif a == "--include-hidden-dirs":
            include_hidden = True
            i += 1
        elif a.startswith("-"):
            i += 1
        else:
            cleaned.append(a)
            i += 1
    if "" in (rules, order, order_file, scope) or not cleaned or \
            fmt not in ("text", "json"):
        _emit_plan(_error_dict("plan", "invalid_option"), fmt)
        return 2
    given = sum(1 for v in (rules, order, order_file) if v is not None)
    if given != 1:
        _emit_plan(_error_dict("plan", "invalid_option"), fmt)
        return 2
    rules_bytes = None
    order_bytes = None
    if rules is not None:
        try:
            rules_bytes = Path(rules).read_bytes()
        except OSError:
            _emit_plan(_error_dict("plan", "input_not_found"), fmt)
            return 2
    if order_file is not None:
        try:
            order_bytes = Path(order_file).read_bytes()
        except OSError:
            _emit_plan(_error_dict("plan", "input_not_found"), fmt)
            return 2
    data = plan_vault(cleaned[0], rules_text=rules_bytes, order=order,
                      order_file_text=order_bytes, scope=scope,
                      reverse=reverse, strict=strict, explain=explain,
                      include_hidden_dirs=include_hidden)
    _emit_plan(data, fmt)
    return data["exit_code"]


# ---------------------------------------------------------------- diagnose, find and diff


def diagnose_vault(path, *, include_hidden_dirs=False,
                   max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                   max_files=DEFAULT_MAX_FILES, no_names=False,
                   checks=(), require_keys=(), aliases=False,
                   properties=False, properties_schema=None,
                   searches=False, searches_file=None):
    """Observe the health findings of a vault (the same shape as the CLI).

    One finding per broken or ambiguous link, per missing fragment, per
    orphan note, per group of notes that share a name, per note without any
    non-blank character and per skipped file. Nothing is written.

    With ``checks`` containing ``"markdown"`` the report also carries the
    ``heading_jump`` and ``fence_no_language`` findings (a heading that
    jumps two or more levels deeper than the previous heading, and a code
    fence whose opening line carries no language). With ``checks``
    containing ``"attachments"`` it carries one ``unreferenced_attachment"
    finding per attachment that no note references (the judgment of
    ``attachments_vault``). With ``checks`` containing ``"duplicates"`` it
    carries one ``duplicate_note_content`` finding per group of readable
    notes whose body content is equal (the sha256 of the stripped body is
    the ``name``, the group members are in ``paths``). With ``require_keys``
    the report also carries one ``missing_front_key`` finding per note
    whose frontmatter is missing a required key. The new kinds appear
    after the existing seven in ``FINDING_KINDS`` and in ``counts``; when
    all three keyword arguments are empty (the default) the output is
    byte-identical to the version without them. With ``aliases``, broken
    name-only links fall back to the frontmatter ``aliases`` values, so an
    alias-resolved link is no longer a ``broken_link`` finding.

    With ``properties`` the report also carries the four property finding
    kinds against the definition file (``properties_schema`` or the
    ``.sieve-notes/properties.json`` of the vault root; without either,
    only the variant spellings inside one note are reported). A malformed
    definition file refuses the run with the closed error word
    ``invalid_properties``. With ``checks`` containing ``chart`` the
    report also carries the ``chart_syntax_error`` and
    ``chart_unsupported`` findings of the `` ```chart `` blocks (the
    ``mermaid`` check rides the state diagrams and the pie charts since
    0.30.0). With ``searches`` the report also carries the two saved
    search findings against the definition file (``searches_file`` or the
    ``.sieve-notes/searches.json`` of the vault root): one
    ``search_invalid`` per search whose predicate breaks (the reason word
    of the ``find`` grammar rides the finding) and one ``search_empty``
    per well-formed search the current vault matches on no note (the
    finding line carries the number of the search in the file, and the
    note field carries the name). A malformed definition file refuses the
    run with the closed word of the defect. The findings observe only;
    nothing is written and no save is refused."""
    root = Path(path)
    if not root.exists():
        return _error_dict("diagnose", "input_not_found")
    if not root.is_dir():
        return _error_dict("diagnose", "not_a_directory")
    markdown_check = "markdown" in checks
    attachments_check = "attachments" in checks
    duplicates_check = "duplicates" in checks
    active_kinds = list(FINDING_KINDS[:7])
    if markdown_check:
        active_kinds.extend(FINDING_KINDS[7:9])
    if require_keys:
        active_kinds.append("missing_front_key")
    if attachments_check:
        active_kinds.append("unreferenced_attachment")
    if duplicates_check:
        active_kinds.append("duplicate_note_content")
    if properties:
        active_kinds.extend(PROP_FINDING_KINDS)
    if searches:
        active_kinds.extend(SEARCH_FINDING_KINDS)
    if "mermaid" in checks:
        active_kinds.extend(MERMAID_FINDING_KINDS)
    if "chart" in checks:
        active_kinds.extend(CHART_FINDING_KINDS)
    if "math" in checks:
        active_kinds.extend(MATH_FINDING_KINDS)
    files, excluded_dirs, symlink_skipped, symlink_rels = _walk_vault(
        root, include_hidden_dirs)
    truncated = []
    if len(files) > max_files:
        truncated = files[max_files:]
        files = files[:max_files]
    vault = _VaultIndex()
    for rel_path in files:
        if rel_path.lower().endswith(".md"):
            vault.notes.append({"rel": rel_path})
        else:
            vault.attachments.append({"rel": rel_path})
    skip_map = _observe_notes(root, vault, max_file_bytes)
    link_rows, _notes_sorted = _resolve_vault_links(vault, no_names,
                                                    aliases=aliases)

    findings = []
    kind_of_state = {"broken": "broken_link",
                     "ambiguous": "ambiguous_link",
                     "fragment_missing": "fragment_missing"}
    for row in link_rows:
        finding = {"note": row["note"], "line": row["line"],
                   "kind": kind_of_state[row["state"]]}
        if "name" in row:
            finding["name"] = row["name"]
        findings.append(finding)
    for note in vault.notes:
        if "links" not in note:
            continue
        if note.get("backlinks", 0) == 0:
            findings.append({"note": note["rel"], "line": 0,
                             "kind": "orphan_note"})
        if not any(not ch.isspace() for ch in "".join(note["lines"])):
            findings.append({"note": note["rel"], "line": 0,
                             "kind": "empty_note"})
    groups = {}
    for rel in files:
        if rel.lower().endswith(".md"):
            stem = rel.rsplit("/", 1)[-1]
            if stem.lower().endswith(".md"):
                stem = stem[:-3]
            groups.setdefault(_fold_key(stem), []).append(rel)
    for key in sorted(groups):
        members = sorted(groups[key])
        if len(members) >= 2:
            finding = {"note": members[0], "line": 0,
                       "kind": "duplicate_name", "paths": members}
            if not no_names:
                finding["name"] = key
            findings.append(finding)
    for rel in symlink_rels:
        findings.append({"note": rel, "line": 0, "kind": "skipped_file",
                         "name": "symlink_skipped"})
    for rel in truncated:
        findings.append({"note": rel, "line": 0, "kind": "skipped_file",
                         "name": "file_limit"})
    for rel, reason in sorted(skip_map.items()):
        findings.append({"note": rel, "line": 0, "kind": "skipped_file",
                         "name": reason})
    if markdown_check or require_keys:
        for note in vault.notes:
            if "lines" not in note:
                continue
            if markdown_check:
                findings.extend(_markdown_check_findings(note))
            if require_keys:
                findings.extend(_missing_front_key_findings(
                    note, require_keys))
    def_keys = None
    if properties:
        schema_path = properties_schema
        if schema_path is None:
            candidate = root / PROPERTIES_DEFINITION_RELPATH
            if candidate.exists():
                schema_path = candidate
        if schema_path is not None:
            loaded = load_properties_definition(schema_path)
            if loaded["error"] is not None:
                result = _error_dict("diagnose", "invalid_properties")
                result["key"] = loaded["error"]["key"]
                result["reason"] = loaded["error"]["reason"]
                return result
            def_keys = loaded["definition"]["keys"]
        else:
            def_keys = {}
        for note in vault.notes:
            if "lines" not in note:
                continue
            findings.extend(_properties_findings(note, def_keys))
    if "mermaid" in checks:
        for note in vault.notes:
            if "lines" not in note:
                continue
            findings.extend(_mermaid_check_findings(note))
    if "chart" in checks:
        for note in vault.notes:
            if "lines" not in note:
                continue
            findings.extend(_chart_check_findings(note))
    if "math" in checks:
        for note in vault.notes:
            if "lines" not in note:
                continue
            findings.extend(_math_check_findings(note))
    if searches:
        rows_saved, error = _searches_read_for_command(root, searches_file,
                                                       "diagnose")
        if error is not None:
            return error
        loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs,
                             max_file_bytes=max_file_bytes,
                             max_files=max_files)
        rows_resolved = _resolved_rows(loaded)
        for i, row in enumerate(rows_saved, 1):
            defect = _search_where_defect(row["where"])
            if defect is not None:
                findings.append({"note": row["name"], "line": i,
                                 "kind": "search_invalid",
                                 "reason": defect["word"]})
                continue
            matched = _search_matched_rels(loaded, _search_specs_of(row),
                                           rows_resolved)
            if not matched:
                findings.append({"note": row["name"], "line": i,
                                 "kind": "search_empty"})
    if attachments_check:
        refs = _referenced_attachments(vault)
        for rel in sorted(refs):
            if not refs[rel]:
                findings.append({"note": rel, "line": 0,
                                 "kind": "unreferenced_attachment"})
    if duplicates_check:
        findings.extend(_duplicate_note_content_findings(vault, no_names))
    kind_order = {k: i for i, k in enumerate(FINDING_KINDS)}
    findings.sort(key=lambda f: (f["note"], f["line"], kind_order[f["kind"]],
                                 f.get("name", "")))
    counts = {k: 0 for k in active_kinds}
    for finding in findings:
        counts[finding["kind"]] += 1
    return {"notes_version": NOTES_VERSION, "command": "diagnose",
            "totals": {"findings": len(findings),
                       "notes": len(vault.notes),
                       "excluded_dirs": excluded_dirs},
            "counts": counts, "findings": findings, "exit_code": 0}


def _mermaid_check_findings(note):
    """The mermaid findings of one note.

    One `mermaid_syntax_error` per fatal error word of every ` ```mermaid `
    block and one `mermaid_unsupported` per notice; the finding line is
    the note line of the code line (the block parser keeps the note
    numbering)."""
    out = []
    blocks = find_mermaid_blocks("\n".join(note["lines"]))
    for block in blocks:
        result = render_mermaid(block["body"])
        for error in result["errors"]:
            out.append({"note": note["rel"],
                        "line": block["start"] + error["line"],
                        "kind": "mermaid_syntax_error",
                        "name": error["word"]})
        for notice in result["notices"]:
            out.append({"note": note["rel"],
                        "line": block["start"] + notice["line"],
                        "kind": "mermaid_unsupported",
                        "name": notice["kind"]})
    return out


_MATH_CODE_SPAN_RE = re.compile(r"`[^`]*`")


def _inline_math_findings(note, lineno, line):
    """The `math_not_rendered` findings of the inline math of one line:
    the code spans and the hidden pairs mask away first, then the
    `$$...$$` and the `$...$` pairs follow the same boundary rules the
    inline renderer runs (no blank at the edges, no digit right after
    the closing dollar)."""
    work = _MATH_CODE_SPAN_RE.sub(lambda m: " " * len(m.group(0)), line)
    work = _PERCENT_PAIR_RE.sub(lambda m: " " * len(m.group(0)), work)
    spans = []
    i = 0
    n = len(work)
    while i < n:
        if work.startswith("$$", i):
            close = work.find("$$", i + 2)
            if close == -1:
                i += 2
                continue
            if work[i + 2:close].strip():
                spans.append(work[i + 2:close])
            i = close + 2
            continue
        if work[i] == "$":
            j = work.find("$", i + 1)
            if j == -1:
                i += 1
                continue
            if j == i + 1 or work[i + 1] in " \t" or work[j - 1] in " \t" \
                    or (j + 1 < n and work[j + 1].isdigit()):
                i += 1
                continue
            spans.append(work[i + 1:j])
            i = j + 1
        else:
            i += 1
    out = []
    for inner in spans:
        r = latex_to_mathml(inner)
        if r["state"] != "rendered":
            out.append({"note": note["rel"], "line": lineno,
                        "kind": "math_not_rendered",
                        "reason": r["reason"], "command": r["command"]})
    return out


def _math_check_findings(note):
    """The math findings of one note.

    One `math_not_rendered` finding per display and inline math
    expression `latex_to_mathml` cannot render; the finding carries the
    note, the note line, the reason and the command name (the body of
    the expression is not reported).  The verbatim ranges
    (frontmatter, code, comment, html) and the display-math lines stay
    out of the inline scan."""
    text = "\n".join(note["lines"])
    out = []
    covered = set()
    nodes, _lines = _parse_document(text)
    for node in nodes:
        if node["type"] in ("frontmatter", "code", "comment", "html"):
            covered.update(range(node["start"], node["end"] + 1))
        elif node["type"] == "math":
            covered.update(range(node["start"], node["end"] + 1))
            inner = _display_math_latex(node["lines"])
            r = latex_to_mathml(inner, display=True)
            if r["state"] != "rendered":
                out.append({"note": note["rel"], "line": node["start"],
                            "kind": "math_not_rendered",
                            "reason": r["reason"], "command": r["command"]})
    lines = _normalize_text(text).split("\n")
    for idx, line in enumerate(lines, 1):
        if idx in covered:
            continue
        out.extend(_inline_math_findings(note, idx, line))
    return out


def _markdown_check_findings(note):
    """The ``heading_jump`` and ``fence_no_language`` findings of one note.

    A heading that is two or more levels deeper than the previous heading
    of the same note is a ``heading_jump`` (the first heading is never
    compared). A code fence whose opening line carries no language is a
    ``fence_no_language``. Headings and fences inside comments or math
    blocks are not observed (the block parser already excludes them).
    """
    out = []
    nodes, _ = _parse_document("\n".join(note["lines"]))
    prev_level = None
    for node in nodes:
        if node["type"] == "heading":
            level = node["level"]
            if prev_level is not None and level >= prev_level + 2:
                out.append({"note": note["rel"], "line": node["start"],
                            "kind": "heading_jump",
                            "name": "%d-%d" % (prev_level, level)})
            prev_level = level
        elif node["type"] == "code":
            first = node["lines"][0]
            m = _FENCE_OPEN_RE.match(first)
            if m and m.group(2).strip() == "":
                out.append({"note": note["rel"], "line": node["start"],
                            "kind": "fence_no_language"})
    return out


def _missing_front_key_findings(note, require_keys):
    """One ``missing_front_key`` finding per required key the note lacks."""
    region = _frontmatter_region(note["lines"])
    present = set()
    if region is not None:
        start, end = region
        for line in note["lines"][start + 1:end]:
            key, sep, _value = line.partition(":")
            if sep:
                present.add(_fold_key(key.strip()))
    out = []
    for key in require_keys:
        if _fold_key(key) not in present:
            out.append({"note": note["rel"], "line": 1,
                        "kind": "missing_front_key", "name": key})
    return out


def _duplicate_note_content_findings(vault: _VaultIndex, no_names):
    """One ``duplicate_note_content`` finding per group of two or more
    readable notes whose body content is equal.

    The content is the note without the leading ``---`` block, with the
    newlines normalized to LF and the surrounding whitespace stripped, as
    UTF-8 bytes; its sha256 (hex, 64 digits) is the ``name`` and the
    ascending member paths are ``paths`` (the shape of a
    ``duplicate_name`` row, the folded name replaced by the checksum). A
    note whose stripped body is empty is not a member (the ``empty_note``
    kind reports it); a note that could not be read is not a member
    either."""
    bodies = {}
    for note in vault.notes:
        if "lines" not in note:
            continue
        region = _frontmatter_region(note["lines"])
        lines = note["lines"] if region is None \
            else note["lines"][region[1] + 1:]
        content = "\n".join(lines).strip()
        if not content:
            continue
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        bodies.setdefault(digest, []).append(note["rel"])
    out = []
    for digest in sorted(bodies):
        members = sorted(bodies[digest])
        if len(members) < 2:
            continue
        finding = {"note": members[0], "line": 0,
                   "kind": "duplicate_note_content", "paths": members}
        if not no_names:
            finding["name"] = digest
        out.append(finding)
    return out


def _parse_property_spec(text):
    """Parse one `--property` condition (`KEY` or `KEY=VALUE`).

    Returns ((key, value), reason): `value` is None for the existence
    form and the text after the first `=` otherwise; reason is None or
    the word `bad_syntax` (an empty key)."""
    key, eq, value = text.partition("=")
    key = key.strip()
    if not key:
        return (key, value), "bad_syntax"
    return (key, value if eq else None), None


def _note_matches_property(entries, key, value):
    """Whether one note's property entries satisfy one `--property`
    condition. The existence form matches any entry with the key; the
    `KEY=VALUE` form matches when a scalar value text is equal or the
    value is one of the elements of a list. The key text is compared as
    written, and an `empty` or `other` entry matches no value."""
    for e in entries:
        if e["key"] != key:
            continue
        if value is None:
            return True
        if e["type"] in ("string", "number", "boolean", "date"):
            if e["value"] == value:
                return True
        elif e["type"] == "list" and e["items"] and value in e["items"]:
            return True
    return False


def find_vault(path, *, predicates, properties=(), search=None,
               include_hidden_dirs=False,
               max_file_bytes=DEFAULT_MAX_FILE_BYTES,
               max_files=DEFAULT_MAX_FILES):
    """List the notes that match every condition (the same shape as the
    CLI).

    The predicates are the eight words of `plan` (see `_parse_predicate`);
    several `--where` values are joined with AND. The `properties` texts
    are `KEY` or `KEY=VALUE` conditions (see `_parse_property_spec`),
    joined with AND with each other and with the predicates. `search`
    names one saved search of the vault (`.sieve-notes/searches.json`; the
    name matches exactly) and rides the same AND: its predicates join the
    `--where` predicates, and a name the file does not carry is
    `name_not_found`. Nothing is written.
    """
    root = Path(path)
    if not root.exists():
        return _error_dict("find", "input_not_found")
    if not root.is_dir():
        return _error_dict("find", "not_a_directory")
    if not predicates and not properties and search is None:
        return _error_dict("find", "invalid_option")
    specs = []
    for i, text in enumerate(predicates, 1):
        word, arg, reason = _parse_predicate(text)
        if reason is not None:
            result = _error_dict("find", "invalid_option")
            result["where"] = i
            result["reason"] = reason
            return result
        specs.append((word, arg))
    prop_specs = []
    for i, text in enumerate(properties, 1):
        spec, reason = _parse_property_spec(text)
        if reason is not None:
            result = _error_dict("find", "invalid_option")
            result["property"] = i
            result["reason"] = reason
            return result
        prop_specs.append(spec)
    if search is not None:
        search_specs, error = _saved_search_specs(root, search, None, "find")
        if error is not None:
            return error
        specs = search_specs + specs
    loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs,
                         max_file_bytes=max_file_bytes,
                         max_files=max_files)
    matchers, _rows = _predicate_matchers(loaded, specs)
    matched = []
    for n in loaded["notes"]:
        if not all(match(n) for match in matchers):
            continue
        if prop_specs:
            entries = parse_properties("\n".join(n["lines"]))["entries"]
            if not all(_note_matches_property(entries, key, value)
                       for key, value in prop_specs):
                continue
        matched.append(n["rel"])
    return {"notes_version": NOTES_VERSION, "command": "find",
            "totals": {"notes": len(matched)},
            "notes": [{"path": rel} for rel in matched], "exit_code": 0}


def _diff_note_fields(row_a, row_b, tags_a, tags_b):
    """The differing observation fields of one note (a fixed field order)."""
    fields = []
    for state in LINK_STATES:
        if row_a["links"][state] != row_b["links"][state]:
            fields.append({"field": f"links.{state}",
                           "a": row_a["links"][state],
                           "b": row_b["links"][state]})
    for lt in LINK_TYPES:
        if row_a["links_by_type"][lt] != row_b["links_by_type"][lt]:
            fields.append({"field": f"links_by_type.{lt}",
                           "a": row_a["links_by_type"][lt],
                           "b": row_b["links_by_type"][lt]})
    for key in ("backlinks", "collapsed_blocks", "comments", "math_blocks",
                "math_inline"):
        if row_a[key] != row_b[key]:
            fields.append({"field": key, "a": row_a[key], "b": row_b[key]})
    if tags_a != tags_b:
        fields.append({"field": "tags", "a": sorted(tags_a),
                       "b": sorted(tags_b)})
    return fields


def diff_vaults(path_a, path_b, *, include_hidden_dirs=False,
                max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                max_files=DEFAULT_MAX_FILES):
    """Compare the observations of two vaults (the same shape as the CLI).

    A note is one of `added`, `removed`, `changed` or `same`; `changed`
    means that the `index` record of the note (the link counts, the counts
    by kind, the backlinks, the folded blocks, the comments, the math
    ranges) or its tag set differs. Nothing is written.
    """
    for path in (path_a, path_b):
        root = Path(path)
        if not root.exists():
            return _error_dict("diff", "input_not_found")
        if not root.is_dir():
            return _error_dict("diff", "not_a_directory")
    idx_a = index_vault(path_a, include_hidden_dirs=include_hidden_dirs,
                        max_file_bytes=max_file_bytes,
                        max_files=max_files)
    idx_b = index_vault(path_b, include_hidden_dirs=include_hidden_dirs,
                        max_file_bytes=max_file_bytes,
                        max_files=max_files)
    tags_a = tags_vault(path_a, include_hidden_dirs=include_hidden_dirs,
                        with_notes=True)
    tags_b = tags_vault(path_b, include_hidden_dirs=include_hidden_dirs,
                        with_notes=True)
    tag_sets_a = {row["path"]: {t["name"] for t in row["tags"]}
                  for row in tags_a["note_tags"]}
    tag_sets_b = {row["path"]: {t["name"] for t in row["tags"]}
                  for row in tags_b["note_tags"]}
    rows_a = {n["path"]: n for n in idx_a["notes"]}
    rows_b = {n["path"]: n for n in idx_b["notes"]}
    notes_out = []
    counts = {state: 0 for state in NOTE_DIFF_STATES}
    for path in sorted(set(rows_a) | set(rows_b)):
        fields = None
        if path not in rows_a:
            state = "added"
        elif path not in rows_b:
            state = "removed"
        else:
            fields = _diff_note_fields(rows_a[path], rows_b[path],
                                       tag_sets_a.get(path, set()),
                                       tag_sets_b.get(path, set()))
            state = "changed" if fields else "same"
        counts[state] += 1
        row = {"path": path, "state": state}
        if fields:
            row["fields"] = fields
        notes_out.append(row)
    aggregate = {
        "link_states": {st: {"a": idx_a["totals"]["link_states"][st],
                             "b": idx_b["totals"]["link_states"][st]}
                        for st in LINK_STATES},
        "orphan_notes": {"a": idx_a["totals"]["orphan_notes"],
                         "b": idx_b["totals"]["orphan_notes"]},
    }
    return {"notes_version": NOTES_VERSION, "command": "diff",
            "totals": {s: counts[s] for s in NOTE_DIFF_STATES},
            "aggregate": aggregate, "notes": notes_out, "exit_code": 0}


# ---------------------------------------------------------------- apply and undo

# Characters that a rewritten link path must carry percent-encoded: they
# would break the link form itself, or survive decoding in a wrong form.
# Spaces, parentheses and `#` break the Markdown form; brackets and `|`
# break the wikilink form; a bare `%` decodes wrongly in both.
_MD_UNSAFE = frozenset({" ", "(", ")", "#", "%"})
_WIKI_UNSAFE = frozenset({"[", "]", "|", "#", "%"})
_PCT_RE = re.compile(r"%([0-9A-Fa-f]{2})")


def _encoded_style_chars(path_raw):
    """The characters the original path carried percent-encoded; a rewrite
    keeps that encoding style."""
    chars = set()
    for m in _PCT_RE.finditer(path_raw):
        try:
            chars.add(bytes([int(m.group(1), 16)]).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
    return chars


def _encode_path_piece(text, style_chars, unsafe):
    """One piece of a rewritten path: characters the original encoded stay
    encoded, characters that would break the link form are encoded, and
    every other character stays raw."""
    out = []
    for ch in text:
        if ch in style_chars or ch in unsafe:
            out.append("".join("%%%02X" % b for b in ch.encode("utf-8")))
        else:
            out.append(ch)
    return "".join(out)


def _relpath_posix(folder_segs, file_segs):
    """The path of a file as seen from a folder, in POSIX form, always
    starting with `./` or `../`."""
    target_folder = file_segs[:-1]
    common = 0
    while common < len(folder_segs) and common < len(target_folder) and \
            folder_segs[common] == target_folder[common]:
        common += 1
    parts = [".."] * (len(folder_segs) - common) + file_segs[common:]
    rel = "/".join(parts)
    if not rel.startswith("../"):
        rel = "./" + rel
    return rel


def _split_target(raw):
    """Split a raw link target into (path, fragment, alias), all verbatim.

    The alias starts at the first `|`, the fragment at the first `#` of the
    path part — the same order `_classify_link_target` resolves with."""
    head, sep_alias, alias = raw.partition("|")
    path, sep_frag, frag = head.partition("#")
    return path, (frag if sep_frag else None), (alias if sep_alias else None)


def _path_kind(path_raw):
    """(kind, has_md_suffix) of the raw path part; the same `.md` rule
    `_classify_link_target` applies to the raw base."""
    base = path_raw.rsplit("/", 1)[-1]
    if base.lower().endswith(".md"):
        return "note", True
    if "." in base:
        return "attach", False
    return "note", False


def _move_dest_folder(new_rel):
    """The folder that holds the moved file ('.' at the vault root)."""
    return new_rel.rsplit("/", 1)[0] if "/" in new_rel else "."


def _is_relative_style(raw):
    path_raw, _frag, _alias = _split_target(raw)
    decoded = _normalize_link_path(path_raw, "")
    return decoded.startswith(("./", "../")) or decoded in (".", "..")


def _attachment_target_rel(decoded, index):
    """The one attachment a decoded attach path resolves to, or None."""
    joined = "/".join(_path_segments(decoded))
    if "/" in joined:
        hits = index.resolve_attachment_target(joined)
    else:
        hits = index.resolve_attachment_basename(joined)
    return hits[0]["rel"] if len(hits) == 1 else None


def _decide_one(link_type, raw, rel_old, rel_new, moves, index_pre,
                index_post_raw, source_moved):
    """The rewrite decision for one link occurrence.

    Returns (new_raw, result_word) with result `rewritten` or `kept`, or
    the stop word `unsupported_link` when no string can keep the link
    pointing at the same note (a move that would repair a broken link or
    resolve an ambiguity cannot be expressed by rewriting)."""
    if link_type == "block_ref":
        return raw, "kept"          # `((id))` carries no path
    path_raw, frag, alias = _split_target(raw)
    decoded = _normalize_link_path(path_raw, rel_old).strip()
    if not decoded or _SCHEME_RE.match(decoded):
        return raw, "kept"          # the self form and external URLs follow
    kind, _has_md = _path_kind(path_raw)
    state_pre, target_pre, _r, cands_pre = _resolve_detailed(
        link_type, raw, rel_old, index_pre)
    state_post, target_post, _r2, cands_post = _resolve_detailed(
        link_type, raw, rel_new, index_post_raw)
    same = state_pre == state_post
    if same and state_pre in ("resolved", "fragment_missing"):
        same = moves.get(target_pre, target_pre) == target_post
    elif same and state_pre == "ambiguous":
        same = tuple(sorted(moves.get(c, c) for c in cands_pre)) == \
            tuple(sorted(cands_post))
    style_rewrite = link_type == "markdown_link" and source_moved
    if same and not style_rewrite:
        return raw, "kept"
    if not same and state_pre in ("broken", "ambiguous"):
        return "unsupported_link"
    if kind == "attach":
        target_new_rel = _attachment_target_rel(decoded, index_pre)
        if target_new_rel is None:
            return raw, "kept"      # broken or ambiguous: the state is kept
    else:
        if target_pre is None:
            return "unsupported_link"
        target_new_rel = moves.get(target_pre, target_pre)
    style_chars = _encoded_style_chars(path_raw)
    unsafe = _MD_UNSAFE if link_type == "markdown_link" else _WIKI_UNSAFE
    base_raw = path_raw.rsplit("/", 1)[-1]
    relative = decoded.startswith(("./", "../")) or decoded in (".", "..")
    if link_type == "markdown_link" or relative:
        # Markdown links and `./` `../` links stand relative to the folder
        # of the note that holds them; recompute from the new location.
        folder_segs = rel_new.rsplit("/", 1)[0].split("/") \
            if "/" in rel_new else []
        rel = _relpath_posix(folder_segs, target_new_rel.split("/"))
        cut = rel.rfind("/")
        prefix = rel[:cut + 1] if cut >= 0 else ""
        new_path = _encode_path_piece(prefix, style_chars, unsafe) + base_raw
    else:
        # a path-form wikilink or embed is rewritten to the vault-relative
        # path of the target after the move (the file name is kept verbatim)
        folder = _note_folder(target_new_rel)
        prefix = "" if folder == "." else _encode_path_piece(
            folder + "/", style_chars, unsafe)
        new_path = prefix + base_raw
    new_raw = new_path
    if frag is not None:
        new_raw += "#" + frag
    if alias is not None:
        new_raw += "|" + alias
    return new_raw, ("rewritten" if new_raw != raw else "kept")


def _apply_load_vault(root, include_hidden_dirs=False):
    """The vault for `apply` and `undo`: the plan load, plus the per-note
    scan data the index would produce (display math and table protections
    included) and the byte bookkeeping for the splices.

    Returns (vault, notes_meta); notes_meta carries, per note path, the raw
    bytes, the codec, the BOM prefix, the byte offsets of the normalized
    text, and the protected occurrences. Nothing is written back."""
    vault = _load_vault(root, include_hidden_dirs=include_hidden_dirs)
    notes_meta = {}
    for note in vault["notes"]:
        p = root.joinpath(*note["rel"].split("/"))
        data, _reason = _read_note_bytes(p, DEFAULT_MAX_FILE_BYTES)
        text, codec, prefix = _decode_note_data(data)
        meta = {"data": data, "codec": codec, "prefix": prefix,
                "offs": None, "occ": [], "lines": None, "error": None}
        if codec is not None:
            body = _body_codec(codec)
            if text.encode(body) != data[prefix:]:
                # the codec does not round trip byte for byte (a CP932
                # quirk); a byte splice could silently shift the offsets
                meta["error"] = "unsupported_encoding"
            else:
                norm, offs = _norm_byte_offsets(text, codec)
                lines = norm.split("\n")
                if lines and lines[-1] == "":
                    lines.pop()
                meta["offs"] = offs
                meta["lines"] = lines
                if note["dialect"] == "outline":
                    nodes, _ = _parse_outline(norm)
                    node_view = [nd for nd, _parent in
                                 _flatten_outline(nodes)]
                else:
                    nodes, _ = _parse_document(norm)
                    node_view = nodes
                protected = set()
                table_lines = set()
                for node in node_view:
                    if node["type"] == "table":
                        table_lines.update(
                            range(node["start"], node["end"] + 1))
                    if node["type"] == "math" or node.get("math_display"):
                        protected.update(
                            range(node["start"], node["end"] + 1))
                meta["occ"] = _scan_occurrences(lines, protected,
                                                table_lines)
        notes_meta[note["rel"]] = meta
    return vault, notes_meta


def _apply_links(vault, notes_meta):
    """Replace the links the plan load saw with the occurrences the
    index scan produces, and build the resolution index."""
    for note in vault["notes"]:
        note["links"] = [(ln, lt, raw)
                         for ln, lt, _s, _e, raw in
                         notes_meta[note["rel"]]["occ"]]
    index = _VaultIndex()
    index.notes = vault["notes"]
    index.attachments = vault["attachments"]
    index.block_ids = {}
    for note in vault["notes"]:
        for bid in note["block_ids"]:
            index.block_ids.setdefault(bid, []).append(note["rel"])
    return index


def _virtual_index(vault, moves, new_targets):
    """The vault as it stands after the moves, with every rewritten link
    target applied (a mapping note path -> one entry per link in scan
    order; None keeps the original target).

    Note contents (headings, block IDs) travel unchanged; only the paths
    and the rewritten target strings change, which is what resolution
    depends on."""
    index = _VaultIndex()
    for note in vault["notes"]:
        rel = moves.get(note["rel"], note["rel"])
        replacements = new_targets.get(note["rel"], [])
        links = []
        for pos, (line_no, link_type, raw) in enumerate(note["links"]):
            value = raw
            if pos < len(replacements) and replacements[pos] is not None:
                value = replacements[pos]
            links.append((line_no, link_type, value))
        index.notes.append({k: v for k, v in note.items() if k != "rel"} |
                           {"rel": rel, "links": links})
    index.attachments = vault["attachments"]
    index.block_ids = {}
    for note in index.notes:
        for bid in note["block_ids"]:
            index.block_ids.setdefault(bid, []).append(note["rel"])
    return index


def _vault_link_rows(notes, index):
    """Every link as (rel, line, type, raw, state, target, reason,
    candidates), resolved against `index`, in scan order."""
    rows = []
    for note in notes:
        for line_no, link_type, raw in note["links"]:
            state, target, reason, cands = _resolve_detailed(
                link_type, raw, note["rel"], index)
            rows.append((note["rel"], line_no, link_type, raw, state,
                         target, reason, cands))
    return rows


def _row_key(row):
    return (row[0], row[1], row[2], row[3])


def _row_equal(moves, before, after):
    """One link keeps its state and its target (the before-run paths mapped
    through the moves); ambiguous rows compare their candidate sets."""
    rel_b, line_b, lt_b, _raw_b, state_b, target_b, _r_b, cands_b = before
    rel_a, line_a, lt_a, _raw_a, state_a, target_a, _r_a, cands_a = after
    if (moves.get(rel_b, rel_b), line_b, lt_b) != (rel_a, line_a, lt_a):
        return False
    if state_b != state_a:
        return False
    if state_b in ("resolved", "fragment_missing"):
        return moves.get(target_b, target_b) == target_a
    if state_b == "ambiguous":
        return tuple(sorted(moves.get(c, c) for c in cands_b)) == \
            tuple(sorted(cands_a))
    return True


def _states_equal(moves, rows_before, rows_after):
    """Every link of the two runs agrees. The before rows are sorted in the
    space of the paths after the moves (stable sort keeps the scan order of
    links that share a line), so the two runs pair up row by row."""
    if len(rows_before) != len(rows_after):
        return False
    before = sorted(rows_before,
                    key=lambda r: (moves.get(r[0], r[0]), r[1], r[2]))
    after = sorted(rows_after, key=lambda r: (r[0], r[1], r[2]))
    return all(_row_equal(moves, b, a) for b, a in zip(before, after))


def _check_move_destinations(root, moves):
    """The destination checks of the pre-verification: no symlink anywhere
    in a destination path (`target_outside_vault`) and nothing that would
    keep the destination from being created (`verification_failed`)."""
    blocked = []
    for old in sorted(moves):
        new = moves[old]
        parts = new.split("/")
        acc = root
        stop = None
        for seg in parts[:-1]:
            acc = acc / seg
            if os.path.islink(acc):
                stop = "target_outside_vault"
                break
            if acc.exists() and not acc.is_dir():
                stop = "verification_failed"
                break
        if stop is None:
            final = root.joinpath(*parts)
            if os.path.islink(final):
                stop = "target_outside_vault"
            elif final.is_dir():
                stop = "verification_failed"
        if stop is not None:
            blocked.append((stop, {"path": new}))
    return blocked


def _apply_plan_phase(vault, notes_meta, rules, root):
    """The dry-run computation: the moves of the rules, the rewrite of every
    affected link, and the virtual verification.

    Returns (moves, plans, rewrites, blocked, new_targets, rows_check);
    blocked holds (word, locator) pairs and rows_check is the sorted link
    rows of the verified virtual vault (the state the execution must
    reproduce)."""
    plan = _plan_rules(vault, rules, [], False)
    moves = {}
    plans = []
    for row in plan["plans"]:
        entry = dict(row)
        if row["state"] == "move":
            base = row["path"].rsplit("/", 1)[-1]
            new_rel = row["destination"] + "/" + base
            moves[row["path"]] = new_rel
            entry["new_path"] = new_rel
        plans.append(entry)
    blocked = _check_move_destinations(root, moves)
    index_pre = _apply_links(vault, notes_meta)
    rows_pre = _vault_link_rows(index_pre.notes, index_pre)
    index_post_raw = _virtual_index(vault, moves, {})
    rewrites = []
    new_targets = {}
    for note in vault["notes"]:
        rel_old = note["rel"]
        rel_new = moves.get(rel_old, rel_old)
        meta = notes_meta[rel_old]
        replacements = [None] * len(note["links"])
        changed = False
        pos = 0
        for line_no, link_type, start, end, raw in meta["occ"]:
            outcome = _decide_one(link_type, raw, rel_old, rel_new, moves,
                                  index_pre, index_post_raw,
                                  rel_old != rel_new)
            if isinstance(outcome, str):
                blocked.append((outcome, {"note": rel_new, "line": line_no,
                                          "link_type": link_type}))
            else:
                new_raw, result = outcome
                if new_raw != raw:
                    failed = meta["error"] is not None
                    if not failed:
                        try:
                            new_raw.encode(_body_codec(meta["codec"]))
                        except UnicodeEncodeError:
                            failed = True
                    if failed:
                        blocked.append(("unsupported_encoding",
                                        {"note": rel_new, "line": line_no,
                                         "link_type": link_type}))
                    else:
                        replacements[pos] = new_raw
                        changed = True
                        rewrites.append({
                            "note": rel_new, "note_old": rel_old,
                            "line": line_no, "link_type": link_type,
                            "start": start, "end": end, "before": raw,
                            "after": new_raw, "result": "rewritten"})
                elif result == "kept" and rel_old != rel_new and (
                        link_type == "markdown_link" or
                        _is_relative_style(raw)):
                    rewrites.append({
                        "note": rel_new, "note_old": rel_old,
                        "line": line_no, "link_type": link_type,
                        "start": start, "end": end, "before": raw,
                        "after": new_raw, "result": "kept"})
            pos += 1
        if changed:
            new_targets[rel_old] = replacements
    # the virtual verification with the rewrites applied; occurrences the
    # decision already stopped carry their own word and are not re-reported
    index_check = _virtual_index(vault, moves, new_targets)
    rows_post = _vault_link_rows(index_check.notes, index_check)
    decided = {(b[1].get("note"), b[1].get("line"), b[1].get("link_type"))
               for b in blocked if "line" in b[1]}
    if not _states_equal(moves, rows_pre, rows_post):
        before = sorted(rows_pre,
                        key=lambda r: (moves.get(r[0], r[0]), r[1], r[2]))
        after = sorted(rows_post, key=lambda r: (r[0], r[1], r[2]))
        for b, a in zip(before, after):
            if not _row_equal(moves, b, a) and                     (a[0], a[1], a[2]) not in decided:
                blocked.append(("verification_failed",
                                {"note": a[0], "line": a[1],
                                 "link_type": a[2]}))
    rewrites.sort(key=lambda r: (r["note"], r["line"], r["link_type"],
                                 r["start"]))
    blocked.sort(key=lambda b: (b[0], b[1].get("path",
                                               b[1].get("note", "")),
                               b[1].get("line", 0)))
    rows_check = sorted(rows_post, key=_row_key)
    return moves, plans, rewrites, blocked, new_targets, rows_check


def _hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _vault_hashes(root):
    """The file list and the sha256 of every file, symlinks skipped."""
    files, _excluded, _links, _rels = _walk_vault(root, True)
    hashes = {}
    for rel in files:
        try:
            data = root.joinpath(*rel.split("/")).read_bytes()
        except OSError:
            data = b""
        hashes[rel] = _hash_bytes(data)
    return files, hashes


def _atomic_write(path, data):
    """Write bytes through a temporary file in the same folder and replace
    the target in one step."""
    fd, tmp = tempfile.mkstemp(dir=str(Path(path).parent),
                               prefix=".sieve-tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _line_bases_of(lines):
    """The character offset of every line inside the normalized text."""
    bases = []
    acc = 0
    for line in lines:
        bases.append(acc)
        acc += len(line) + 1
    return bases


def _spliced_note_bytes(root, rel, rows_of_note):
    """The file bytes with every rewrite of the note spliced in; the bytes
    outside the rewritten link spans stay verbatim. Returns (old, new)."""
    data = root.joinpath(*rel.split("/")).read_bytes()
    text, codec, prefix = _decode_note_data(data)
    body = _body_codec(codec)
    norm, offs = _norm_byte_offsets(text, codec)
    lines = norm.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    bases = _line_bases_of(lines)
    edits = []
    for row in rows_of_note:
        base = bases[row["line"] - 1]
        start = base + row["start"]
        end = base + row["end"]
        edits.append((prefix + offs[start], prefix + offs[end],
                      row["after"].encode(body)))
    return data, _splice_bytes(data, edits)


def _rollback(steps, created_dirs):
    """Undo the executed steps, newest first; returns the paths that could
    not be restored (the leftover state)."""
    leftover = []
    for step in reversed(steps):
        kind, first, second = step
        try:
            if kind == "move":
                os.rename(second, first)
            else:
                _atomic_write(first, second)
        except OSError:
            leftover.append(str(second if kind == "move" else first))
    for d in sorted(created_dirs, key=lambda p: len(p.parts),
                    reverse=True):
        try:
            d.rmdir()
        except OSError:
            pass
    return leftover


def _action_contract(command, action, plans, rewrites, blocked, leftover,
                     no_names, exit_code=0):
    """The report contract of `apply` and `undo` (the shape the CLI
    emits)."""
    moved = [p for p in plans if p.get("state") == "move"]
    public_rewrites = []
    for row in rewrites:
        entry = {k: v for k, v in row.items() if k != "note_old"}
        if no_names:
            entry.pop("before", None)
            entry.pop("after", None)
        public_rewrites.append(entry)
    return {
        "notes_version": NOTES_VERSION,
        "command": command,
        "action": action,
        "exit_code": exit_code,
        "totals": {
            "moves": len(moved),
            "rewritten_links": sum(1 for r in rewrites
                                   if r["result"] == "rewritten"),
            "rewritten_notes": len({r["note"] for r in rewrites
                                    if r["result"] == "rewritten"}),
        },
        "plans": plans,
        "rewrites": public_rewrites,
        "blocked": [{"word": word, **locator} for word, locator in blocked],
        "leftover": leftover,
    }


def _undo_log_payload(internal, hashes, created_dirs=(), line_edits=()):
    """The undo log: the moves, the folders the run created, the position
    and the strings of every rewrite, and the hash of every vault file
    right after the run. Note bodies are not part of the log. Logs written
    before 0.7.0 carry no `created_dirs`; the undo reads both shapes.
    A `props-apply` run records its whole-line changes in `line_edits`
    (the raw lines of the changed head, with their carriage returns); a
    run without them writes no such key."""
    # the log records the span of the after string in the line as it stands
    # right after the run (later rewrites of one line shift earlier spans)
    by_line = {}
    for row in internal["rewrites"]:
        by_line.setdefault((row["note"], row["line"]), []).append(row)
    rewrites = []
    for key in sorted(by_line):
        delta = 0
        for row in sorted(by_line[key], key=lambda r: r["start"]):
            rewrites.append({
                "note": row["note"], "line": row["line"],
                "start": row["start"] + delta,
                "end": row["start"] + delta + len(row["after"]),
                "link_type": row["link_type"],
                "before": row["before"], "after": row["after"]})
            delta += len(row["after"]) - len(row["before"])
    rewrites.sort(key=lambda r: (r["note"], r["line"], r["start"]))
    moves = [{"from": old, "to": internal["moves"][old]}
             for old in sorted(internal["moves"])]
    payload = {
        "notes_version": NOTES_VERSION,
        "kind": "sieve-notes-undo-log",
        "state": "executed",
        "vault": internal["vault_arg"],
        "moves": moves,
        "created_dirs": sorted(set(created_dirs)),
        "rewrites": rewrites,
        "hashes": hashes,
    }
    if line_edits:
        payload["line_edits"] = [
            {"note": e["note"], "line": e["line"],
             "before": list(e["before"]), "after": list(e["after"])}
            for e in sorted(line_edits,
                            key=lambda e: (e["note"], e["line"]))]
    return payload


def apply_plan_vault(path, *, rules_text, include_hidden_dirs=False,
                     no_names=False):
    """The dry run of `apply`: the moves of the rules and the links a
    rewrite would touch, with every pre-verification performed on a virtual
    vault. Nothing is written. The result carries the internal plan for
    `apply_execute_vault`."""
    root = Path(path)
    if not root.exists():
        return _error_dict("apply", "input_not_found")
    if not root.is_dir():
        return _error_dict("apply", "not_a_directory")
    data, reason = _decode_policy(rules_text)
    if data is None:
        return _error_dict("apply", "unsupported_encoding")
    rules, error = _parse_rules(data)
    if error is not None:
        result = _error_dict("apply", "invalid_rules")
        result["line"] = error["line"]
        result["reason"] = error["reason"]
        return result
    vault, notes_meta = _apply_load_vault(root, include_hidden_dirs)
    (moves, plans, rewrites, blocked, new_targets,
     rows_check) = _apply_plan_phase(vault, notes_meta, rules, root)
    if blocked:
        return _action_contract("apply", "blocked", plans, [], blocked, [],
                                no_names, exit_code=1)
    files, hashes = _vault_hashes(root)
    result = _action_contract("apply", "dry_run", plans, rewrites, [], [],
                              no_names)
    result["_internal"] = {
        "root": str(root),
        "vault_arg": str(path),
        "include_hidden_dirs": include_hidden_dirs,
        "files": files,
        "hashes": hashes,
        "moves": moves,
        "rewrites": rewrites,
        "new_targets": new_targets,
        "rows_check": rows_check,
    }
    return result


def apply_execute_vault(path, plan_data, *, undo_log_path, no_names=False):
    """Execute a dry-run plan: the source gate (every file still carries the
    hash the plan recorded), the writes with a full rollback on failure, the
    verification of the real vault, and the undo log outside the vault."""
    internal = plan_data.get("_internal")
    if plan_data.get("error") or internal is None or \
            plan_data["action"] == "blocked":
        return plan_data
    root = Path(internal["root"])
    moves = internal["moves"]
    plans = plan_data["plans"]
    rewrites = internal["rewrites"]
    # the source gate: every file must still be the one the plan saw
    files_now, hashes_now = _vault_hashes(root)
    changed = []
    before_set = set(internal["files"])
    after_set = set(files_now)
    for rel in sorted((before_set | after_set) - (before_set & after_set)):
        changed.append(("source_changed", {"path": rel}))
    for rel in sorted(before_set & after_set):
        if internal["hashes"][rel] != hashes_now[rel]:
            changed.append(("source_changed", {"path": rel}))
    for word, locator in _check_move_destinations(root, moves):
        changed.append((word, locator))
    if changed:
        changed.sort(key=lambda b: (b[0], b[1].get("path",
                                                   b[1].get("note", "")),
                                    b[1].get("line", 0)))
        return _action_contract("apply", "blocked", plans, [], changed, [],
                                no_names, exit_code=1)
    steps = []
    created_dirs = []
    created_dir_rels = []
    try:
        # 1. rewrite the note contents in place; the bytes outside the link
        #    spans stay verbatim
        by_note = {}
        for row in rewrites:
            by_note.setdefault(row["note_old"], []).append(row)
        for rel in sorted(by_note):
            old_bytes, new_bytes = _spliced_note_bytes(root, rel,
                                                       by_note[rel])
            target = root.joinpath(*rel.split("/"))
            _atomic_write(target, new_bytes)
            steps.append(("rewrite", target, old_bytes))
        # 2. create the destination folders, then move; every folder the
        #    run creates is recorded so the undo can take the empty ones
        #    back out
        dests = sorted({_move_dest_folder(new) for new in moves.values()
                        if _move_dest_folder(new) != "."})
        for dest in dests:
            parts = dest.split("/")
            for i in range(1, len(parts) + 1):
                d = root.joinpath(*parts[:i])
                if not d.exists():
                    d.mkdir()
                    created_dirs.append(d)
                    created_dir_rels.append("/".join(parts[:i]))
        for old in sorted(moves):
            src = root.joinpath(*old.split("/"))
            dst = root.joinpath(*moves[old].split("/"))
            os.rename(src, dst)
            steps.append(("move", src, dst))
    except OSError:
        leftover = _rollback(steps, created_dirs)
        return _action_contract("apply", "blocked", plans, [],
                                [("write_failed", {"path": "-"})], leftover,
                                no_names, exit_code=1)
    # 3. the verification on the real vault (index semantics)
    real_vault, real_meta = _apply_load_vault(
        root, internal["include_hidden_dirs"])
    index_real = _apply_links(real_vault, real_meta)
    rows_real = _vault_link_rows(index_real.notes, index_real)
    files_post, hashes_post = _vault_hashes(root)
    if not _states_equal({}, internal["rows_check"], rows_real):
        check = internal["rows_check"]
        real = sorted(rows_real, key=_row_key)
        rows = []
        for b, a in zip(check, real):
            if not _row_equal({}, b, a):
                rows.append(("verification_failed",
                             {"note": a[0], "line": a[1],
                              "link_type": a[2]}))
        log_written = True
        try:
            _write_undo_log(undo_log_path,
                            _undo_log_payload(internal, hashes_post,
                                              created_dir_rels))
        except OSError:
            log_written = False
        result = _action_contract("apply", "executed", plans, rewrites, rows,
                                  [], no_names, exit_code=1)
        if log_written:
            result["undo_log"] = undo_log_path
        else:
            result["blocked"].append({"word": "write_failed",
                                      "path": "-"})
        return result
    # 4. the undo log (the caller checked the placement outside the vault)
    try:
        _write_undo_log(undo_log_path,
                        _undo_log_payload(internal, hashes_post,
                                          created_dir_rels))
    except OSError:
        return _action_contract("apply", "executed", plans, rewrites,
                                [("write_failed", {"path": "-"})], [],
                                no_names, exit_code=1)
    result = _action_contract("apply", "executed", plans, rewrites, [], [],
                              no_names)
    result["undo_log"] = undo_log_path
    return result


def apply_vault(path, *, rules_text, execute=False, undo_log_path=None,
                no_names=False, include_hidden_dirs=False):
    """Plan, verify and (with `execute`) perform the placement with the link
    rewrites. With `execute=True` the vault is modified only when every
    check passes; any stop leaves the vault untouched."""
    plan_data = apply_plan_vault(path, rules_text=rules_text,
                                 include_hidden_dirs=include_hidden_dirs,
                                 no_names=no_names)
    if plan_data.get("error") or not execute:
        return plan_data
    return apply_execute_vault(path, plan_data, undo_log_path=undo_log_path,
                               no_names=no_names)


def _rows_for_contents(root, rel_map, overrides):
    """The link rows of a virtual vault: the walked files with their paths
    mapped through rel_map and the note bytes taken from `overrides`
    (current path -> bytes) when present. Resolution runs against the
    mapped structure."""
    files, _excluded, _links, _rels = _walk_vault(root, False)
    index = _VaultIndex()
    notes = []
    for rel in files:
        vrel = rel_map.get(rel, rel)
        if rel.lower().endswith(".md"):
            data = overrides.get(rel)
            if data is None:
                data = root.joinpath(*rel.split("/")).read_bytes()
            text, _codec, _prefix = _decode_note_data(data)
            norm = _normalize_text(text)
            lines = norm.split("\n")
            if lines and lines[-1] == "":
                lines.pop()
            if detect_dialect(norm) == "outline":
                nodes, _ = _parse_outline(norm)
                flat = _flatten_outline(nodes)
                node_view = [nd for nd, _parent in flat]
                headings = []
                for node, _parent in flat:
                    if node["type"] == "heading":
                        m = _HEADING_RE.match(node.get("heading_text") or "")
                        if m:
                            headings.append(m.group(2))
            else:
                nodes, _ = _parse_document(norm)
                node_view = nodes
                headings = _heading_texts(nodes)
            protected = set()
            table_lines = set()
            for node in node_view:
                if node["type"] == "table":
                    table_lines.update(range(node["start"],
                                             node["end"] + 1))
                if node["type"] == "math" or node.get("math_display"):
                    protected.update(range(node["start"], node["end"] + 1))
            links, _c, block_ids, _m = _scan_lines(lines, protected,
                                                   table_lines)
            notes.append({"rel": vrel, "links": links, "headings": headings,
                          "block_ids": block_ids})
        else:
            index.attachments.append({"rel": vrel})
    index.notes = notes
    index.block_ids = {}
    for note in notes:
        for bid in note["block_ids"]:
            index.block_ids.setdefault(bid, []).append(note["rel"])
    return _vault_link_rows(notes, index)


def undo_apply_log(log_path, *, no_names=False):
    """Reverse an executed `apply` from its undo log. The vault must be
    byte-identical to the state right after the execution (the log carries
    the hashes of every file); one differing file stops the undo before
    anything is written."""
    p = Path(log_path)
    if not p.exists():
        return _error_dict("undo", "input_not_found")
    try:
        data = p.read_bytes()
    except OSError:
        return _error_dict("undo", "input_not_found")
    text, _codec, _prefix = _decode_note_data(data)
    if text is None:
        return _error_dict("undo", "unsupported_encoding")
    try:
        log = json.loads(text)
    except ValueError:
        return _error_dict("undo", "invalid_option")
    if not isinstance(log, dict) or \
            log.get("kind") != "sieve-notes-undo-log" or \
            log.get("state") not in ("executed", "undone") or \
            not isinstance(log.get("moves"), list) or \
            not isinstance(log.get("rewrites"), list) or \
            not isinstance(log.get("hashes"), dict):
        return _error_dict("undo", "invalid_option")
    line_edits = log.get("line_edits", [])
    if not isinstance(line_edits, list):
        return _error_dict("undo", "invalid_option")
    for entry in line_edits:
        if not isinstance(entry, dict) or \
                set(entry) != {"note", "line", "before", "after"} or \
                not isinstance(entry["note"], str) or \
                not isinstance(entry["line"], int) or entry["line"] < 1 or \
                not isinstance(entry["before"], list) or \
                not isinstance(entry["after"], list) or \
                not entry["after"] or \
                not all(isinstance(t, str) for t in entry["before"]) or \
                not all(isinstance(t, str) for t in entry["after"]):
            return _error_dict("undo", "invalid_option")
    if log["state"] == "undone":
        return _action_contract("undo", "already_undone", [], [], [], [],
                                no_names)
    root = Path(log.get("vault", ""))
    if not root.exists() or not root.is_dir():
        return _error_dict("undo", "input_not_found")
    files_now, hashes_now = _vault_hashes(root)
    changed = []
    logged = set(log["hashes"])
    current = set(files_now)
    for rel in sorted((logged | current) - (logged & current)):
        changed.append(("undo_state_changed", {"path": rel}))
    for rel in sorted(logged & current):
        if log["hashes"][rel] != hashes_now[rel]:
            changed.append(("undo_state_changed", {"path": rel}))
    if changed:
        changed.sort(key=lambda b: b[1]["path"])
        return _action_contract("undo", "blocked", [], [], changed, [],
                                no_names, exit_code=1)
    moves = {m["to"]: m["from"] for m in log["moves"]}
    undo_moves = [{"path": m["to"], "new_path": m["from"],
                   "state": "move"} for m in log["moves"]]
    by_note = {}
    for row in sorted(log["rewrites"],
                      key=lambda r: (r["note"], r["line"], r["start"])):
        by_note.setdefault(row["note"], []).append(row)
    line_edits_by_note = {}
    for entry in line_edits:
        line_edits_by_note.setdefault(entry["note"], []).append(entry)
    if set(line_edits_by_note) & set(by_note):
        return _error_dict("undo", "invalid_option")
    # the undone bytes in memory: the after strings replaced by the before
    # strings at the recorded positions, every other byte verbatim
    new_bytes_map = {}
    span_error = False
    for rel in sorted(by_note):
        note_data = root.joinpath(*rel.split("/")).read_bytes()
        text_note, codec_note, prefix_note = _decode_note_data(note_data)
        if text_note is None:
            span_error = True
            break
        body = _body_codec(codec_note)
        norm, offs = _norm_byte_offsets(text_note, codec_note)
        lines = norm.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        bases = _line_bases_of(lines)
        edits = []
        for row in by_note[rel]:
            base = bases[row["line"] - 1]
            start = base + row["start"]
            end = base + row["end"]
            if norm[start:end] != row["after"]:
                span_error = True
                break
            edits.append((prefix_note + offs[start], prefix_note + offs[end],
                          row["before"].encode(body)))
        if span_error:
            break
        new_bytes_map[rel] = _splice_bytes(note_data, edits)
    # the whole-line changes of a `props-apply` run: the after lines of
    # the log are the lines as they stand right after the run; the undo
    # replaces them with the before lines, every other byte verbatim
    for rel in sorted(line_edits_by_note):
        note_data = root.joinpath(*rel.split("/")).read_bytes()
        text_note, codec_note, prefix_note = _decode_note_data(note_data)
        if text_note is None:
            span_error = True
            break
        body = _body_codec(codec_note)
        elements = text_note.split("\n")
        sizes = [len(t.encode(body)) for t in elements]
        edits = []
        for entry in sorted(line_edits_by_note[rel],
                            key=lambda e: e["line"], reverse=True):
            a = entry["line"] - 1
            b = a + len(entry["after"])
            if b > len(elements) or elements[a:b] != entry["after"]:
                span_error = True
                break
            start = sum(sizes[:a]) + a
            end = sum(sizes[:b]) + b
            if entry["before"]:
                repl = "\n".join(entry["before"]).encode(body)
                if b < len(elements):
                    repl += b"\n"
            else:
                repl = b""
            edits.append((start, end, repl))
        if span_error:
            break
        new_bytes_map[rel] = note_data[:prefix_note] + \
            _splice_bytes(note_data[prefix_note:], edits)
    if span_error:
        return _action_contract("undo", "blocked", [], [],
                                [("undo_state_changed", {"path": "-"})], [],
                                no_names, exit_code=1)
    # the virtual check: the undone vault resolves like the executed one
    executed_vault, executed_meta = _apply_load_vault(root)
    index_executed = _apply_links(executed_vault, executed_meta)
    rows_executed = _vault_link_rows(index_executed.notes,
                                     index_executed)
    rel_map = {rel: moves.get(rel, rel) for rel in files_now}
    if not line_edits_by_note:
        rows_undone = _rows_for_contents(root, rel_map, new_bytes_map)
        if not _states_equal(moves, rows_executed, rows_undone):
            return _action_contract("undo", "blocked", [], [],
                                    [("verification_failed",
                                      {"path": "-"})],
                                    [], no_names, exit_code=1)
    # write: the rewrites first (the files still sit at the post-move
    # paths), then the moves in reverse
    steps = []
    try:
        for rel in sorted(new_bytes_map):
            target = root.joinpath(*rel.split("/"))
            old_bytes = target.read_bytes()
            _atomic_write(target, new_bytes_map[rel])
            steps.append(("rewrite", target, old_bytes))
        for m in log["moves"]:
            src = root.joinpath(*m["to"].split("/"))
            dst = root.joinpath(*m["from"].split("/"))
            os.rename(src, dst)
            steps.append(("move", src, dst))
    except OSError:
        leftover = []
        for step in reversed(steps):
            try:
                if step[0] == "move":
                    os.rename(step[2], step[1])
                else:
                    _atomic_write(step[1], step[2])
            except OSError:
                leftover.append(str(step[1] if step[0] == "rewrite"
                                   else step[2]))
        return _action_contract("undo", "blocked", [], [],
                                [("write_failed", {"path": "-"})], leftover,
                                no_names, exit_code=1)
    # the folders the apply created and that stand empty now are taken back
    # out (deepest first; a folder that is not empty is left alone). Logs
    # written before 0.7.0 record no folders, so they change nothing.
    for rel in sorted(log.get("created_dirs", []), reverse=True):
        try:
            root.joinpath(*rel.split("/")).rmdir()
        except OSError:
            pass
    new_log = dict(log)
    new_log["state"] = "undone"
    _write_undo_log(p, new_log)
    rewrites = []
    for row in sorted(log["rewrites"],
                      key=lambda r: (r["note"], r["line"], r["start"])):
        entry = {"note": row["note"], "line": row["line"],
                 "link_type": row["link_type"], "result": "rewritten",
                 "before": row["after"], "after": row["before"]}
        if no_names:
            entry.pop("before", None)
            entry.pop("after", None)
        rewrites.append(entry)
    result = _action_contract("undo", "undone", undo_moves, rewrites, [], [],
                              no_names)
    if line_edits:
        result["line_edits"] = [
            {"note": e["note"], "line": e["line"],
             "count_before": len(e["before"]),
             "count_after": len(e["after"])}
            for e in sorted(line_edits,
                            key=lambda r: (r["note"], r["line"]))]
    return result


def _write_undo_log(path, payload):
    _atomic_write(Path(path), _dump_json(payload))


def _action_text(data):
    """The text report of `apply` and `undo`: the action word, the counts,
    the move rows, the rewrite rows, and (when stopped) the blocked rows."""
    lines = ["%s %s" % (data["command"], data["action"]),
             "moves %d" % data["totals"]["moves"],
             "rewritten_links %d" % data["totals"]["rewritten_links"],
             "rewritten_notes %d" % data["totals"]["rewritten_notes"]]
    for row in data.get("plans", []):
        if row.get("state") == "move":
            lines.append("move %s -> %s" % (row["path"], row["new_path"]))
        elif row.get("state") == "blocked_collision":
            lines.append("blocked_collision %s -> %s"
                         % (row["path"], row["destination"]))
    for row in data.get("rewrites", []):
        line = "rewrite %s:%d %s %s" % (row["note"], row["line"],
                                        row["link_type"], row["result"])
        if "before" in row:
            line += " from=%s to=%s" % (row["before"], row["after"])
        lines.append(line)
    for row in data.get("line_edits", []):
        lines.append("line_edit %s:%d %d->%d"
                     % (row["note"], row["line"], row["count_after"],
                        row["count_before"]))
    for row in data.get("blocked", []):
        if "line" in row:
            lines.append("blocked %s %s:%d %s"
                         % (row["word"], row["note"], row["line"],
                            row["link_type"]))
        else:
            lines.append("blocked %s %s" % (row["word"], row["path"]))
    for path in data.get("leftover", []):
        lines.append("leftover %s" % path)
    return "\n".join(lines) + "\n"


def _emit_action(data, fmt):
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            line = "sieve-notes: error: %s" % data["error"]
            if data["error"] == "invalid_rules":
                line += " line=%d reason=%s" % (data["line"],
                                                data["reason"])
            _write_out((line + "\n").encode("utf-8"))
        return
    payload = {k: v for k, v in data.items() if k != "_internal"}
    if fmt == "json":
        _write_out(_dump_json(payload))
    else:
        _write_out(_action_text(payload).encode("utf-8"))


def _run_apply_command(rest, fmt):
    rules = None
    undo_log = None
    execute = False
    no_names = False
    include_hidden = False
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("--order", "--order-file"):
            _emit_action(_error_dict("apply", "invalid_option"), fmt)
            return 2
        if a == "--rules":
            rules = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--undo-log":
            undo_log = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--execute":
            execute = True
            i += 1
        elif a == "--no-names":
            no_names = True
            i += 1
        elif a == "--include-hidden-dirs":
            include_hidden = True
            i += 1
        elif a.startswith("-"):
            i += 1
        else:
            cleaned.append(a)
            i += 1
    if not cleaned or rules is None or rules == "" or \
            fmt not in ("text", "json") or \
            (execute and (undo_log is None or undo_log == "")) or \
            (not execute and undo_log is not None):
        _emit_action(_error_dict("apply", "invalid_option"), fmt)
        return 2
    try:
        rules_bytes = Path(rules).read_bytes()
    except OSError:
        _emit_action(_error_dict("apply", "input_not_found"), fmt)
        return 2
    vault_arg = cleaned[0]
    if undo_log is not None:
        vault_abs = os.path.abspath(vault_arg)
        log_abs = os.path.abspath(undo_log)
        if log_abs == vault_abs or log_abs.startswith(vault_abs + os.sep):
            _emit_action(_error_dict("apply", "invalid_option"), fmt)
            return 2
        if Path(undo_log).exists():
            _emit_action(_error_dict("apply", "output_exists"), fmt)
            return 2
    data = apply_vault(vault_arg, rules_text=rules_bytes, execute=execute,
                       undo_log_path=undo_log, no_names=no_names,
                       include_hidden_dirs=include_hidden)
    _emit_action(data, fmt)
    return data["exit_code"]


def _run_undo_command(rest, fmt):
    no_names = False
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--no-names":
            no_names = True
            i += 1
        elif a.startswith("-"):
            i += 1
        else:
            cleaned.append(a)
            i += 1
    if not cleaned or fmt not in ("text", "json"):
        _emit_action(_error_dict("undo", "invalid_option"), fmt)
        return 2
    data = undo_apply_log(cleaned[0], no_names=no_names)
    _emit_action(data, fmt)
    return data["exit_code"]


def _run_props_apply_command(rest, fmt):
    """The CLI of `props-apply`: the ops file, the target selection and
    the same undo-log placement checks `apply` performs."""
    ops_file = None
    undo_log = None
    execute = False
    new_format = "yaml"
    include_hidden = False
    note_paths = []
    where = []
    search = None
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--ops":
            ops_file = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--undo-log":
            undo_log = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--execute":
            execute = True
            i += 1
        elif a == "--format":
            # the region a note without properties gets (yaml or toml)
            new_format = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a == "--include-hidden-dirs":
            include_hidden = True
            i += 1
        elif a == "--note":
            if i + 1 < len(rest):
                note_paths.append(rest[i + 1])
            i += 2
        elif a == "--where":
            if i + 1 < len(rest):
                where.append(rest[i + 1])
            i += 2
        elif a == "--search":
            search = rest[i + 1] if i + 1 < len(rest) else ""
            i += 2
        elif a.startswith("-"):
            i += 1
        else:
            cleaned.append(a)
            i += 1
    if not cleaned or not ops_file or \
            fmt not in ("text", "json") or \
            new_format not in ("yaml", "toml") or \
            (execute and (undo_log is None or undo_log == "")) or \
            (not execute and undo_log is not None):
        _emit_action(_error_dict("props-apply", "invalid_option"), fmt)
        return 2
    try:
        ops_bytes = Path(ops_file).read_bytes()
    except OSError:
        _emit_action(_error_dict("props-apply", "input_not_found"), fmt)
        return 2
    ops_text, _codec = _decode_policy(ops_bytes)[:2]
    if ops_text is None:
        _emit_action(_error_dict("props-apply", "unsupported_encoding"), fmt)
        return 2
    try:
        ops_doc = json.loads(ops_text)
    except ValueError:
        _emit_action(_error_dict("props-apply", "invalid_option"), fmt)
        return 2
    if not isinstance(ops_doc, dict) or set(ops_doc) != {"schema", "ops"} \
            or ops_doc["schema"] != 1 or \
            not isinstance(ops_doc["ops"], list):
        _emit_action(_error_dict("props-apply", "invalid_option"), fmt)
        return 2
    vault_arg = cleaned[0]
    if undo_log is not None:
        vault_abs = os.path.abspath(vault_arg)
        log_abs = os.path.abspath(undo_log)
        if log_abs == vault_abs or log_abs.startswith(vault_abs + os.sep):
            _emit_action(_error_dict("props-apply", "invalid_option"), fmt)
            return 2
        if Path(undo_log).exists():
            _emit_action(_error_dict("props-apply", "output_exists"), fmt)
            return 2
    data = props_apply_vault(vault_arg, ops=ops_doc["ops"],
                             notes=tuple(note_paths), where=tuple(where),
                             search=search,
                             execute=execute, undo_log_path=undo_log,
                             new_format=new_format,
                             include_hidden_dirs=include_hidden)
    # the report of props-apply is text only; --format names the region
    # delimiter (yaml or toml), not the output format
    _emit_props_apply(data, "text")
    return data["exit_code"]


def _emit_props_apply(data, fmt="text"):
    """The text report of `props-apply`."""
    if data.get("error"):
        _write_out(("sieve-notes: error: %s" % data["error"]
                    + "\n").encode("utf-8"))
        return
    payload = {k: v for k, v in data.items() if k != "_internal"}
    _write_out(_props_apply_text(payload).encode("utf-8"))


# ---------------------------------------------------------------- properties
#
# The 0.27.0 commands: `props`, `props-inventory` and `props-apply`.
# The leading metadata region of a note (`---` YAML or `+++` TOML) is
# observed with a limited deterministic parser (no full YAML/TOML
# reading; the closed type list below) and, with `props-apply`,
# rewritten under the byte rules: only the lines of the touched keys
# change, the comment of a touched line and every other byte stay
# verbatim, and the execution is undoable with the same `undo` command
# that reverses `apply`.

PROP_FORMATS = ("yaml", "toml", "none")
PROP_TYPES = ("string", "number", "boolean", "date", "list", "empty",
              "other")
PROP_DEF_TYPES = ("string", "number", "boolean", "date", "list")
PROP_OPS = ("set", "remove", "rename_key", "list_add", "list_remove")
PROP_REJECTS = ("not_editable", "type_mismatch", "no_properties",
                "key_exists", "key_missing")
PROP_FINDING_KINDS = ("property_missing_required", "property_type_mismatch",
                      "property_value_not_allowed", "property_key_variant")
PROP_DEF_ERROR_REASONS = ("unreadable", "bad_json", "bad_schema",
                          "unknown_key", "bad_type", "bad_values",
                          "bad_required", "bad_text")
PROP_DEF_ATTRS = ("type", "required", "description", "example", "values")
PROPERTIES_DEFINITION_RELPATH = ".sieve-notes/properties.json"
_PROP_NUMBER_RE = re.compile(r"^-?\d+(\.\d+)?$")
_PROP_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PROP_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z?$")
_PROP_RFC3339_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[-+]\d{2}:\d{2})?$")
_PROP_YAML_INDICATORS = "-?:,[]{}#&*!|>'\"%@`"
_PROP_KEY_BAD_CHARS = (":", "\n", "\r", "#", "=")
_PROP_VALUE_BAD = object()


class PropertyOpError(Exception):
    """One property op that cannot apply. `word` is a closed
    `PROP_REJECTS` word and `key` the key the op named."""

    def __init__(self, word, key):
        super().__init__(f"{word}: {key}")
        self.word = word
        self.key = key


def _props_number_text(value):
    """The text form of one JSON number (int as digits, float as repr)."""
    if isinstance(value, int):
        return str(value)
    return repr(value)


def _props_json_scalar_text(value):
    """The text form of one JSON scalar (bool, then number, then str)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return _props_number_text(value)
    return value


def _props_scalar_type(text):
    """(type, value) of one scalar value text (the comment already cut).

    The shape decides: `true` / `false` (lowercase only) are `boolean`,
    plain integers and decimals are `number`, `YYYY-MM-DD` and
    `YYYY-MM-DDTHH:MM:SS` with an optional trailing `Z` are `date`,
    `null` and `~` are `empty`, and every other text is `string`."""
    if text in ("null", "~"):
        return "empty", None
    if text in ("true", "false"):
        return "boolean", text
    if _PROP_NUMBER_RE.match(text):
        return "number", text
    if _PROP_DATE_RE.match(text) or _PROP_DATETIME_RE.match(text):
        return "date", text
    return "string", text


def _props_scalar_type_toml(text):
    """The TOML scalar shapes: the date also accepts the RFC 3339 forms."""
    if text in ("null", "~"):
        return "empty", None
    if text in ("true", "false"):
        return "boolean", text
    if _PROP_NUMBER_RE.match(text):
        return "number", text
    if _PROP_DATE_RE.match(text) or _PROP_DATETIME_RE.match(text) \
            or _PROP_RFC3339_RE.match(text):
        return "date", text
    return "string", text


def _props_comment_start(text):
    """The index of the comment start in one value part: the first `#`
    that a blank precedes and that no quote span carries. None when the
    part carries no comment."""
    in_s = in_d = False
    for i, ch in enumerate(text):
        if in_s:
            if ch == "'":
                in_s = False
        elif in_d:
            if ch == '"':
                in_d = False
        elif ch == "'":
            in_s = True
        elif ch == '"':
            in_d = True
        elif ch == "#":
            if i == 0 or text[i - 1] in " \t":
                return i
    return None


def _props_region(elements):
    """The (first, last) 0-based line indexes of the leading properties
    region: elements[0] is `---` (YAML) or `+++` (TOML), closed by the
    same delimiter before any blank line. None when there is no such
    region (the same rule the frontmatter observation uses; a trailing
    carriage return is ignored)."""
    if not elements:
        return None
    first = elements[0].rstrip("\r")
    if first not in ("---", "+++"):
        return None
    for i in range(1, len(elements)):
        line = elements[i].rstrip("\r")
        if line.strip() == "":
            return None
        if line == first:
            return (0, i)
    return None


def _props_strip_quotes(text):
    """The value text with one pair of surrounding quotes stripped."""
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _props_item_kind(text):
    """`scalar` when one list item text is a plain scalar, else `nested`."""
    stripped = text.strip()
    if not stripped:
        return "nested"
    if stripped[0] in "[{&*!|>":
        return "nested"
    if len(stripped) < 2 and stripped[0] in "\"'":
        return "nested"
    if ": " in stripped or stripped.endswith(":"):
        return "nested"
    return "scalar"


def _props_split_inline(text):
    """The elements of one `[a, b]` span: (items, spans, ok). items are
    the raw element texts, spans their (start, end) offsets inside text
    (which excludes the brackets). ok is False when the form is not a
    one-line scalar list (a nested item, an empty element or an unclosed
    bracket)."""
    depth = 0
    in_s = in_d = False
    parts = []
    start = None
    for i, ch in enumerate(text):
        if in_s:
            if ch == "'":
                in_s = False
        elif in_d:
            if ch == '"':
                in_d = False
        elif ch == "'":
            in_s = True
            if start is None:
                start = i
        elif ch == '"':
            in_d = True
            if start is None:
                start = i
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            if depth == 0:
                return [], [], False
            depth -= 1
        elif ch == "," and depth == 0:
            if start is None:
                return [], [], False
            parts.append((start, i))
            start = None
        elif start is None:
            start = i
    if depth != 0 or in_s or in_d:
        return [], [], False
    if start is not None:
        if not text[start:].strip():
            return [], [], False
        parts.append((start, len(text)))
    items = []
    spans = []
    for s, e in parts:
        part = text[s:e]
        raw = part.strip()
        if not raw:
            return [], [], False
        if _props_item_kind(_props_strip_quotes(raw)) != "scalar":
            return [], [], False
        items.append(raw)
        # the span hugs the item text, so the separators the one-line
        # form keeps and the ones a rewrite inserts stay verbatim
        spans.append((s + len(part) - len(part.lstrip()),
                      e - (len(part) - len(part.rstrip()))))
    return items, spans, True


def _props_entry(key, kind, start, end, **extra):
    entry = {"key": key, "type": kind, "editable": kind != "other",
             "start": start, "end": end, "value": None, "items": None,
             "list_style": None, "item_indent": None, "key_span": None,
             "value_span": None, "comment_span": None, "key_end": None,
             "item_spans": None}
    entry.update(extra)
    return entry


def _parse_yaml_props(elements, start, end):
    """The entries of one YAML region: the top-level `key: value` lines
    and the `- item` block lists. Nested mappings, block scalars,
    anchors, aliases, tags, flow collections, stray lines and duplicate
    keys come out as `other` (reported, not editable)."""
    entries = []
    seen = {}
    open_i = None
    i = start + 1
    while i < end:
        raw = elements[i]
        line = raw.rstrip("\r")
        if line.lstrip().startswith("#"):
            i += 1
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            open_i = None
            stripped = line.strip()
            colon = -1
            for j, ch in enumerate(line):
                if ch == ":" and (j + 1 == len(line) or line[j + 1]
                                  in " \t"):
                    colon = j
                    break
            if stripped.startswith("- ") or stripped == "-" or colon < 0:
                entries.append(_props_entry(stripped, "other", i, i))
                i += 1
                continue
            key_part = line[:colon]
            key_text = key_part.rstrip()
            key_span = (len(key_part) - len(key_text), len(key_part))
            if not key_text:
                entries.append(_props_entry(stripped, "other", i, i))
                i += 1
                continue
            after = line[colon + 1:]
            cs_local = _props_comment_start(after)
            if cs_local is not None:
                comment_span = (colon + 1 + cs_local, len(line))
                value_full = after[:cs_local]
            else:
                comment_span = None
                value_full = after
            vt = value_full.strip()
            v0 = colon + 1 + (len(value_full) - len(value_full.lstrip()))
            v1 = v0 + len(vt)
            entry = None
            if not vt:
                entry = _props_entry(key_text, "empty", i, i,
                                     key_span=key_span, key_end=colon + 1,
                                     comment_span=comment_span)
            elif vt[0] in "\"'" and len(vt) >= 2 and vt[-1] == vt[0]:
                entry = _props_entry(key_text, "string", i, i,
                                     value=_props_strip_quotes(vt),
                                     key_span=key_span,
                                     value_span=(v0, v1),
                                     comment_span=comment_span,
                                     key_end=colon + 1)
            elif vt[0] in "|>&*!{?%,]}":
                entry = _props_entry(key_text, "other", i, i,
                                     key_span=key_span, key_end=colon + 1,
                                     comment_span=comment_span)
            elif vt[0] == "[":
                inner = vt[1:-1] if vt[-1] == "]" else None
                items, spans, ok = (([], [], False) if inner is None
                                    else _props_split_inline(inner))
                if ok:
                    values = [_props_scalar_type(
                        _props_strip_quotes(t))[1] for t in items]
                    entry = _props_entry(key_text, "list", i, i,
                                         items=values, list_style="inline",
                                         key_span=key_span,
                                         value_span=(v0, v1),
                                         comment_span=comment_span,
                                         key_end=colon + 1,
                                         item_spans=[(v0 + 1 + s,
                                                      v0 + 1 + e)
                                                     for s, e in spans])
                else:
                    entry = _props_entry(key_text, "other", i, i,
                                         key_span=key_span,
                                         key_end=colon + 1,
                                         comment_span=comment_span)
            elif ": " in vt or vt.endswith(":"):
                entry = _props_entry(key_text, "other", i, i,
                                     key_span=key_span, key_end=colon + 1,
                                     comment_span=comment_span)
            else:
                kind, value = _props_scalar_type(vt)
                entry = _props_entry(key_text, kind, i, i, value=value,
                                     key_span=key_span,
                                     value_span=(v0, v1),
                                     comment_span=comment_span,
                                     key_end=colon + 1)
            if key_text in seen:
                entry["type"] = "other"
                entry["editable"] = False
                entries[seen[key_text]]["type"] = "other"
                entries[seen[key_text]]["editable"] = False
            else:
                seen[key_text] = len(entries)
            if entry["type"] == "empty":
                open_i = len(entries)
            entries.append(entry)
            i += 1
            continue
        # an indented line: the block content of the open key, a
        # continuation of the previous scalar, or a stray line
        if open_i is not None:
            entry = entries[open_i]
            m = _BULLET_RE.match(line)
            item_text = m.group(3) if m else None
            if m and item_text is not None:
                item_indent = m.group(1)
                if entry["item_indent"] is None:
                    entry["item_indent"] = item_indent
                item_kind = _props_item_kind(
                    _props_strip_quotes(item_text.strip()))
                if item_indent != entry["item_indent"] \
                        or item_kind != "scalar":
                    entry["type"] = "other"
                    entry["editable"] = False
                elif entry["items"] is None:
                    entry["items"] = [_props_scalar_type(
                        _props_strip_quotes(item_text.strip()))[1]]
                    entry["type"] = "list"
                    entry["list_style"] = "block"
                else:
                    entry["items"].append(_props_scalar_type(
                        _props_strip_quotes(item_text.strip()))[1])
            else:
                entry["type"] = "other"
                entry["editable"] = False
            entry["end"] = i
            i += 1
            continue
        last = entries[-1] if entries else None
        if last is not None and last["key_span"] is not None \
                and last["end"] == i - 1:
            # a continuation line of the previous keyed entry: a
            # multi-line scalar or a deeper block, never editable
            last["type"] = "other"
            last["editable"] = False
            last["end"] = i
            i += 1
            continue
        entries.append(_props_entry(line.strip(), "other", i, i))
        i += 1
    return entries


def _parse_toml_props(elements, start, end):
    """The entries of one TOML region: the `key = value` lines before the
    first table heading. Everything from the first heading on comes out
    as one `other` span; multi-line strings and arrays, inline tables
    and bare (unquoted) values are `other` too."""
    entries = []
    seen = {}
    for i in range(start + 1, end):
        raw = elements[i]
        line = raw.rstrip("\r")
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            continue
        if stripped[0] == "[":
            entries.append(_props_entry(stripped, "other", i, end - 1))
            break
        eq = line.find("=")
        if eq < 0:
            entries.append(_props_entry(stripped, "other", i, i))
            continue
        key_part = line[:eq]
        key_text = key_part.strip()
        if not key_text:
            entries.append(_props_entry(stripped, "other", i, i))
            continue
        after = line[eq + 1:]
        cs_local = _props_comment_start(after)
        if cs_local is not None:
            comment_span = (eq + 1 + cs_local, len(line))
            value_full = after[:cs_local]
        else:
            comment_span = None
            value_full = after
        vt = value_full.strip()
        v0 = eq + 1 + (len(value_full) - len(value_full.lstrip()))
        v1 = v0 + len(vt)
        k0 = len(key_part) - len(key_part.lstrip())
        key_span = (k0, k0 + len(key_text))
        if not vt or vt.startswith('"""') or vt.startswith("'''"):
            entry = _props_entry(key_text, "other", i, i,
                                 key_span=key_span, key_end=eq + 1,
                                 comment_span=comment_span)
        elif vt[0] in "\"'":
            if len(vt) < 2 or vt[-1] != vt[0]:
                entry = _props_entry(key_text, "other", i, i,
                                     key_span=key_span, key_end=eq + 1,
                                     comment_span=comment_span)
            else:
                entry = _props_entry(key_text, "string", i, i,
                                     value=_props_strip_quotes(vt),
                                     key_span=key_span,
                                     value_span=(v0, v1),
                                     comment_span=comment_span,
                                     key_end=eq + 1)
        elif vt[0] == "[":
            inner = vt[1:-1] if vt[-1] == "]" else None
            items, spans, ok = (([], [], False) if inner is None
                                else _props_split_inline(inner))
            if ok:
                values = [_props_scalar_type_toml(
                    _props_strip_quotes(t))[1] for t in items]
                entry = _props_entry(key_text, "list", i, i, items=values,
                                     list_style="inline", key_span=key_span,
                                     value_span=(v0, v1),
                                     comment_span=comment_span,
                                     key_end=eq + 1,
                                     item_spans=[(v0 + 1 + s, v0 + 1 + e)
                                                 for s, e in spans])
            else:
                entry = _props_entry(key_text, "other", i, i,
                                     key_span=key_span, key_end=eq + 1,
                                     comment_span=comment_span)
        elif vt[0] == "{":
            entry = _props_entry(key_text, "other", i, i,
                                 key_span=key_span, key_end=eq + 1,
                                 comment_span=comment_span)
        else:
            kind, value = _props_scalar_type_toml(vt)
            if kind == "string":
                # a bare value is not a written TOML form: reported, not
                # editable
                entry = _props_entry(key_text, "other", i, i,
                                     key_span=key_span, key_end=eq + 1,
                                     comment_span=comment_span)
            else:
                entry = _props_entry(key_text, kind, i, i, value=value,
                                     key_span=key_span,
                                     value_span=(v0, v1),
                                     comment_span=comment_span,
                                     key_end=eq + 1)
        if key_text in seen:
            entry["type"] = "other"
            entry["editable"] = False
            entries[seen[key_text]]["type"] = "other"
            entries[seen[key_text]]["editable"] = False
        else:
            seen[key_text] = len(entries)
        entries.append(entry)
    return entries


def parse_properties(text):
    """Parse the leading properties region of one note text.

    The region is the leading `---` (YAML) or `+++` (TOML) block that
    closes before the first blank line (the same rule the frontmatter
    observation uses). Returns {"format", "start", "end", "entries"}
    with one entry per key (and per unparseable span): the key, the
    closed type, the editable flag, the 0-based inclusive line range
    (`start`, `end`) and, for the scalar and list forms, the value text
    (`value`, `items`). The value of a quoted string keeps the text as
    written (one pair of quotes stripped, escapes not interpreted).
    Nothing is written."""
    elements = text.split("\n")
    region = _props_region(elements)
    if region is None:
        return {"format": "none", "start": None, "end": None,
                "entries": []}
    start, end = region
    fmt = "yaml" if elements[0].rstrip("\r") == "---" else "toml"
    if fmt == "yaml":
        entries = _parse_yaml_props(elements, start, end)
    else:
        entries = _parse_toml_props(elements, start, end)
    return {"format": fmt, "start": start, "end": end, "entries": entries}


def _props_render_string(text, fmt):
    """The written form of one string value.

    A YAML value stays bare when the text is safe as a plain scalar (no
    leading or trailing blank, no `: `, no ` #`, no line break, no YAML
    indicator at the start, no trailing colon and not readable as
    boolean, number, date or null); otherwise it is double quoted with
    the backslash and the quote escaped. A TOML value is always quoted
    (a bare value is not a written TOML form)."""
    if fmt == "yaml" and text and not text[0].isspace() \
            and not text[-1].isspace() and ": " not in text \
            and " #" not in text and "\t#" not in text \
            and "\n" not in text and "\r" not in text \
            and not text.endswith(":") \
            and text[0] not in _PROP_YAML_INDICATORS \
            and text not in ("true", "false", "null", "~") \
            and not _PROP_NUMBER_RE.match(text) \
            and not _PROP_DATE_RE.match(text) \
            and not _PROP_DATETIME_RE.match(text):
        return text
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _props_render_item(value, fmt):
    """The written form of one list item (a JSON scalar)."""
    if isinstance(value, str):
        return _props_render_string(value, fmt)
    return _props_json_scalar_text(value)


def _props_render_set(kind, value, fmt):
    """The written form of one `set` value (the JSON type fits the
    declared type; `list` is rebuilt by the caller)."""
    if kind == "string":
        return _props_render_string(_props_json_scalar_text(value), fmt)
    if kind == "empty":
        return ""
    return _props_json_scalar_text(value)


def _props_valid_key(key):
    """The written key grammar: non-empty, none of `:` `#` `=` or a line
    break inside, no leading or trailing blank, and no YAML indicator at
    the start."""
    if not key or key[:1].isspace() or key[-1:].isspace():
        return False
    for ch in _PROP_KEY_BAD_CHARS:
        if ch in key:
            return False
    return key[0] not in _PROP_YAML_INDICATORS


def _props_check_set_value(kind, value):
    """The value check of one `set` op: the JSON type must fit the
    declared type. Returns the value, or the `_PROP_VALUE_BAD` marker
    when it does not fit."""
    bad = _PROP_VALUE_BAD
    if kind == "string":
        if not isinstance(value, (str, int, float, bool)):
            return bad
        if isinstance(value, str) and ("\n" in value or "\r" in value):
            return bad
        return value
    if kind == "number":
        if isinstance(value, bool):
            return bad
        if isinstance(value, (int, float)):
            return value
        if isinstance(value, str) and _PROP_NUMBER_RE.match(value):
            return value
        return bad
    if kind == "boolean":
        if isinstance(value, bool) or value in ("true", "false"):
            return value
        return bad
    if kind == "date":
        if isinstance(value, str) and (
                _PROP_DATE_RE.match(value) or _PROP_DATETIME_RE.match(value)
                or _PROP_RFC3339_RE.match(value)):
            return value
        return bad
    if kind == "list":
        if not isinstance(value, list):
            return bad
        for item in value:
            if not isinstance(item, (str, int, float, bool)):
                return bad
            if isinstance(item, str) and ("\n" in item or "\r" in item):
                return bad
        return value
    if kind == "empty":
        return value if value is None else bad
    return bad


def _props_validate_ops(ops):
    """The ops list check (the closed shape of every op). Returns an
    error dict, or None when the list is well formed."""
    if not isinstance(ops, list):
        return _error_dict("props-apply", "invalid_option")
    for op in ops:
        if not isinstance(op, dict) or "op" not in op:
            return _error_dict("props-apply", "invalid_option")
        word = op["op"]
        if word not in PROP_OPS:
            return _error_dict("props-apply", "invalid_option")
        if word == "set":
            need = {"op", "key", "type", "value"}
        elif word == "remove":
            need = {"op", "key"}
        elif word == "rename_key":
            need = {"op", "key", "new_key"}
        else:
            need = {"op", "key", "value"}
        if set(op) != need or not isinstance(op["key"], str) \
                or not _props_valid_key(op["key"]):
            return _error_dict("props-apply", "invalid_option")
        if word == "rename_key":
            if not isinstance(op["new_key"], str) \
                    or not _props_valid_key(op["new_key"]):
                return _error_dict("props-apply", "invalid_option")
        if word == "set":
            kind = op["type"]
            if kind not in PROP_TYPES or kind == "other" \
                    or _props_check_set_value(kind, op["value"]) \
                    is _PROP_VALUE_BAD:
                return _error_dict("props-apply", "invalid_option")
        if word in ("list_add", "list_remove") \
                and not isinstance(op["value"], (str, int, float, bool)):
            return _error_dict("props-apply", "invalid_option")
    return None


def _props_resolve(entries, key):
    """The entry the op key names: (entry, reason). The exact key text
    matches; two or more matches are ambiguous and one `other` entry
    among them refuses the op (`not_editable`); a dotted key whose first
    segment names an entry addresses a nested property and is
    `not_editable` too. (None, None) means the key is missing."""
    matches = [e for e in entries if e["key"] == key]
    if len(matches) == 1:
        entry = matches[0]
        if not entry["editable"]:
            return entry, "not_editable"
        return entry, None
    if len(matches) > 1:
        return None, "not_editable"
    head = key.split(".", 1)[0]
    for e in entries:
        if e["key"] == head:
            return None, "not_editable"
    return None, None


def _props_line_suffix(line):
    return "\r" if line.endswith("\r") else ""


def _props_splice_value(rows, entry, rendered):
    """Replace the value span of one entry line; the spacing around the
    value and the comment stay verbatim."""
    line = rows[entry["start"]][1]
    suffix = _props_line_suffix(line)
    bare = line[:-1] if suffix else line
    v0, v1 = entry["value_span"]
    rows[entry["start"]][1] = bare[:v0] + rendered + bare[v1:] + suffix


def _props_new_key_lines(key, kind, value, fmt):
    """The lines a created key writes (without the delimiters). A new
    list is a block list in a YAML region and a one-line array in a TOML
    region."""
    if kind == "list":
        if fmt == "yaml":
            lines = [key + ":"]
            for item in value:
                lines.append("  - " + _props_render_item(item, fmt))
            return lines
        inner = ", ".join(_props_render_item(item, fmt) for item in value)
        return ["%s = [%s]" % (key, inner)]
    if fmt == "yaml":
        if kind == "empty":
            return [key + ":"]
        return ["%s: %s" % (key, _props_render_set(kind, value, fmt))]
    return ["%s = %s" % (key, _props_render_set(kind, value, fmt))]


def _props_apply_one_op(rows, op, new_format):
    """One op on the current rows ([[origin, text], ...]). Returns None
    when the op applied, else (word, key) of the first rejection."""
    word = op["op"]
    key = op["key"]
    texts = [r[1] for r in rows]
    parsed = parse_properties("\n".join(texts))
    if parsed["format"] == "none":
        if word != "set":
            return ("no_properties", key)
        if op["type"] == "empty" and new_format == "toml":
            return ("type_mismatch", key)
        delim = "---" if new_format == "yaml" else "+++"
        content = _props_new_key_lines(key, op["type"], op["value"],
                                       new_format)
        rows[0:0] = [[None, delim]] + [[None, t] for t in content] \
            + [[None, delim]]
        return None
    entries = parsed["entries"]
    entry, reason = _props_resolve(entries, key)
    if reason is not None:
        return (reason, key)
    if entry is None:
        if word == "set":
            if op["type"] == "empty" and parsed["format"] == "toml":
                return ("type_mismatch", key)
            lines = _props_new_key_lines(key, op["type"], op["value"],
                                         parsed["format"])
            rows[parsed["end"]:parsed["end"]] = [[None, t] for t in lines]
            return None
        if word == "list_add":
            item = _props_render_item(op["value"], parsed["format"])
            if parsed["format"] == "yaml":
                rows[parsed["end"]:parsed["end"]] = [
                    [None, key + ":"], [None, "  - " + item]]
            else:
                rows[parsed["end"]:parsed["end"]] = [
                    [None, "%s = [%s]" % (key, item)]]
            return None
        return ("key_missing", key)
    if word == "set":
        return _props_set_op(rows, entry, op, parsed["format"])
    if word == "remove":
        rows[entry["start"]:entry["end"] + 1] = []
        return None
    if word == "rename_key":
        others = [e for e in entries if e["key"] == op["new_key"]
                  and e["start"] != entry["start"]]
        if others:
            return ("key_exists", key)
        line = rows[entry["start"]][1]
        suffix = _props_line_suffix(line)
        bare = line[:-1] if suffix else line
        k0, k1 = entry["key_span"]
        rows[entry["start"]][1] = bare[:k0] + op["new_key"] + bare[k1:] \
            + suffix
        return None
    if word == "list_add":
        return _props_list_add_op(rows, entry, op, parsed["format"])
    return _props_list_remove_op(rows, entry, op, parsed["format"])


def _props_set_op(rows, entry, op, fmt):
    """The `set` op on one resolved entry. The written shape keeps the
    shape the key already carries (block list stays block, one-line list
    stays one-line); a new list on a scalar key is a block list in YAML
    and a one-line array in TOML."""
    kind = op["type"]
    value = op["value"]
    key = op["key"]
    if kind == "empty" and fmt == "toml":
        return ("type_mismatch", key)
    if kind == "empty":
        # the value goes away with the blanks that separated it
        line = rows[entry["start"]][1]
        suffix = _props_line_suffix(line)
        bare = line[:-1] if suffix else line
        if entry["value_span"] is not None:
            v0, v1 = entry["value_span"]
            rows[entry["start"]][1] = bare[:v0].rstrip() + bare[v1:] \
                + suffix
        else:
            cs = entry["comment_span"]
            comment = bare[cs[0]:] if cs else ""
            rows[entry["start"]][1] = bare[:entry["key_end"]].rstrip() \
                + comment + suffix
            if entry["end"] > entry["start"]:
                del rows[entry["start"] + 1:entry["end"] + 1]
        return None
    style = entry["list_style"]
    if kind == "list":
        if style == "block":
            start = entry["start"]
            end = entry["end"]
            indent = entry["item_indent"] or "  "
            old = rows[start + 1:end + 1]
            new_items = ["%s- %s" % (indent, _props_render_item(item, fmt))
                         for item in value]
            rows[start + 1:end + 1] = [
                [old[i][0] if i < len(old) else None, t]
                for i, t in enumerate(new_items)]
            return None
        if style == "inline" or fmt == "toml":
            inner = ", ".join(_props_render_item(item, fmt)
                              for item in value)
            _props_splice_value(rows, entry, "[" + inner + "]")
            return None
        # a scalar or empty key becomes a block list
        line = rows[entry["start"]][1]
        suffix = _props_line_suffix(line)
        bare = line[:-1] if suffix else line
        cs = entry["comment_span"]
        comment = bare[cs[0]:] if cs else ""
        new_key_line = bare[:entry["key_end"]] + comment + suffix
        rows[entry["start"]:entry["end"] + 1] = [
            [rows[entry["start"]][0], new_key_line]]
        rows[entry["start"] + 1:entry["start"] + 1] = [
            [None, "  - " + _props_render_item(item, fmt)]
            for item in value]
        return None
    if entry["value_span"] is None:
        # a block list becomes a scalar: the value goes between the
        # colon and the comment, one blank after the colon
        line = rows[entry["start"]][1]
        suffix = _props_line_suffix(line)
        bare = line[:-1] if suffix else line
        cs = entry["comment_span"]
        comment = bare[cs[0]:] if cs else ""
        rows[entry["start"]:entry["end"] + 1] = [[
            rows[entry["start"]][0],
            bare[:entry["key_end"]] + " "
            + _props_render_set(kind, value, fmt) + comment + suffix]]
        return None
    _props_splice_value(rows, entry, _props_render_set(kind, value, fmt))
    return None


def _props_list_add_op(rows, entry, op, fmt):
    """The `list_add` op: the first free shape of the key decides. A
    block list grows at the item indent, a one-line list keeps its
    separator style, an empty key starts a block list."""
    kind = entry["type"]
    if kind not in ("list", "empty"):
        return ("type_mismatch", op["key"])
    item = _props_render_item(op["value"], fmt)
    if entry["list_style"] == "block" or kind == "empty":
        indent = entry["item_indent"] or "  "
        rows[entry["end"] + 1:entry["end"] + 1] = [
            [None, indent + "- " + item]]
        return None
    if entry["list_style"] == "inline":
        line = rows[entry["start"]][1]
        suffix = _props_line_suffix(line)
        bare = line[:-1] if suffix else line
        spans = entry["item_spans"]
        if not spans:
            cut = entry["value_span"][0] + 1
            sep = ""
        else:
            cut = spans[-1][1]
            if len(spans) >= 2:
                sep = bare[spans[-2][1]:spans[-1][0]]
            else:
                sep = ", "
        rows[entry["start"]][1] = bare[:cut] + sep + item + bare[cut:] \
            + suffix
        return None
    return ("type_mismatch", op["key"])


def _props_list_remove_op(rows, entry, op, fmt):
    """The `list_remove` op: the first item whose value text matches is
    taken out (one item and one separator); a key that carries no list
    or a value the list does not hold refuses the op."""
    kind = entry["type"]
    if kind != "list":
        return ("type_mismatch", op["key"])
    wanted = _props_json_scalar_text(op["value"])
    items = entry["items"] or []
    idx = None
    for i, item in enumerate(items):
        if item == wanted:
            idx = i
            break
    if idx is None:
        return ("key_missing", op["key"])
    if entry["list_style"] == "block":
        del rows[entry["start"] + 1 + idx]
        return None
    line = rows[entry["start"]][1]
    suffix = _props_line_suffix(line)
    bare = line[:-1] if suffix else line
    spans = entry["item_spans"]
    v0, v1 = entry["value_span"]
    if len(spans) == 1:
        rows[entry["start"]][1] = bare[:v0] + "[]" + bare[v1:] + suffix
        return None
    if idx == 0:
        cut0, cut1 = spans[0][0], spans[1][0]
    else:
        cut0, cut1 = spans[idx - 1][1], spans[idx][1]
    rows[entry["start"]][1] = bare[:cut0] + bare[cut1:] + suffix
    return None


def _props_apply_note_newline(elements, rows):
    """The written lines take the line ending the note carries: a note
    that uses CRLF anywhere writes the new lines with CRLF; the lines it
    already had keep their own endings."""
    if not any(e.endswith("\r") for e in elements):
        return
    for row in rows:
        if row[0] is None and not row[1].endswith("\r"):
            row[1] += "\r"


def _props_diff_prefix(elements, rows):
    """The changed head of one note: (m0, m1, changes).

    rows are [[origin, text], ...] with the original line index (None
    for a written line). Everything from elements[m0] on is untouched
    and rows[m1:] carries exactly those lines; the changed head is
    elements[:m0] against the texts of rows[:m1]. changes lists one row
    per written, replaced or removed line, in file order. (None, None,
    []) when not one line differs."""
    n0 = len(elements)
    j = len(rows)
    o = n0
    while j > 0 and o > 0:
        origin, text = rows[j - 1]
        if origin is None or origin != o - 1 or text != elements[o - 1]:
            break
        j -= 1
        o -= 1
    if j == 0 and o == 0:
        return None, None, []
    m0, m1 = o, j
    changes = []
    ri = 0
    for t0 in range(m0):
        while ri < m1 and rows[ri][0] is None:
            changes.append({"after": rows[ri][1].rstrip("\r")})
            ri += 1
        if ri < m1 and rows[ri][0] == t0:
            if rows[ri][1] != elements[t0]:
                changes.append({"before": elements[t0].rstrip("\r"),
                                "after": rows[ri][1].rstrip("\r")})
            ri += 1
        else:
            changes.append({"before": elements[t0].rstrip("\r")})
    while ri < m1:
        changes.append({"after": rows[ri][1].rstrip("\r")})
        ri += 1
    return m0, m1, changes


def apply_property_ops(text, ops, new_format="yaml"):
    """Apply property ops to one note text and return the new text.

    ops is the closed list of op dicts the `props-apply --ops` file
    carries. The ops run in order, each one against the result of the
    previous one. Every op must apply: the first rejection raises
    PropertyOpError with the closed word (`word`) and the key (`key`).
    The bytes outside the touched key lines stay as they are, the
    comment of a touched line survives, and the written lines take the
    line ending the text carries. Same input, same ops, same bytes."""
    error = _props_validate_ops(ops)
    if error is not None:
        raise PropertyOpError("invalid_option", "-")
    elements = text.split("\n")
    rows = [[i, elements[i]] for i in range(len(elements))]
    for op in ops:
        reject = _props_apply_one_op(rows, op, new_format)
        if reject is not None:
            raise PropertyOpError(reject[0], reject[1])
    _props_apply_note_newline(elements, rows)
    m0, m1, _changes = _props_diff_prefix(elements, rows)
    if m0 is None:
        return text
    head = "\n".join(r[1] for r in rows[:m1])
    if m0 >= len(elements):
        return head
    return head + "\n" + "\n".join(elements[m0:])


def props_file(path):
    """Observe the properties of one note (the same shape as the CLI).

    The report carries the region format (`yaml`, `toml` or `none`) and
    one row per entry: the key, the closed type, the editable flag, the
    0-based inclusive line range and, for the scalar and list forms, the
    value texts. Nothing is written."""
    p = Path(path)
    if not p.exists():
        return _error_dict("props", "input_not_found")
    if p.is_dir():
        return _error_dict("props", "not_a_directory")
    data, reason = _read_note_bytes(p, DEFAULT_MAX_FILE_BYTES)
    if reason is not None:
        return _error_dict("props", reason)
    text, _codec, _prefix = _decode_note_data(data)
    if text is None:
        return _error_dict("props", "unsupported_encoding")
    parsed = parse_properties(text)
    return {"notes_version": NOTES_VERSION, "command": "props",
            "format": parsed["format"], "entries": parsed["entries"],
            "exit_code": 0}


def _props_key_variant_fold(key):
    """The variant key: NFKC, casefold, then every `-`, `_` and blank
    character removed. The fold the `key_variants` groups compare."""
    folded = unicodedata.normalize("NFKC", key).casefold()
    return "".join(ch for ch in folded
                   if ch not in ("-", "_") and not ch.isspace())


def props_inventory_vault(path, *, top=20, include_hidden_dirs=False):
    """Aggregate the properties of a vault (the same shape as the CLI).

    One row per key text: the number of notes that carry it, the types
    that were found (in the closed type order) and the top value texts
    with their counts (the note count descending, ties in code point
    order; scalar keys count the value, list keys count every element).
    Every row and every value row carries `paths`: the vault-relative
    paths of the notes that carry the key (or the value), in code point
    order. `key_variants` lists the groups of two or more key spellings
    that the variant fold makes equal. Nothing is written."""
    root = Path(path)
    if not root.exists():
        return _error_dict("props-inventory", "input_not_found")
    if not root.is_dir():
        return _error_dict("props-inventory", "not_a_directory")
    if not isinstance(top, int) or top < 1:
        return _error_dict("props-inventory", "invalid_option")
    loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs)
    agg = {}
    for note in loaded["notes"]:
        parsed = parse_properties("\n".join(note["lines"]))
        for e in parsed["entries"]:
            slot = agg.setdefault(e["key"], {"notes": set(), "types": set(),
                                             "values": {}})
            slot["notes"].add(note["rel"])
            slot["types"].add(e["type"])
            if e["type"] in ("string", "number", "boolean", "date") \
                    and e["value"] is not None:
                vs = slot["values"].setdefault(e["value"], [0, set()])
                vs[0] += 1
                vs[1].add(note["rel"])
            elif e["type"] == "list" and e["items"]:
                for item in e["items"]:
                    vs = slot["values"].setdefault(item, [0, set()])
                    vs[0] += 1
                    vs[1].add(note["rel"])
    rows = []
    for key in sorted(agg, key=lambda k: (-len(agg[k]["notes"]), k)):
        slot = agg[key]
        types = [t for t in PROP_TYPES if t in slot["types"]]
        values = sorted(slot["values"].items(),
                        key=lambda kv: (-kv[1][0], kv[0]))[:top]
        rows.append({"key": key, "notes": len(slot["notes"]),
                     "paths": sorted(slot["notes"]), "types": types,
                     "values": [{"value": v, "count": c,
                                 "paths": sorted(notes)}
                                for v, (c, notes) in values]})
    groups = {}
    for key in agg:
        groups.setdefault(_props_key_variant_fold(key), set()).add(key)
    variants = [sorted(g) for g in groups.values() if len(g) >= 2]
    variants.sort(key=lambda g: g[0])
    return {"notes_version": NOTES_VERSION,
            "command": "props-inventory",
            "totals": {"notes": len(loaded["notes"]), "keys": len(agg),
                       "key_variants": len(variants)},
            "keys": rows, "key_variants": variants, "exit_code": 0}


def load_properties_definition(path):
    """Load and check one properties definition file.

    Returns {"definition", "error"}: the definition dict and None when
    the file is well formed, or None and {"key", "reason"} with one key
    name and a closed `PROP_DEF_ERROR_REASONS` word when it is not."""
    p = Path(path)
    try:
        data = p.read_bytes()
    except OSError:
        return {"definition": None,
                "error": {"key": "-", "reason": "unreadable"}}
    text, _decode_reason = _decode_policy(data)
    if text is None:
        return {"definition": None,
                "error": {"key": "-", "reason": "unreadable"}}
    try:
        doc = json.loads(text)
    except ValueError:
        return {"definition": None,
                "error": {"key": "-", "reason": "bad_json"}}
    if not isinstance(doc, dict) or not isinstance(doc.get("keys"), dict) \
            or doc.get("schema") != 1:
        return {"definition": None,
                "error": {"key": "-", "reason": "bad_schema"}}
    for name in doc:
        if name not in ("schema", "keys"):
            return {"definition": None,
                    "error": {"key": name, "reason": "unknown_key"}}
    for key, spec in doc["keys"].items():
        if not isinstance(spec, dict):
            return {"definition": None,
                    "error": {"key": key, "reason": "bad_schema"}}
        for attr in spec:
            if attr not in PROP_DEF_ATTRS:
                return {"definition": None,
                        "error": {"key": key, "reason": "unknown_key"}}
        if "type" in spec and spec["type"] not in PROP_DEF_TYPES:
            return {"definition": None,
                    "error": {"key": key, "reason": "bad_type"}}
        if "required" in spec and not isinstance(spec["required"], bool):
            return {"definition": None,
                    "error": {"key": key, "reason": "bad_required"}}
        for attr in ("description", "example"):
            if attr in spec and not isinstance(spec[attr], str):
                return {"definition": None,
                        "error": {"key": key, "reason": "bad_text"}}
        if "values" in spec:
            values = spec["values"]
            if not isinstance(values, list) \
                    or not all(isinstance(v, (str, int, float, bool))
                               for v in values):
                return {"definition": None,
                        "error": {"key": key, "reason": "bad_values"}}
    return {"definition": doc, "error": None}


def _props_definition_value_texts(spec):
    """The allowed value texts of one definition key (the JSON scalars
    of `values` rendered the way the notes write them)."""
    return [_props_json_scalar_text(v) for v in spec.get("values", [])]


def _properties_findings(note, def_keys):
    """The property findings of one note against the definition keys.

    A definition key the note spells differently (the variant fold makes
    the spellings equal) is a `property_key_variant`; the type and the
    value checks ride the first variant spelling. A required key the
    note does not carry is `property_missing_required`. Without a
    definition, two or more keys of one note that fold together are
    `property_key_variant` findings."""
    rel = note["rel"]
    parsed = parse_properties("\n".join(note["lines"]))
    out = []
    entries = parsed["entries"]
    if not def_keys:
        groups = {}
        for e in entries:
            groups.setdefault(_props_key_variant_fold(e["key"]),
                              []).append(e)
        for fold in sorted(groups):
            members = groups[fold]
            if len(members) >= 2:
                for e in members:
                    out.append({"note": rel, "line": e["start"] + 1,
                                "kind": "property_key_variant",
                                "name": e["key"]})
        return out
    by_key = {}
    for e in entries:
        by_key.setdefault(e["key"], []).append(e)
    defined = set(def_keys)
    for key in def_keys:
        spec = def_keys[key]
        kind = spec.get("type", "string")
        required = spec.get("required", False)
        allowed = _props_definition_value_texts(spec)
        own = by_key.get(key, [])
        if own:
            e = own[0]
            if e["type"] != kind:
                out.append({"note": rel, "line": e["start"] + 1,
                            "kind": "property_type_mismatch",
                            "name": key})
            elif allowed:
                texts = ([e["value"]] if e["type"] in
                         ("string", "number", "boolean", "date")
                         else list(e["items"] or []))
                for t in texts:
                    if t not in allowed:
                        out.append({"note": rel, "line": e["start"] + 1,
                                    "kind": "property_value_not_allowed",
                                    "name": key})
                        break
            continue
        fold = _props_key_variant_fold(key)
        variants = [e for e in entries if e["key"] not in defined
                    and _props_key_variant_fold(e["key"]) == fold]
        if variants:
            e = variants[0]
            out.append({"note": rel, "line": e["start"] + 1,
                        "kind": "property_key_variant", "name": e["key"]})
            if e["type"] != kind:
                out.append({"note": rel, "line": e["start"] + 1,
                            "kind": "property_type_mismatch", "name": key})
            elif allowed:
                texts = ([e["value"]] if e["type"] in
                         ("string", "number", "boolean", "date")
                         else list(e["items"] or []))
                for t in texts:
                    if t not in allowed:
                        out.append({"note": rel, "line": e["start"] + 1,
                                    "kind": "property_value_not_allowed",
                                    "name": key})
                        break
        elif required:
            out.append({"note": rel, "line": 1,
                        "kind": "property_missing_required", "name": key})
    return out


def props_apply_vault(path, *, ops, notes=(), where=(), search=None,
                      execute=False,
                      undo_log_path=None, new_format="yaml",
                      include_hidden_dirs=False):
    """Plan (or, with `execute`, perform) a batch of property ops.

    The targets are the `notes` paths and the notes that match every
    `where` predicate (the eight words of `find` and `plan`); `search`
    names one saved search of the vault (`.sieve-notes/searches.json`; the
    name matches exactly) and rides the same AND with the `where`
    predicates. Without all three, every note of the vault. The plan
    reports, per note, the changed lines of the property region (the body
    is never emitted) and the rejection of the first op that cannot
    apply — one rejection keeps the note untouched (all ops or none).
    With `execute` the notes whose plan carries changes are written and
    an undo log the `undo` command reverses is written outside the vault;
    a file that changed since the plan stops the run before anything is
    written."""
    root = Path(path)
    if not root.exists():
        return _error_dict("props-apply", "input_not_found")
    if not root.is_dir():
        return _error_dict("props-apply", "not_a_directory")
    if new_format not in ("yaml", "toml"):
        return _error_dict("props-apply", "invalid_option")
    error = _props_validate_ops(ops)
    if error is not None:
        return error
    specs = []
    for i, text in enumerate(where, 1):
        word, arg, reason = _parse_predicate(text)
        if reason is not None:
            result = _error_dict("props-apply", "invalid_option")
            result["where"] = i
            result["reason"] = reason
            return result
        specs.append((word, arg))
    if search is not None:
        search_specs, error = _saved_search_specs(root, search, None,
                                                  "props-apply")
        if error is not None:
            return error
        specs = search_specs + specs
    known = tuple(notes)
    loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs)
    rels = {n["rel"] for n in loaded["notes"]}
    for rel in known:
        if rel not in rels:
            return _error_dict("props-apply", "invalid_option")
    matchers = None
    if specs:
        matchers, _rows = _predicate_matchers(loaded, specs)
    if not known and not specs:
        selected = [n["rel"] for n in loaded["notes"]]
    else:
        selected = []
        for n in loaded["notes"]:
            if n["rel"] in known or (matchers is not None
                                     and all(m(n) for m in matchers)):
                selected.append(n["rel"])
    rows = []
    blocked = []
    writes = []
    for rel in selected:
        p = root.joinpath(*rel.split("/"))
        data, reason = _read_note_bytes(p, DEFAULT_MAX_FILE_BYTES)
        if reason is not None:
            blocked.append({"word": reason, "path": rel})
            continue
        text, codec, prefix = _decode_note_data(data)
        if text is None:
            blocked.append({"word": "unsupported_encoding", "path": rel})
            continue
        elements = text.split("\n")
        plan_rows = [[i, elements[i]] for i in range(len(elements))]
        reject = None
        for op in ops:
            reject = _props_apply_one_op(plan_rows, op, new_format)
            if reject is not None:
                break
        if reject is not None:
            rows.append({"path": rel, "changes": [],
                         "rejects": [{"word": reject[0], "key": reject[1]}]})
            continue
        _props_apply_note_newline(elements, plan_rows)
        m0, m1, changes = _props_diff_prefix(elements, plan_rows)
        if m0 is None:
            continue
        t1_prefix = [r[1] for r in plan_rows[:m1]]
        body = _body_codec(codec)
        off0 = sum(len(elements[i].encode(body)) + 1 for i in range(m0))
        try:
            head = ("\n".join(t1_prefix) + "\n").encode(body) \
                if m0 < len(elements) else \
                "\n".join(t1_prefix).encode(body)
            new_data = data[:prefix] + head + data[prefix + off0:]
        except UnicodeEncodeError:
            blocked.append({"word": "unencodable", "path": rel})
            continue
        writes.append({"rel": rel, "data": data, "new_data": new_data,
                       "before": elements[:m0], "after": t1_prefix})
        rows.append({"path": rel, "changes": changes, "rejects": []})
    rejected = sum(1 for r in rows if r["rejects"])
    action = "dry_run" if not execute else "executed"
    exit_code = 1 if (rejected or blocked) else 0
    result = {"notes_version": NOTES_VERSION, "command": "props-apply",
              "action": action, "exit_code": exit_code,
              "totals": {"notes": len(selected), "changed": len(writes),
                         "rejected": rejected},
              "notes": rows, "blocked": blocked}
    if not execute:
        return result
    if blocked or rejected:
        return result
    vault_abs = os.path.abspath(str(root))
    log_abs = os.path.abspath(undo_log_path)
    if log_abs == vault_abs or log_abs.startswith(vault_abs + os.sep):
        return _error_dict("props-apply", "invalid_option")
    # the source gate: every note must still carry the bytes the plan
    # saw, or nothing is written
    gate = []
    for w in writes:
        try:
            now = root.joinpath(*w["rel"].split("/")).read_bytes()
        except OSError:
            now = None
        if now != w["data"]:
            gate.append(w["rel"])
    if gate:
        result["action"] = "blocked"
        result["exit_code"] = 1
        result["blocked"] = [{"word": "source_changed", "path": rel}
                             for rel in sorted(gate)]
        return result
    steps = []
    try:
        for w in writes:
            target = root.joinpath(*w["rel"].split("/"))
            _atomic_write(target, w["new_data"])
            steps.append((target, w["data"]))
    except OSError:
        leftover = []
        for target, old in reversed(steps):
            try:
                _atomic_write(target, old)
            except OSError:
                leftover.append(str(target))
        result["action"] = "blocked"
        result["exit_code"] = 1
        result["blocked"] = [{"word": "write_failed", "path": "-"}]
        result["leftover"] = leftover
        return result
    _files_post, hashes_post = _vault_hashes(root)
    line_edits = [{"note": w["rel"], "line": 1,
                   "before": list(w["before"]), "after": list(w["after"])}
                  for w in writes]
    payload = _undo_log_payload(
        {"vault_arg": str(path), "moves": {}, "rewrites": []},
        hashes_post, (), line_edits)
    try:
        _write_undo_log(undo_log_path, payload)
    except OSError:
        result["blocked"] = [{"word": "write_failed", "path": "-"}]
        result["exit_code"] = 1
        return result
    result["undo_log"] = undo_log_path
    return result


def _props_text(data, values=False):
    """The text report of `props`: the region format and one line per
    entry; the value texts ride the report only with `values`."""
    lines = ["format %s" % data["format"]]
    for e in data["entries"]:
        row = "%s %s %s" % (e["key"], e["type"],
                            "editable" if e["editable"] else "not_editable")
        if values and e["type"] in ("string", "number", "boolean", "date") \
                and e["value"] is not None:
            row += " " + e["value"]
        elif values and e["type"] == "list" and e["items"]:
            row += " [" + ", ".join(e["items"]) + "]"
        lines.append(row)
    return "\n".join(lines) + "\n"


def _props_inventory_text(data, values=False, with_notes=False):
    """The text report of `props-inventory`; the value texts ride the
    report only with `values`, the note paths only with `notes`."""
    t = data["totals"]
    lines = ["notes %d" % t["notes"], "keys %d" % t["keys"]]
    for row in data["keys"]:
        types = ",".join(row["types"])
        if values:
            lines.append("%s notes=%d types=%s" % (row["key"], row["notes"],
                                                   types))
        else:
            lines.append("%s notes=%d types=%s values=%d"
                         % (row["key"], row["notes"], types,
                            len(row["values"])))
        if with_notes:
            for p in row["paths"]:
                lines.append("  note %s" % p)
        for v in row["values"] if values else []:
            lines.append("  %s %d" % (v["value"], v["count"]))
            if with_notes:
                for p in v["paths"]:
                    lines.append("    note %s" % p)
    lines.append("key_variants %d" % t["key_variants"])
    for group in data["key_variants"]:
        lines.append("  " + " ".join(group))
    return "\n".join(lines) + "\n"


def _props_apply_text(data):
    """The text report of `props-apply`: the action word, the counts and,
    per note, the changed region lines and the first rejection."""
    lines = ["%s %s" % (data["command"], data["action"]),
             "notes %d" % data["totals"]["notes"],
             "changed %d" % data["totals"]["changed"],
             "rejected %d" % data["totals"]["rejected"]]
    for row in data["notes"]:
        lines.append(row["path"])
        for ch in row["changes"]:
            if "before" in ch:
                lines.append("  - %s" % ch["before"])
            if "after" in ch:
                lines.append("  + %s" % ch["after"])
        for rj in row["rejects"]:
            lines.append("  reject %s %s" % (rj["word"], rj["key"]))
    for row in data.get("blocked", []):
        lines.append("blocked %s %s" % (row["word"], row["path"]))
    for path in data.get("leftover", []):
        lines.append("leftover %s" % path)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- searches
#
# The 0.32.0 commands: `searches`, `search-run`, `search-save`,
# `search-remove` and `search-rename`. The named search conditions of a
# vault live in `.sieve-notes/searches.json` (the same folder and the same
# reading as `properties.json`). The conditions are the `find --where`
# predicates, read with the same parser; no new search language. The three
# write commands rewrite the definition file only, through a temporary
# file, and the default is a dry run (`--execute` writes); the notes and
# every other file stay untouched, and no undo record is made — the
# inverse operation brings the bytes back.

SEARCHES_DEFINITION_RELPATH = ".sieve-notes/searches.json"
SEARCH_NAME_MAX = 60
SEARCH_DESCRIPTION_MAX = 200
SEARCH_WHERE_MAX = 20
SEARCHES_MAX = 100
SEARCH_ERROR_WORDS = ("bad_json", "bad_schema", "bad_name", "duplicate_name",
                      "bad_where", "bad_predicate", "too_many",
                      "name_not_found")
SEARCH_PREDICATE_REASONS = ("bad_syntax", "unknown_predicate", "bad_glob")
SEARCH_FINDING_KINDS = ("search_invalid", "search_empty")
SEARCH_LANGS = ("ja", "en")
# the fixed human words (the `--lang` vocabulary, closed): the change
# kinds the dry run of the three write commands reports
SEARCH_WORDS = {
    "added": {"ja": "増える", "en": "added"},
    "changed": {"ja": "変わる", "en": "changed"},
    "removed": {"ja": "減る", "en": "removed"},
}
_SEARCH_ITEM_KEYS = ("name", "where", "description")


def _search_name_fold(name):
    """The fold that decides the sameness of two search names (NFKC,
    case-insensitive — the same fold that makes two names in one file a
    `duplicate_name`)."""
    return unicodedata.normalize("NFKC", name).casefold()


def _search_name_defect(name):
    """True when the name breaks the rules: a string of 1..60 characters
    with no control character and no leading or trailing whitespace."""
    if not isinstance(name, str) or not 1 <= len(name) <= SEARCH_NAME_MAX:
        return True
    if name != name.strip():
        return True
    return any(unicodedata.category(ch) == "Cc" for ch in name)


def read_searches(path, file=None):
    """Read the saved searches of a vault, or of one explicit file.

    Returns {"searches", "errors"}: one {"name", "where", "description"}
    row per well-formed search in file order (`description` is None when
    the search carries none), and one error record per defect. A
    whole-file defect (`bad_json`, `bad_schema`) is {"reason": word} with
    the searches empty; a defect of one search is {"search": N,
    "reason": word} with N counting the searches of the file from 1, and
    that search stays out of the list. A broken predicate inside a
    well-formed search is not a read error: the search reads, and the
    evaluation answers the reason word. A missing file reads as no
    searches. Nothing is written.
    """
    target = Path(file) if file is not None else \
        Path(path) / SEARCHES_DEFINITION_RELPATH
    try:
        data = target.read_bytes()
    except (OSError, ValueError):
        return {"searches": [], "errors": []}
    text, _decode_reason = _decode_policy(data)
    if text is None:
        return {"searches": [], "errors": [{"reason": "bad_json"}]}
    try:
        doc = json.loads(text)
    except ValueError:
        return {"searches": [], "errors": [{"reason": "bad_json"}]}
    if not isinstance(doc, dict) or doc.get("schema") != 1 \
            or not isinstance(doc.get("searches"), list) \
            or any(k not in ("schema", "searches") for k in doc):
        return {"searches": [], "errors": [{"reason": "bad_schema"}]}
    searches = []
    errors = []
    folds = {}
    for i, item in enumerate(doc["searches"], 1):
        if i > SEARCHES_MAX:
            errors.append({"search": SEARCHES_MAX + 1,
                           "reason": "too_many"})
            break
        if not isinstance(item, dict) or \
                any(k not in _SEARCH_ITEM_KEYS for k in item):
            errors.append({"search": i, "reason": "bad_schema"})
            continue
        name = item.get("name")
        if _search_name_defect(name):
            errors.append({"search": i, "reason": "bad_name"})
            continue
        fold = _search_name_fold(name)
        if fold in folds:
            errors.append({"search": i, "reason": "duplicate_name"})
            continue
        folds[fold] = i
        where = item.get("where")
        if not isinstance(where, list) or not where or \
                any(not isinstance(w, str) for w in where):
            errors.append({"search": i, "reason": "bad_where"})
            continue
        if len(where) > SEARCH_WHERE_MAX:
            errors.append({"search": i, "reason": "too_many"})
            continue
        description = item.get("description")
        if description is not None and \
                (not isinstance(description, str)
                 or len(description) > SEARCH_DESCRIPTION_MAX):
            errors.append({"search": i, "reason": "bad_schema"})
            continue
        searches.append({"name": name, "where": list(where),
                         "description": description})
    return {"searches": searches, "errors": errors}


def _dump_searches_doc(doc):
    """The canonical text of one definition document (indent 2, one
    trailing newline, non-ASCII characters stay as written)."""
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def _searches_doc_of(rows):
    """The document of one row list (the key order `name`, `where`,
    `description`; the description key rides only when present)."""
    searches = []
    for row in rows:
        item = {"name": row["name"], "where": list(row["where"])}
        if row["description"] is not None:
            item["description"] = row["description"]
        searches.append(item)
    return {"schema": 1, "searches": searches}


def _write_searches_definition(target, rows):
    """Write the canonical definition file of one row list.

    The write goes through a temporary file in the same folder, so a
    failure leaves the old file in place; a target whose bytes already
    match the canonical form is left untouched. Returns None or
    "write_failed".
    """
    payload = _dump_searches_doc(_searches_doc_of(rows)).encode("utf-8")
    try:
        current = target.read_bytes()
    except OSError:
        current = None
    if current == payload:
        return None
    tmp = target.with_name(target.name + ".tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(payload)
        os.replace(tmp, target)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return "write_failed"
    return None


def _searches_read_for_command(root, file, command):
    """(rows, error) of one definition file for a command: a whole-file
    or per-search defect refuses the command with its word (the search
    number rides when the defect belongs to one search)."""
    read = read_searches(root, file)
    for rec in read["errors"]:
        result = _error_dict(command, rec["reason"])
        if "search" in rec:
            result["search"] = rec["search"]
        return None, result
    return read["searches"], None


def _search_where_defect(where_texts):
    """{"predicate": k, "word": reason} of the first broken predicate of
    one `where` list, or None."""
    for k, text in enumerate(where_texts, 1):
        _word, _arg, reason = _parse_predicate(text)
        if reason is not None:
            return {"predicate": k, "word": reason}
    return None


def _saved_search_specs(root, name, file, command):
    """(specs, None) of one saved search, or (None, error dict) when the
    definition file refuses, the name misses (exact match) or a predicate
    breaks (`bad_predicate` with the search, the predicate position and
    the reason word of the `find` grammar)."""
    if not isinstance(name, str) or name == "":
        return None, _error_dict(command, "invalid_option")
    rows, error = _searches_read_for_command(root, file, command)
    if error is not None:
        return None, error
    position = None
    for i, row in enumerate(rows):
        if row["name"] == name:
            position = i
            break
    if position is None:
        return None, _error_dict(command, "name_not_found")
    defect = _search_where_defect(rows[position]["where"])
    if defect is not None:
        result = _error_dict(command, "bad_predicate")
        result["search"] = position + 1
        result["predicate"] = defect["predicate"]
        result["reason"] = defect["word"]
        return None, result
    specs = []
    for text in rows[position]["where"]:
        word, arg, _reason = _parse_predicate(text)
        specs.append((word, arg))
    return specs, None


def _search_matched_rels(loaded, specs, rows):
    """The rel paths that match every spec (the `find` interpretation,
    one row set shared by every search of the run)."""
    matchers, _rows = _predicate_matchers(loaded, specs, rows=rows)
    return [n["rel"] for n in loaded["notes"]
            if all(match(n) for match in matchers)]


def _search_specs_of(row):
    """The (word, arg) specs of one saved search row."""
    specs = []
    for text in row["where"]:
        word, arg, _reason = _parse_predicate(text)
        specs.append((word, arg))
    return specs


def searches_vault(path, *, file=None, counts=False,
                   include_hidden_dirs=False,
                   max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                   max_files=DEFAULT_MAX_FILES):
    """List the saved searches of a vault (the same shape as the CLI).

    One row per search: the file position, the name, the predicate count
    and, with `counts`, the `where` texts, the description and the note
    count the search matches in the current vault (one vault index serves
    every search). A search whose predicate breaks answers `invalid` with
    the reason word and no count. A whole-file or per-search defect
    refuses with its word. Nothing is written.
    """
    command = "searches"
    root = Path(path)
    if not root.exists():
        return _error_dict(command, "input_not_found")
    if not root.is_dir():
        return _error_dict(command, "not_a_directory")
    rows, error = _searches_read_for_command(root, file, command)
    if error is not None:
        return error
    loaded = None
    rows_resolved = None
    if counts:
        loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs,
                             max_file_bytes=max_file_bytes,
                             max_files=max_files)
        rows_resolved = _resolved_rows(loaded)
    out = []
    invalid = False
    for i, row in enumerate(rows, 1):
        entry = {"search": i, "name": row["name"],
                 "predicates": len(row["where"])}
        if counts:
            entry["where"] = list(row["where"])
            entry["description"] = row["description"]
        defect = _search_where_defect(row["where"])
        if defect is not None:
            invalid = True
            entry["invalid"] = True
            entry["reason"] = defect["word"]
        elif counts:
            entry["matches"] = len(_search_matched_rels(
                loaded, _search_specs_of(row), rows_resolved))
        out.append(entry)
    return {"notes_version": NOTES_VERSION, "command": command,
            "totals": {"searches": len(out)}, "searches": out,
            "exit_code": 1 if invalid else 0}


def run_search(path, name, *, file=None, include_hidden_dirs=False,
               max_file_bytes=DEFAULT_MAX_FILE_BYTES,
               max_files=DEFAULT_MAX_FILES):
    """Run one saved search (the `find` output shape; the command word is
    `search-run`).

    The name matches exactly (no pattern, no folding). The predicates of
    the search carry the same interpretation as `find --where`, so a
    saved search and the same predicates of `find` list the same notes.
    Nothing is written.
    """
    command = "search-run"
    root = Path(path)
    if not root.exists():
        return _error_dict(command, "input_not_found")
    if not root.is_dir():
        return _error_dict(command, "not_a_directory")
    specs, error = _saved_search_specs(root, name, file, command)
    if error is not None:
        return error
    loaded = _load_vault(path, include_hidden_dirs=include_hidden_dirs,
                         max_file_bytes=max_file_bytes,
                         max_files=max_files)
    rows = _resolved_rows(loaded)
    matched = _search_matched_rels(loaded, specs, rows)
    return {"notes_version": NOTES_VERSION, "command": command,
            "totals": {"notes": len(matched)},
            "notes": [{"path": rel} for rel in matched], "exit_code": 0}


def _search_write_result(command, action, rows, added, changed, removed):
    """The report of one write command (the counts and the names of the
    searches the run adds, changes or removes)."""
    return {"notes_version": NOTES_VERSION, "command": command,
            "action": action,
            "totals": {"searches": len(rows), "added": len(added),
                       "changed": len(changed), "removed": len(removed)},
            "added": added, "changed": changed, "removed": removed,
            "exit_code": 0}


def _search_write_target(root, file):
    """The definition file a write command touches."""
    return Path(file) if file is not None else \
        root / SEARCHES_DEFINITION_RELPATH


def _search_write_finish(root, file, command, rows, result):
    """The execute tail of one write command: the definition file only
    (the folder `.sieve-notes/` is created when missing; a file whose
    bytes already match the canonical form is left untouched)."""
    if result["action"] != "executed":
        return result
    if _write_searches_definition(_search_write_target(root, file),
                                  rows) is not None:
        return _error_dict(command, "write_failed")
    return result


def save_search(path, name, *, where, description=None, file=None,
                execute=False):
    """Save one named search (the `search-save` CLI).

    The `where` strings are the `find --where` predicates, joined with
    AND, and they are stored as written: a predicate the grammar does not
    accept reads and lists (`invalid` with the reason word) and answers
    `search_invalid` of `diagnose --searches`; only the commands that
    evaluate the search refuse (`bad_predicate`). A name that folds to an
    existing search (NFKC, case-insensitive) replaces that search in
    place; otherwise the search appends at the end of the file. The
    default is a dry run; `execute` writes the definition file only. No
    undo record is made: saving the same name with the same content
    restores the original bytes.
    """
    command = "search-save"
    if _search_name_defect(name):
        return _error_dict(command, "bad_name")
    if not isinstance(where, (list, tuple)) or not where or \
            any(not isinstance(w, str) for w in where):
        return _error_dict(command, "bad_where")
    if len(where) > SEARCH_WHERE_MAX:
        return _error_dict(command, "too_many")
    if description is not None and \
            (not isinstance(description, str)
             or len(description) > SEARCH_DESCRIPTION_MAX):
        return _error_dict(command, "bad_schema")
    root = Path(path)
    rows, error = _searches_read_for_command(root, file, command)
    if error is not None:
        return error
    fold = _search_name_fold(name)
    position = None
    for i, row in enumerate(rows):
        if _search_name_fold(row["name"]) == fold:
            position = i
            break
    added, changed, removed = [], [], []
    new_rows = list(rows)
    if position is None:
        if len(rows) + 1 > SEARCHES_MAX:
            return _error_dict(command, "too_many")
        new_rows.append({"name": name, "where": list(where),
                         "description": description})
        added = [name]
    else:
        old = rows[position]
        if list(old["where"]) != list(where) or \
                old["description"] != description:
            changed = [name]
        new_rows[position] = {"name": name, "where": list(where),
                              "description": description}
    result = _search_write_result(command, "executed" if execute
                                  else "dry_run", new_rows, added, changed,
                                  removed)
    return _search_write_finish(root, file, command, new_rows, result)


def remove_search(path, name, *, file=None, execute=False):
    """Remove one named search (the `search-remove` CLI).

    The name matches under the same fold as the replace of `search-save`
    (NFKC, case-insensitive). The default is a dry run; `execute` writes
    the definition file only. Saving the same name again brings the
    removed search back at the end of the file.
    """
    command = "search-remove"
    if not isinstance(name, str) or name == "":
        return _error_dict(command, "invalid_option")
    root = Path(path)
    rows, error = _searches_read_for_command(root, file, command)
    if error is not None:
        return error
    fold = _search_name_fold(name)
    new_rows = []
    removed = []
    for row in rows:
        if _search_name_fold(row["name"]) == fold:
            removed.append(row["name"])
        else:
            new_rows.append(row)
    if not removed:
        return _error_dict(command, "name_not_found")
    result = _search_write_result(command, "executed" if execute
                                  else "dry_run", new_rows, [], [],
                                  removed)
    return _search_write_finish(root, file, command, new_rows, result)


def rename_search(path, name, new_name, *, file=None, execute=False):
    """Rename one named search (the `search-rename` CLI); the predicates
    and the description ride unchanged, and the search keeps its place in
    the file.

    The name matches under the same fold as the replace of
    `search-save`; the new name must not fold to another search of the
    file (`duplicate_name`). The default is a dry run; `execute` writes
    the definition file only.
    """
    command = "search-rename"
    if not isinstance(name, str) or name == "":
        return _error_dict(command, "invalid_option")
    if _search_name_defect(new_name):
        return _error_dict(command, "bad_name")
    root = Path(path)
    rows, error = _searches_read_for_command(root, file, command)
    if error is not None:
        return error
    fold = _search_name_fold(name)
    position = None
    for i, row in enumerate(rows):
        if _search_name_fold(row["name"]) == fold:
            position = i
            break
    if position is None:
        return _error_dict(command, "name_not_found")
    new_fold = _search_name_fold(new_name)
    for i, row in enumerate(rows):
        if i != position and _search_name_fold(row["name"]) == new_fold:
            return _error_dict(command, "duplicate_name")
    new_rows = list(rows)
    new_rows[position] = {"name": new_name,
                          "where": list(rows[position]["where"]),
                          "description": rows[position]["description"]}
    result = _search_write_result(command, "executed" if execute
                                  else "dry_run", new_rows, [],
                                  [new_name], [])
    return _search_write_finish(root, file, command, new_rows, result)


def _searches_text(data, counts=False):
    """The text report of `searches`: one line per search (the number in
    the file, the name and the predicate count; the match count with
    `--counts`), a broken predicate riding `invalid` and its reason
    word."""
    lines = ["searches %d" % data["totals"]["searches"]]
    for row in data["searches"]:
        if row.get("invalid"):
            lines.append("%d %s invalid %s"
                         % (row["search"], row["name"], row["reason"]))
        elif counts:
            lines.append("%d %s %d matches=%d"
                         % (row["search"], row["name"], row["predicates"],
                            row["matches"]))
        else:
            lines.append("%d %s %d"
                         % (row["search"], row["name"], row["predicates"]))
    return "\n".join(lines) + "\n"


def _search_write_text(data, lang="ja"):
    """The text report of `search-save`, `search-remove` and
    `search-rename`: the action word, the resulting search count and the
    names of the searches the run adds, changes or removes (the change
    words ride `--lang`)."""
    lines = ["%s %s" % (data["command"], data["action"]),
             "searches %d" % data["totals"]["searches"]]
    for kind in ("added", "changed", "removed"):
        names = data[kind]
        if not names:
            continue
        word = SEARCH_WORDS[kind]["ja" if lang == "ja" else "en"]
        lines.append("%s %d" % (word, len(names)))
        for name in names:
            lines.append("  %s %s" % (word, name))
    return "\n".join(lines) + "\n"


def _emit_searches(data, fmt, text_fn):
    """Print the result of one search command (or a closed-vocabulary
    error; the search number rides the JSON and the plain error line)."""
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            line = "sieve-notes: error: %s" % data["error"]
            if "search" in data:
                line += " search=%d" % data["search"]
            _write_out((line + "\n").encode("utf-8"))
        return
    if fmt == "json":
        _write_out(_dump_json(data))
    else:
        _write_out(text_fn(data).encode("utf-8"))


def _run_searches_command(rest, fmt):
    """The CLI of `searches`: the listing of the saved searches."""
    counts = False
    searches_file = None
    lang = "ja"
    missing_value = False
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("--format", "--searches", "--lang"):
            if i + 1 >= len(rest):
                missing_value = True
                break
            if a == "--searches":
                searches_file = rest[i + 1]
            elif a == "--lang":
                lang = rest[i + 1]
            i += 2
            continue
        if a == "--counts":
            counts = True
            i += 1
            continue
        if a.startswith("--"):
            i += 1
            continue
        cleaned.append(a)
        i += 1
    if len(cleaned) != 1 or missing_value or lang not in SEARCH_LANGS:
        data = _error_dict("searches", "invalid_option")
        _emit_searches(data, fmt, None)
        return 2
    data = searches_vault(cleaned[0], file=searches_file, counts=counts)
    if counts:
        _emit_searches(data, fmt, lambda d: _searches_text(d, True))
    else:
        _emit_searches(data, fmt, _searches_text)
    return data["exit_code"]


def _run_search_run_command(rest, fmt):
    """The CLI of `search-run`: one saved search as a `find` listing."""
    searches_file = None
    lang = "ja"
    missing_value = False
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("--format", "--searches", "--lang"):
            if i + 1 >= len(rest):
                missing_value = True
                break
            if a == "--searches":
                searches_file = rest[i + 1]
            elif a == "--lang":
                lang = rest[i + 1]
            i += 2
            continue
        if a.startswith("--"):
            i += 1
            continue
        cleaned.append(a)
        i += 1
    if len(cleaned) != 2 or missing_value or lang not in SEARCH_LANGS:
        data = _error_dict("search-run", "invalid_option")
        _emit_searches(data, fmt, None)
        return 2
    data = run_search(cleaned[0], cleaned[1], file=searches_file)
    _emit_searches(data, fmt, _find_text)
    return data["exit_code"]


_SEARCH_WRITE_ARITY = {"search-save": 2, "search-remove": 2,
                       "search-rename": 3}


def _run_search_write_command(rest, fmt, command):
    """The CLI of `search-save`, `search-remove` and `search-rename` (the
    dry run is the default; `--execute` writes the definition file)."""
    where = []
    description = None
    searches_file = None
    lang = "ja"
    execute = False
    missing_value = False
    cleaned = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("--format", "--searches", "--lang", "--description"):
            if i + 1 >= len(rest):
                missing_value = True
                break
            if a == "--searches":
                searches_file = rest[i + 1]
            elif a == "--lang":
                lang = rest[i + 1]
            elif a == "--description":
                description = rest[i + 1]
            i += 2
            continue
        if a == "--where":
            if i + 1 >= len(rest):
                missing_value = True
                break
            where.append(rest[i + 1])
            i += 2
            continue
        if a == "--execute":
            execute = True
            i += 1
            continue
        if a.startswith("--"):
            i += 1
            continue
        cleaned.append(a)
        i += 1
    if len(cleaned) != _SEARCH_WRITE_ARITY[command] or missing_value or \
            lang not in SEARCH_LANGS or (command == "search-save"
                                         and not where):
        data = _error_dict(command, "invalid_option")
        _emit_searches(data, fmt, None)
        return 2
    if command == "search-save":
        data = save_search(cleaned[0], cleaned[1], where=where,
                           description=description, file=searches_file,
                           execute=execute)
    elif command == "search-remove":
        data = remove_search(cleaned[0], cleaned[1], file=searches_file,
                             execute=execute)
    else:
        data = rename_search(cleaned[0], cleaned[1], cleaned[2],
                             file=searches_file, execute=execute)
    _emit_searches(data, fmt, lambda d: _search_write_text(d, lang))
    return data["exit_code"]


#
# The 0.9.0 CLI command: `rename`. Renames one note or attachment and
# rewrites the links of every other note so they keep pointing at the same
# target. The plan is a dry run; with `--execute` the rename is performed
# and an undo log (compatible with `undo`) is written outside the vault.


def _rename_decide_one(link_type, raw, rel_old, rel_new, moves, index_pre,
                       source_moved):
    """The rename rewrite decision for one link occurrence.

    A rename changes the file name (the folder stays the same), so the
    base name of the rewritten path is the new file name, not the original.
    The link form (name-only, path-form, relative, markdown) is preserved,
    and so are the fragment and alias. Returns (new_raw, result_word) or
    the stop word `unsupported_link`."""
    if link_type == "block_ref":
        return raw, "kept"          # `((id))` carries no path
    path_raw, frag, alias = _split_target(raw)
    decoded = _normalize_link_path(path_raw, rel_old).strip()
    if not decoded or _SCHEME_RE.match(decoded):
        return raw, "kept"          # the self form and external URLs follow
    kind, _has_md = _path_kind(path_raw)
    state_pre, target_pre, _r, _cands = _resolve_detailed(
        link_type, raw, rel_old, index_pre)
    if state_pre == "ambiguous":
        return "unsupported_link"
    if state_pre == "broken":
        return raw, "kept"
    # the target's rel before the move (and after)
    if kind == "attach":
        target_pre_rel = _attachment_target_rel(decoded, index_pre)
        if target_pre_rel is None:
            return raw, "kept"
        target_new_rel = moves.get(target_pre_rel, target_pre_rel)
        target_unchanged = target_new_rel == target_pre_rel
    else:
        if target_pre is None:
            return raw, "kept"
        target_new_rel = moves.get(target_pre, target_pre)
        target_unchanged = target_new_rel == target_pre
    # a markdown link from a moved source may need a style rewrite even
    # when the target is unchanged (the relative path is recomputed); for
    # rename the source folder never changes, so this is usually a no-op
    style_rewrite = link_type == "markdown_link" and source_moved
    if target_unchanged and not style_rewrite:
        return raw, "kept"
    # the new base name: the new file name, with the .md suffix matching
    # the original link's form (a wikilink may omit it, a markdown link
    # or an attachment keeps it)
    original_base = path_raw.rsplit("/", 1)[-1]
    new_target_base = target_new_rel.rsplit("/", 1)[-1]
    if original_base.lower().endswith(".md"):
        new_base = new_target_base
    elif new_target_base.lower().endswith(".md"):
        new_base = new_target_base[:-3]
    else:
        new_base = new_target_base
    style_chars = _encoded_style_chars(path_raw)
    unsafe = _MD_UNSAFE if link_type == "markdown_link" else _WIKI_UNSAFE
    relative = decoded.startswith(("./", "../")) or decoded in (".", "..")
    has_folder = "/" in path_raw
    if link_type == "markdown_link" or relative:
        folder_segs = rel_new.rsplit("/", 1)[0].split("/") \
            if "/" in rel_new else []
        rel = _relpath_posix(folder_segs, target_new_rel.split("/"))
        if not relative and link_type == "markdown_link" and \
                rel.startswith("./"):
            rel = rel[2:]      # a bare markdown link carries no `./` prefix
        new_path = rel
    elif has_folder:
        folder = _note_folder(target_new_rel)
        prefix = "" if folder == "." else _encode_path_piece(
            folder + "/", style_chars, unsafe)
        new_path = prefix + _encode_path_piece(new_base, style_chars, unsafe)
    else:
        new_path = _encode_path_piece(new_base, style_chars, unsafe)
    new_raw = new_path
    if frag is not None:
        new_raw += "#" + frag
    if alias is not None:
        new_raw += "|" + alias
    return new_raw, ("rewritten" if new_raw != raw else "kept")


def _rename_comment_lines(note, meta):
    """The 1-based line numbers inside block comments (multi-line
    `%% ... %%` regions). A line whose opening content is a complete
    `%%...%%` pair is a one-line inline comment, not a block comment, so
    its line is not added here (the inline pair is masked per-line)."""
    if meta.get("lines") is None:
        return set()
    norm = "\n".join(meta["lines"])
    if note.get("dialect") == "outline":
        nodes, _ = _parse_outline(norm)
        node_view = [nd for nd, _parent in _flatten_outline(nodes)]
    else:
        nodes, _ = _parse_document(norm)
        node_view = nodes
    out = set()
    for node in node_view:
        if node["type"] != "comment":
            continue
        head = node["lines"][0].lstrip(" \t").removeprefix("- ").lstrip()
        if _PERCENT_PAIR_RE.search(head):
            continue
        out.update(range(node["start"], node["end"] + 1))
    return out


def _rename_inline_comment_spans(line):
    """Character spans of inline `%%...%%` pairs on one line, masked the
    same way `_scan_occurrences` masks (inline code and math first). The
    spans are valid for the original line: masking only replaces characters
    with spaces, so positions are preserved."""
    masked = _mask_inline_code(line)
    masked = _mask_spans(masked, _math_spans(masked))
    return [m.span() for m in _PERCENT_PAIR_RE.finditer(masked)]


def _rename_span_in_comments(start, end, spans):
    """True when [start:end) overlaps any of the inline comment spans."""
    for s, e in spans:
        if start < e and end > s:
            return True
    return False


def _rename_plan(vault_data, notes_meta, moves):
    """The dry-run plan: the rewrites and the ambiguous links kept, with
    every occurrence inside a code fence or a `%%...%%` comment skipped.

    Returns (rewrites, ambiguous_kept) where rewrites is the internal list
    (with note, note_old, line, link_type, start, end, before, after) and
    ambiguous_kept is the public list ({path, line})."""
    index_pre = _apply_links(vault_data, notes_meta)
    rewrites = []
    ambiguous_kept = []
    for note in vault_data["notes"]:
        rel_old = note["rel"]
        rel_new = moves.get(rel_old, rel_old)
        meta = notes_meta[rel_old]
        if meta["error"] is not None or not meta["occ"]:
            continue
        comment_lines = _rename_comment_lines(note, meta)
        inline_spans_cache = {}
        for line_no, link_type, start, end, raw in meta["occ"]:
            if line_no in comment_lines:
                continue
            if line_no not in inline_spans_cache:
                inline_spans_cache[line_no] = \
                    _rename_inline_comment_spans(
                        meta["lines"][line_no - 1])
            if _rename_span_in_comments(start, end,
                                        inline_spans_cache[line_no]):
                continue
            outcome = _rename_decide_one(link_type, raw, rel_old, rel_new,
                                         moves, index_pre,
                                         rel_old != rel_new)
            if isinstance(outcome, str):
                # unsupported_link: the pre-state was ambiguous; report it
                ambiguous_kept.append({"path": rel_new,
                                       "line": line_no})
                continue
            new_raw, result = outcome
            if result == "rewritten" and new_raw != raw:
                rewrites.append({
                    "note": rel_new, "note_old": rel_old,
                    "line": line_no, "link_type": link_type,
                    "start": start, "end": end,
                    "before": raw, "after": new_raw,
                    "result": "rewritten"})
    rewrites.sort(key=lambda r: (r["note"], r["line"], r["link_type"],
                                 r["start"]))
    ambiguous_kept.sort(key=lambda r: (r["path"], r["line"]))
    return rewrites, ambiguous_kept


def _rename_rows_check(vault_data, notes_meta, moves, rewrites):
    """The link rows of the virtual post-move vault with the rewrites
    applied (the state the execution must reproduce)."""
    by_note_old = {}
    for row in rewrites:
        by_note_old.setdefault(row["note_old"], []).append(row)
    new_targets = {}
    for rel_old, rows in by_note_old.items():
        meta = notes_meta[rel_old]
        replacements = [None] * len(meta["occ"])
        pos_map = {(ln, s): i for i, (ln, _lt, s, _e, _r)
                   in enumerate(meta["occ"])}
        for row in rows:
            key = (row["line"], row["start"])
            if key in pos_map:
                replacements[pos_map[key]] = row["after"]
        new_targets[rel_old] = replacements
    index_check = _virtual_index(vault_data, moves, new_targets)
    return sorted(_vault_link_rows(index_check.notes, index_check),
                  key=_row_key)


def rename_vault(vault, path, new_name, *, execute=False,
                 undo_log_path=None, include_hidden_dirs=False,
                 no_names=False):
    """Plan or execute the rename of one note or attachment, rewriting the
    links of every other note so they keep pointing at the same target.

    The plan carries the new path, the rewrites and the ambiguous links
    kept (an ambiguous link is never rewritten). With `execute=True` the
    rename is performed in place, the byte-level rewrites are spliced into
    the note bodies, and an undo log (compatible with `undo_apply_log`) is
    written outside the vault. Nothing else is written."""
    root = Path(vault)
    if not root.exists():
        return _error_dict("rename", "input_not_found")
    if not root.is_dir():
        return _error_dict("rename", "not_a_directory")
    if not isinstance(path, str) or not path or \
            not isinstance(new_name, str) or not new_name or \
            "/" in new_name:
        return _error_dict("rename", "invalid_option")
    name_err = _note_name_error(new_name)
    if name_err is not None:
        result = _error_dict("rename", "invalid_name")
        result["reason"] = name_err
        return result
    vault_data, notes_meta = _apply_load_vault(root, include_hidden_dirs)
    files = vault_data["files"]
    if path not in files:
        return _error_dict("rename", "not_found")
    if "/" in path:
        new_path = path.rsplit("/", 1)[0] + "/" + new_name
    else:
        new_path = new_name
    old_name = path.rsplit("/", 1)[-1]
    if new_name.lower() == old_name.lower() and new_name != old_name:
        return _error_dict("rename", "case_only")
    if "/" in path:
        folder_prefix = path.rsplit("/", 1)[0] + "/"
    else:
        folder_prefix = ""
    for rel in files:
        if rel == path:
            continue
        if "/" in rel:
            rel_folder, rel_name = rel.rsplit("/", 1)
            rel_folder += "/"
        else:
            rel_folder, rel_name = "", rel
        if rel_folder == folder_prefix and \
                rel_name.lower() == new_name.lower():
            return _error_dict("rename", "target_exists")
    # Check if the new name collides with an existing directory.
    dir_names = set()
    for rel in files:
        parts = rel.split("/")
        for part in parts[:-1]:
            dir_names.add(part.lower())
    if new_name.lower() in dir_names:
        return _error_dict("rename", "target_exists")
    moves = {path: new_path}
    rewrites, ambiguous_kept = _rename_plan(vault_data, notes_meta, moves)
    rows_check = _rename_rows_check(vault_data, notes_meta, moves, rewrites)
    pre_files, pre_hashes = _vault_hashes(root)
    public_rewrites = [{"path": r["note"], "line": r["line"]}
                       for r in rewrites]
    plan = {
        "notes_version": NOTES_VERSION,
        "command": "rename",
        "action": "dry_run",
        "path": path,
        "new_name": new_name,
        "new_path": new_path,
        "moves": [{"from": path, "to": new_path}],
        "rewrites": public_rewrites,
        "ambiguous_kept": ambiguous_kept,
        "rewrite_count": len(rewrites),
        "ambiguous_count": len(ambiguous_kept),
        "exit_code": 0,
    }
    if not execute:
        return plan
    if undo_log_path is None or undo_log_path == "":
        return _error_dict("rename", "invalid_option")
    vault_abs = os.path.abspath(str(vault))
    log_abs = os.path.abspath(undo_log_path)
    if log_abs == vault_abs or log_abs.startswith(vault_abs + os.sep):
        return _error_dict("rename", "invalid_option")
    if Path(undo_log_path).exists():
        return _error_dict("rename", "output_exists")
    return _rename_execute(root, vault_data, notes_meta, plan, moves,
                           rewrites, rows_check, undo_log_path,
                           str(vault), include_hidden_dirs, no_names,
                           pre_files, pre_hashes)


def _rename_execute(root, vault_data, notes_meta, plan, moves, rewrites,
                    rows_check, undo_log_path, vault_arg,
                    include_hidden_dirs, no_names, pre_files, pre_hashes):
    """Execute the rename: the source gate, the byte-level rewrites, the
    atomic move, the post-execution verification and the undo log. The
    undo log is compatible with `undo_apply_log`."""
    # the source gate: every file must still be the one the plan saw
    files_now, hashes_now = _vault_hashes(root)
    changed = []
    before_set = set(pre_files)
    after_set = set(files_now)
    for rel in sorted((before_set | after_set) - (before_set & after_set)):
        changed.append(("source_changed", {"path": rel}))
    for rel in sorted(before_set & after_set):
        if pre_hashes[rel] != hashes_now[rel]:
            changed.append(("source_changed", {"path": rel}))
    if changed:
        result = _error_dict("rename", "source_changed")
        result["action"] = "blocked"
        result["exit_code"] = 1
        result["blocked"] = [{"word": w, **loc} for w, loc in changed]
        return result
    # the destination check (no symlink, nothing blocking the rename)
    for word, locator in _check_move_destinations(root, moves):
        result = _error_dict("rename", word)
        result["action"] = "blocked"
        result["exit_code"] = 1
        result["blocked"] = [{"word": word, **locator}]
        return result
    steps = []
    try:
        by_note_old = {}
        for row in rewrites:
            by_note_old.setdefault(row["note_old"], []).append(row)
        for rel in sorted(by_note_old):
            old_bytes, new_bytes = _spliced_note_bytes(
                root, rel, by_note_old[rel])
            target = root.joinpath(*rel.split("/"))
            _atomic_write(target, new_bytes)
            steps.append(("rewrite", target, old_bytes))
        for old in sorted(moves):
            src = root.joinpath(*old.split("/"))
            dst = root.joinpath(*moves[old].split("/"))
            os.rename(src, dst)
            steps.append(("move", src, dst))
    except OSError:
        leftover = _rollback(steps, [])
        result = _error_dict("rename", "write_failed")
        result["action"] = "blocked"
        result["exit_code"] = 1
        result["leftover"] = leftover
        return result
    # the verification on the real vault
    real_vault, real_meta = _apply_load_vault(root, include_hidden_dirs)
    index_real = _apply_links(real_vault, real_meta)
    rows_real = _vault_link_rows(index_real.notes, index_real)
    files_post, hashes_post = _vault_hashes(root)
    internal = {"vault_arg": vault_arg, "moves": moves,
                "rewrites": rewrites}
    verified = _states_equal({}, rows_check, rows_real)
    if not verified:
        # write the undo log so the user can recover, then report
        try:
            _write_undo_log(undo_log_path,
                            _undo_log_payload(internal, hashes_post, []))
        except OSError:
            pass
        result = dict(plan)
        result["action"] = "executed"
        result["executed"] = True
        result["verification"] = "failed"
        result["exit_code"] = 1
        result["undo_log"] = undo_log_path
        return result
    try:
        _write_undo_log(undo_log_path,
                        _undo_log_payload(internal, hashes_post, []))
    except OSError:
        leftover = _rollback(steps, [])
        result = _error_dict("rename", "write_failed")
        result["action"] = "blocked"
        result["exit_code"] = 1
        result["leftover"] = leftover
        return result
    result = dict(plan)
    result["action"] = "executed"
    result["executed"] = True
    result["undo_log"] = undo_log_path
    return result


def _emit_rename(data, fmt):
    """Print the rename result (counts and paths only, no link content)."""
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            line = "sieve-notes: error: %s" % data["error"]
            if data["error"] == "invalid_name" and "reason" in data:
                line += " reason=%s" % data["reason"]
            _write_out((line + "\n").encode("utf-8"))
        return
    if fmt == "json":
        _write_out(_dump_json(data))
        return
    lines = [
        "rename %s" % data["action"],
        "move %s -> %s" % (data["path"], data["new_path"]),
        "rewrites %d" % data["rewrite_count"],
        "ambiguous_kept %d" % data["ambiguous_count"],
    ]
    for r in data["rewrites"]:
        lines.append("rewrite %s:%d" % (r["path"], r["line"]))
    for r in data["ambiguous_kept"]:
        lines.append("ambiguous %s:%d" % (r["path"], r["line"]))
    if data.get("undo_log"):
        lines.append("undo_log %s" % data["undo_log"])
    _write_out(("\n".join(lines) + "\n").encode("utf-8"))


def _run_rename_command(rest, fmt):
    """Parse and run the `rename` command."""
    execute = False
    undo_log = None
    cleaned = []
    missing_value = False
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            if i + 1 >= len(rest):
                missing_value = True
                break
            i += 2
            continue
        if a == "--execute":
            execute = True
            i += 1
            continue
        if a == "--undo-log":
            if i + 1 >= len(rest):
                missing_value = True
                break
            undo_log = rest[i + 1]
            i += 2
            continue
        if a == "--no-names":
            i += 1
            continue
        if a.startswith("--"):
            i += 1
            continue
        cleaned.append(a)
        i += 1
    if missing_value or len(cleaned) != 3 or fmt not in ("text", "json"):
        _write_out(_dump_json(_error_dict("rename", "invalid_option")))
        return 2
    if execute and (undo_log is None or undo_log == ""):
        _write_out(_dump_json(_error_dict("rename", "invalid_option")))
        return 2
    if not execute and undo_log is not None:
        _write_out(_dump_json(_error_dict("rename", "invalid_option")))
        return 2
    vault_path, rel, new_name = cleaned[0], cleaned[1], cleaned[2]
    data = rename_vault(vault_path, rel, new_name, execute=execute,
                        undo_log_path=undo_log)
    _emit_rename(data, fmt)
    return data.get("exit_code", 2)


# ---------------------------------------------------------------- tasks and export-html
#
# The 0.10.0 CLI commands: `tasks` lists the task items of a vault (counts
# only by default, full JSON with `--format json`; the task text is never
# emitted). `export-html` writes one self-contained HTML file per note call
# (a fixed minimal style, no scripts, no external resources, no timestamps).


def _run_tasks_command(rest, fmt):
    """Parse and run the `tasks` command."""
    cleaned = []
    skip_next = False
    include_hidden = False
    no_names = False
    for a in rest:
        if skip_next:
            skip_next = False
            continue
        if a == "--format":
            skip_next = True
            continue
        if a == "--include-hidden-dirs":
            include_hidden = True
            continue
        if a == "--no-names":
            no_names = True
            continue
        if a.startswith("--"):
            continue
        cleaned.append(a)
    if not cleaned or fmt not in ("text", "json"):
        _write_out(_dump_json(_error_dict("tasks", "invalid_option")))
        return 2
    data = tasks_vault(cleaned[0], include_hidden_dirs=include_hidden,
                       no_names=no_names)
    if data.get("error"):
        _write_out(_dump_json(data))
        return data["exit_code"]
    if fmt == "json":
        _write_out(_dump_json(data))
        return data["exit_code"]
    _write_out(_tasks_text(data).encode("utf-8"))
    return data["exit_code"]


def _run_attachments_command(rest, fmt):
    """Parse and run the `attachments` command."""
    cleaned = []
    include_hidden = False
    no_names = False
    for a in rest:
        if a == "--include-hidden-dirs":
            include_hidden = True
            continue
        if a == "--no-names":
            no_names = True
            continue
        if a == "--json":
            continue
        if a.startswith("--"):
            continue
        cleaned.append(a)
    if not cleaned or fmt not in ("text", "json"):
        _write_out(_dump_json(_error_dict("attachments", "invalid_option")))
        return 2
    data = attachments_vault(cleaned[0], include_hidden_dirs=include_hidden,
                             no_names=no_names)
    if data.get("error"):
        _write_out(_dump_json(data))
        return data["exit_code"]
    if fmt == "json":
        _write_out(_dump_json(data))
        return data["exit_code"]
    lines = []
    t = data["totals"]
    lines.append("attachments: %d" % t["attachments"])
    lines.append("referenced: %d" % t["referenced"])
    lines.append("unreferenced: %d" % t["unreferenced"])
    lines.append("bytes: %d" % t["bytes"])
    lines.append("duplicate_groups: %d" % t["duplicate_groups"])
    _write_out(("\n".join(lines) + "\n").encode("utf-8"))
    return data["exit_code"]


def _run_export_html_command(rest, fmt):
    """Parse and run the `export-html` command."""
    vault_path = None
    note = None
    out_dir = None
    on_exists = "error"
    lang = "ja"
    include_frontmatter = False
    math = "raw"
    toc = False
    aliases = False
    embeds = "expand"
    theme = "default"
    footnotes = "render"
    highlight = "none"
    paper = None
    orientation = None
    margin = None
    diagrams = False
    missing_value = False
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            if i + 1 >= len(rest):
                missing_value = True
                break
            i += 2
            continue
        if a == "--theme":
            if i + 1 >= len(rest):
                missing_value = True
                break
            theme = rest[i + 1]
            i += 2
            continue
        if a == "--out":
            if i + 1 >= len(rest):
                missing_value = True
                break
            out_dir = rest[i + 1]
            i += 2
            continue
        if a == "--on-exists":
            if i + 1 >= len(rest):
                missing_value = True
                break
            on_exists = rest[i + 1]
            i += 2
            continue
        if a == "--lang":
            if i + 1 >= len(rest):
                missing_value = True
                break
            lang = rest[i + 1]
            i += 2
            continue
        if a == "--math":
            if i + 1 >= len(rest):
                missing_value = True
                break
            math = rest[i + 1]
            i += 2
            continue
        if a == "--include-frontmatter":
            include_frontmatter = True
            i += 1
            continue
        if a == "--toc":
            toc = True
            i += 1
            continue
        if a == "--aliases":
            aliases = True
            i += 1
            continue
        if a == "--embeds":
            if i + 1 >= len(rest):
                missing_value = True
                break
            embeds = rest[i + 1]
            i += 2
            continue
        if a == "--footnotes":
            if i + 1 >= len(rest):
                missing_value = True
                break
            footnotes = rest[i + 1]
            i += 2
            continue
        if a == "--highlight":
            if i + 1 >= len(rest):
                missing_value = True
                break
            highlight = rest[i + 1]
            i += 2
            continue
        if a == "--paper":
            if i + 1 >= len(rest):
                missing_value = True
                break
            paper = rest[i + 1]
            i += 2
            continue
        if a == "--orientation":
            if i + 1 >= len(rest):
                missing_value = True
                break
            orientation = rest[i + 1]
            i += 2
            continue
        if a == "--margin":
            if i + 1 >= len(rest):
                missing_value = True
                break
            margin = rest[i + 1]
            i += 2
            continue
        if a == "--diagrams":
            diagrams = True
            i += 1
            continue
        if a.startswith("--"):
            i += 1
            continue
        if vault_path is None:
            vault_path = a
        elif note is None:
            note = a
        i += 1
    if missing_value or vault_path is None or note is None or out_dir is None \
            or fmt not in ("text", "json"):
        _write_out(_dump_json(_error_dict("export-html", "invalid_option")))
        return 2
    data = export_html(vault_path, note, out_dir, on_exists=on_exists,
                       lang=lang, include_frontmatter=include_frontmatter,
                       math=math, toc=toc, aliases=aliases, embeds=embeds,
                       theme=theme, footnotes=footnotes,
                       highlight=highlight, paper=paper,
                       orientation=orientation, margin=margin,
                       diagrams=diagrams)
    _emit_export_html(data, fmt)
    return data.get("exit_code", 2)


# ---------------------------------------------------------------- pack and friends
#
# The 0.8.0 CLI commands: `pack` (with `--verify`), `templates`, `diet` and
# `chunks`. Each one writes only what the spec allows: `pack` writes the
# materials file and an optional receipt, and prints only the note count, the
# token count and the inspection counts (no material body, no input values);
# `templates` prints one line per template; `diet` writes the dieted file and
# prints the saved tokens; `chunks` writes the chunk files into a new folder.


def _emit_pack_summary(result, fmt):
    """Print only the note count, the token count and the inspection counts.

    The materials body and the input values never reach stdout/stderr."""
    totals = result["totals"]
    inspection = result["inspection"]
    if fmt == "json":
        payload = {
            "notes_version": NOTES_VERSION,
            "command": "pack",
            "notes": totals["notes"],
            "tokens": totals["tokens"],
            "inspection": {k: inspection[k] for k in PACK_INSPECTION_WORDS},
            "exit_code": 0,
        }
        _write_out(_dump_json(payload))
        return
    lines = [
        f"notes {totals['notes']}",
        f"tokens {totals['tokens']}",
    ]
    for word in PACK_INSPECTION_WORDS:
        lines.append(f"{word} {inspection[word]['count']}")
    _write_out(("\n".join(lines) + "\n").encode("utf-8"))


def _emit_pack_verify(result, fmt):
    """Print the verify result and the causes (one row per cause)."""
    if fmt == "json":
        payload = {
            "notes_version": NOTES_VERSION,
            "command": "pack",
            "result": result["result"],
            "causes": result["causes"],
            "exit_code": 0 if result["result"] == "reproduced" else 1,
        }
        _write_out(_dump_json(payload))
        return
    lines = [f"result {result['result']}"]
    for cause in result["causes"]:
        line = f"cause {cause['type']}"
        if cause.get("path"):
            line += f" {cause['path']}"
        lines.append(line)
    _write_out(("\n".join(lines) + "\n").encode("utf-8"))


def _emit_templates(templates, fmt):
    """Print one line per template (name and description)."""
    if fmt == "json":
        payload = {
            "notes_version": NOTES_VERSION,
            "command": "templates",
            "templates": templates,
            "exit_code": 0,
        }
        _write_out(_dump_json(payload))
        return
    lines = [f"{t['name']} {t['description']}" for t in templates]
    _write_out(("\n".join(lines) + "\n").encode("utf-8"))


def _emit_diet_summary(result, fmt):
    """Print the saved tokens and the saved percent of one diet."""
    if fmt == "json":
        payload = {
            "notes_version": NOTES_VERSION,
            "command": "diet",
            "saved_tokens": result["saved_tokens"],
            "saved_percent": result["saved_percent"],
            "applied": result["applied"],
            "before": result["before"],
            "after": result["after"],
            "exit_code": 0,
        }
        _write_out(_dump_json(payload))
        return
    _write_out((f"saved_tokens {result['saved_tokens']}\n"
                f"saved_percent {result['saved_percent']}\n"
                ).encode("utf-8"))


def _emit_chunks_summary(count, fmt):
    """Print the number of chunk files written."""
    if fmt == "json":
        payload = {
            "notes_version": NOTES_VERSION,
            "command": "chunks",
            "chunks": count,
            "exit_code": 0,
        }
        _write_out(_dump_json(payload))
        return
    _write_out(f"chunks {count}\n".encode("utf-8"))


def _path_is_inside(path, root):
    """True when `path` is `root` or below `root` (both resolved absolute)."""
    path_abs = os.path.abspath(path)
    root_abs = os.path.abspath(root)
    return path_abs == root_abs or path_abs.startswith(root_abs + os.sep)


def _run_pack_command(rest, fmt):
    """Parse and run the `pack` command, with the optional `--verify` mode."""
    verify_mode = "--verify" in rest
    if verify_mode:
        cleaned = []
        skip_next = False
        for a in rest:
            if skip_next:
                skip_next = False
                continue
            if a == "--format":
                skip_next = True
                continue
            if a == "--verify":
                continue
            if a.startswith("--"):
                continue
            cleaned.append(a)
        if len(cleaned) != 2:
            _write_out(_dump_json(_error_dict("pack", "invalid_option")))
            return 2
        receipt_path, vault_path = cleaned
        try:
            receipt_bytes = Path(receipt_path).read_bytes()
            receipt = json.loads(receipt_bytes.decode("utf-8"))
        except (OSError, ValueError):
            _write_out(_dump_json(_error_dict("pack", "input_not_found")))
            return 2
        result = pack_verify(vault_path, receipt)
        _emit_pack_verify(result, fmt)
        return 0 if result["result"] == "reproduced" else 1

    roots = []
    hops = 0
    direction = "out"
    component = False
    template = None
    goal = None
    constraints = None
    ask_values = {}
    budget = None
    diet = False
    aliases = False
    out_path = None
    receipt_path = None
    vault_path = None

    def _need(i, label):
        if i + 1 >= len(rest):
            return None
        return rest[i + 1]

    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            i += 2
            continue
        if a == "--root":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            roots.append(v)
            i += 2
            continue
        if a == "--hops":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            try:
                hops = int(v)
            except ValueError:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            i += 2
            continue
        if a == "--direction":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            direction = v
            i += 2
            continue
        if a == "--component":
            component = True
            i += 1
            continue
        if a == "--template":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            template = v
            i += 2
            continue
        if a == "--goal":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            goal = v
            i += 2
            continue
        if a == "--constraints":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            constraints = v
            i += 2
            continue
        if a == "--ask":
            v = _need(i, a)
            if v is None or "=" not in v:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            key, _, val = v.partition("=")
            ask_values[key] = val
            i += 2
            continue
        if a == "--budget":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            try:
                budget = int(v)
            except ValueError:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            i += 2
            continue
        if a == "--diet":
            diet = True
            i += 1
            continue
        if a == "--aliases":
            aliases = True
            i += 1
            continue
        if a == "-o":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            out_path = v
            i += 2
            continue
        if a == "--receipt":
            v = _need(i, a)
            if v is None:
                _write_out(_dump_json(_error_dict("pack", "invalid_option")))
                return 2
            receipt_path = v
            i += 2
            continue
        if a.startswith("--"):
            i += 1
            continue
        if vault_path is None:
            vault_path = a
        i += 1

    if vault_path is None or not roots or out_path is None:
        _write_out(_dump_json(_error_dict("pack", "invalid_option")))
        return 2

    if _path_is_inside(out_path, vault_path):
        _write_out(_dump_json(_error_dict("pack", "output_inside_vault")))
        return 2
    if Path(out_path).exists():
        _write_out(_dump_json(_error_dict("pack", "output_exists")))
        return 2
    if receipt_path is not None:
        if Path(receipt_path).exists():
            _write_out(_dump_json(_error_dict("pack", "output_exists")))
            return 2

    result = pack_vault(
        vault_path,
        roots=roots,
        hops=hops,
        direction=direction,
        component=component,
        template=template,
        values=ask_values,
        goal=goal,
        constraints=constraints,
        budget_tokens=budget,
        diet=diet,
        aliases=aliases,
    )
    if result.get("error"):
        _write_out(_dump_json(result))
        return 2

    Path(out_path).write_bytes(result["text"].encode("utf-8"))
    if receipt_path is not None:
        receipt_json = (json.dumps(result["receipt"], ensure_ascii=False,
                                   sort_keys=True, indent=2) + "\n")
        Path(receipt_path).write_bytes(receipt_json.encode("utf-8"))
    _emit_pack_summary(result, fmt)
    return 0


def _run_templates_command(rest, fmt):
    """List the pack templates (one line per template)."""
    templates = list_templates()
    _emit_templates(templates, fmt)
    return 0


def _run_diet_command(rest, fmt):
    """Diet one note file and write the dieted copy to a new file."""
    in_path = None
    out_path = None
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            i += 2
            continue
        if a == "-o":
            v = rest[i + 1] if i + 1 < len(rest) else None
            if v is None:
                _write_out(_dump_json(_error_dict("diet", "invalid_option")))
                return 2
            out_path = v
            i += 2
            continue
        if a.startswith("--"):
            i += 1
            continue
        if in_path is None:
            in_path = a
        i += 1
    if in_path is None or out_path is None:
        _write_out(_dump_json(_error_dict("diet", "invalid_option")))
        return 2
    if Path(out_path).exists():
        _write_out(_dump_json(_error_dict("diet", "output_exists")))
        return 2
    try:
        data = Path(in_path).read_bytes()
    except OSError:
        _write_out(_dump_json(_error_dict("diet", "input_not_found")))
        return 2
    text, decode_reason = _decode_policy(data)
    if decode_reason is not None:
        _write_out(_dump_json(_error_dict("diet", "input_not_found")))
        return 2
    text = _normalize_text(text)
    result = diet_text(text)
    if result.get("error"):
        _write_out(_dump_json(result))
        return 2
    Path(out_path).write_bytes(result["text"].encode("utf-8"))
    _emit_diet_summary(result, fmt)
    return 0


def _run_chunks_command(rest, fmt):
    """Split one note body into token-budgeted chunk files in a new folder."""
    in_path = None
    out_dir = None
    max_tokens = None
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            i += 2
            continue
        if a == "--max-tokens":
            v = rest[i + 1] if i + 1 < len(rest) else None
            if v is None:
                _write_out(_dump_json(_error_dict("chunks", "invalid_option")))
                return 2
            try:
                max_tokens = int(v)
            except ValueError:
                _write_out(_dump_json(_error_dict("chunks", "invalid_option")))
                return 2
            i += 2
            continue
        if a == "-o":
            v = rest[i + 1] if i + 1 < len(rest) else None
            if v is None:
                _write_out(_dump_json(_error_dict("chunks", "invalid_option")))
                return 2
            out_dir = v
            i += 2
            continue
        if a.startswith("--"):
            i += 1
            continue
        if in_path is None:
            in_path = a
        i += 1
    if in_path is None or out_dir is None or max_tokens is None:
        _write_out(_dump_json(_error_dict("chunks", "invalid_option")))
        return 2
    if Path(out_dir).exists():
        _write_out(_dump_json(_error_dict("chunks", "output_exists")))
        return 2
    try:
        data = Path(in_path).read_bytes()
    except OSError:
        _write_out(_dump_json(_error_dict("chunks", "input_not_found")))
        return 2
    text, decode_reason = _decode_policy(data)
    if decode_reason is not None:
        _write_out(_dump_json(_error_dict("chunks", "input_not_found")))
        return 2
    text = _normalize_text(text)
    result = chunks(text, max_tokens)
    if isinstance(result, dict) and "error" in result:
        _write_out(_dump_json(result))
        return 2
    out_dir_path = Path(out_dir)
    out_dir_path.mkdir(parents=True)
    for chunk in result:
        name = f"chunk-{chunk['index'] + 1:03d}.md"
        (out_dir_path / name).write_bytes(chunk["text"].encode("utf-8"))
    _emit_chunks_summary(len(result), fmt)
    return 0


# ---------------------------------------------------------------- editor

EDITOR_ENCODINGS = ("utf-8", "cp932")
_TOKEN_ASCII_COST = 1
_TOKEN_OTHER_COST = 6
_TOKEN_DIVISOR = 4
_UNLOCKED_WINERRORS = (32, 33)   # sharing and lock violation


def _editor_error(word):
    """The closed error dict of the editor functions (no command name)."""
    return {"notes_version": NOTES_VERSION, "error": word, "exit_code": 2}


def _editor_vault_checks(vault):
    """The entry checks every editor function shares: the vault must be an
    existing directory. Returns an error dict or None."""
    root = Path(vault)
    if not root.exists():
        return _editor_error("input_not_found")
    if not root.is_dir():
        return _editor_error("not_a_directory")
    return None


def _editor_relpath_checks(relpath):
    """A relative path must be a non-empty string. Returns an error dict or
    None."""
    if not isinstance(relpath, str) or not relpath:
        return _editor_error("invalid_option")
    return None


def _editor_target(root, relpath):
    """The normalized absolute path of a vault-relative note path."""
    parts = relpath.split("/")
    return Path(os.path.normpath(str(root.joinpath(*parts))))


def _editor_symlink_component(root, relpath):
    """The first symbolic link on the path (the final name included), or
    None. A link anywhere on the path keeps every write away from places
    the caller cannot see."""
    parts = relpath.split("/")
    for i in range(1, len(parts) + 1):
        p = root.joinpath(*parts[:i])
        if p.is_symlink():
            return p
    return None


def _editor_place_gate(root, relpath):
    """The placement checks that do not need the file: no symbolic link on
    the path, and the normalized path stays inside the vault. Returns a
    reason word or None."""
    if _editor_symlink_component(root, relpath) is not None:
        return "symlink"
    target = _editor_target(root, relpath)
    vault_root = Path(os.path.normpath(str(root)))
    if target == vault_root or vault_root not in target.parents:
        return "outside_vault"
    return None


def _editor_decode_gate(data):
    """The content checks of a readable note: the shared decode policy and
    the line-break shape. Returns (text, codec, prefix, reason); the text
    is None when reason is not None."""
    text, codec, prefix = _decode_note_data(data)
    if text is None:
        return None, None, 0, "unsupported_encoding"
    if _newline_kind(text) == "mixed":
        return None, None, 0, "mixed_newline"
    return text, codec, prefix, None


def _newline_kind(text):
    """The line-break shape of a decoded text: `lf`, `crlf`, `none` or
    `mixed` (LF and CRLF together, or a lone CR)."""
    if "\r" not in text:
        return "lf" if "\n" in text else "none"
    has_crlf = "\r\n" in text
    stripped = text.replace("\r\n", "")
    if has_crlf and "\n" not in stripped and "\r" not in stripped:
        return "crlf"
    return "mixed"


def _line_column_of(text, index):
    """The 1-based line and the 1-based column (in code points) of the
    character at `index`."""
    line = text.count("\n", 0, index) + 1
    column = index - text.rfind("\n", 0, index)
    return line, column


def _write_failed_cause(exc):
    """The closed cause word of an OS error during a write."""
    if isinstance(exc, PermissionError):
        if getattr(exc, "winerror", None) in _UNLOCKED_WINERRORS:
            return "locked"
        return "permission"
    if getattr(exc, "errno", None) == errno.ENOSPC:
        return "no_space"
    return "other"


def _editor_write(target, data, inherit_from):
    """Write bytes through a temporary file in the same folder, read them
    back, inherit the permissions of `inherit_from` (when given) and
    replace the target in one step.

    Returns None on success or a cause word of WRITE_FAILED_REASONS; the
    target is then untouched and no temporary file is left behind."""
    try:
        fd, tmp = tempfile.mkstemp(dir=str(target.parent),
                                   prefix=".sieve-tmp")
    except OSError as exc:
        return _write_failed_cause(exc)
    cause = None
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        with open(tmp, "rb") as fh:
            if fh.read() != data:
                cause = "other"
        if cause is None and inherit_from is not None:
            try:
                os.chmod(tmp, os.stat(inherit_from).st_mode & 0o7777)
            except OSError as exc:
                cause = _write_failed_cause(exc)
        if cause is None:
            os.replace(tmp, target)
    except OSError as exc:
        cause = _write_failed_cause(exc)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    finally:
        if cause is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return cause


def _editor_view(data, text, codec, prefix):
    """The content fields of an editable note: the normalized text, the
    encoding and BOM the decode policy won, the line-break shape and the
    hash of the bytes on disk."""
    return {
        "text": _normalize_text(text),
        "encoding": "cp932" if codec == "cp932" else "utf-8",
        "bom": prefix == 3,
        "newline": _newline_kind(text),
        "sha256": _hash_bytes(data),
    }


def _editor_read_only(relpath, reason):
    """The read-only result of the save family."""
    return {"notes_version": NOTES_VERSION, "path": relpath,
            "result": "read_only", "reason": reason}


def open_note(vault, relpath):
    """Open one note for editing.

    Returns the content fields an editor needs — `text` (the line breaks
    normalized to `\\n`), `encoding` (`utf-8` or `cp932`), `bom`, `newline`
    (`lf`, `crlf` or `none`; a file with mixed line breaks is refused),
    `sha256` (the hash of the bytes on disk) and `mode` (`editable`). A
    note the editor must not save back comes as `mode` `read_only` with a
    `reason` of the closed six-word vocabulary (`symlink`, `outside_vault`,
    `too_large`, `unsupported_encoding`, `mixed_newline`, `unreadable`) and
    without content fields. A path that does not name a file reports the
    error word `input_not_found`. Reading never writes."""
    error = _editor_vault_checks(vault)
    if error is not None:
        return error
    error = _editor_relpath_checks(relpath)
    if error is not None:
        return error
    root = Path(vault)
    reason = _editor_place_gate(root, relpath)
    if reason is not None:
        result = {"notes_version": NOTES_VERSION, "path": relpath,
                  "mode": "read_only", "reason": reason, "text": None,
                  "encoding": None, "bom": None, "newline": None,
                  "sha256": None}
        return result
    target = _editor_target(root, relpath)
    if not target.exists():
        return _editor_error("input_not_found")
    data, reason = _read_note_bytes(target, DEFAULT_MAX_FILE_BYTES)
    if reason is not None:
        result = {"notes_version": NOTES_VERSION, "path": relpath,
                  "mode": "read_only", "reason": reason, "text": None,
                  "encoding": None, "bom": None, "newline": None,
                  "sha256": None}
        return result
    text, codec, prefix, decode_reason = _editor_decode_gate(data)
    if decode_reason is not None:
        result = {"notes_version": NOTES_VERSION, "path": relpath,
                  "mode": "read_only", "reason": decode_reason, "text": None,
                  "encoding": None, "bom": None, "newline": None,
                  "sha256": None}
        if decode_reason == "mixed_newline":
            result["newline"] = "mixed"
        return result
    view = _editor_view(data, text, codec, prefix)
    return {"notes_version": NOTES_VERSION, "path": relpath,
            "mode": "editable", **view}


def _editor_encoding_checks(encoding, bom, newline):
    """The option checks of the save family. Returns an error dict or
    None."""
    if encoding not in EDITOR_ENCODINGS:
        return _editor_error("invalid_option")
    if not isinstance(bom, bool):
        return _editor_error("invalid_option")
    if encoding == "cp932" and bom:
        return _editor_error("invalid_option")
    if newline not in ("lf", "crlf", "none"):
        return _editor_error("invalid_option")
    return None


def _encode_for_save(text, encoding, bom, newline):
    """Encode a text for saving; the text is normalized first, so a buffer
    that still carries CR or CRLF saves as the editor would have typed it.
    A BOM is the three UTF-8 bytes the note was opened with (UTF-8 only).

    Returns (data, None) or (None, (line, column)) of the first character
    the encoding cannot carry (a character outside the codec, or one the
    codec does not carry back unchanged)."""
    body = _normalize_text(text)
    try:
        probe = body.encode(encoding)
    except UnicodeEncodeError as exc:
        return None, _line_column_of(body, exc.start)
    if probe.decode(encoding) != body:
        back = probe.decode(encoding)
        i = 0
        while i < min(len(back), len(body)) and back[i] == body[i]:
            i += 1
        return None, _line_column_of(body, min(i, len(body) - 1))
    if newline == "crlf":
        probe = body.replace("\n", "\r\n").encode(encoding)
    if bom:
        return b"\xef\xbb\xbf" + probe, None
    return probe, None


def save_note(vault, relpath, text, *, expected_sha256, encoding, bom,
              newline, overwrite=False):
    """Save one note back to its place, changing nothing but the text.

    The save refuses (`external_change`, nothing written) unless the bytes
    on disk still carry the `expected_sha256` that `open_note` reported;
    `overwrite=True` skips that check for a change the user confirmed. The
    text is encoded with the `encoding`, `bom` and `newline` the note was
    opened with; a character the codec cannot carry refuses the save
    (`unencodable`, with the line and column of the first one). The bytes
    go through a temporary file in the same folder, are read back, inherit
    the permissions of the note and replace it in one step; every failure
    leaves the note byte-identical and reports `write_failed` with a cause
    (`permission`, `locked`, `no_space` or `other`). A note `open_note`
    calls `read_only` cannot be saved (`read_only`, with the same reason),
    and a note that vanished from the disk is an external change like any
    other.

    Result words: `saved` (with the new `sha256`), `external_change`,
    `unencodable`, `write_failed`, `read_only`."""
    error = _editor_vault_checks(vault)
    if error is not None:
        return error
    error = _editor_relpath_checks(relpath)
    if error is not None:
        return error
    if not isinstance(text, str) or not isinstance(expected_sha256, str):
        return _editor_error("invalid_option")
    error = _editor_encoding_checks(encoding, bom, newline)
    if error is not None:
        return error
    root = Path(vault)
    reason = _editor_place_gate(root, relpath)
    if reason is not None:
        return _editor_read_only(relpath, reason)
    target = _editor_target(root, relpath)
    try:
        stat = target.stat()
    except OSError:
        stat = None
    if stat is None:
        # the note is gone from the disk; that is an external change like
        # any other (with overwrite=True the save recreates it)
        if not overwrite:
            return {"notes_version": NOTES_VERSION, "path": relpath,
                    "result": "external_change"}
    else:
        data, reason = _read_note_bytes(target, DEFAULT_MAX_FILE_BYTES)
        if reason == "too_large":
            return _editor_read_only(relpath, "too_large")
        if reason == "unreadable":
            return _editor_read_only(relpath, "unreadable")
        _text, _codec, _prefix, decode_reason = _editor_decode_gate(data)
        if decode_reason is not None:
            return _editor_read_only(relpath, decode_reason)
        if not overwrite and _hash_bytes(data) != expected_sha256:
            return {"notes_version": NOTES_VERSION, "path": relpath,
                    "result": "external_change"}
    encoded, position = _encode_for_save(text, encoding, bom, newline)
    if position is not None:
        return {"notes_version": NOTES_VERSION, "path": relpath,
                "result": "unencodable", "line": position[0],
                "column": position[1]}
    cause = _editor_write(target, encoded,
                          target if stat is not None else None)
    if cause is not None:
        return {"notes_version": NOTES_VERSION, "path": relpath,
                "result": "write_failed", "cause": cause}
    return {"notes_version": NOTES_VERSION, "path": relpath,
            "result": "saved", "sha256": _hash_bytes(encoded)}


def _note_reserved_char_error(relpath):
    """The reserved-character rule alone: a control character or one of
    the reserved punctuation characters in any segment. The placement
    checks of a new note run it before the inside/outside decision, so a
    name the rules refuse is reported as a name (`invalid_name` /
    `reserved_char`) and not as a shape of the path (`a:b.md` is a name
    with a colon, not a drive path)."""
    for seg in relpath.split("/"):
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in seg):
            return "reserved_char"
        if any(ch in ':*?"<>|\\' for ch in seg):
            return "reserved_char"
    return None


def _note_name_error(relpath):
    """The first name-rule break of a vault-relative note path, or None.

    The rules are the names every system accepts: no empty segment, none of
    the reserved characters, no control character, no Windows reserved name
    (with or without an extension), no trailing dot or space, and no
    segment over 255 UTF-8 bytes."""
    for seg in relpath.split("/"):
        if seg == "":
            return "empty"
        if seg == ".":
            return "reserved_name"
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in seg):
            return "reserved_char"
        if any(ch in ':*?"<>|\\' for ch in seg):
            return "reserved_char"
        if seg.split(".")[0].upper() in _WINDOWS_RESERVED:
            return "reserved_name"
        if seg.endswith(".") or seg.endswith(" "):
            return "trailing_dot_or_space"
        if len(seg.encode("utf-8")) > 255:
            return "too_long"
    return None


def _editor_outside_result(relpath):
    return {"notes_version": NOTES_VERSION, "path": relpath,
            "result": "read_only", "reason": "outside_vault"}


def _editor_new_path_checks(relpath):
    """The path checks of a new note: a non-string path is invalid_option,
    an empty one is the name rule's `empty`."""
    if not isinstance(relpath, str):
        return _editor_error("invalid_option")
    if not relpath:
        return {"notes_version": NOTES_VERSION, "path": relpath,
                "result": "invalid_name", "reason": "empty"}
    return None


def _editor_destination_checks(root, relpath):
    """The placement checks of a new note path: the reserved-character
    rule first (before any judgment of the path's shape), then inside the
    vault (a `..` segment, an absolute path or a drive path is outside),
    the rest of the name rules, and no symbolic link on the parent chain.
    Returns (target, error_result); exactly one is None."""
    word = _note_reserved_char_error(relpath)
    if word is not None:
        return None, {"notes_version": NOTES_VERSION, "path": relpath,
                      "result": "invalid_name", "reason": word}
    if relpath.startswith("/") or \
            (len(relpath) >= 2 and relpath[1] == ":"):
        return None, _editor_outside_result(relpath)
    target = _editor_target(root, relpath)
    vault_root = Path(os.path.normpath(str(root)))
    if target == vault_root or vault_root not in target.parents:
        return None, _editor_outside_result(relpath)
    word = _note_name_error(relpath)
    if word is not None:
        return None, {"notes_version": NOTES_VERSION, "path": relpath,
                      "result": "invalid_name", "reason": word}
    parts = relpath.split("/")
    for i in range(1, len(parts)):
        if root.joinpath(*parts[:i]).is_symlink():
            return None, {"notes_version": NOTES_VERSION, "path": relpath,
                          "result": "read_only", "reason": "symlink"}
    return target, None


def _editor_name_taken(root, target):
    """True when the target name or one that differs only in case is
    already taken in its folder (a case-insensitive file system would
    overwrite it, so no system may create it)."""
    if target.exists() or target.is_symlink():
        return True
    parent = target.parent
    if not parent.is_dir():
        return False
    key = _fold_key(target.name)
    try:
        names = list(os.listdir(parent))
    except OSError:
        return False
    return any(_fold_key(name) == key for name in names)


def _editor_folder_case_taken(root, relpath):
    """True when a parent folder of a new note path differs only in case
    from a folder that already exists on the disk (a case-insensitive file
    system would merge the two, so no system may create them). An exact
    folder is descended into; a chain that does not exist yet has nothing
    to collide with."""
    parts = relpath.split("/")
    current = Path(root)
    for seg in parts[:-1]:
        if not current.is_dir():
            return False
        key = _fold_key(seg)
        try:
            names = os.listdir(current)
        except OSError:
            return False
        if seg in names:
            current = current / seg
            continue
        if any(_fold_key(name) == key and (current / name).is_dir()
               for name in names):
            return True
        return False
    return False


def _editor_mkdir_parents(target, relpath):
    """Create the parent folders of a new note path. Returns an error dict
    or None."""
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"notes_version": NOTES_VERSION, "path": relpath,
                "result": "write_failed", "cause": _write_failed_cause(exc)}
    return None


def _editor_save_result(relpath, result, **extra):
    return {"notes_version": NOTES_VERSION, "path": relpath,
            "result": result, **extra}


def save_note_as(vault, new_relpath, text, *, encoding, bom, newline):
    """Save the text under a new note path. An existing file (or one that
    differs only in case) is never written (`exists`); the portable name
    rules apply (`invalid_name`); the parent folders are created when
    missing. Result words as in `save_note`, plus `exists` and
    `invalid_name`."""
    error = _editor_vault_checks(vault)
    if error is not None:
        return error
    error = _editor_new_path_checks(new_relpath)
    if error is not None:
        return error
    if not isinstance(text, str):
        return _editor_error("invalid_option")
    error = _editor_encoding_checks(encoding, bom, newline)
    if error is not None:
        return error
    root = Path(vault)
    target, placed = _editor_destination_checks(root, new_relpath)
    if placed is not None:
        return placed
    if _editor_folder_case_taken(root, new_relpath):
        return _editor_save_result(new_relpath, "exists")
    if _editor_name_taken(root, target):
        return _editor_save_result(new_relpath, "exists")
    error = _editor_mkdir_parents(target, new_relpath)
    if error is not None:
        return error
    encoded, position = _encode_for_save(text, encoding, bom, newline)
    if position is not None:
        return _editor_save_result(new_relpath, "unencodable",
                                   line=position[0], column=position[1])
    cause = _editor_write(target, encoded, None)
    if cause is not None:
        return _editor_save_result(new_relpath, "write_failed", cause=cause)
    return _editor_save_result(new_relpath, "saved",
                               sha256=_hash_bytes(encoded))


def create_note(vault, relpath, text="", *, newline="lf"):
    """Create a new note. New notes are UTF-8 without a BOM; `newline`
    chooses the line breaks (`lf` or `crlf`; `none` writes the text as it
    stands). The name rules of `save_note_as` apply, an existing name (or
    one that differs only in case) is refused (`exists`), and a path
    outside the vault — a `..` segment, an absolute path, or a parent
    folder that is a symbolic link — is refused (`outside_vault`). The
    parent folders are created when missing."""
    error = _editor_vault_checks(vault)
    if error is not None:
        return error
    error = _editor_new_path_checks(relpath)
    if error is not None:
        return error
    if not isinstance(text, str):
        return _editor_error("invalid_option")
    error = _editor_encoding_checks("utf-8", False, newline)
    if error is not None:
        return error
    root = Path(vault)
    target, placed = _editor_destination_checks(root, relpath)
    if placed is not None:
        return placed
    if _editor_folder_case_taken(root, relpath):
        return _editor_save_result(relpath, "exists")
    if _editor_name_taken(root, target):
        return _editor_save_result(relpath, "exists")
    error = _editor_mkdir_parents(target, relpath)
    if error is not None:
        return error
    encoded, position = _encode_for_save(text, "utf-8", False, newline)
    if position is not None:
        return _editor_save_result(relpath, "unencodable",
                                   line=position[0], column=position[1])
    cause = _editor_write(target, encoded, None)
    if cause is not None:
        return _editor_save_result(relpath, "write_failed", cause=cause)
    return _editor_save_result(relpath, "saved", sha256=_hash_bytes(encoded))


def _recovery_name(vault, relpath):
    """The fixed recovery file name of one note: the hash of the absolute
    vault path and the note path, so the same note always maps to the same
    file and no note name appears in the file name."""
    key = str(Path(vault).resolve()) + "\n" + relpath
    return hashlib.sha256(key.encode("utf-8")).hexdigest() + ".json"


def _recovery_dir_check(recovery_dir, vault):
    """A recovery folder inside the vault would make the engine write into
    the vault by itself; that is refused."""
    inside = Path(os.path.normpath(str(Path(vault).resolve())))
    recovery = Path(os.path.normpath(str(Path(recovery_dir).resolve())))
    if recovery == inside or inside in recovery.parents:
        return {"notes_version": NOTES_VERSION,
                "error": "recovery_inside_vault", "exit_code": 2}
    return None


def write_recovery(recovery_dir, vault, relpath, text, *, base_sha256):
    """Write the recovery file of one note into a folder outside the vault.

    The file carries the note path, the hash the editor opened the note
    with and the text, as JSON with ascending keys (`ensure_ascii` off);
    it is written through a temporary file and replaced in one step, like
    every save. The same note always maps to the same file name. Returns
    the file name, or the closed words for a folder inside the vault
    (`recovery_inside_vault`) or a failed write."""
    error = _recovery_dir_check(recovery_dir, vault)
    if error is not None:
        return error
    error = _editor_relpath_checks(relpath)
    if error is not None:
        return error
    if not isinstance(text, str) or not isinstance(base_sha256, str):
        return _editor_error("invalid_option")
    name = _recovery_name(vault, relpath)
    payload = {"base_sha256": base_sha256, "relpath": relpath, "text": text}
    data = (json.dumps(payload, ensure_ascii=False, sort_keys=True,
                       indent=2) + "\n").encode("utf-8")
    folder = Path(recovery_dir)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"notes_version": NOTES_VERSION, "file": name,
                "result": "write_failed", "cause": _write_failed_cause(exc)}
    cause = _editor_write(folder / name, data, None)
    if cause is not None:
        return {"notes_version": NOTES_VERSION, "file": name,
                "result": "write_failed", "cause": cause}
    return {"notes_version": NOTES_VERSION, "file": name,
            "result": "saved"}


def list_recovery(recovery_dir, vault=None):
    """List the recovery files of a folder by file name.

    Every entry carries the file name, the note path, the base hash and the
    text. With `vault`, an entry of that vault also carries `base_unchanged`
    — whether the original note on disk still carries the base hash (a note
    that moved on, or is gone, reports False) — while entries of other
    vaults report None there. Files that are not recovery files are
    ignored. Nothing is written. With `vault`, a folder inside the vault is
    refused like every recovery call."""
    if vault is not None:
        error = _recovery_dir_check(recovery_dir, vault)
        if error is not None:
            return error
    entries = []
    folder = Path(recovery_dir)
    if folder.is_dir():
        for path in sorted(folder.iterdir(), key=lambda p: p.name):
            if not path.is_file():
                continue
            try:
                payload = json.loads(path.read_bytes().decode("utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            if not isinstance(payload, dict) or \
                    not isinstance(payload.get("relpath"), str) or \
                    not isinstance(payload.get("base_sha256"), str) or \
                    not isinstance(payload.get("text"), str):
                continue
            entry = {"file": path.name,
                     "relpath": payload["relpath"],
                     "base_sha256": payload["base_sha256"],
                     "text": payload["text"],
                     "base_unchanged": None}
            if vault is not None and \
                    path.name == _recovery_name(vault, entry["relpath"]):
                try:
                    original = Path(vault).joinpath(
                        *entry["relpath"].split("/")).read_bytes()
                    entry["base_unchanged"] = \
                        _hash_bytes(original) == entry["base_sha256"]
                except OSError:
                    entry["base_unchanged"] = False
            entries.append(entry)
    return {"notes_version": NOTES_VERSION,
            "recovery_dir": str(recovery_dir), "recovery": entries}


def discard_recovery(recovery_dir, vault, relpath):
    """Discard the recovery file of one note (the editor calls this when
    the note was saved or the user drops the recovery). Returns whether a
    file was removed; a failed removal reports `write_failed` with its
    cause."""
    error = _recovery_dir_check(recovery_dir, vault)
    if error is not None:
        return error
    error = _editor_relpath_checks(relpath)
    if error is not None:
        return error
    name = _recovery_name(vault, relpath)
    path = Path(recovery_dir) / name
    try:
        path.unlink()
    except FileNotFoundError:
        return {"notes_version": NOTES_VERSION, "file": name,
                "discarded": False}
    except OSError as exc:
        return {"notes_version": NOTES_VERSION, "file": name,
                "result": "write_failed", "cause": _write_failed_cause(exc)}
    return {"notes_version": NOTES_VERSION, "file": name,
            "discarded": True}


def should_write_recovery(changes_since_last, idle_seconds, *,
                          change_limit, idle_limit):
    """The pure decision to flush a recovery file: enough changes since the
    last one, or any change and enough idle time. The clock is never read —
    the caller owns both numbers."""
    return (changes_since_last >= change_limit or
            (changes_since_last > 0 and idle_seconds >= idle_limit))


def estimate_tokens(text):
    """The size estimate a display can show while the user types: every
    ASCII code point counts 1 and every other code point counts 6, and the
    sum divided by 4 is rounded up (about 0.25 token per ASCII and 1.5
    tokens per other character). An empty text is 0. The value is a rough
    guide, not a measurement; the wording around it belongs to the display."""
    if not isinstance(text, str):
        return _editor_error("invalid_option")
    total = 0
    for ch in text:
        total += _TOKEN_ASCII_COST if ord(ch) < 128 else _TOKEN_OTHER_COST
    return (total + _TOKEN_DIVISOR - 1) // _TOKEN_DIVISOR


def text_metrics(text, *, encoding="utf-8", bom=False, newline="lf"):
    """Measure the body an editor keeps in its buffer, in integers only.

    The counts are pure data for a display to word as it likes — no
    wording around them, no rounding beyond the token estimate, no clock
    and no screen:

    - `chars` counts the code points of the text without the line-break
      characters (`\\n` and `\\r`).
    - `lines` is 0 for an empty text; otherwise the number of `\\n` plus
      one, minus one when the text ends with a line break (`"a\\n"` is 1,
      `"a\\nb"` is 2, `"\\n"` is 1). A lone `\\r` is not a line break
      here — exactly what a buffer shows.
    - `bytes` is what a save of this text would write with the given
      `encoding`, `bom` and `newline` (the same encoding path as
      `save_note`, so the BOM and CRLF line breaks count), or `None` when
      a character cannot be encoded — the same criterion as
      `unencodable`.
    - `tokens` is the value of `estimate_tokens(text)`.

    The return value is a dict with exactly these four keys. A misuse — a
    non-string text, an unknown `encoding`, a non-bool `bom`, `cp932`
    with a BOM, or `newline` outside `lf` / `crlf` / `none` — is the
    existing word `invalid_option`."""
    if not isinstance(text, str):
        return _editor_error("invalid_option")
    error = _editor_encoding_checks(encoding, bom, newline)
    if error is not None:
        return error
    data, _position = _encode_for_save(text, encoding, bom, newline)
    return {
        "chars": len(text) - text.count("\n") - text.count("\r"),
        "lines": 0 if not text else text.count("\n") + 1 - (
            1 if text.endswith("\n") else 0),
        "bytes": None if data is None else len(data),
        "tokens": estimate_tokens(text),
    }


def _parse_note_text(text):
    """Parse one decoded, normalized note body into the per-note view every
    observer shares: lines, headings, block IDs, links and the per-note
    counters. The extraction of the loop body of `_observe_notes`; the
    incremental observation reuses it, so a buffer resolves exactly like
    the file it stands for."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    dialect = detect_dialect(text)
    if dialect == "outline":
        nodes, _ = _parse_outline(text)
        flat = _flatten_outline(nodes)
        headings = []
        for node, _parent in flat:
            if node["type"] == "heading":
                m = _HEADING_RE.match(node.get("heading_text") or "")
                if m:
                    headings.append(m.group(2))
        node_view = [node for node, _parent in flat]
    else:
        nodes, _ = _parse_document(text)
        headings = _heading_texts(nodes)
        node_view = nodes
    protected = set()
    table_lines = set()
    math_blocks_count = 0
    for node in node_view:
        if node["type"] == "table":
            table_lines.update(range(node["start"], node["end"] + 1))
        if node["type"] == "math" or node.get("math_display"):
            math_blocks_count += 1
            protected.update(range(node["start"], node["end"] + 1))
    links, inline_comments, block_ids, math_inline = _scan_lines(
        lines, protected, table_lines)
    folded = 0
    for node in node_view:
        if node["type"] == "callout" and node.get("folded"):
            folded += 1
        if node["type"] == "properties" and \
                node.get("prop_key", "").casefold() == "collapsed":
            folded += 1
    comments = inline_comments
    for node in node_view:
        if node["type"] == "comment":
            comments += 1
    return {"lines": lines, "headings": headings, "block_ids": block_ids,
            "links": links, "collapsed": folded, "comments": comments,
            "math_blocks": math_blocks_count, "math_inline": math_inline}


class VaultIndex:
    """The one-pass index behind the incremental observation.

    Built once from the vault (the same walk, the same reading and the same
    exclusion rules as `index`), it answers the questions of an editor for
    one note without reading the other notes again: `resolve_note` resolves
    one buffer against the index, `update_note` folds a saved note into the
    index, `backlinks` reports the backlinks of the stored view and
    `rebuild` starts over from the disk. Nothing here writes a file."""

    def __init__(self, root, *, include_hidden_dirs=False,
                 max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                 max_files=DEFAULT_MAX_FILES):
        self._root = Path(root)
        self._include_hidden_dirs = include_hidden_dirs
        self._max_file_bytes = max_file_bytes
        self._max_files = max_files
        self._vault = _VaultIndex()
        self._skipped = {}
        self._load()

    def _load(self):
        files, excluded_dirs, _symlinks, _rels = _walk_vault(
            self._root, self._include_hidden_dirs)
        self._excluded_dirs = excluded_dirs
        if len(files) > self._max_files:
            files = files[:self._max_files]
        vault = self._vault
        vault.notes = []
        vault.attachments = []
        for rel in files:
            if rel.lower().endswith(".md"):
                vault.notes.append({"rel": rel})
            else:
                vault.attachments.append({"rel": rel})
        self._skipped = _observe_notes(self._root, vault,
                                       self._max_file_bytes)
        for note in vault.notes:
            if "links" in note:
                note["_link_keys"] = [
                    _link_lookup_key(lt, raw, note["rel"])
                    for _ln, lt, raw in note["links"]]

    def _parse_buffer(self, relpath, text):
        norm = _normalize_text(text)
        note = {"rel": relpath, **_parse_note_text(norm)}
        note["_link_keys"] = [_link_lookup_key(lt, raw, relpath)
                              for _ln, lt, raw in note["links"]]
        return note

    def _swap_note(self, note):
        """Put one note's parsed view into the index in place and return
        the callable that restores the stored view."""
        vault = self._vault
        slot = None
        for i, stored in enumerate(vault.notes):
            if stored["rel"] == note["rel"]:
                slot = i
                break
        stored_note = vault.notes[slot] if slot is not None else None
        if slot is None:
            vault.notes.append(note)
        else:
            vault.notes[slot] = note
        old_block_ids = vault.block_ids
        vault.block_ids = {}
        for stored in vault.notes:
            for bid in stored.get("block_ids", set()):
                vault.block_ids.setdefault(bid, []).append(stored["rel"])

        def restore():
            if slot is None:
                vault.notes.remove(note)
            else:
                vault.notes[slot] = stored_note
            vault.block_ids = old_block_ids
        return restore

    def _resolve_rows(self, note):
        """The outgoing links of one note, resolved against the index: the
        state counts, the per-type counts and the broken rows in the order
        and the shape of `index --explain`."""
        counts = {state: 0 for state in LINK_STATES}
        by_type = {lt: 0 for lt in LINK_TYPES}
        rows = []
        for line_no, link_type, raw_target in note["links"]:
            state, _target, reason, candidates = _resolve_detailed(
                link_type, raw_target, note["rel"], self._vault)
            counts[state] += 1
            by_type[link_type] += 1
            if state == "resolved":
                continue
            name = raw_target.split("|", 1)[0].strip()
            row = {"note": note["rel"], "line": line_no,
                   "link_type": link_type, "state": state}
            if name:
                row["name"] = name
            row["reason"] = reason
            if candidates:
                row["candidates"] = list(candidates)
            rows.append(row)
        rows.sort(key=lambda r: (r["line"], r["link_type"], r["state"],
                                 r.get("name", "")))
        return counts, by_type, rows

    def _count_backlinks(self, relpath, block_ids):
        """The backlinks of one note, resolved against the index as it
        stands. A link can only resolve to the note when its lookup key
        matches one of the note's keys (the folded path, a suffix of it at
        a component boundary, or a block ID), so only those stored links
        are resolved — the result is exact while the cost stays with the
        contributors. Self links are excluded."""
        keys = _note_lookup_keys(relpath, block_ids)
        total = 0
        for stored in self._vault.notes:
            if stored["rel"] == relpath:
                continue
            links = stored.get("links")
            if not links:
                continue
            for link, key in zip(links, stored.get("_link_keys", [])):
                if key is None or key not in keys:
                    continue
                state, target = _resolve_one(link[1], link[2],
                                             stored["rel"], self._vault)
                if state == "resolved" and target == relpath:
                    total += 1
        return total

    def _note_row(self, relpath, note, counts, by_type, rows, backlinks):
        return {
            "notes_version": NOTES_VERSION,
            "path": relpath,
            "links": counts,
            "links_by_type": by_type,
            "backlinks": backlinks,
            "collapsed_blocks": note["collapsed"],
            "comments": note["comments"],
            "math_blocks": note["math_blocks"],
            "math_inline": note["math_inline"],
            "broken_links": rows,
        }

    def resolve_note(self, relpath, text):
        """Resolve one buffer against the index and return the row
        `index --explain` prints for a note with exactly this content: the
        state and per-type counts, the backlinks, the per-note counters and
        one `broken_links` row per link that is not resolved (the same
        words, reasons and candidates). No other note is read again; the
        stored view is put back before the call returns. Nothing is
        written."""
        error = _editor_relpath_checks(relpath)
        if error is not None:
            return error
        if not isinstance(text, str):
            return _editor_error("invalid_option")
        note = self._parse_buffer(relpath, text)
        restore = self._swap_note(note)
        try:
            counts, by_type, rows = self._resolve_rows(note)
            backlinks = self._count_backlinks(relpath, note["block_ids"])
        finally:
            restore()
        return self._note_row(relpath, note, counts, by_type, rows,
                              backlinks)

    def update_note(self, relpath, text):
        """Fold a saved note into the index (the editor calls this after
        every save): the headings, block IDs, links and per-note counters
        of the note take the saved content, and every other note stays as
        it is. A path the index does not know yet joins it. Returns the row
        `resolve_note` returns for the same text."""
        error = _editor_relpath_checks(relpath)
        if error is not None:
            return error
        if not isinstance(text, str):
            return _editor_error("invalid_option")
        note = self._parse_buffer(relpath, text)
        vault = self._vault
        slot = None
        for i, stored in enumerate(vault.notes):
            if stored["rel"] == relpath:
                slot = i
                break
        if slot is None:
            vault.notes.append(note)
        else:
            vault.notes[slot] = note
        vault.block_ids = {}
        for stored in vault.notes:
            for bid in stored.get("block_ids", set()):
                vault.block_ids.setdefault(bid, []).append(stored["rel"])
        return self.resolve_note(relpath, text)

    def backlinks(self, relpath):
        """The backlinks of one note as the stored view of the whole vault
        stands (the saved contents; a save updates them through
        `update_note`, a change outside the editor through `rebuild`)."""
        error = _editor_relpath_checks(relpath)
        if error is not None:
            return error
        stored = None
        for note in self._vault.notes:
            if note["rel"] == relpath:
                stored = note
                break
        block_ids = stored["block_ids"] if stored is not None and \
            "block_ids" in stored else set()
        return self._count_backlinks(relpath, block_ids)

    def rebuild(self):
        """Read the vault again and rebuild every stored view (the same one
        pass as a fresh build). Nothing is written."""
        self._load()

    def note_paths(self):
        """The vault-relative paths of the notes the observation read, in
        ascending order. The walk, the exclusion rules and the skip rules
        are the ones `index` uses, so a note the walk listed but the
        observation could not read (too large, unreadable, unsupported
        encoding) stays out — the same notes the rows of `index` report.
        A note that joins through `update_note` is listed from then on."""
        return sorted(note["rel"] for note in self._vault.notes
                      if "links" in note)

    def attachment_paths(self):
        """The vault-relative paths of the files the observation counts as
        attachments, in ascending order. Attachments are never read; the
        same walk found them, so the exclusion rules are the ones `index`
        uses."""
        return sorted(att["rel"] for att in self._vault.attachments)


def build_vault_index(vault, *, include_hidden_dirs=False,
                      max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                      max_files=DEFAULT_MAX_FILES):
    """Build the one-pass index the editor questions (`VaultIndex`).

    The same walk, the same reading, the same exclusion and skip rules and
    the same per-note parse as `index` — one pass over the vault, nothing
    written. Returns the `VaultIndex`, or the closed error dict of the
    entry checks (`input_not_found`, `not_a_directory`,
    `invalid_option`)."""
    error = _editor_vault_checks(vault)
    if error is not None:
        return error
    for value in (max_file_bytes, max_files):
        if not isinstance(value, int) or isinstance(value, bool) or \
                value < 0:
            return _editor_error("invalid_option")
    return VaultIndex(vault, include_hidden_dirs=include_hidden_dirs,
                      max_file_bytes=max_file_bytes,
                      max_files=max_files)


# ---------------------------------------------------------------- output and CLI


# ---- 0.10.0: the HTML export (render_html_body and export_html)
#
# `render_html_body(text)` is a pure function: a note body becomes an HTML
# fragment (no `<html>`/`<head>`/`<body>`). `export_html(vault, note, out_dir,
# ...)` writes a self-contained HTML file (a fixed minimal style, no scripts,
# no external resources, no timestamps) and returns the path or an error word.
# The original `.md` file is never touched.

_HTML_STYLE = (
    "body{font-family:system-ui,sans-serif;max-width:720px;margin:24px auto;"
    "padding:0 16px;line-height:1.6;color:#222}"
    "pre{background:#f6f6f6;padding:8px;overflow:auto;border-radius:4px}"
    "code{font-family:ui-monospace,monospace}"
    "pre code{background:none;padding:0}"
    "table{border-collapse:collapse;margin:12px 0}"
    "th,td{border:1px solid #ddd;padding:4px 8px;text-align:left}"
    "blockquote{border-left:4px solid #ccc;margin:12px 0;padding:0 12px;"
    "color:#666}"
    ".callout{border-left:4px solid #69c;padding:8px 12px;margin:12px 0;"
    "background:#eef5fc;border-radius:4px}"
    ".callout-title{font-weight:bold;margin:0 0 4px 0}"
    ".task{padding-left:0}"
    "hr{border:none;border-top:1px solid #ddd;margin:16px 0}"
)


def _html_escape(text, *, with_quote=False):
    """Escape the HTML special characters of a text.

    Only `&`, `<` and `>` are escaped by default; ``"`` is escaped too when
    `with_quote` is set (for attribute values and code blocks).
    """
    out = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if with_quote:
        out = out.replace('"', "&quot;")
    return out


def _is_href_allowed(url):
    """Whether a markdown link URL may appear in an ``href`` attribute.

    The allowed forms are ``http://``, ``https://``, ``mailto:``, a leading
    ``#`` fragment, and a relative path. Any other URL scheme is refused
    (the link text is emitted as plain text instead).
    """
    if url.startswith(("http://", "https://", "mailto:", "#")):
        return True
    if _SCHEME_RE.match(url):
        return False
    return True


def _is_image_src_allowed(url):
    """Whether a markdown image URL may appear in an ``src`` attribute.

    Only relative paths without a URL scheme, without a leading ``/`` and
    without ``..`` are accepted. Every other form (absolute path, parent
    traversal, ``http://``, ``https://``, ``mailto:``, ``javascript:``,
    ...) is refused — the alt text is emitted as plain text instead.
    """
    if _SCHEME_RE.match(url):
        return False
    if url.startswith("/"):
        return False
    if ".." in url:
        return False
    return True


class _HtmlInlineCtx:
    """Context for vault-aware inline HTML rendering (export_vault).

    When passed to ``_html_inline`` (and the block renderers that call it),
    wikilinks and embeds are resolved against the vault and rewritten to
    interlinked HTML; markdown links to selected notes get ``.md`` →
    ``link_ext`` (``.html`` by default). The context accumulates link and
    embed state counts across every page that shares it. The ``source_rel``
    attribute is set per page before the body is rendered. With ``aliases``,
    broken name-only links fall back to the frontmatter ``aliases`` values
    (see ``_resolve_detailed``). With ``embeds='expand'``, a note embed that
    fills a whole paragraph (or sits where a div is allowed) is inlined as
    ``<div class="embed-note">``; ``note_text`` carries the body text the
    expansion reads, ``embed_depth`` and ``embed_chain`` bound the
    recursion, ``embed_counter`` and ``embed_id_prefix`` give the heading
    ids of an expanded body their ``embed-N-`` prefix.
    """
    __slots__ = ("vault", "selection", "heading_ids", "image_exts",
                 "source_rel", "link_counts", "embed_counts", "aliases",
                 "link_ext", "embeds", "note_text", "embed_depth",
                 "embed_chain", "embed_expand_counts", "skip_attachments",
                 "attachments_skipped", "embed_counter", "embed_id_prefix",
                 "block_anchors", "block_markers", "highlight_lang",
                 "highlight_stats", "diagrams", "diagram_lang",
                 "diagram_seq")

    def __init__(self, vault, selection, heading_ids, image_exts,
                 aliases=False, link_ext=".html", embeds="keep",
                 note_text=None, skip_attachments=False):
        self.vault = vault
        self.selection = selection
        self.heading_ids = heading_ids
        self.image_exts = image_exts
        self.aliases = aliases
        self.link_ext = link_ext
        self.embeds = embeds
        self.note_text = note_text or {}
        self.embed_depth = 0
        self.embed_chain = []
        self.embed_counter = 0
        self.embed_id_prefix = ""
        self.skip_attachments = skip_attachments
        self.attachments_skipped = 0
        self.source_rel = None
        # 0.20.0: the `blk-` anchors the selected pages carry (page rel
        # -> the ID set) and the markers of the body being rendered
        # (line number -> ID); both fill from the export entry points
        self.block_anchors = {}
        self.block_markers = {}
        # 0.21.0: the highlight mode and the counter dict the exports
        # pass; the expanded embeds read them through the recursion
        self.highlight_lang = None
        self.highlight_stats = None
        # 0.28.0: the `--diagrams` switch of the exports (the mermaid
        # fences render to the inline SVG) and the word language
        self.diagrams = False
        self.diagram_lang = "ja"
        # 0.29.0: the per-document diagram count (the marker ids of the
        # figures stay unique inside one document: arrow-1, arrow-2, ...)
        self.diagram_seq = 0
        self.link_counts = {s: 0 for s in EXPORT_SITE_LINK_STATES}
        self.embed_counts = {s: 0 for s in EXPORT_SITE_EMBED_STATES}
        self.embed_expand_counts = {
            s: 0 for s in EXPORT_SITE_EMBED_EXPAND_STATES}


def _relative_html_path(source_rel, target_rel, ext=".html"):
    """The relative path from a source note to a target note, with the
    target's ``.md`` suffix replaced by ``ext``."""
    source_folder = source_rel.rsplit("/", 1)[0] if "/" in source_rel else "."
    target_path = target_rel
    if target_path.lower().endswith(".md"):
        target_path = target_path[:-3]
    target_path = target_path + ext
    return posixpath.relpath(target_path, source_folder)


def _relative_attachment_path(source_rel, att_rel):
    """The relative path from a source note to an attachment file."""
    source_folder = source_rel.rsplit("/", 1)[0] if "/" in source_rel else "."
    return posixpath.relpath(att_rel, source_folder)


def _resolve_attachment_rel(raw_target, source_rel, vault):
    """Resolve an embed target to an attachment rel, or None.

    Mirrors the attachment branch of ``_resolve_detailed`` but returns the
    rel of the single matched attachment (or None for no match, an
    ambiguous match, or a non-attachment target).
    """
    kind, path_part, _fragment = _classify_link_target(raw_target)
    if kind != "attach":
        return None
    path_part = _normalize_link_path(path_part, source_rel)
    if _SCHEME_RE.match(path_part):
        return None
    source_folder = source_rel.rsplit("/", 1)[0] if "/" in source_rel else ""
    segs = _path_segments(path_part)
    if path_part.startswith(("./", "../")) or path_part in (".", ".."):
        segs = _resolve_segments(segs, _path_segments(source_folder))
        joined = "/".join(segs)
    else:
        joined = "/".join(segs)
    if "/" in joined:
        hits = vault.resolve_attachment_target(joined)
    else:
        hits = vault.resolve_attachment_basename(joined)
    if len(hits) == 1:
        return hits[0]["rel"]
    return None


def _wikilink_display_text(content):
    """The display text of one wikilink without a written alias.

    A heading link displays `note > heading` (each `#` reads as the
    separator), a same-note heading link drops the leading separator,
    and a block reference displays `note > ^id` (the written alias
    wins before this helper runs; a same-note block reference drops
    the leading separator and displays `^id`)."""
    if "#" not in content:
        return content
    note_part, _sep, fragment = content.partition("#")
    if fragment == "":
        return content
    if fragment.startswith("^"):
        if note_part == "":
            return fragment
        return note_part + " > " + fragment
    if note_part == "":
        return fragment.replace("#", " > ")
    return note_part + " > " + fragment.replace("#", " > ")


def _wikilink_display_html(display):
    """The display text of one wikilink as HTML: the escaped text whose
    `==…==` pairs render as `<mark>` (the highlight the help
    documents describe).  The other inline forms stay as written
    text."""
    out = []
    pos = 0
    while True:
        start = display.find("==", pos)
        if start == -1:
            break
        end = display.find("==", start + 2)
        if end == -1:
            break
        inner = display[start + 2:end]
        if not inner:
            pos = end + 1
            continue
        out.append(_html_escape(display[pos:start]))
        out.append("<mark>%s</mark>" % _html_escape(inner))
        pos = end + 2
    out.append(_html_escape(display[pos:]))
    return "".join(out)


def _render_wikilink_export(content, ctx):
    """Render one wikilink content (between ``[[`` and ``]]``) for export."""
    if "|" in content:
        target_part, display = content.split("|", 1)
    else:
        target_part = content
        display = _wikilink_display_text(content)
    # 0.19.0: the display text is body text - an inline `%%…%%` pair in
    # it renders away, the resolution target stays the written one
    display = _PERCENT_PAIR_RE.sub("", display)
    state, target_rel, _reason, _cands = _resolve_detailed(
        "wikilink", target_part, ctx.source_rel, ctx.vault,
        aliases=ctx.aliases)
    _kind, path_part, fragment = _classify_link_target(target_part)
    is_self_fragment = (path_part.strip() == "" and fragment != "")
    is_block_ref = fragment.startswith("^")
    if _kind == "attach" and state == "resolved":
        # 0.26.2: a link to an attachment rides the copied file in the
        # other styles (the fragment keeps riding the href, as the
        # embed form does); the epub renders every attachment link as
        # the unresolved display below (the form 0.25.0 rendered, an
        # image included - the embeds of the images keep riding the
        # copied files)
        att_rel = _resolve_attachment_rel(path_part, ctx.source_rel,
                                          ctx.vault)
        if att_rel is not None and not ctx.skip_attachments:
            href_rel = _relative_attachment_path(ctx.source_rel, att_rel)
            href = _url_encode_href(href_rel + "#" + fragment) \
                if fragment else _url_encode_path(href_rel)
            ctx.link_counts["resolved"] += 1
            return '<a class="wikilink" href="%s">%s</a>' % (
                _html_escape(href, with_quote=True),
                _wikilink_display_html(display))
    if state == "resolved" and target_rel in ctx.selection:
        if is_self_fragment:
            if is_block_ref:
                # 0.20.0: the block anchor this page carries
                bid = fragment[1:]
                if bid in ctx.block_anchors.get(ctx.source_rel, ()):
                    href = "#blk-" + bid
                else:
                    href = "#"
            else:
                hid = ctx.heading_ids.get(target_rel, {}).get(
                    _fold_key(fragment), "")
                href = "#" + hid if hid else "#"
        else:
            rel = _url_encode_path(_relative_html_path(
                ctx.source_rel, target_rel, ctx.link_ext))
            if fragment and not is_block_ref:
                # 0.26.0: a nested heading fragment anchors the last
                # heading of the chain (`note#大#小` anchors 小)
                last_heading = fragment.rsplit("#", 1)[-1]
                hid = ctx.heading_ids.get(target_rel, {}).get(
                    _fold_key(last_heading), "")
                href = rel + "#" + hid if hid else rel
            elif is_block_ref:
                # 0.20.0: the anchor the target page carries (the
                # first occurrence of the ID; a marker the export
                # keeps as text points no anchor, as before)
                bid = fragment[1:]
                if bid in ctx.block_anchors.get(target_rel, ()):
                    href = rel + "#blk-" + bid
                else:
                    href = rel
            else:
                href = rel
        ctx.link_counts["resolved"] += 1
        return '<a class="wikilink" href="%s">%s</a>' % (
            _html_escape(href, with_quote=True),
            _wikilink_display_html(display))
    if state == "resolved" and target_rel not in ctx.selection:
        ctx.link_counts["outside"] += 1
        return '<span class="wikilink" data-state="outside">%s</span>' % \
            _wikilink_display_html(display)
    if state == "ambiguous":
        ctx.link_counts["ambiguous"] += 1
        return '<span class="wikilink" data-state="ambiguous">%s</span>' % \
            _wikilink_display_html(display)
    if state == "fragment_missing":
        ctx.link_counts["fragment_missing"] += 1
        return '<span class="wikilink" data-state="fragment_missing">%s</span>' \
            % _wikilink_display_html(display)
    ctx.link_counts["broken"] += 1
    return '<span class="wikilink" data-state="broken">%s</span>' % \
        _wikilink_display_html(display)


def _parse_image_dim(text):
    """Parse a dimension string like '300' or '300x200'.

    Returns (width,) or (width, height), or None if not a dimension.
    Numbers must be 1-4 digits, greater than 0.
    """
    text = text.strip()
    if "x" in text:
        parts = text.split("x", 1)
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            w, h = int(parts[0]), int(parts[1])
            if 0 < w < 10000 and 0 < h < 10000:
                return (str(w), str(h))
        return None
    if text.isdigit():
        w = int(text)
        if 0 < w < 10000:
            return (str(w),)
    return None


def _render_embed_export(name, ctx, math="raw", math_stats=None,
                         allow_div=True):
    """Render one embed content (between ``![[`` and ``]]``) for export.

    With ``ctx.embeds == 'expand'``, a note embed (``![[note]]``,
    ``![[note#heading]]``, ``![[note#^block]]``, with or without a
    ``|`` alias, which the expansion drops) whose expansion is allowed
    at this position is inlined as ``<div class="embed-note">``; a
    cycle, a depth beyond ``_EMBED_EXPAND_DEPTH`` and a missing
    fragment keep the ``<span class="embed">`` form and are counted in
    ``ctx.embed_expand_counts``. With ``ctx.skip_attachments``, embeds of
    attachments outside ``ctx.image_exts`` keep the span form and are
    counted in ``ctx.attachments_skipped``.
    """
    if ".." in name:
        ctx.embed_counts["unresolved"] += 1
        return '<span class="embed" data-state="unresolved">%s</span>' % \
            _html_escape(name)
    kind, _path_part, fragment = _classify_link_target(name)
    if kind == "note":
        if ctx.embeds == "expand":
            expanded = _expand_note_embed(name, ctx, math, math_stats,
                                          allow_div)
            if expanded is not None:
                return expanded
        return '<span class="embed">%s</span>' % _html_escape(
            _PERCENT_PAIR_RE.sub("", name))
    att_rel = _resolve_attachment_rel(name, ctx.source_rel, ctx.vault)
    if att_rel is None and "#" not in name and "|" in name:
        # 0.24.0: a `|digits` / `|digitsxdigits` suffix of an image embed
        # is a size, not part of the path - the path before the `|`
        # resolves (a suffix that is not a size keeps the 0.23.0 form,
        # and so does a target that does not resolve to an image)
        path_part, _sep, suffix = name.rpartition("|")
        if path_part and suffix.strip() and \
                _parse_image_dim(suffix) is not None:
            retry_rel = _resolve_attachment_rel(path_part, ctx.source_rel,
                                                ctx.vault)
            if retry_rel is not None:
                ext = retry_rel.rsplit(".", 1)[-1].lower() \
                    if "." in retry_rel else ""
                if ext in ctx.image_exts:
                    att_rel = retry_rel
    if att_rel is None:
        ctx.embed_counts["unresolved"] += 1
        return '<span class="embed" data-state="unresolved">%s</span>' % \
            _html_escape(_PERCENT_PAIR_RE.sub("", name))
    ext = att_rel.rsplit(".", 1)[-1].lower() if "." in att_rel else ""
    if ext in ctx.image_exts:
        src_name = name.split("#", 1)[0]
        src_rel = _relative_attachment_path(ctx.source_rel, att_rel)
        ctx.embed_counts["attached"] += 1
        # Parse |suffix for width/height/alt
        alt_text = att_rel.rsplit("/", 1)[-1]  # filename only
        width = height = None
        if "|" in src_name:
            parts = src_name.split("|")
            path_part = parts[0]
            src_name = path_part
            for part in parts[1:]:
                dim = _parse_image_dim(part)
                if dim is not None:
                    if len(dim) == 2:
                        width, height = dim
                    else:
                        width = dim[0]
                else:
                    alt_text = part
        # 0.19.0: the alt text is body text - an inline pair renders away
        alt_text = _PERCENT_PAIR_RE.sub("", alt_text)
        attrs = '<img src="%s" alt="%s"' % (
            _html_escape(_url_encode_path(src_rel), with_quote=True),
            _html_escape(alt_text, with_quote=True))
        if width:
            attrs += ' width="%s"' % _html_escape(width, with_quote=True)
        if height:
            attrs += ' height="%s"' % _html_escape(height, with_quote=True)
        return attrs + ">"
    href_rel = _relative_attachment_path(ctx.source_rel, att_rel)
    href = _url_encode_href(href_rel + "#" + fragment) if fragment \
        else _url_encode_path(href_rel)
    if ctx.skip_attachments:
        ctx.attachments_skipped += 1
        return '<span class="embed">%s</span>' % _html_escape(
            _PERCENT_PAIR_RE.sub("", name))
    ctx.embed_counts["attached"] += 1
    # a PDF embed renders the viewer element, an audio or video embed
    # renders the player element (the book keeps the span form, the
    # attachments it does not carry never ride a player)
    if ext == "pdf":
        return '<embed type="application/pdf" src="%s">' % _html_escape(
            href, with_quote=True)
    if ext in _EMBED_AUDIO_EXTS:
        return '<audio controls src="%s"></audio>' % _html_escape(
            href, with_quote=True)
    if ext in _EMBED_VIDEO_EXTS:
        return '<video controls src="%s"></video>' % _html_escape(
            href, with_quote=True)
    return '<a class="embed" href="%s">%s</a>' % (
        _html_escape(href, with_quote=True),
        _html_escape(_PERCENT_PAIR_RE.sub("", name)))


def _expand_note_embed(name, ctx, math, math_stats, allow_div):
    """The ``<div class="embed-note">`` form of one note embed, or None.

    The target is resolved like a wikilink (with ``aliases``). A missing
    heading or block ID counts as ``fragment_missing``; a target that is
    already being expanded (the page itself included) counts as
    ``cycle``; an expansion that would nest deeper than
    ``_EMBED_EXPAND_DEPTH`` counts as ``depth_limit``. A successful
    expansion takes the next ``embed-N-`` number of the page (the parent
    before its children) and the heading ids of its body carry that
    prefix. Every other note embed that cannot expand here returns None
    and keeps the ``<span class="embed">`` form without a count.
    """
    if not allow_div:
        return None
    state, target_rel, _reason, _cands = _resolve_detailed(
        "wikilink", name, ctx.source_rel, ctx.vault, aliases=ctx.aliases)
    if state == "fragment_missing":
        ctx.embed_expand_counts["fragment_missing"] += 1
        return None
    if state != "resolved" or target_rel is None:
        return None
    text = ctx.note_text.get(target_rel)
    if text is None:
        return None
    if target_rel in ctx.embed_chain:
        ctx.embed_expand_counts["cycle"] += 1
        return None
    if ctx.embed_depth + 1 > _EMBED_EXPAND_DEPTH:
        ctx.embed_expand_counts["depth_limit"] += 1
        return None
    body = _embed_body_text(text, name)
    if body is None:
        return None
    # 0.20.0: the markers of the fragment carry away with the same
    # rules and their anchors ride the embed-N- prefix of this
    # expansion (the block fragment already lost its own marker when
    # the block lines were cut)
    body, markers, _anchors = _block_marker_strip(body)
    ctx.embed_expand_counts["expanded"] += 1
    ctx.embed_chain.append(target_rel)
    ctx.embed_depth += 1
    ctx.embed_counter += 1
    outer_prefix = ctx.embed_id_prefix
    ctx.embed_id_prefix = "embed-%d-" % ctx.embed_counter
    outer_markers = ctx.block_markers
    ctx.block_markers = markers
    try:
        inner = render_html_body(body, ctx=ctx, math=math,
                                 math_stats=math_stats,
                                 highlight=ctx.highlight_lang,
                                 highlight_stats=ctx.highlight_stats)
    finally:
        ctx.embed_depth -= 1
        ctx.embed_chain.pop()
        ctx.embed_id_prefix = outer_prefix
        ctx.block_markers = outer_markers
    if inner.endswith("\n"):
        inner = inner[:-1]
    return '<div class="embed-note">%s</div>' % inner


def _embed_body_text(text, target):
    """The body text one note embed expands to: the whole body, or the
    section of one heading, or the block of one block ID. None when the
    fragment names nothing readable."""
    _kind, _path_part, fragment = _classify_link_target(target)
    if not fragment:
        return text
    lines = text.split("\n")
    if fragment.startswith("^"):
        return _embed_block_lines(lines, fragment[1:])
    return _embed_section_lines(lines, fragment)


def _embed_section_lines(lines, fragment):
    """The lines of one heading's section: the heading itself and every
    node before the next heading of the same or a higher level."""
    nodes, _ = _parse_document("\n".join(lines))
    key = _fold_key(fragment)
    start_node = None
    level = None
    for node in nodes:
        if node["type"] != "heading":
            continue
        m = _HEADING_RE.match(node["lines"][0])
        if not m:
            continue
        if _fold_key(m.group(2).strip()) == key:
            start_node = node
            level = len(m.group(1))
            break
    if start_node is None:
        return None
    end_line = len(lines)
    for node in nodes:
        if node["start"] <= start_node["start"]:
            continue
        if node["type"] != "heading":
            continue
        m = _HEADING_RE.match(node["lines"][0])
        if m and len(m.group(1)) <= level:
            end_line = node["start"] - 1
            break
    return "\n".join(lines[start_node["start"] - 1:end_line])


def _embed_block_lines(lines, block_id):
    """The lines of the block one block ID is attached to (the ``^id``
    marker itself is stripped from the line it ends)."""
    line_no = None
    for i, line in enumerate(lines):
        m = _BLOCK_ID_TAIL_RE.search(line)
        if m and m.group(1) == block_id:
            line_no = i + 1
            break
    if line_no is None:
        return None
    nodes, _ = _parse_document("\n".join(lines))
    for node in nodes:
        if node["start"] <= line_no <= node["end"]:
            out = list(lines[node["start"] - 1:node["end"]])
            idx = line_no - node["start"]
            m = _BLOCK_ID_TAIL_RE.search(out[idx])
            if m:
                out[idx] = out[idx][:m.start()].rstrip()
            return "\n".join(out)
    return lines[line_no - 1]


# 0.20.0: the automatic links.  The angle form carries http, https and
# mailto only (every other scheme keeps the escaped text); the bare
# form rides http and https in the prose and stops at `<`, `>`, `"`,
# a whitespace or a non-ASCII character (every code point above DEL,
# so a CJK sentence mark ends the URL too), with the closing sentence
# punctuation left outside the URL.
_AUTOLINK_ANGLE_RE = re.compile(
    r"<((?:https?://|mailto:)[^\x00-\x20\x7f-\U0010ffff<>\"]+)>")
_AUTOLINK_BARE_RE = re.compile(
    r"https?://[^\x00-\x20\x7f-\U0010ffff<>\"]+")


def _blk_anchor_id(bid, ctx):
    """The `blk-ID` anchor value of one block marker (the `embed-N-`
    prefix rides in an expanded body, the same way the heading ids do)."""
    if ctx is not None and ctx.embed_id_prefix:
        return ctx.embed_id_prefix + "blk-" + bid
    return "blk-" + bid


def _html_inline(text, ctx=None, math="raw", math_stats=None,
                 allow_div=True, in_link=False):
    """Render the inline markdown of one line as HTML.

    When ``ctx`` (a ``_HtmlInlineCtx``) is provided, wikilinks and embeds
    are resolved against the vault and rewritten; markdown links to
    selected notes get ``.md`` → ``ctx.link_ext``. When ``ctx`` is None
    (the default), wikilinks and embeds become plain spans and markdown
    links follow the ``_is_href_allowed`` rule — the same behavior as
    before. ``allow_div`` is False inside ``<p>`` and heading elements,
    where an expanded embed keeps the span form. ``in_link`` is True for
    the display text of a markdown link, where no automatic link is
    drawn (a link never rides inside a link).
    """
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == _HARD_BREAK_MARK:
            out.append("<br>")
            i += 1
            continue
        if c == "`":
            j = text.find("`", i + 1)
            if j != -1:
                out.append("<code>" + _html_escape(text[i + 1:j],
                                                   with_quote=True) + "</code>")
                i = j + 1
                continue
        if c == "\\" and i + 1 < n and text[i + 1] in _ASCII_PUNCTUATION:
            # 0.24.0: a backslash before an ASCII punctuation mark keeps
            # only the punctuation itself (code spans, code blocks and
            # math keep their backslashes); before any other character
            # the backslash stays
            out.append(_html_escape(text[i + 1]))
            i += 2
            continue
        if not in_link and (text[i:i + 7] == "http://" or
                            text[i:i + 8] == "https://"):
            # 0.20.0: a bare URL in the prose becomes a link; the URL
            # keeps to the ASCII run and the closing sentence
            # punctuation stays outside
            m = _AUTOLINK_BARE_RE.match(text, i)
            if m is not None:
                url = m.group(0).rstrip(".,;:!?)]")
                if url:
                    out.append('<a href="%s">%s</a>' % (
                        _html_escape(url, with_quote=True),
                        _html_escape(url)))
                    i += len(url)
                    continue
        if not in_link and c == "<":
            # 0.20.0: an angle URL with a drawn scheme becomes a link
            # without the angle brackets; the other schemes keep the
            # escaped text
            m = _AUTOLINK_ANGLE_RE.match(text, i)
            if m is not None:
                url = m.group(1)
                out.append('<a href="%s">%s</a>' % (
                    _html_escape(url, with_quote=True),
                    _html_escape(url)))
                i = m.end()
                continue
        if text[i:i + 2] == "%%":
            # 0.19.0: an inline `%%…%%` pair is a writer's hidden note -
            # the export renders it away (the pair rule is the same one
            # the link and the tag scans mask with).  A lone `%%` and
            # the pairs inside code spans and inline math stay.
            m = _PERCENT_PAIR_RE.match(text, i)
            if m:
                i = m.end()
                continue
        if c == "$" and text[i:i + 2] == "$$":
            # an inline `$$…$$` pair keeps both delimiters in the math
            # span, like the block form does
            close = text.find("$$", i + 2)
            if close != -1:
                inner = text[i + 2:close]
                if math == "mathml":
                    r = latex_to_mathml(inner)
                    if r["state"] == "rendered":
                        if math_stats is not None:
                            math_stats["rendered"] += 1
                        out.append(r["mathml"])
                    else:
                        if math_stats is not None:
                            math_stats["not_rendered"] += 1
                            math_stats["reasons"][r["reason"]] = \
                                math_stats["reasons"].get(r["reason"], 0) + 1
                        out.append('<code class="math">' +
                                   _html_escape(text[i:close + 2]) +
                                   "</code>")
                else:
                    out.append('<code class="math">' +
                               _html_escape(text[i:close + 2]) +
                               "</code>")
                i = close + 2
                continue
            out.append(_html_escape("$$"))
            i += 2
            continue
        if c == "$":
            j = i + 1
            while j < n and text[j] != "$":
                j += 1
            # 0.26.0: the pair needs the Obsidian boundary rules - the
            # content carries no blank right after the opening `$` or
            # right before the closing one, and a digit right after the
            # closing `$` (a currency amount such as `$5 と $10`) keeps
            # the dollars as text
            if j < n and j > i + 1 \
                    and text[i + 1] not in " \t" \
                    and text[j - 1] not in " \t" \
                    and (j + 1 >= n or not text[j + 1].isdigit()):
                inner = text[i + 1:j]
                if math == "mathml":
                    r = latex_to_mathml(inner)
                    if r["state"] == "rendered":
                        if math_stats is not None:
                            math_stats["rendered"] += 1
                        out.append(r["mathml"])
                    else:
                        if math_stats is not None:
                            math_stats["not_rendered"] += 1
                            math_stats["reasons"][r["reason"]] = \
                                math_stats["reasons"].get(r["reason"], 0) + 1
                        out.append('<code class="math">' +
                                   _html_escape(text[i:j + 1]) +
                                   "</code>")
                else:
                    out.append('<code class="math">' +
                               _html_escape(text[i:j + 1]) + "</code>")
                i = j + 1
                continue
        if text[i:i + 3] == "![[":
            j = text.find("]]", i + 3)
            if j != -1:
                name = text[i + 3:j]
                if ctx is not None:
                    out.append(_render_embed_export(name, ctx, math,
                                                    math_stats, allow_div))
                else:
                    out.append('<span class="embed">' +
                               _html_escape(name) + "</span>")
                i = j + 2
                continue
        if text[i:i + 2] == "[[":
            j = text.find("]]", i + 2)
            if j != -1:
                content = text[i + 2:j]
                if ctx is not None:
                    out.append(_render_wikilink_export(content, ctx))
                else:
                    if "|" in content:
                        display = content.split("|", 1)[1]
                    else:
                        display = _wikilink_display_text(content)
                    out.append('<span class="wikilink">' +
                               _html_escape(display) + "</span>")
                i = j + 2
                continue
        if text[i:i + 2] == "![":
            j = text.find("]", i + 2)
            if j != -1 and j + 1 < n and text[j + 1] == "(":
                # Walk the URL with balanced parens to find the closing ).
                url_start = j + 2
                depth = 0
                k = url_start
                while k < n:
                    if text[k] == "(":
                        depth += 1
                    elif text[k] == ")":
                        if depth == 0:
                            break
                        depth -= 1
                    k += 1
                if k < n:
                    alt = text[i + 2:j]
                    url, img_title = _split_link_target(text[url_start:k])
                    # Parse |width or |widthxheight in alt
                    img_width = img_height = None
                    img_alt = alt
                    if "|" in alt:
                        parts = alt.split("|")
                        img_alt = parts[0]
                        for part in parts[1:]:
                            dim = _parse_image_dim(part)
                            if dim is not None:
                                if len(dim) == 2:
                                    img_width, img_height = dim
                                else:
                                    img_width = dim[0]
                            else:
                                img_alt = part
                    if _is_image_src_allowed(url):
                        attrs = '<img src="%s" alt="%s"' % (
                            _html_escape(_url_encode_href(url),
                                         with_quote=True),
                            _html_escape(img_alt, with_quote=True))
                        if img_width:
                            attrs += ' width="%s"' % _html_escape(
                                img_width, with_quote=True)
                        if img_height:
                            attrs += ' height="%s"' % _html_escape(
                                img_height, with_quote=True)
                        if img_title is not None:
                            # 0.24.0: the title of the image rides the
                            # title attribute (after the sizes)
                            attrs += ' title="%s"' % _html_escape(
                                img_title, with_quote=True)
                        out.append(attrs + ">")
                    else:
                        out.append(_html_inline(img_alt, ctx, math,
                                                  math_stats, allow_div,
                                                  True))
                    i = k + 1
                    continue
        if c == "[":
            j = text.find("]", i + 1)
            if j != -1 and j + 1 < n and text[j + 1] == "(":
                # Walk the URL with balanced parens to find the closing ).
                url_start = j + 2
                depth = 0
                k = url_start
                while k < n:
                    if text[k] == "(":
                        depth += 1
                    elif text[k] == ")":
                        if depth == 0:
                            break
                        depth -= 1
                    k += 1
                if k < n:
                    link_text = text[i + 1:j]
                    url, link_title = _split_link_target(text[url_start:k])
                    if _is_href_allowed(url):
                        href = _url_encode_href(url)
                        if ctx is not None:
                            state, target_rel = _resolve_one(
                                "markdown_link", url, ctx.source_rel,
                                ctx.vault, aliases=ctx.aliases)
                            if state == "resolved" and \
                                    target_rel in ctx.selection:
                                ctx.link_counts["resolved"] += 1
                                if "#" in url:
                                    p, frag = url.split("#", 1)
                                    frag = "#" + frag
                                else:
                                    p, frag = url, ""
                                if p.lower().endswith(".md"):
                                    href = _url_encode_path(
                                        p[:-3] + ctx.link_ext) + frag
                                else:
                                    href = _url_encode_href(url)
                        if link_title is not None:
                            # 0.24.0: the title of the link rides the
                            # title attribute
                            out.append('<a href="%s" title="%s">%s</a>' % (
                                _html_escape(href, with_quote=True),
                                _html_escape(link_title, with_quote=True),
                                _html_inline(link_text, ctx, math,
                                             math_stats, allow_div, True)))
                        else:
                            out.append('<a href="%s">%s</a>' % (
                                _html_escape(href, with_quote=True),
                                _html_inline(link_text, ctx, math,
                                             math_stats, allow_div,
                                             True)))
                    else:
                        out.append(_html_inline(link_text, ctx, math,
                                                math_stats, allow_div,
                                                True))
                    i = k + 1
                    continue
        if text[i:i + 2] == "**":
            j = text.find("**", i + 2)
            if j != -1:
                out.append("<strong>" + _html_inline(text[i + 2:j], ctx, math, math_stats,
                                                     allow_div) +
                           "</strong>")
                i = j + 2
                continue
        if text[i:i + 2] == "~~":
            j = text.find("~~", i + 2)
            if j != -1:
                out.append("<del>" + _html_inline(text[i + 2:j], ctx, math, math_stats,
                                                  allow_div) +
                           "</del>")
                i = j + 2
                continue
        if text[i:i + 2] == "==":
            j = text.find("==", i + 2)
            if j != -1:
                out.append("<mark>" + _html_inline(text[i + 2:j], ctx, math, math_stats,
                                                   allow_div) +
                           "</mark>")
                i = j + 2
                continue
        if c == "*":
            j = text.find("*", i + 1)
            if j != -1:
                out.append("<em>" + _html_inline(text[i + 1:j], ctx, math, math_stats,
                                                 allow_div) + "</em>")
                i = j + 1
                continue
        if c == "#" and (i == 0 or text[i - 1].isspace()):
            j = i + 1
            while j < n and _tag_allowed_char(text[j]):
                j += 1
            if j > i + 1:
                out.append('<span class="tag">' +
                           _html_escape(text[i:j]) + "</span>")
                i = j
                continue
        if c == "&":
            out.append("&amp;")
        elif c == "<":
            out.append("&lt;")
        elif c == ">":
            out.append("&gt;")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _html_heading_id(text, seen):
    """The deduplicated heading ID of a heading text (display form)."""
    display = _strip_inline_for_id(text)
    base = display.replace(" ", "-")
    if not base:
        base = "heading"
    candidate = base
    counter = 2
    while candidate in seen:
        candidate = "%s-%d" % (base, counter)
        counter += 1
    seen.add(candidate)
    return candidate


def _strip_inline_for_id(text):
    """Strip inline markdown markers, keeping only the display text."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "`":
            j = text.find("`", i + 1)
            if j != -1:
                out.append(text[i + 1:j])
                i = j + 1
                continue
        if text[i:i + 3] == "![[":
            j = text.find("]]", i + 3)
            if j != -1:
                out.append(text[i + 3:j])
                i = j + 2
                continue
        if text[i:i + 2] == "[[":
            j = text.find("]]", i + 2)
            if j != -1:
                content = text[i + 2:j]
                if "|" in content:
                    out.append(content.split("|", 1)[1])
                else:
                    out.append(content)
                i = j + 2
                continue
        if text[i:i + 2] == "![":
            j = text.find("]", i + 2)
            if j != -1 and j + 1 < n and text[j + 1] == "(":
                k = text.find(")", j + 2)
                if k != -1:
                    out.append(text[i + 2:j])
                    i = k + 1
                    continue
        if c == "[":
            j = text.find("]", i + 1)
            if j != -1 and j + 1 < n and text[j + 1] == "(":
                k = text.find(")", j + 2)
                if k != -1:
                    out.append(text[i + 1:j])
                    i = k + 1
                    continue
        if text[i:i + 2] in ("**", "~~", "=="):
            i += 2
            continue
        if c == "*":
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _list_marker_kind(item):
    """The marker kind of one list item: the bullet character, or the
    ordered separator (`.` or `)`). A kind change opens a new list."""
    if item["ordered"]:
        return "ordered-" + item.get("marker_sep", ".")
    return "bullet-" + item.get("marker_sep", "-")


def _html_render_list(items, seen, ctx=None, math="raw", math_stats=None,
                      all_lines=None):
    """Render a run of consecutive list_item nodes as HTML lines.

    0.24.0: a change of the marker kind (the bullet character, or the
    `.` / `)` separator of the numbers) closes the open list and opens a
    new one, and the first number of an ordered list rides the `start`
    attribute (no attribute when the list starts at 1)."""
    lines = []
    stack = []   # (nesting, kind, is_ordered)
    for idx, item in enumerate(items):
        nesting = item["nesting"]
        ordered = item["ordered"]
        kind = _list_marker_kind(item)
        while stack and stack[-1][0] > nesting:
            _n, _k, o = stack.pop()
            lines.append("</%s>" % ("ol" if o else "ul"))
            if stack:
                lines.append("</li>")
        if stack and stack[-1][0] == nesting and stack[-1][1] != kind:
            # 0.24.0: the marker kind changed at this level - the open
            # list closes here and a new list opens for the item (the
            # parent item stays open when one is still above)
            _n, _k, o = stack.pop()
            lines.append("</%s>" % ("ol" if o else "ul"))
        if not stack or stack[-1][0] < nesting:
            stack.append((nesting, kind, ordered))
            tag = "ol" if ordered else "ul"
            if ordered and item.get("start_num") not in (None, 1):
                lines.append('<%s start="%d">' % (tag, item["start_num"]))
            else:
                lines.append("<%s>" % tag)
        has_children = (idx + 1 < len(items) and
                        items[idx + 1]["nesting"] > nesting)
        content = item["content"]
        # 0.20.0: a marker at the end of the item's line names the item
        item_open = "<li>"
        if ctx is not None and ctx.block_markers:
            bid = ctx.block_markers.get(item["start"])
            if bid is not None:
                item_open = '<li id="%s">' % _html_escape(
                    _blk_anchor_id(bid, ctx), with_quote=True)
        m = _TASK_MARKER_RE.match(content)
        if m:
            char = m.group(1)
            # any character inside the brackets marks the task complete
            # (the blank bracket stays open)
            done = char != " "
            text = content[m.end():]
            data_done = "true" if done else "false"
            checkbox = '<input type="checkbox" disabled'
            if done:
                checkbox += " checked"
            checkbox += ">"
            if item_open != "<li>":
                li = ('<li class="task" data-done="%s" id="%s">%s %s'
                      % (data_done,
                         _html_escape(_blk_anchor_id(bid, ctx),
                                      with_quote=True),
                         checkbox, _html_inline(text, ctx, math,
                                                math_stats)))
            else:
                li = ('<li class="task" data-done="%s">%s %s'
                      % (data_done, checkbox,
                         _html_inline(text, ctx, math, math_stats)))
        else:
            li = "%s%s" % (item_open,
                           _html_inline(content, ctx, math, math_stats))
        extra = item.get("extra_lines")
        if extra is not None:
            # 0.26.0: the continuation block renders inside the item
            stripped = [ln for ln in extra if ln.strip()]
            base = min(len(ln) - len(ln.lstrip()) for ln in stripped)
            dedented = "\n".join(
                (ln[base:] if ln.strip() else "") for ln in extra)
            extra_html = render_html_body(dedented, ctx=ctx, math=math,
                                          math_stats=math_stats)
            lines.append(li)
            lines.extend(
                ln for ln in extra_html.split("\n") if ln)
            if not has_children:
                lines.append("</li>")
        elif has_children:
            lines.append(li)
        else:
            lines.append(li + "</li>")
    while stack:
        _n, _k, o = stack.pop()
        lines.append("</%s>" % ("ol" if o else "ul"))
        if stack:
            lines.append("</li>")
    return lines


def _html_table_align(row):
    """The align attribute values of one table row (None for default)."""
    aligns = []
    for cell in _split_table_row(row)[1:-1]:
        cell = cell.strip()
        left = cell.startswith(":")
        right = cell.endswith(":")
        if left and right:
            aligns.append("center")
        elif right:
            aligns.append("right")
        elif left:
            aligns.append("left")
        else:
            aligns.append(None)
    return aligns


def _html_table_cell(cell, ctx=None, math="raw", math_stats=None):
    html = _html_inline(cell.strip(), ctx, math, math_stats)
    # 0.26.0: a `<br>` inside a cell breaks the cell text (only the
    # break tag rides through; the other angle brackets stay escaped)
    return html.replace("&lt;br&gt;", "<br>").replace(
        "&lt;br/&gt;", "<br>")


def _html_render_table(node, ctx=None, math="raw", math_stats=None):
    """Render one table node as HTML lines.

    0.24.0: a `\\|` in a row does not split the cell and renders as a
    single `|` (also inside a code span); the plain pipes of a code
    span keep splitting the row as before."""
    lines = node["lines"]
    if len(lines) < 2:
        return []
    header = [c for c in _split_table_row(lines[0])[1:-1]]
    aligns = _html_table_align(lines[1])
    out = ["<table>", "<thead>", "<tr>"]
    for i, cell in enumerate(header):
        align = aligns[i] if i < len(aligns) else None
        if align:
            out.append('<th align="%s">%s</th>' % (align,
                                                   _html_table_cell(cell, ctx, math, math_stats)))
        else:
            out.append("<th>%s</th>" % _html_table_cell(cell, ctx, math, math_stats))
    out.append("</tr>")
    out.append("</thead>")
    out.append("<tbody>")
    for row in lines[2:]:
        cells = [c for c in _split_table_row(row)[1:-1]]
        out.append("<tr>")
        for i, cell in enumerate(cells):
            align = aligns[i] if i < len(aligns) else None
            if align:
                out.append('<td align="%s">%s</td>' % (align,
                                                       _html_table_cell(cell, ctx, math, math_stats)))
            else:
                out.append("<td>%s</td>" % _html_table_cell(cell, ctx, math, math_stats))
        out.append("</tr>")
    out.append("</tbody>")
    out.append("</table>")
    return out


def _html_render_callout(node, seen, ctx=None, math="raw", math_stats=None):
    """Render one callout node as HTML lines."""
    first = node["lines"][0]
    m = _CALLOUT_RE.match(first)
    callout_type = m.group(1) if m else "note"
    title_start = m.end() if m else 0
    title = first[title_start:].strip()
    # 0.20.0: the fold mark right after the type (`-` closed, `+` open)
    # turns the box into a details element with the title in a summary;
    # the plain callouts keep the div form
    fold = m.group(2) if m else ""
    default_title = _CALLOUT_DEFAULT_TITLES.get(callout_type.lower())
    if default_title is None:
        default_title = callout_type[:1].upper() + callout_type[1:] \
            if callout_type else callout_type
    if fold:
        open_attr = " open" if fold == "+" else ""
        out = ['<details class="callout" data-type="%s"%s>' % (
            _html_escape(callout_type, with_quote=True), open_attr)]
        if title:
            out.append('<summary class="callout-title">%s</summary>' %
                       _html_inline(title, ctx, math, math_stats, False))
        else:
            out.append('<summary class="callout-title">%s</summary>' %
                       _html_escape(default_title))
    else:
        out = ['<div class="callout" data-type="%s">' % _html_escape(
            callout_type, with_quote=True)]
        if title:
            out.append('<p class="callout-title">%s</p>' % _html_inline(
                title, ctx, math, math_stats, False))
        else:
            out.append('<p class="callout-title">%s</p>' %
                       _html_escape(default_title))
    out.extend(_html_quote_body_lines(node["lines"][1:], ctx, math,
                                      math_stats))
    out.append("</details>" if fold else "</div>")
    return out


def _html_quote_body_lines(lines, ctx=None, math="raw", math_stats=None):
    """The body of one quote (or callout) block as HTML lines.

    Every `>` body line is one paragraph, as before. 0.24.0: a run of
    body lines that carry a second `>` themselves renders as a nested
    blockquote (recursively, so deeper runs nest the same way)."""
    out = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.startswith(">"):
            i += 1
            continue
        body = line[1:].lstrip()
        if body.startswith(">"):
            group = []
            j = i
            while j < n:
                gl = lines[j]
                if not gl.startswith(">"):
                    break
                gbody = gl[1:].lstrip()
                if not gbody.startswith(">"):
                    break
                group.append(gbody)
                j += 1
            # a nested run whose first line carries the callout marker
            # renders as a nested callout box (the marker no longer
            # rides the quote text)
            if _CALLOUT_RE.match(group[0]):
                out.extend(_html_render_callout(
                    {"type": "callout", "lines": group, "start": 0,
                     "end": 0}, set(), ctx, math, math_stats))
            else:
                out.extend(_html_render_quote(
                    {"type": "quote", "lines": group, "start": 0,
                     "end": 0}, ctx, math, math_stats))
            i = j
            continue
        if body and (_QUOTE_LIST_RUN_RE.match(body)
                     or _FENCE_OPEN_RE.match(body)):
            # 0.26.0: a run of body lines that opens with a list marker
            # renders as a list, and a fenced code run renders as the
            # code block form (the other body lines keep the paragraph
            # form)
            group = [body]
            j = i + 1
            while j < n:
                gl = lines[j]
                if not gl.startswith(">"):
                    break
                gb = gl[1:].lstrip()
                if not gb or gb.startswith(">"):
                    break
                group.append(gb)
                j += 1
            run_nodes, _run_lines = _parse_document("\n".join(group))
            rendered = None
            if run_nodes and run_nodes[0]["type"] == "list_item":
                rendered = _html_render_list(run_nodes, set(), ctx, math,
                                             math_stats)
            elif run_nodes and run_nodes[0]["type"] == "code":
                rendered = _html_render_code(run_nodes[0], None)
            if rendered is not None:
                out.extend(rendered)
                i = j
                continue
        if body:
            out.append("<p>%s</p>" % _html_inline(body, ctx, math,
                                                 math_stats, False))
        i += 1
    return out


def _html_render_quote(node, ctx=None, math="raw", math_stats=None):
    """Render one blockquote node as HTML lines."""
    # 0.20.0: a marker at the end of the quote's last line names the
    # quote element
    open_tag = "<blockquote>"
    if ctx is not None and ctx.block_markers and node.get("start"):
        bid = ctx.block_markers.get(node["end"])
        if bid is not None:
            open_tag = '<blockquote id="%s">' % _html_escape(
                _blk_anchor_id(bid, ctx), with_quote=True)
    out = [open_tag]
    out.extend(_html_quote_body_lines(node["lines"], ctx, math,
                                      math_stats))
    out.append("</blockquote>")
    return out


def _highlight_fence_language(first_line):
    """The canonical highlight language of one fence opening line, or
    None when the fence carries no info word of the list."""
    m = _FENCE_OPEN_RE.match(first_line)
    if not m:
        return None
    info = m.group(2).strip()
    if not info:
        return None
    return _HIGHLIGHT_CANONICAL.get(info.split()[0].casefold())


def _highlight_tokenize_html(text):
    """The html/xml/svg token scan: the comments ride `c`, and the
    strings inside a tag (an attribute value) ride `s`; the tag names,
    the attribute names and the rest stay unwrapped, and a quote
    outside a tag is a plain character.  One tag region runs from `<`
    to the closing `>` outside the strings, or to the end of its line
    (the newline stays unwrapped), and a `<!--` comment runs to its
    `-->` (an unterminated one runs to the end of the text, like the
    block comments)."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("<!--", i):
            m = _HIGHLIGHT_HTML_COMMENT.match(text, i)
            out.append(("c", m.group(0)))
            i = m.end()
            continue
        if text[i] == "<" and _HIGHLIGHT_HTML_TAG_HEAD.match(text, i):
            j = i
            while j < n and text[j] not in ">\n":
                if text[j] in "\"'":
                    rx = _HIGHLIGHT_HTML_STRING_DQ if text[j] == '"' \
                        else _HIGHLIGHT_HTML_STRING_SQ
                    sm = rx.match(text, j)
                    piece = sm.group(0) if sm else text[j]
                    out.append(("s", piece))
                    j += len(piece)
                else:
                    out.append((None, text[j]))
                    j += 1
            if j < n and text[j] == ">":
                out.append((None, ">"))
                j += 1
            i = j
            continue
        out.append((None, text[i]))
        i += 1
    return out


def _highlight_tokenize(text, canonical):
    """Split one code text into (kind, piece) pairs.

    The pieces join back to the text exactly (the scan takes at least
    one character at every position); kind is None for the text that
    stays unwrapped and one of `k`, `s`, `c`, `n` for the tokens."""
    if canonical == "html":
        return _highlight_tokenize_html(text)
    scanners = _HIGHLIGHT_SCANNERS[canonical]
    out = []
    i = 0
    n = len(text)
    while i < n:
        for rx, kind in scanners:
            m = rx.match(text, i)
            if m:
                out.append((kind, m.group(0)))
                i = m.end()
                break
        else:
            out.append((None, text[i]))
            i += 1
    return out


def _highlight_render(text, canonical):
    """The highlighted body of one code block: every token rides a
    `<span class="tok-X">`, the escaped text stays the same, so
    stripping the tags and decoding the entities gives the original
    code back (the trailing newline rides the same convention as the
    plain body)."""
    pieces = []
    for kind, piece in _highlight_tokenize(text, canonical):
        escaped = _html_escape(piece, with_quote=True)
        if kind is None:
            pieces.append(escaped)
        else:
            pieces.append('<span class="tok-%s">%s</span>'
                          % (kind, escaped))
    body = "".join(pieces)
    if body:
        body += "\n"
    return body


def _html_render_code(node, highlight=None):
    """Render one code fence node as a single multi-line HTML block.

    `highlight` names the canonical language when the fence carries a
    listed language and the export runs with highlight='syntax'; the
    body then wraps the tokens in the fixed `<span class="tok-X">`
    forms.  Without it the body keeps the plain escaped lines."""
    first = node["lines"][0]
    m = _FENCE_OPEN_RE.match(first)
    language = m.group(2).strip() if m else ""
    inner = node["lines"][1:-1] if len(node["lines"]) >= 2 else []
    if highlight is not None:
        body = _highlight_render("\n".join(inner), highlight)
    else:
        body = "\n".join(_html_escape(line, with_quote=True)
                         for line in inner)
        if body:
            body += "\n"
    if language:
        return ['<pre><code class="language-%s">%s</code></pre>' % (
            _html_escape(language, with_quote=True), body)]
    return ["<pre><code>%s</code></pre>" % body]


# ---------------------------------------------------------- latex to mathml
_LATEX_GREEK = {
    "alpha": "\u03b1", "beta": "\u03b2", "gamma": "\u03b3", "delta": "\u03b4",
    "epsilon": "\u03b5", "varepsilon": "\u03b5", "zeta": "\u03b6", "eta": "\u03b7",
    "theta": "\u03b8", "vartheta": "\u03d1", "iota": "\u03b9", "kappa": "\u03ba",
    "lambda": "\u03bb", "mu": "\u03bc", "nu": "\u03bd", "xi": "\u03be",
    "pi": "\u03c0", "varpi": "\u03d6", "rho": "\u03c1", "varrho": "\u03f1",
    "sigma": "\u03c3", "varsigma": "\u03c2", "tau": "\u03c4", "upsilon": "\u03c5",
    "phi": "\u03c6", "varphi": "\u03d5", "chi": "\u03c7", "psi": "\u03c8",
    "omega": "\u03c9", "Gamma": "\u0393", "Delta": "\u0394", "Theta": "\u0398",
    "Lambda": "\u039b", "Xi": "\u039e", "Pi": "\u03a0", "Sigma": "\u03a3",
    "Upsilon": "\u03a5", "Phi": "\u03a6", "Psi": "\u03a8", "Omega": "\u03a9",
}
_LATEX_SYMBOLS = {
    "times": "\u00d7", "cdot": "\u22c5", "div": "\u00f7", "pm": "\u00b1",
    "mp": "\u2213", "le": "\u2264", "leq": "\u2264", "ge": "\u2265",
    "geq": "\u2265", "ne": "\u2260", "neq": "\u2260", "approx": "\u2248",
    "equiv": "\u2261", "sim": "\u223c", "to": "\u2192", "rightarrow": "\u2192",
    "Rightarrow": "\u21d2", "leftarrow": "\u2190", "leftrightarrow": "\u2194",
    "implies": "\u27f9", "iff": "\u27fa",
    "in": "\u2208", "notin": "\u2209", "subset": "\u2282", "subseteq": "\u2286",
    "supseteq": "\u2287", "cup": "\u222a", "cap": "\u2229",
    "setminus": "\u2216", "mid": "\u2223",
    "land": "\u2227", "wedge": "\u2227", "lor": "\u2228", "vee": "\u2228",
    "neg": "\u00ac", "lnot": "\u00ac",
    "emptyset": "\u2205", "varnothing": "\u2205",
    "forall": "\u2200", "exists": "\u2203",
    "ldots": "\u2026", "cdots": "\u22ef",
    # 0.29.0: the wider relation and arrow symbols
    "circ": "\u2218", "mapsto": "\u21a6", "perp": "\u22a5",
    "parallel": "\u2225", "angle": "\u2220", "ll": "\u226a",
    "gg": "\u226b", "simeq": "\u2243", "cong": "\u2245",
    "propto": "\u221d", "therefore": "\u2234", "because": "\u2235",
    "vdots": "\u22ee", "ddots": "\u22f1",
}
_LATEX_MI_SYMBOLS = {"infty": "\u221e", "partial": "\u2202", "nabla": "\u2207"}
# 0.29.0: the letters that ride as names (an `<mi>` element each)
_LATEX_MI_MORE = {"Re": "\u211c", "Im": "\u2111", "ell": "\u2113",
                  "hbar": "\u210f", "aleph": "\u2135",
                  "imath": "\u0131", "jmath": "\u0237"}
_LATEX_FUNCS = frozenset([
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan",
    "sinh", "cosh", "tanh", "log", "ln", "exp", "lim", "max", "min", "sup",
    "inf", "det", "gcd", "dim"])
_LATEX_BIGOPS = {
    "sum": "\u2211", "prod": "\u220f", "int": "\u222b", "oint": "\u222e",
    "bigcup": "\u22c3", "bigcap": "\u22c2"}
_LATEX_LIMITS = frozenset([
    "sum", "prod", "lim", "max", "min", "sup", "inf", "bigcup", "bigcap"])
_LATEX_ACCENTS = {"hat": "^", "bar": "\u00af", "overline": "\u00af",
                   "vec": "\u2192", "tilde": "~",
                   # 0.29.0: the wider accents (the wide forms draw the
                   # same mark the base form carries)
                   "dot": "\u02d9", "ddot": "\u00a8",
                   "widehat": "^", "widetilde": "~",
                   "overrightarrow": "\u2192",
                   "overleftarrow": "\u2190"}
_LATEX_SPACES = {",": "0.1667em", ":": "0.2222em", ";": "0.2778em",
                  " ": "0.25em",
                  "quad": "1em", "qquad": "2em"}
_LATEX_MATHBB = {"C": "\u2102", "H": "\u210d", "N": "\u2115", "P": "\u2119",
                  "Q": "\u211a", "R": "\u211d", "Z": "\u2124"}
_LATEX_ENVS = frozenset([
    "matrix", "pmatrix", "bmatrix", "vmatrix", "cases", "aligned",
    # 0.29.0: the wider environments
    "array", "split", "gather", "gathered", "Bmatrix"])
_LATEX_FENCE = {
    "(": "(", ")": ")", "[": "[", "]": "]",
    "\\{": "{", "\\}": "}", "|": "|", "\\|": "\u2016",
    "\\langle": "\u27e8", "\\rangle": "\u27e9", ".": None}
# the brace commands draw the same `<mo>` the literal fence characters
# carry (non-stretching); the `\left`/`\right` fences keep their own
# stretchy form
_LATEX_BRACE_CMDS = {"lbrace": "{", "rbrace": "}"}
# 0.29.0: the floor, ceiling and angle fence commands (the same
# non-stretching `<mo>` form the brace commands carry) and the fences the
# `\left`/`\right` pair accepts
_LATEX_FENCE_CMDS = {"langle": "\u27e8", "rangle": "\u27e9",
                     "lfloor": "\u230a", "rfloor": "\u230b",
                     "lceil": "\u2308", "rceil": "\u2309",
                     "lVert": "\u2016", "rVert": "\u2016"}
_LATEX_LEFT_FENCES = {"langle": "\u27e8", "rangle": "\u27e9",
                      "lfloor": "\u230a", "rfloor": "\u230b",
                      "lceil": "\u2308", "rceil": "\u2309",
                      "lVert": "\u2016", "rVert": "\u2016",
                      "lbrace": "{", "rbrace": "}"}
# the single fence characters that may follow the backslash of `\left`
# or `\right` before a named fence
_LATEX_LEFT_FENCE_CHARS = {"{": "{", "}": "}", "|": "\u2016"}
# ---- 0.29.0: the wider math vocabulary (closed sets, see docs/math.md)
MATH_FONT_COMMANDS = ("mathit", "mathsf", "mathtt", "boldsymbol",
                      "mathcal", "mathscr", "mathfrak")
MATH_FONT_TABLES = {"mathit": "mathit", "boldsymbol": "boldsymbol",
                    "mathsf": "mathsf", "mathtt": "mathtt",
                    "mathcal": "script", "mathscr": "script",
                    "mathfrak": "fraktur"}
MATH_ACCENT_COMMANDS = ("dot", "ddot", "underline", "widehat",
                        "widetilde", "overrightarrow", "overleftarrow")
MATH_STRUCTURE_COMMANDS = ("dfrac", "tfrac", "binom", "dbinom", "tbinom",
                           "choose", "over", "atop", "overset", "underset",
                           "stackrel", "underbrace", "overbrace", "substack",
                           "xrightarrow", "xleftarrow", "limits", "nolimits",
                           "mathop", "displaystyle", "textstyle", "phantom",
                           "hspace", "bmod", "pmod", "pod", "tag",
                           "newcommand", "renewcommand", "not")
MATH_SYMBOL_COMMANDS = ("circ", "ell", "hbar", "aleph", "mapsto", "perp",
                        "parallel", "angle", "ll", "gg", "simeq", "cong",
                        "propto", "therefore", "because", "Re", "Im",
                        "vdots", "ddots", "imath", "jmath")
MATH_FORM_COMMANDS = ("frac", "sqrt", "text", "operatorname", "left",
                      "right", "begin", "end")
MATH_FENCE_COMMANDS = ("langle", "rangle", "lfloor", "rfloor",
                       "lceil", "rceil", "lVert", "rVert")
MATH_REFUSED_COMMANDS = ("color", "textcolor", "colorbox", "href", "url",
                         "cancel", "bcancel", "sout", "boxed", "fbox",
                         "includegraphics", "verb", "require")
MATH_REFUSED_ENVS = ("CD",)
MATH_EXTRA_ENVS = ("array", "split", "gather", "gathered", "Bmatrix")
MATH_FINDING_KINDS = ("math_not_rendered",)
# the fixed letter tables of the mathematical alphanumerics (the blocks
# the font commands map onto; the letterlike exceptions ride the same
# table: the script capitals the letterlike forms carry, the fraktur
# capitals and the italic small h)
MATH_ALNUM_TABLES = {
    "mathit": {
        "\u0041": "\U0001D434", "\u0042": "\U0001D435", "\u0043": "\U0001D436",
        "\u0044": "\U0001D437", "\u0045": "\U0001D438", "\u0046": "\U0001D439",
        "\u0047": "\U0001D43A", "\u0048": "\U0001D43B", "\u0049": "\U0001D43C",
        "\u004A": "\U0001D43D", "\u004B": "\U0001D43E", "\u004C": "\U0001D43F",
        "\u004D": "\U0001D440", "\u004E": "\U0001D441", "\u004F": "\U0001D442",
        "\u0050": "\U0001D443", "\u0051": "\U0001D444", "\u0052": "\U0001D445",
        "\u0053": "\U0001D446", "\u0054": "\U0001D447", "\u0055": "\U0001D448",
        "\u0056": "\U0001D449", "\u0057": "\U0001D44A", "\u0058": "\U0001D44B",
        "\u0059": "\U0001D44C", "\u005A": "\U0001D44D", "\u0061": "\U0001D44E",
        "\u0062": "\U0001D44F", "\u0063": "\U0001D450", "\u0064": "\U0001D451",
        "\u0065": "\U0001D452", "\u0066": "\U0001D453", "\u0067": "\U0001D454",
        "\u0068": "\U0000210E", "\u0069": "\U0001D456", "\u006A": "\U0001D457",
        "\u006B": "\U0001D458", "\u006C": "\U0001D459", "\u006D": "\U0001D45A",
        "\u006E": "\U0001D45B", "\u006F": "\U0001D45C", "\u0070": "\U0001D45D",
        "\u0071": "\U0001D45E", "\u0072": "\U0001D45F", "\u0073": "\U0001D460",
        "\u0074": "\U0001D461", "\u0075": "\U0001D462", "\u0076": "\U0001D463",
        "\u0077": "\U0001D464", "\u0078": "\U0001D465", "\u0079": "\U0001D466",
        "\u007A": "\U0001D467", "\u0393": "\U0001D6E3", "\u0394": "\U0001D6E4",
        "\u0398": "\U0001D6E5", "\u039B": "\U0001D6E7", "\u039E": "\U0001D6E9",
        "\u03A0": "\U0001D6EB", "\u03A3": "\U0001D6EC", "\u03A5": "\U0001D6EE",
        "\u03A6": "\U0001D6EF", "\u03A8": "\U0001D6F0", "\u03A9": "\U0001D6F1",
        "\u03B1": "\U0001D6FC", "\u03B2": "\U0001D6FD", "\u03B3": "\U0001D6FE",
        "\u03B4": "\U0001D6FF", "\u03B5": "\U0001D700", "\u03B6": "\U0001D701",
        "\u03B7": "\U0001D702", "\u03B8": "\U0001D703", "\u03B9": "\U0001D704",
        "\u03BA": "\U0001D705", "\u03BB": "\U0001D706", "\u03BC": "\U0001D707",
        "\u03BD": "\U0001D708", "\u03BE": "\U0001D709", "\u03C0": "\U0001D70B",
        "\u03C1": "\U0001D70C", "\u03C2": "\U0001D70D", "\u03C3": "\U0001D70E",
        "\u03C4": "\U0001D70F", "\u03C5": "\U0001D710", "\u03C6": "\U0001D711",
        "\u03C7": "\U0001D712", "\u03C8": "\U0001D713", "\u03C9": "\U0001D714",
        "\u03D1": "\U0001D717", "\u03D5": "\U0001D719", "\u03D6": "\U0001D71B",
        "\u03F1": "\U0001D71A",
    },
    "boldsymbol": {
        "\u0041": "\U0001D468", "\u0042": "\U0001D469", "\u0043": "\U0001D46A",
        "\u0044": "\U0001D46B", "\u0045": "\U0001D46C", "\u0046": "\U0001D46D",
        "\u0047": "\U0001D46E", "\u0048": "\U0001D46F", "\u0049": "\U0001D470",
        "\u004A": "\U0001D471", "\u004B": "\U0001D472", "\u004C": "\U0001D473",
        "\u004D": "\U0001D474", "\u004E": "\U0001D475", "\u004F": "\U0001D476",
        "\u0050": "\U0001D477", "\u0051": "\U0001D478", "\u0052": "\U0001D479",
        "\u0053": "\U0001D47A", "\u0054": "\U0001D47B", "\u0055": "\U0001D47C",
        "\u0056": "\U0001D47D", "\u0057": "\U0001D47E", "\u0058": "\U0001D47F",
        "\u0059": "\U0001D480", "\u005A": "\U0001D481", "\u0061": "\U0001D482",
        "\u0062": "\U0001D483", "\u0063": "\U0001D484", "\u0064": "\U0001D485",
        "\u0065": "\U0001D486", "\u0066": "\U0001D487", "\u0067": "\U0001D488",
        "\u0068": "\U0001D489", "\u0069": "\U0001D48A", "\u006A": "\U0001D48B",
        "\u006B": "\U0001D48C", "\u006C": "\U0001D48D", "\u006D": "\U0001D48E",
        "\u006E": "\U0001D48F", "\u006F": "\U0001D490", "\u0070": "\U0001D491",
        "\u0071": "\U0001D492", "\u0072": "\U0001D493", "\u0073": "\U0001D494",
        "\u0074": "\U0001D495", "\u0075": "\U0001D496", "\u0076": "\U0001D497",
        "\u0077": "\U0001D498", "\u0078": "\U0001D499", "\u0079": "\U0001D49A",
        "\u007A": "\U0001D49B", "\u0393": "\U0001D71D", "\u0394": "\U0001D71E",
        "\u0398": "\U0001D71F", "\u039B": "\U0001D721", "\u039E": "\U0001D723",
        "\u03A0": "\U0001D725", "\u03A3": "\U0001D726", "\u03A5": "\U0001D728",
        "\u03A6": "\U0001D729", "\u03A8": "\U0001D72A", "\u03A9": "\U0001D72B",
        "\u03B1": "\U0001D736", "\u03B2": "\U0001D737", "\u03B3": "\U0001D738",
        "\u03B4": "\U0001D739", "\u03B5": "\U0001D73A", "\u03B6": "\U0001D73B",
        "\u03B7": "\U0001D73C", "\u03B8": "\U0001D73D", "\u03B9": "\U0001D73E",
        "\u03BA": "\U0001D73F", "\u03BB": "\U0001D740", "\u03BC": "\U0001D741",
        "\u03BD": "\U0001D742", "\u03BE": "\U0001D743", "\u03C0": "\U0001D745",
        "\u03C1": "\U0001D746", "\u03C2": "\U0001D747", "\u03C3": "\U0001D748",
        "\u03C4": "\U0001D749", "\u03C5": "\U0001D74A", "\u03C6": "\U0001D74B",
        "\u03C7": "\U0001D74C", "\u03C8": "\U0001D74D", "\u03C9": "\U0001D74E",
        "\u03D1": "\U0001D751", "\u03D5": "\U0001D753", "\u03D6": "\U0001D755",
        "\u03F1": "\U0001D754",
    },
    "mathsf": {
        "\u0041": "\U0001D5A0", "\u0042": "\U0001D5A1", "\u0043": "\U0001D5A2",
        "\u0044": "\U0001D5A3", "\u0045": "\U0001D5A4", "\u0046": "\U0001D5A5",
        "\u0047": "\U0001D5A6", "\u0048": "\U0001D5A7", "\u0049": "\U0001D5A8",
        "\u004A": "\U0001D5A9", "\u004B": "\U0001D5AA", "\u004C": "\U0001D5AB",
        "\u004D": "\U0001D5AC", "\u004E": "\U0001D5AD", "\u004F": "\U0001D5AE",
        "\u0050": "\U0001D5AF", "\u0051": "\U0001D5B0", "\u0052": "\U0001D5B1",
        "\u0053": "\U0001D5B2", "\u0054": "\U0001D5B3", "\u0055": "\U0001D5B4",
        "\u0056": "\U0001D5B5", "\u0057": "\U0001D5B6", "\u0058": "\U0001D5B7",
        "\u0059": "\U0001D5B8", "\u005A": "\U0001D5B9", "\u0061": "\U0001D5BA",
        "\u0062": "\U0001D5BB", "\u0063": "\U0001D5BC", "\u0064": "\U0001D5BD",
        "\u0065": "\U0001D5BE", "\u0066": "\U0001D5BF", "\u0067": "\U0001D5C0",
        "\u0068": "\U0001D5C1", "\u0069": "\U0001D5C2", "\u006A": "\U0001D5C3",
        "\u006B": "\U0001D5C4", "\u006C": "\U0001D5C5", "\u006D": "\U0001D5C6",
        "\u006E": "\U0001D5C7", "\u006F": "\U0001D5C8", "\u0070": "\U0001D5C9",
        "\u0071": "\U0001D5CA", "\u0072": "\U0001D5CB", "\u0073": "\U0001D5CC",
        "\u0074": "\U0001D5CD", "\u0075": "\U0001D5CE", "\u0076": "\U0001D5CF",
        "\u0077": "\U0001D5D0", "\u0078": "\U0001D5D1", "\u0079": "\U0001D5D2",
        "\u007A": "\U0001D5D3",
    },
    "mathtt": {
        "\u0030": "\U0001D7F6", "\u0031": "\U0001D7F7", "\u0032": "\U0001D7F8",
        "\u0033": "\U0001D7F9", "\u0034": "\U0001D7FA", "\u0035": "\U0001D7FB",
        "\u0036": "\U0001D7FC", "\u0037": "\U0001D7FD", "\u0038": "\U0001D7FE",
        "\u0039": "\U0001D7FF", "\u0041": "\U0001D670", "\u0042": "\U0001D671",
        "\u0043": "\U0001D672", "\u0044": "\U0001D673", "\u0045": "\U0001D674",
        "\u0046": "\U0001D675", "\u0047": "\U0001D676", "\u0048": "\U0001D677",
        "\u0049": "\U0001D678", "\u004A": "\U0001D679", "\u004B": "\U0001D67A",
        "\u004C": "\U0001D67B", "\u004D": "\U0001D67C", "\u004E": "\U0001D67D",
        "\u004F": "\U0001D67E", "\u0050": "\U0001D67F", "\u0051": "\U0001D680",
        "\u0052": "\U0001D681", "\u0053": "\U0001D682", "\u0054": "\U0001D683",
        "\u0055": "\U0001D684", "\u0056": "\U0001D685", "\u0057": "\U0001D686",
        "\u0058": "\U0001D687", "\u0059": "\U0001D688", "\u005A": "\U0001D689",
        "\u0061": "\U0001D68A", "\u0062": "\U0001D68B", "\u0063": "\U0001D68C",
        "\u0064": "\U0001D68D", "\u0065": "\U0001D68E", "\u0066": "\U0001D68F",
        "\u0067": "\U0001D690", "\u0068": "\U0001D691", "\u0069": "\U0001D692",
        "\u006A": "\U0001D693", "\u006B": "\U0001D694", "\u006C": "\U0001D695",
        "\u006D": "\U0001D696", "\u006E": "\U0001D697", "\u006F": "\U0001D698",
        "\u0070": "\U0001D699", "\u0071": "\U0001D69A", "\u0072": "\U0001D69B",
        "\u0073": "\U0001D69C", "\u0074": "\U0001D69D", "\u0075": "\U0001D69E",
        "\u0076": "\U0001D69F", "\u0077": "\U0001D6A0", "\u0078": "\U0001D6A1",
        "\u0079": "\U0001D6A2", "\u007A": "\U0001D6A3",
    },
    "script": {
        "\u0041": "\U0001D49C", "\u0042": "\U0000212C", "\u0043": "\U0001D49E",
        "\u0044": "\U0001D49F", "\u0045": "\U00002130", "\u0046": "\U00002131",
        "\u0047": "\U0001D4A2", "\u0048": "\U0000210B", "\u0049": "\U00002110",
        "\u004A": "\U0001D4A5", "\u004B": "\U0001D4A6", "\u004C": "\U00002112",
        "\u004D": "\U00002133", "\u004E": "\U0001D4A9", "\u004F": "\U0001D4AA",
        "\u0050": "\U0001D4AB", "\u0051": "\U0001D4AC", "\u0052": "\U0000211B",
        "\u0053": "\U0001D4AE", "\u0054": "\U0001D4AF", "\u0055": "\U0001D4B0",
        "\u0056": "\U0001D4B1", "\u0057": "\U0001D4B2", "\u0058": "\U0001D4B3",
        "\u0059": "\U0001D4B4", "\u005A": "\U0001D4B5", "\u0061": "\U0001D4B6",
        "\u0062": "\U0001D4B7", "\u0063": "\U0001D4B8", "\u0064": "\U0001D4B9",
        "\u0065": "\U0000212F", "\u0066": "\U0001D4BB", "\u0067": "\U0000210A",
        "\u0068": "\U0001D4BD", "\u0069": "\U0001D4BE", "\u006A": "\U0001D4BF",
        "\u006B": "\U0001D4C0", "\u006C": "\U0001D4C1", "\u006D": "\U0001D4C2",
        "\u006E": "\U0001D4C3", "\u006F": "\U00002134", "\u0070": "\U0001D4C5",
        "\u0071": "\U0001D4C6", "\u0072": "\U0001D4C7", "\u0073": "\U0001D4C8",
        "\u0074": "\U0001D4C9", "\u0075": "\U0001D4CA", "\u0076": "\U0001D4CB",
        "\u0077": "\U0001D4CC", "\u0078": "\U0001D4CD", "\u0079": "\U0001D4CE",
        "\u007A": "\U0001D4CF",
    },
    "fraktur": {
        "\u0041": "\U0001D504", "\u0042": "\U0001D505", "\u0043": "\U0000212D",
        "\u0044": "\U0001D507", "\u0045": "\U0001D508", "\u0046": "\U0001D509",
        "\u0047": "\U0001D50A", "\u0048": "\U0000210C", "\u0049": "\U00002111",
        "\u004A": "\U0001D50D", "\u004B": "\U0001D50E", "\u004C": "\U0001D50F",
        "\u004D": "\U0001D510", "\u004E": "\U0001D511", "\u004F": "\U0001D512",
        "\u0050": "\U0001D513", "\u0051": "\U0001D514", "\u0052": "\U0000211C",
        "\u0053": "\U0001D516", "\u0054": "\U0001D517", "\u0055": "\U0001D518",
        "\u0056": "\U0001D519", "\u0057": "\U0001D51A", "\u0058": "\U0001D51B",
        "\u0059": "\U0001D51C", "\u005A": "\U00002128", "\u0061": "\U0001D51E",
        "\u0062": "\U0001D51F", "\u0063": "\U0001D520", "\u0064": "\U0001D521",
        "\u0065": "\U0001D522", "\u0066": "\U0001D523", "\u0067": "\U0001D524",
        "\u0068": "\U0001D525", "\u0069": "\U0001D526", "\u006A": "\U0001D527",
        "\u006B": "\U0001D528", "\u006C": "\U0001D529", "\u006D": "\U0001D52A",
        "\u006E": "\U0001D52B", "\u006F": "\U0001D52C", "\u0070": "\U0001D52D",
        "\u0071": "\U0001D52E", "\u0072": "\U0001D52F", "\u0073": "\U0001D530",
        "\u0074": "\U0001D531", "\u0075": "\U0001D532", "\u0076": "\U0001D533",
        "\u0077": "\U0001D534", "\u0078": "\U0001D535", "\u0079": "\U0001D536",
        "\u007A": "\U0001D537",
    },
}



def _substitute_macro_body(body, args):
    """One pass of the `#n` substitution of a macro body (a `##` is the
    literal `#`; a number beyond the argument list keeps its `#`)."""
    out = []
    i = 0
    while i < len(body):
        c = body[i]
        if c == "#" and i + 1 < len(body):
            nxt = body[i + 1]
            if nxt == "#":
                out.append("#")
                i += 2
                continue
            if nxt.isdigit() and nxt != "0" and int(nxt) <= len(args):
                out.append(args[int(nxt) - 1])
                i += 2
                continue
            out.append("#")
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _latex_text_escape(text):
    """The escape the text elements (`mtext`) carry."""
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


class _LatexError(Exception):
    def __init__(self, reason, command=None):
        super().__init__(reason)
        self.reason = reason
        self.command = command


class _LatexParser:
    def __init__(self, text, macros=None, macro_stack=None):
        self.t = text
        self.p = 0
        self.n = len(text)
        # 0.29.0: the `\newcommand` definitions of one formula (the
        # same dict rides the sub-parses, so a definition made at the
        # top is visible inside the environments) and the expansion
        # stack the recursion guard reads
        self.macros = macros if macros is not None else {}
        self.macro_stack = macro_stack if macro_stack is not None else []

    def parse(self):
        s = self.t.strip()
        if not s:
            raise _LatexError("empty")
        return self._grp(None)

    def _sk(self):
        while self.p < self.n and self.t[self.p] in " \t\n\r":
            self.p += 1

    def _peek_name(self):
        """The command name the parser sits at (without consuming), or
        None when the next token is not a named command."""
        if self.p + 1 < self.n and self.t[self.p] == "\\":
            j = self.p + 1
            name = ""
            while j < self.n and self.t[j].isalpha():
                name += self.t[j]
                j += 1
            if name:
                return name
        return None

    def _join_group_head(self, out):
        """The elements collected so far as one element (the infix
        numerator and the tagged formula); the list is emptied."""
        elems = [e for e in out if e is not None]
        out.clear()
        if not elems:
            return "<mrow></mrow>"
        if len(elems) == 1:
            return elems[0]
        return "<mrow>" + "".join(elems) + "</mrow>"

    def _forced_supsub(self, base, is_lim):
        r"""The sub/superscripts that follow the base, with the limits
        placement the `\limits`/`\nolimits` pair forces."""
        self._sk()
        subs = []
        while self.p < self.n and self.t[self.p] in "^_":
            is_sup = self.t[self.p] == "^"
            self.p += 1
            self._sk()
            subs.append((is_sup, self._arg()))
        if not subs:
            return base
        sub_a = sup_a = None
        for is_sup, a in subs:
            if is_sup:
                sup_a = a
            else:
                sub_a = a
        if is_lim:
            if sub_a and sup_a:
                return "<munderover>%s%s%s</munderover>" % (base, sub_a, sup_a)
            if sub_a:
                return "<munder>%s%s</munder>" % (base, sub_a)
            return "<mover>%s%s</mover>" % (base, sup_a)
        if sub_a and sup_a:
            return "<msubsup>%s%s%s</msubsup>" % (base, sub_a, sup_a)
        if sub_a:
            return "<msub>%s%s</msub>" % (base, sub_a)
        return "<msup>%s%s</msup>" % (base, sup_a)

    def _infix_pre(self, pre, out, stop):
        """The infix and scope commands the group loop answers before
        the plain command dispatch (`\\over`, `\\choose`, `\\tag`, the
        style switches, the limits placement).  True when handled."""
        if pre in ("over", "atop", "choose"):
            self.p += 1 + len(pre)
            num = self._join_group_head(out)
            den = self._arg()
            if pre == "choose":
                out.append('<mrow><mo fence="true" stretchy="true">(</mo>'
                           '<mfrac linethickness="0">%s%s</mfrac>'
                           '<mo fence="true" stretchy="true">)</mo></mrow>'
                           % (num, den))
            elif pre == "over":
                out.append("<mfrac>%s%s</mfrac>" % (num, den))
            else:
                out.append('<mfrac linethickness="0">%s%s</mfrac>'
                           % (num, den))
            return True
        if pre == "tag":
            self.p += 4
            formula = self._join_group_head(out)
            tag_text = self._raw_group()
            out.append('<mtable><mtr><mtd>%s</mtd><mtd><mtext>(%s)</mtext>'
                       '</mtd></mtr></mtable>'
                       % (formula, _latex_text_escape(tag_text)))
            return True
        if pre in ("displaystyle", "textstyle"):
            self.p += 1 + len(pre)
            rest = self._grp(stop)
            body = rest[0] if len(rest) == 1 else (
                "<mrow>" + "".join(rest) + "</mrow>" if rest
                else "<mrow></mrow>")
            out.append('<mstyle displaystyle="%s">%s</mstyle>'
                       % ("true" if pre == "displaystyle" else "false",
                          body))
            return True
        if pre in ("limits", "nolimits"):
            self.p += 1 + len(pre)
            if out and out[-1] is not None:
                base = out.pop()
                out.append(self._forced_supsub(base, pre == "limits"))
            return True
        return False

    def _grp(self, stop):
        out = []
        while self.p < self.n:
            self._sk()
            if self.p >= self.n:
                break
            c = self.t[self.p]
            if stop is not None and c == stop:
                break
            if c == "\\":
                pre = self._peek_name()
                if pre is not None and self._infix_pre(pre, out, stop):
                    continue
                el = self._cmd()
                if el is not None:
                    out.append(el)
            elif c == "{":
                self.p += 1
                inner = self._grp("}")
                if self.p >= self.n or self.t[self.p] != "}":
                    raise _LatexError("unbalanced")
                self.p += 1
                out.append(inner[0] if len(inner) == 1 else
                           "<mrow></mrow>" if not inner else
                           "<mrow>" + "".join(inner) + "</mrow>")
            elif c == "&":
                out.append(None)
                self.p += 1
            elif c.isdigit():
                num = ""
                while self.p < self.n and self.t[self.p].isdigit():
                    num += self.t[self.p]
                    self.p += 1
                if self.p < self.n and self.t[self.p] == ".":
                    num += "."
                    self.p += 1
                    while self.p < self.n and self.t[self.p].isdigit():
                        num += self.t[self.p]
                        self.p += 1
                out.append("<mn>%s</mn>" % num)
            elif c.isalpha():
                out.append("<mi>%s</mi>" % c)
                self.p += 1
            elif c == "+":
                out.append("<mo>+</mo>")
                self.p += 1
            elif c == "-":
                out.append("<mo>\u2212</mo>")
                self.p += 1
            elif c == "=":
                out.append("<mo>=</mo>")
                self.p += 1
            elif c == "<":
                out.append("<mo>&lt;</mo>")
                self.p += 1
            elif c == ">":
                out.append("<mo>&gt;</mo>")
                self.p += 1
            elif c == "/":
                out.append("<mo>/</mo>")
                self.p += 1
            elif c == "|":
                out.append("<mo>|</mo>")
                self.p += 1
            elif c == "!":
                out.append("<mo>!</mo>")
                self.p += 1
            elif c == "'":
                out.append("<mo>'</mo>")
                self.p += 1
            elif c == "*":
                out.append("<mo>\u2217</mo>")
                self.p += 1
            elif c in "()[]":
                out.append('<mo fence="true" stretchy="false">%s</mo>' % c)
                self.p += 1
            elif c == ",":
                out.append('<mo separator="true">,</mo>')
                self.p += 1
            elif c == ";":
                out.append('<mo separator="true">;</mo>')
                self.p += 1
            else:
                out.append("<mo>%s</mo>" % c)
                self.p += 1
            # subscript/superscript
            if out and out[-1] is not None:
                while self.p < self.n and self.t[self.p] in "^_":
                    base = out[-1]
                    is_lim = False
                    m = re.match(r"<mo>(.)</mo>", base)
                    if m:
                        sym = m.group(1)
                        for nm, sp in _LATEX_BIGOPS.items():
                            if sp == sym and nm in _LATEX_LIMITS:
                                is_lim = True
                                break
                        if sym in "\u222b\u222e":
                            is_lim = False
                    subs = []
                    while self.p < self.n and self.t[self.p] in "^_":
                        is_sup = self.t[self.p] == "^"
                        self.p += 1
                        self._sk()
                        subs.append((is_sup, self._arg()))
                    if not subs:
                        continue
                    out.pop()
                    sub_a = sup_a = None
                    for is_sup, a in subs:
                        if is_sup:
                            sup_a = a
                        else:
                            sub_a = a
                    if is_lim:
                        if sub_a and sup_a:
                            out.append("<munderover>%s%s%s</munderover>" % (base, sub_a, sup_a))
                        elif sub_a:
                            out.append("<munder>%s%s</munder>" % (base, sub_a))
                        elif sup_a:
                            out.append("<mover>%s%s</mover>" % (base, sup_a))
                    else:
                        if sub_a and sup_a:
                            out.append("<msubsup>%s%s%s</msubsup>" % (base, sub_a, sup_a))
                        elif sub_a:
                            out.append("<msub>%s%s</msub>" % (base, sub_a))
                        elif sup_a:
                            out.append("<msup>%s%s</msup>" % (base, sup_a))
        return [e for e in out if e is not None]

    def _raw_group(self):
        """The raw text of one braced group (the escapes keep their
        braces); the parser moves past the closing brace."""
        self._sk()
        if self.p >= self.n or self.t[self.p] != "{":
            raise _LatexError("unbalanced")
        depth = 0
        i = self.p
        start = self.p + 1
        while i < self.n:
            c = self.t[i]
            if c == "\\":
                i += 2
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    body = self.t[start:i]
                    self.p = i + 1
                    return body
            i += 1
        raise _LatexError("unbalanced")

    def _parse_fragment(self, text, extra_stack=None):
        """One text the caller extracted (an optional argument, a
        substack row, a macro body) as one element; the macros and the
        expansion stack ride along (`extra_stack` pushes one name)."""
        stack = self.macro_stack
        if extra_stack is not None:
            stack = stack + [extra_stack]
        sub = _LatexParser(text, self.macros, stack)
        els = sub.parse()
        if not els:
            return "<mrow></mrow>"
        return els[0] if len(els) == 1 else "<mrow>" + "".join(els) + "</mrow>"

    def _expand_macro(self, name):
        """One user macro call: the arguments ride the raw text, the
        body re-parses with the definition on the stack (a definition
        that expands itself stops with `macro_recursion`)."""
        n_args, body = self.macros[name]
        args = []
        for _ in range(n_args):
            self._sk()
            if self.p >= self.n:
                raise _LatexError("unbalanced")
            c = self.t[self.p]
            if c == "{":
                args.append(self._raw_group())
            elif c == "\\":
                m = re.match(r"\\[A-Za-z]+|\\.", self.t[self.p:])
                if not m:
                    raise _LatexError("unbalanced")
                args.append(m.group(0))
                self.p += len(m.group(0))
            else:
                args.append(c)
                self.p += 1
        if name in self.macro_stack:
            raise _LatexError("macro_recursion")
        expanded = _substitute_macro_body(body, args)
        return self._parse_fragment(expanded, extra_stack=name)

    def _arg(self):
        self._sk()
        if self.p >= self.n:
            raise _LatexError("unbalanced")
        c = self.t[self.p]
        if c == "{":
            self.p += 1
            inner = self._grp("}")
            if self.p >= self.n or self.t[self.p] != "}":
                raise _LatexError("unbalanced")
            self.p += 1
            if not inner:
                return "<mrow></mrow>"
            return inner[0] if len(inner) == 1 else "<mrow>" + "".join(inner) + "</mrow>"
        if c == "\\":
            return self._cmd()
        if c.isdigit():
            num = c
            self.p += 1
            return "<mn>%s</mn>" % num
        if c.isalpha():
            self.p += 1
            return "<mi>%s</mi>" % c
        raise _LatexError("unsupported_command")

    def _cmd(self):
        self.p += 1  # backslash
        if self.p >= self.n:
            raise _LatexError("unsupported_command")
        if self.t[self.p] == "\\":
            self.p += 1
            if self.p < self.n and self.t[self.p] == "[":
                while self.p < self.n and self.t[self.p] != "]":
                    self.p += 1
                if self.p < self.n:
                    self.p += 1
            return None
        if self.t[self.p] in ",:; ":
            cmd = self.t[self.p]
            self.p += 1
            return '<mspace width="%s"></mspace>' % _LATEX_SPACES[cmd]
        if self.t[self.p] in "{}":
            # 0.19.1: the escaped brace commands draw the literal brace
            c = self.t[self.p]
            self.p += 1
            return ('<mo fence="true" stretchy="false">%s</mo>' % c)
        # 0.29.0: the negative thin space and the double bar
        if self.t[self.p] == "!":
            self.p += 1
            return '<mspace width="-0.1667em"></mspace>'
        if self.t[self.p] == "|":
            self.p += 1
            return '<mo fence="true" stretchy="false">\u2016</mo>'
        name = ""
        while self.p < self.n and self.t[self.p].isalpha():
            name += self.t[self.p]
            self.p += 1
        if not name:
            raise _LatexError("unsupported_command")
        # 0.29.0: the definitions `\newcommand` made ride first (the
        # same formula only; `\renewcommand` overwrites)
        if name in self.macros:
            return self._expand_macro(name)
        if name in _LATEX_GREEK:
            return "<mi>%s</mi>" % _LATEX_GREEK[name]
        if name in _LATEX_SYMBOLS:
            return "<mo>%s</mo>" % _LATEX_SYMBOLS[name]
        if name in _LATEX_BRACE_CMDS:
            return ('<mo fence="true" stretchy="false">%s</mo>'
                    % _LATEX_BRACE_CMDS[name])
        if name in _LATEX_FENCE_CMDS:
            return ('<mo fence="true" stretchy="false">%s</mo>'
                    % _LATEX_FENCE_CMDS[name])
        if name in _LATEX_MI_SYMBOLS:
            return "<mi>%s</mi>" % _LATEX_MI_SYMBOLS[name]
        if name in _LATEX_MI_MORE:
            return "<mi>%s</mi>" % _LATEX_MI_MORE[name]
        if name in _LATEX_FUNCS:
            return '<mi mathvariant="normal">%s</mi>' % name
        if name in _LATEX_BIGOPS:
            return "<mo>%s</mo>" % _LATEX_BIGOPS[name]
        if name == "not":
            return self._parse_not()
        if name == "frac":
            return "<mfrac>%s%s</mfrac>" % (self._arg(), self._arg())
        if name in ("dfrac", "tfrac"):
            # 0.29.0: the display and the text style of the same fraction
            return ('<mstyle displaystyle="%s"><mfrac>%s%s</mfrac></mstyle>'
                    % ("true" if name == "dfrac" else "false",
                       self._arg(), self._arg()))
        if name in ("binom", "dbinom", "tbinom"):
            top = self._arg()
            bottom = self._arg()
            form = ('<mfrac linethickness="0">%s%s</mfrac>' % (top, bottom))
            inner = ('<mrow><mo fence="true" stretchy="true">(</mo>%s'
                     '<mo fence="true" stretchy="true">)</mo></mrow>' % form)
            if name == "binom":
                return inner
            return ('<mstyle displaystyle="%s">%s</mstyle>'
                    % ("true" if name == "dbinom" else "false", inner))
        if name == "sqrt":
            self._sk()
            if self.p < self.n and self.t[self.p] == "[":
                self.p += 1
                idx = ""
                while self.p < self.n and self.t[self.p] != "]":
                    idx += self.t[self.p]
                    self.p += 1
                if self.p >= self.n:
                    raise _LatexError("unbalanced")
                self.p += 1
                ie = _LatexParser(idx, self.macros,
                                  self.macro_stack).parse()
                i = ie[0] if len(ie) == 1 else "<mrow>" + "".join(ie) + "</mrow>"
                return "<mroot>%s%s</mroot>" % (self._arg(), i)
            return "<msqrt>%s</msqrt>" % self._arg()
        if name in ("underbrace", "overbrace"):
            inner = self._arg()
            brace = "\u23df" if name == "underbrace" else "\u23de"
            if name == "underbrace":
                base = "<munder>%s<mo>%s</mo></munder>" % (inner, brace)
            else:
                base = "<mover>%s<mo>%s</mo></mover>" % (inner, brace)
            # the script the brace carries nests around it (the label
            # rides under the underbrace, over the overbrace)
            self._sk()
            marks = []
            while self.p < self.n and self.t[self.p] in "^_":
                is_sup = self.t[self.p] == "^"
                self.p += 1
                self._sk()
                marks.append((is_sup, self._arg()))
            sub_a = sup_a = None
            for is_sup, a in marks:
                if is_sup:
                    sup_a = a
                else:
                    sub_a = a
            if name == "underbrace":
                if sub_a:
                    base = "<munder>%s%s</munder>" % (base, sub_a)
                if sup_a:
                    base = "<mover>%s%s</mover>" % (base, sup_a)
            else:
                if sup_a:
                    base = "<mover>%s%s</mover>" % (base, sup_a)
                if sub_a:
                    base = "<munder>%s%s</munder>" % (base, sub_a)
            return base
        if name in ("overset", "underset", "stackrel"):
            first = self._arg()
            second = self._arg()
            if name == "underset":
                return "<munder>%s%s</munder>" % (second, first)
            return "<mover>%s%s</mover>" % (second, first)
        if name in ("xrightarrow", "xleftarrow"):
            arrow = "\u2192" if name == "xrightarrow" else "\u2190"
            below = None
            self._sk()
            if self.p < self.n and self.t[self.p] == "[":
                close = self.t.find("]", self.p)
                if close == -1:
                    raise _LatexError("unbalanced")
                below = self._parse_fragment(self.t[self.p + 1:close])
                self.p = close + 1
            above = self._arg()
            op = '<mo stretchy="true">%s</mo>' % arrow
            if below is not None:
                return "<munderover>%s%s%s</munderover>" % (op, below, above)
            return "<mover>%s%s</mover>" % (op, above)
        if name == "substack":
            body = self._raw_group()
            rows = re.split(r"\\\\", body)
            trs = []
            for rr in rows:
                trs.append("<mtr><mtd>%s</mtd></mtr>"
                           % self._parse_fragment(rr))
            return '<mtable columnalign="center">%s</mtable>' % "".join(trs)
        if name == "phantom":
            return "<mphantom>%s</mphantom>" % self._arg()
        if name == "mathop":
            # 0.29.0: the operator class rides transparently (the
            # elements carry the same content)
            return self._arg()
        if name == "hspace":
            dim = self._raw_group().strip()
            if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
                            r"(?:em|ex|px|pt|mm|cm|in|mu)", dim):
                return '<mspace width="%s"></mspace>' % dim
            raise _LatexError("unsupported_command", "hspace")
        if name == "bmod":
            return "<mo>mod</mo>"
        if name in ("pmod", "pod"):
            inner = self._arg()
            body = ("<mo>mod</mo>"
                    '<mspace width="0.2222em"></mspace>' + inner)
            if name == "pod":
                body = inner
            return ('<mrow><mo fence="true" stretchy="false">(</mo>%s'
                    '<mo fence="true" stretchy="false">)</mo></mrow>' % body)
        if name == "text":
            if self.p >= self.n or self.t[self.p] != "{":
                raise _LatexError("unbalanced")
            self.p += 1
            d = 1
            txt = ""
            while self.p < self.n and d > 0:
                c = self.t[self.p]
                if c == "{":
                    d += 1
                    txt += c
                elif c == "}":
                    d -= 1
                    if d > 0:
                        txt += c
                else:
                    txt += c
                self.p += 1
            if d != 0:
                raise _LatexError("unbalanced")
            return "<mtext>%s</mtext>" % txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if name == "operatorname":
            # 0.19.0: an upright operator name, the same treatment the
            # function names carry (`<mi mathvariant="normal">`); the
            # braces hold the raw name text
            if self.p >= self.n or self.t[self.p] != "{":
                raise _LatexError("unbalanced")
            self.p += 1
            d = 1
            txt = ""
            while self.p < self.n and d > 0:
                c = self.t[self.p]
                if c == "{":
                    d += 1
                    txt += c
                elif c == "}":
                    d -= 1
                    if d > 0:
                        txt += c
                else:
                    txt += c
                self.p += 1
            if d != 0:
                raise _LatexError("unbalanced")
            return '<mi mathvariant="normal">%s</mi>' % txt.replace(
                "&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if name == "left":
            return self._parse_left()
        if name == "right":
            raise _LatexError("unbalanced")
        if name in _LATEX_ACCENTS:
            return '<mover accent="true">%s<mo>%s</mo></mover>' % (self._arg(), _LATEX_ACCENTS[name])
        if name == "underline":
            return "<munder>%s<mo>_</mo></munder>" % self._arg()
        if name == "mathrm":
            a = self._arg()
            m = re.match(r"<(?:mi|mrow)[^>]*>(.*)</(?:mi|mrow)>", a, re.S)
            return '<mi mathvariant="normal">%s</mi>' % (m.group(1) if m else a)
        if name == "mathbb":
            a = self._arg()
            m = re.match(r"<(?:mi|mrow)[^>]*>(.*)</(?:mi|mrow)>", a, re.S)
            inner = m.group(1) if m else a
            # 0.29.0: the group the braces add may hold several `<mi>`
            # children (the letters ride one after the other)
            if inner.startswith("<"):
                parts = re.findall(r"<mi>([^<]*)</mi>", inner)
                if parts and "".join(parts) == re.sub(r"<[^>]*>", "", inner):
                    inner = "".join(parts)
                else:
                    raise _LatexError("unsupported_command", "mathbb")
            r = ""
            for ch in inner:
                if ch in _LATEX_MATHBB:
                    r += _LATEX_MATHBB[ch]
                elif ch.isalpha() and ch.isupper():
                    r += ch
                else:
                    raise _LatexError("unsupported_command", "mathbb")
            return "<mi>%s</mi>" % r
        if name == "mathbf":
            a = self._arg()
            m = re.match(r"<(?:mi|mrow)[^>]*>(.*)</(?:mi|mrow)>", a, re.S)
            inner = m.group(1) if m else a
            return '<mi mathvariant="bold">%s</mi>' % inner
        if name in MATH_FONT_COMMANDS:
            table = MATH_ALNUM_TABLES[MATH_FONT_TABLES[name]]
            kind, text_body = self._font_arg_text(name)
            mapped = ""
            for ch in text_body:
                if ch not in table:
                    raise _LatexError("unsupported_command", name)
                mapped += table[ch]
            return "<%s>%s</%s>" % (kind, mapped, kind)
        if name in _LATEX_SPACES:
            return '<mspace width="%s"></mspace>' % _LATEX_SPACES[name]
        if name in ("newcommand", "renewcommand"):
            return self._define_macro(name)
        if name == "begin":
            return self._env()
        if name == "end":
            raise _LatexError("unbalanced")
        raise _LatexError("unsupported_command", name)

    def _font_arg_text(self, cmd):
        """The letters of one font-command argument: the argument
        element must be a run of `<mi>` (or `<mn>`) children; the run
        maps onto the fixed table as a whole."""
        a = self._arg()
        while True:
            m = re.fullmatch(r"<mrow>(.*)</mrow>", a, re.S)
            if not m:
                break
            a = m.group(1)
        parts = []
        i = 0
        while i < len(a):
            m = re.match(r"<(mi|mn)>([^<]*)</\1>", a[i:])
            if not m:
                raise _LatexError("unsupported_command", cmd)
            parts.append((m.group(1), m.group(2)))
            i += m.end()
        if not parts or len({k for k, _ in parts}) != 1:
            raise _LatexError("unsupported_command", cmd)
        return parts[0][0], "".join(t for _, t in parts)

    def _parse_not(self):
        """The `\\not` overlay: the relation symbol right after carries
        the combining solidus (`\\not=` is the same `≠` the `\\ne`
        command draws)."""
        self._sk()
        if self.p >= self.n:
            raise _LatexError("unbalanced")
        if self.t[self.p] == "\\":
            m = re.match(r"\\([A-Za-z]+)", self.t[self.p:])
            if not m:
                raise _LatexError("unsupported_command", "not")
            target = m.group(1)
            self.p += m.end()
            ch = _LATEX_SYMBOLS.get(target)
            if ch is None:
                ch = _LATEX_GREEK.get(target)
            if ch is None:
                ch = _LATEX_MI_SYMBOLS.get(target)
            if ch is None:
                raise _LatexError("unsupported_command", "not")
        else:
            ch = self.t[self.p]
            self.p += 1
            if ch not in "=<>+-":
                raise _LatexError("unsupported_command", "not")
        if ch == "=":
            return "<mo>\u2260</mo>"
        if ch == "\u2208":
            return "<mo>\u2209</mo>"
        return "<mo>%s\u0338</mo>" % _latex_text_escape(ch)

    def _define_macro(self, name):
        """The `\\newcommand`/`\\renewcommand` definition: the name, the
        argument count (0 to 9) and the body text ride this formula
        only; the optional default of the first argument is not part of
        the closed set."""
        self._sk()
        if self.p >= self.n:
            raise _LatexError("unbalanced")
        c = self.t[self.p]
        if c == "{":
            raw = self._raw_group().strip()
            m = re.fullmatch(r"\\([A-Za-z]+)", raw)
            if not m:
                raise _LatexError("unsupported_command", name)
            macro = m.group(1)
        elif c == "\\":
            m = re.match(r"\\([A-Za-z]+)", self.t[self.p:])
            if not m:
                raise _LatexError("unsupported_command", name)
            macro = m.group(1)
            self.p += m.end()
        else:
            raise _LatexError("unbalanced")
        self._sk()
        n_args = 0
        if self.p < self.n and self.t[self.p] == "[":
            close = self.t.find("]", self.p)
            if close == -1:
                raise _LatexError("unbalanced")
            count = self.t[self.p + 1:close].strip()
            if not count.isdigit() or not 1 <= int(count) <= 9:
                raise _LatexError("unsupported_command", name)
            n_args = int(count)
            self.p = close + 1
        self._sk()
        if self.p < self.n and self.t[self.p] == "[":
            raise _LatexError("unsupported_command", name)
        body = self._raw_group()
        self.macros[macro] = (n_args, body)
        return None

    def _env(self):
        self._sk()
        if self.p >= self.n or self.t[self.p] != "{":
            raise _LatexError("unbalanced")
        self.p += 1
        env = ""
        while self.p < self.n and self.t[self.p] != "}":
            env += self.t[self.p]
            self.p += 1
        if self.p >= self.n:
            raise _LatexError("unbalanced")
        self.p += 1
        if self.p < self.n and self.t[self.p] == "[":
            while self.p < self.n and self.t[self.p] != "]":
                self.p += 1
            if self.p < self.n:
                self.p += 1
        if env not in _LATEX_ENVS:
            raise _LatexError("unsupported_environment", env)
        # 0.29.0: the array column spec (the `l` `c` `r` letters; the
        # vertical bars stay as written but draw nothing)
        cols = None
        if env == "array":
            self._sk()
            if self.p >= self.n or self.t[self.p] != "{":
                raise _LatexError("unbalanced")
            spec = self._raw_group()
            aligns = []
            for ch in spec:
                if ch == "|":
                    continue
                if ch not in "lcr":
                    raise _LatexError("unsupported_environment", env)
                aligns.append({"l": "left", "c": "center",
                               "r": "right"}[ch])
            if not aligns:
                raise _LatexError("unsupported_environment", env)
            cols = " ".join(aligns)
        bs = self.p
        d = 1
        while self.p < self.n:
            if self.t[self.p:self.p + 5] == "\\begin":
                d += 1
                self.p += 5
                self._sk()
                if self.p < self.n and self.t[self.p] == "{":
                    while self.p < self.n and self.t[self.p] != "}":
                        self.p += 1
                    if self.p < self.n:
                        self.p += 1
            elif self.t[self.p:self.p + 4] == "\\end":
                d -= 1
                if d == 0:
                    break
                self.p += 4
                self._sk()
                if self.p < self.n and self.t[self.p] == "{":
                    while self.p < self.n and self.t[self.p] != "}":
                        self.p += 1
                    if self.p < self.n:
                        self.p += 1
            else:
                self.p += 1
        if self.p >= self.n:
            raise _LatexError("unbalanced")
        body = self.t[bs:self.p]
        self.p += 4
        self._sk()
        if self.p < self.n and self.t[self.p] == "{":
            while self.p < self.n and self.t[self.p] != "}":
                self.p += 1
            if self.p < self.n:
                self.p += 1
        rows = []
        cur = []
        db = 0
        for c in body:
            if c == "{":
                db += 1
                cur.append(c)
            elif c == "}":
                db -= 1
                cur.append(c)
            elif db == 0 and body[len("".join(cur)):len("".join(cur)) + 2] if False else False:
                pass
            else:
                cur.append(c)
        # split rows by \\
        raw_rows = re.split(r'\\\\', body)
        table_rows = []
        for rr in raw_rows:
            cells = re.split(r'&', rr)
            parsed = []
            for cell in cells:
                cell = cell.strip()
                if cell:
                    ce = _LatexParser(cell, self.macros,
                                      self.macro_stack).parse()
                    if len(ce) == 0:
                        parsed.append("<mtd></mtd>")
                    elif len(ce) == 1:
                        parsed.append("<mtd>%s</mtd>" % ce[0])
                    else:
                        parsed.append("<mtd><mrow>%s</mrow></mtd>" % "".join(ce))
                else:
                    parsed.append("<mtd></mtd>")
            table_rows.append("<mtr>%s</mtr>" % "".join(parsed))
        table_open = "<mtable>" if cols is None else \
            '<mtable columnalign="%s">' % cols
        mt = "%s%s</mtable>" % (table_open, "".join(table_rows))
        if env in ("matrix", "array"):
            return mt
        if env == "pmatrix":
            return '<mrow><mo fence="true" stretchy="true">(</mo>%s<mo fence="true" stretchy="true">)</mo></mrow>' % mt
        if env in ("bmatrix",):
            return '<mrow><mo fence="true" stretchy="true">[</mo>%s<mo fence="true" stretchy="true">]</mo></mrow>' % mt
        if env == "Bmatrix":
            return '<mrow><mo fence="true" stretchy="true">{</mo>%s<mo fence="true" stretchy="true">}</mo></mrow>' % mt
        if env == "vmatrix":
            return '<mrow><mo fence="true" stretchy="true">|</mo>%s<mo fence="true" stretchy="true">|</mo></mrow>' % mt
        if env == "cases":
            return '<mrow><mo fence="true" stretchy="true">{</mo><mtable columnalign="left">%s</mtable></mrow>' % "".join(table_rows)
        if env in ("aligned", "split"):
            return '<mrow><mtable columnalign="right left">%s</mtable></mrow>' % "".join(table_rows)
        if env in ("gather", "gathered"):
            return '<mrow><mtable columnalign="center">%s</mtable></mrow>' % "".join(table_rows)
        raise _LatexError("unsupported_environment", env)

    def _parse_left(self):
        """Parse \\left ... \\right ... and return an mrow with fences."""
        self._sk()
        # Read the opening fence char (the invisible fence returns None)
        open_char = self._read_fence()
        # Parse content until \right
        content = self._grp_stop_at_right()
        if content is None:
            raise _LatexError("unbalanced")
        # Read \right
        self._sk()
        if self.t[self.p:self.p + 6] != "\\right":
            raise _LatexError("unbalanced")
        self.p += 6
        self._sk()
        close_char = self._read_fence()
        parts = ""
        if open_char is not None:
            parts += '<mo fence="true" stretchy="true">%s</mo>' % open_char
        parts += "".join(content)
        if close_char is not None:
            parts += '<mo fence="true" stretchy="true">%s</mo>' % close_char
        return "<mrow>%s</mrow>" % parts

    def _read_fence(self):
        """Read one fence character after \\left or \\right."""
        if self.p >= self.n:
            raise _LatexError("unbalanced")
        c = self.t[self.p]
        if c == "\\":
            # \{ \} \| \langle \rangle \lfloor ... (the named fences and
            # the three characters the backslash may carry directly)
            self.p += 1
            if self.p < self.n and self.t[self.p] in _LATEX_LEFT_FENCE_CHARS:
                fence = _LATEX_LEFT_FENCE_CHARS[self.t[self.p]]
                self.p += 1
                return fence
            name = ""
            while self.p < self.n and self.t[self.p].isalpha():
                name += self.t[self.p]
                self.p += 1
            fence = _LATEX_LEFT_FENCES.get(name)
            if fence is None:
                raise _LatexError("unsupported_command")
            return fence
        if c == ".":
            self.p += 1
            return None  # no fence
        self.p += 1
        return c

    def _grp_stop_at_right(self):
        """Parse elements until \\right is found. Returns list or None."""
        out = []
        while self.p < self.n:
            self._sk()
            if self.p >= self.n:
                return None
            if self.t[self.p:self.p + 6] == "\\right":
                return out
            c = self.t[self.p]
            if c == "\\":
                pre = self._peek_name()
                # the safe subset only: the style switches scope the
                # rest of a group, which the `\right` scan cannot hand
                # over
                if pre is not None and pre not in ("displaystyle",
                                                   "textstyle") and \
                        self._infix_pre(pre, out, None):
                    continue
                el = self._cmd()
                if el is not None:
                    out.append(el)
            elif c == "{":
                self.p += 1
                inner = self._grp("}")
                if self.p >= self.n or self.t[self.p] != "}":
                    return None
                self.p += 1
                out.append(inner[0] if len(inner) == 1 else
                           "<mrow></mrow>" if not inner else
                           "<mrow>" + "".join(inner) + "</mrow>")
            elif c.isdigit():
                num = ""
                while self.p < self.n and self.t[self.p].isdigit():
                    num += self.t[self.p]
                    self.p += 1
                if self.p < self.n and self.t[self.p] == ".":
                    num += "."
                    self.p += 1
                    while self.p < self.n and self.t[self.p].isdigit():
                        num += self.t[self.p]
                        self.p += 1
                out.append("<mn>%s</mn>" % num)
            elif c.isalpha():
                out.append("<mi>%s</mi>" % c)
                self.p += 1
            elif c == "+":
                out.append("<mo>+</mo>")
                self.p += 1
            elif c == "-":
                out.append("<mo>\u2212</mo>")
                self.p += 1
            elif c == "=":
                out.append("<mo>=</mo>")
                self.p += 1
            elif c in "()[]":
                out.append('<mo fence="true" stretchy="false">%s</mo>' % c)
                self.p += 1
            elif c == " ":
                self.p += 1
            else:
                out.append("<mo>%s</mo>" % c)
                self.p += 1
            # sub/sup
            if out and out[-1] is not None:
                while self.p < self.n and self.t[self.p] in "^_":
                    base = out[-1]
                    is_lim = False
                    m = re.match(r"<mo>(.)</mo>", base)
                    if m:
                        sym = m.group(1)
                        for nm, sp in _LATEX_BIGOPS.items():
                            if sp == sym and nm in _LATEX_LIMITS:
                                is_lim = True
                                break
                        if sym in "\u222b\u222e":
                            is_lim = False
                    subs = []
                    while self.p < self.n and self.t[self.p] in "^_":
                        is_sup = self.t[self.p] == "^"
                        self.p += 1
                        self._sk()
                        subs.append((is_sup, self._arg()))
                    if not subs:
                        continue
                    out.pop()
                    sub_a = sup_a = None
                    for is_sup, a in subs:
                        if is_sup:
                            sup_a = a
                        else:
                            sub_a = a
                    if is_lim:
                        if sub_a and sup_a:
                            out.append("<munderover>%s%s%s</munderover>" % (base, sub_a, sup_a))
                        elif sub_a:
                            out.append("<munder>%s%s</munder>" % (base, sub_a))
                        elif sup_a:
                            out.append("<mover>%s%s</mover>" % (base, sup_a))
                    else:
                        if sub_a and sup_a:
                            out.append("<msubsup>%s%s%s</msubsup>" % (base, sub_a, sup_a))
                        elif sub_a:
                            out.append("<msub>%s%s</msub>" % (base, sub_a))
                        elif sup_a:
                            out.append("<msup>%s%s</msup>" % (base, sup_a))
        return None


MATHML_REASON_WORDS = ("unsupported_command", "unsupported_environment",
                       "unbalanced", "empty", "macro_recursion")


def _new_math_stats():
    """A fresh math summary dict (the shape the exports return)."""
    return {"rendered": 0, "not_rendered": 0,
            "reasons": {"empty": 0, "unbalanced": 0,
                        "unsupported_command": 0,
                        "unsupported_environment": 0}}


def _new_highlight_stats():
    """A fresh highlight counter dict (the shape the exports sum)."""
    return {"blocks": 0, "languages": {}, "plain": 0}


def _highlight_result(stats):
    """The return-value form of one highlight counter dict (the
    languages ride the ascending order)."""
    return {"blocks": stats["blocks"],
            "languages": {lang: stats["languages"][lang]
                          for lang in sorted(stats["languages"])},
            "plain": stats["plain"]}


def latex_to_mathml(latex, *, display=False):
    """Convert a LaTeX math expression to MathML.

    Returns a dict with keys (sorted): ``command`` (the name of the
    first command or environment that stopped the render, ``None`` for
    the other reasons), ``mathml`` (string, empty if not rendered),
    ``reason`` (string or None) and ``state`` ("rendered" or
    "not_rendered"). Standard library only. Deterministic. Pure
    function.
    """
    if not latex or not latex.strip():
        return {"command": None, "mathml": "", "reason": "empty",
                "state": "not_rendered"}
    try:
        parser = _LatexParser(latex)
        elements = parser.parse()
        if not elements:
            return {"command": None, "mathml": "", "reason": "empty",
                    "state": "not_rendered"}
        if len(elements) == 1:
            inner = elements[0]
        else:
            inner = "<mrow>" + "".join(elements) + "</mrow>"
        esc = latex.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        tag = '<math xmlns="http://www.w3.org/1998/Math/MathML"'
        if display:
            tag += ' display="block"'
        tag += ">"
        return {"command": None,
                "mathml": tag + "<semantics>" + inner +
                '<annotation encoding="application/x-tex">' + esc +
                "</annotation></semantics></math>",
                "reason": None, "state": "rendered"}
    except _LatexError as e:
        return {"command": e.command, "mathml": "", "reason": e.reason,
                "state": "not_rendered"}
    except Exception:
        return {"command": None, "mathml": "", "reason": "unsupported_command",
                "state": "not_rendered"}


# ---- 0.29.0: the unicode fallback of the simple expressions ---------------
# the superscript and the subscript characters the digits and a part of
# the letters carry in Unicode (the letters without a Unicode form stay
# out of the closed table and stop the conversion)
_MATH_SUPERSCRIPTS = {
    "0": "\u2070", "1": "\u00b9", "2": "\u00b2", "3": "\u00b3",
    "4": "\u2074", "5": "\u2075", "6": "\u2076", "7": "\u2077",
    "8": "\u2078", "9": "\u2079", "+": "\u207a", "-": "\u207b",
    "=": "\u207c", "(": "\u207d", ")": "\u207e", "n": "\u207f",
    "a": "\u1d43", "b": "\u1d47", "c": "\u1d9c", "d": "\u1d48",
    "e": "\u1d49", "f": "\u1da0", "g": "\u1d4d", "h": "\u02b0",
    "i": "\u2071", "j": "\u02b2", "k": "\u1d4f", "l": "\u02e1",
    "m": "\u1d50", "o": "\u1d52", "p": "\u1d56", "r": "\u02b3",
    "s": "\u02e2", "t": "\u1d57", "u": "\u1d58", "v": "\u1d5b",
    "w": "\u02b7", "x": "\u02e3", "y": "\u02b8", "z": "\u1dbb",
}
_MATH_SUBSCRIPTS = {
    "0": "\u2080", "1": "\u2081", "2": "\u2082", "3": "\u2083",
    "4": "\u2084", "5": "\u2085", "6": "\u2086", "7": "\u2087",
    "8": "\u2088", "9": "\u2089", "+": "\u208a", "-": "\u208b",
    "=": "\u208c", "(": "\u208d", ")": "\u208e",
    "a": "\u2090", "e": "\u2091", "h": "\u2095", "i": "\u1d62",
    "j": "\u2c7c", "k": "\u2096", "l": "\u2097", "m": "\u2098",
    "n": "\u2099", "o": "\u2092", "p": "\u209a", "r": "\u1d63",
    "s": "\u209b", "t": "\u209c", "u": "\u1d64", "v": "\u1d65",
    "x": "\u2093",
}
_MATH_UNICODE_PLAIN = "+-=<>/|!':;,.*()[]?"
# the symbol commands the fallback keeps (the same maps the MathML
# conversion reads, so one command draws the same character in both)
_MATH_UNICODE_SYMBOLS = {}


class _LatexUnicode:
    """The converter of the simple expressions: every token must map
    (one unknown command, one unmappable letter, an environment and a
    leftover brace alike stop the whole conversion)."""

    def __init__(self, text):
        self.t = text
        self.p = 0
        self.n = len(text)

    def convert(self):
        out = self._group(None)
        if out is None:
            return None
        return out

    def _sk(self):
        while self.p < self.n and self.t[self.p] in " \t\n\r":
            self.p += 1

    def _group(self, stop):
        parts = []
        while self.p < self.n:
            self._sk()
            if self.p >= self.n:
                break
            c = self.t[self.p]
            if stop is not None and c == stop:
                break
            if c == "\\":
                el = self._cmd()
                if el is None:
                    return None
                if el:
                    parts.append(el)
            elif c == "{":
                self.p += 1
                inner = self._group("}")
                if inner is None or inner == "" or self.p >= self.n \
                        or self.t[self.p] != "}":
                    return None
                self.p += 1
                parts.append(inner)
            elif c in "^_":
                script = self._script(c)
                if script is None or not parts:
                    return None
                parts[-1] = parts[-1] + script
            elif c.isalpha() or c.isdigit() or c in _MATH_UNICODE_PLAIN:
                parts.append(c)
                self.p += 1
            else:
                return None
        if stop is not None and (self.p >= self.n or self.t[self.p] != stop):
            return None
        return "".join(parts)

    def _script(self, mark):
        self.p += 1
        self._sk()
        if self.p >= self.n:
            return None
        table = _MATH_SUPERSCRIPTS if mark == "^" else _MATH_SUBSCRIPTS
        if self.t[self.p] == "{":
            self.p += 1
            inner = self._group("}")
            if inner is None or inner == "" or self.p >= self.n \
                    or self.t[self.p] != "}":
                return None
            self.p += 1
            content = inner
        elif self.t[self.p] == "\\":
            content = self._cmd()
            if content is None:
                return None
        elif self.t[self.p].isalpha() or self.t[self.p].isdigit():
            content = self.t[self.p]
            self.p += 1
        else:
            return None
        out = ""
        for ch in content:
            if ch not in table:
                return None
            out += table[ch]
        return out

    def _cmd(self):
        self.p += 1
        if self.p >= self.n:
            return None
        c = self.t[self.p]
        if c in ",:; !":
            self.p += 1
            return ""
        name = ""
        while self.p < self.n and self.t[self.p].isalpha():
            name += self.t[self.p]
            self.p += 1
        if not name:
            return None
        if name in _LATEX_GREEK:
            return _LATEX_GREEK[name]
        if name in _MATH_UNICODE_SYMBOLS:
            return _MATH_UNICODE_SYMBOLS[name]
        if name == "sqrt":
            self._sk()
            if self.p < self.n and self.t[self.p] == "[":
                return None
            if self.p >= self.n or self.t[self.p] != "{":
                return None
            self.p += 1
            inner = self._group("}")
            if inner is None or inner == "" or self.p >= self.n \
                    or self.t[self.p] != "}":
                return None
            self.p += 1
            return "\u221a(" + inner + ")"
        if name in ("frac", "dfrac", "tfrac"):
            num = self._one_char_group()
            den = self._one_char_group()
            if num is None or den is None:
                return None
            return num + "/" + den
        return None

    def _one_char_group(self):
        """The content of one braced group when it reduces to exactly
        one character (the closed `\\frac` rule of the fallback)."""
        self._sk()
        if self.p >= self.n or self.t[self.p] != "{":
            return None
        self.p += 1
        inner = self._group("}")
        if inner is None or len(inner) != 1 or self.p >= self.n \
                or self.t[self.p] != "}":
            return None
        self.p += 1
        return inner


_MATH_UNICODE_SYMBOLS.update(_LATEX_SYMBOLS)
_MATH_UNICODE_SYMBOLS.update(_LATEX_MI_SYMBOLS)
_MATH_UNICODE_SYMBOLS.update(_LATEX_MI_MORE)


def latex_to_unicode(latex):
    """Convert a simple LaTeX math expression to the Unicode text (the
    preview fallback of the surfaces without MathML).

    Returns ``{"text", "state"}`` with ``state`` ``"converted"`` or
    ``"not_converted"``; a formula that does not convert as a whole
    returns no text (no partial conversion).  Greek letters, the symbol
    commands, the superscript/subscript digits and letters, `\\sqrt{..}`
    and the one-character fractions convert.  Standard library only.
    Deterministic. Pure function.
    """
    if not isinstance(latex, str) or not latex.strip():
        return {"text": "", "state": "not_converted"}
    try:
        text = _LatexUnicode(latex).convert()
    except Exception:
        text = None
    if text is None or not text:
        return {"text": "", "state": "not_converted"}
    return {"text": text, "state": "converted"}


def _display_math_latex(lines):
    """The LaTeX body of one display-math node: the `$$` marks of the
    first and the last line go away (the same split the renderer and
    the math check run)."""
    first = lines[0].strip()
    last = lines[-1].strip()
    if first == "$$" and last == "$$":
        inner = "\n".join(lines[1:-1]).strip()
    elif first.startswith("$$") and last == "$$":
        inner = (first[2:] + "\n" +
                 "\n".join(lines[1:-1])).strip()
        if inner:
            inner += "\n"
        if len(lines) > 2:
            inner += last[:-2]
        inner = inner.strip()
    elif first == "$$" and last.endswith("$$"):
        inner = "\n".join(lines[1:-1]).strip()
        if inner:
            inner += "\n"
        inner += last[:-2].strip()
    else:
        # first starts with $$ and last ends with $$
        inner = (first[2:] + "\n" +
                 "\n".join(lines[1:-1]) +
                 ("\n" + last[:-2] if len(lines) > 2 else
                  last[:-2])).strip()
    return inner


def _html_render_math(node, math="raw", math_stats=None):
    """Render one display math node as a single multi-line HTML block.

    When ``math`` is ``"mathml"``, display math whose first line starts
    with ``$$`` and whose last line ends with ``$$`` is converted to
    MathML; everything else stays as the raw text.
    """
    raw = "\n".join(node["lines"])
    if math == "mathml":
        lines = node["lines"]
        first = lines[0].strip()
        last = lines[-1].strip()
        if first.startswith("$$") and last.endswith("$$") and \
                len(first) > 2 or first == "$$":
            # Extract the LaTeX content between the opening and closing $$
            inner = _display_math_latex(lines)
            r = latex_to_mathml(inner, display=True)
            if r["state"] == "rendered":
                if math_stats is not None:
                    math_stats["rendered"] += 1
                return ['<div class="math-block">%s</div>' % r["mathml"]]
            else:
                if math_stats is not None:
                    math_stats["not_rendered"] += 1
                    math_stats["reasons"][r["reason"]] = \
                        math_stats["reasons"].get(r["reason"], 0) + 1
                body = _html_escape(raw, with_quote=True)
                return ['<pre class="math">%s</pre>' % body]
    body = _html_escape(raw, with_quote=True)
    return ['<pre class="math">%s</pre>' % body]


def _html_inline_math_replacement(latex_text, math_stats, display=False):
    """Convert inline math `$...$` to MathML, or return the raw form."""
    r = latex_to_mathml(latex_text, display=display)
    if r["state"] == "rendered":
        if math_stats is not None:
            math_stats["rendered"] += 1
        return r["mathml"]
    else:
        if math_stats is not None:
            math_stats["not_rendered"] += 1
            math_stats["reasons"][r["reason"]] = \
                math_stats["reasons"].get(r["reason"], 0) + 1
        if display:
            return '<pre class="math">$$%s$$</pre>' % _html_escape(
                latex_text, with_quote=True)
        return '<code class="math">$%s$</code>' % _html_escape(
            latex_text, with_quote=True)


_SOLO_EMBED_RE = re.compile(r"!\[\[([^\]]*)\]\]")


def _block_marker_strip(text):
    """The 0.20.0 source pass for the block markers (default behavior;
    the notes without the markers come back unchanged).

    A `^ID` that follows one or more spaces at the end of the last line
    of a paragraph, a list item or a quote is carried away from the
    text and recorded as the anchor of that element (`blk-ID`, the
    first occurrence of an ID only).  A marker at the end of a heading
    line is carried away too and the heading keeps its own id, so no
    `blk-` anchor is recorded for it.  The callout, table, properties
    and rule lines and the verbatim ranges (the frontmatter, the code,
    the math, the hidden comment and the raw html block) keep their
    lines as written.  Returns (text, {line_no: ID}, {ID: True}) with
    the line numbers counted on the returned text.
    """
    nodes, lines = _parse_document(text)
    protected = set()
    for node in nodes:
        if node["type"] in ("frontmatter", "code", "math", "comment",
                            "html"):
            protected.update(range(node["start"] - 1, node["end"]))
    out = list(lines)
    anchors = {}
    markers = {}
    for node in nodes:
        ntype = node["type"]
        if ntype in ("frontmatter", "code", "math", "comment", "html",
                     "callout", "table", "properties", "rule"):
            continue
        if ntype == "heading":
            idx = node["start"] - 1
            m = _BLOCK_MARK_RE.search(out[idx])
            if m is not None:
                out[idx] = out[idx][:m.start()]
            continue
        if ntype == "list_item":
            idx = node["start"] - 1
        else:
            idx = node["end"] - 1
        m = _BLOCK_MARK_RE.search(out[idx])
        if m is None:
            continue
        out[idx] = out[idx][:m.start()]
        bid = m.group(1)
        if bid not in anchors:
            anchors[bid] = True
            markers[idx + 1] = bid
    return "\n".join(out), markers, anchors


def _attach_list_continuations(nodes, lines):
    """Mark the continuation block of one list item (the blank line and
    the more-indented lines after it) as the item's own content.

    The item node gains `extra_lines` and the block nodes the plain
    parse made from those lines gain `hidden`, because the exports
    render that block inside the item.  The other readers of the parse
    ride the plain nodes unchanged."""
    for pos, node in enumerate(nodes):
        if node["type"] != "list_item":
            continue
        bound = len(lines)
        nesting = node["nesting"]
        extra = []
        first = True
        taken = set()
        j = node["start"]
        while j < bound:
            if lines[j].strip() != "":
                break
            k = j + 1
            while k < bound and lines[k].strip() == "":
                k += 1
            if k >= bound:
                break
            nxt = lines[k]
            # one content indent rides the item; a deeper block (an
            # indented code line, as 0.24.0 shaped it) stays out
            if _indent_units(nxt[:len(nxt) - len(nxt.lstrip())]) \
                    != nesting + 1:
                break
            if _BULLET_RE.match(nxt) is not None or \
                    _ORDERED_RE.match(nxt) is not None:
                break
            if not first:
                extra.append("")
            first = False
            while k < bound and lines[k].strip() != "":
                extra.append(lines[k])
                taken.add(k)
                k += 1
            j = k
        if not extra:
            continue
        node["extra_lines"] = extra
        for other in nodes:
            if other is node:
                continue
            span = range(other["start"] - 1, other["end"])
            if span and all(r in taken for r in span):
                other["hidden"] = True


def render_html_body(text, ctx=None, *, math="raw", math_stats=None,
                     highlight=None, highlight_stats=None):
    """Render a note body to a self-contained HTML fragment.

    The fragment carries no ``<html>``, ``<head>`` or ``<body>`` element.
    Frontmatter and ``%%...%%`` comments are skipped, every other block
    becomes one HTML line (a code or math block keeps its inner newlines).
    Inline formatting follows a fixed rule set (bold, italic, strike, mark,
    inline code, inline math, markdown and wikilink forms, embeds, tags)
    and raw HTML is escaped, never interpreted. The same input always
    produces the same output.

    When ``ctx`` (a ``_HtmlInlineCtx``) is provided, wikilinks and embeds
    are resolved and rewritten (see ``export_vault``); otherwise the
    default behavior is unchanged.

    When ``math`` is ``"mathml"``, inline ``$...$`` and display
    ``$$...$$`` math are converted to MathML (rendered expressions only;
    unrendered ones keep the raw form); the counts accumulate into
    ``math_stats`` when one is passed.

    When ``highlight`` is ``"syntax"``, a fenced code block whose first
    info word names one of the ``HIGHLIGHT_LANGUAGES`` languages wraps
    its tokens in the fixed ``<span class="tok-X">`` forms, and the
    block counts accumulate into ``highlight_stats``
    (``blocks``/``languages``/``plain``) when one is passed.  Any other
    value keeps the plain escaped body (``None`` is the default).
    """
    norm = _normalize_text(text)
    nodes, norm_lines = _parse_document(norm)
    _attach_list_continuations(nodes, norm_lines)
    out = []
    seen_ids = set()
    if ctx is not None and highlight is not None:
        ctx.highlight_lang = highlight
        ctx.highlight_stats = highlight_stats
    if math == "mathml":
        if math_stats is None:
            math_stats = _new_math_stats()
    else:
        math_stats = None
    i = 0
    while i < len(nodes):
        node = nodes[i]
        ntype = node["type"]
        if ntype in ("frontmatter", "comment"):
            i += 1
            continue
        if node.get("hidden"):
            # 0.26.0: a continuation block that rides its list item
            # renders inside the item, so the block nodes stay out
            i += 1
            continue
        if ntype == "list_item":
            group = []
            while i < len(nodes) and nodes[i]["type"] == "list_item":
                group.append(nodes[i])
                i += 1
            out.extend(_html_render_list(group, seen_ids, ctx, math,
                                          math_stats, all_lines=norm_lines))
            continue
        if ntype == "heading":
            if node.get("setext"):
                # 0.24.0: a Setext heading carries the whole paragraph
                # (the lines joined with one blank)
                text_part = " ".join(
                    line.strip() for line in node["lines"])
            else:
                level = node["level"]
                text_part = node["lines"][0][level + 1:]
                # 0.24.0: the closing `#` run goes away when a blank
                # sits right before it (`## C#` keeps its `C#`)
                text_part = _strip_heading_tail_hash(text_part)
            level = node["level"]
            heading_id = _html_heading_id(text_part, seen_ids)
            if ctx is not None and ctx.embed_id_prefix:
                heading_id = ctx.embed_id_prefix + heading_id
            out.append('<h%d id="%s">%s</h%d>' % (
                level, _html_escape(heading_id, with_quote=True),
                _html_inline(text_part, ctx, math, math_stats, False),
                level))
        elif ntype == "paragraph":
            body = _paragraph_body_join(node["lines"])
            if ctx is not None and ctx.embeds == "expand":
                solo = _SOLO_EMBED_RE.fullmatch(body)
                if solo:
                    rendered = _render_embed_export(
                        solo.group(1), ctx, math, math_stats)
                    if rendered.startswith('<div class="embed-note">'):
                        out.append(rendered)
                        i += 1
                        continue
                    # not expanded: the same <p> form as keep
                    out.append("<p>%s</p>" % rendered)
                    i += 1
                    continue
            # 0.20.0: the block marker of the paragraph's last line
            # names this element (the expanded embed keeps its own
            # anchor namespace, so a solo embed paragraph stays as is)
            open_tag = "<p>"
            if ctx is not None and ctx.block_markers:
                bid = ctx.block_markers.get(node["end"])
                if bid is not None:
                    open_tag = '<p id="%s">' % _html_escape(
                        _blk_anchor_id(bid, ctx), with_quote=True)
            out.append("%s%s</p>" % (open_tag, _html_inline(
                body, ctx, math, math_stats, False)))
        elif ntype == "code":
            if node.get("indented"):
                # 0.24.0: an indented code block (no language, no
                # highlighting)
                if highlight is not None and highlight_stats is not None:
                    highlight_stats["plain"] += 1
                body = "\n".join(_html_escape(line, with_quote=True)
                                 for line in node["lines"])
                if body:
                    body += "\n"
                out.append("<pre><code>%s</code></pre>" % body)
            else:
                figure = None
                if ctx is not None and ctx.diagrams and \
                        _fence_info_word(node["lines"][0]) in \
                        ("mermaid", "chart"):
                    # 0.29.0: the figure of this document takes the next
                    # number (the marker id stays unique per document);
                    # 0.30.0: the chart fences ride the same figure form
                    ctx.diagram_seq += 1
                    figure = _diagram_figure(node, ctx.diagram_lang,
                                             "arrow-%d" % ctx.diagram_seq)
                if figure is not None:
                    out.append(figure)
                else:
                    hl = None
                    if highlight is not None:
                        hl = _highlight_fence_language(node["lines"][0])
                        if highlight_stats is not None:
                            if hl is None:
                                highlight_stats["plain"] += 1
                            else:
                                highlight_stats["blocks"] += 1
                                highlight_stats["languages"][hl] = \
                                    highlight_stats["languages"].get(hl, 0) + 1
                    out.extend(_html_render_code(node, hl))
        elif ntype == "math":
            out.extend(_html_render_math(node, math, math_stats))
        elif ntype == "rule":
            out.append("<hr>")
        elif ntype == "table":
            out.extend(_html_render_table(node, ctx, math, math_stats))
        elif ntype == "callout":
            out.extend(_html_render_callout(node, seen_ids, ctx, math,
                                             math_stats))
        elif ntype == "quote":
            out.extend(_html_render_quote(node, ctx, math, math_stats))
        elif ntype == "html":
            # 0.21.0: the paragraph that begins with `<` renders like
            # every other paragraph: the <p> fences, the inline
            # formatting, and the `<` characters escaped (raw HTML is
            # never interpreted).  0.20.0 kept the lines verbatim and
            # drew only the angle URLs as links.
            body = _paragraph_body_join(node["lines"])
            out.append("<p>%s</p>" % _html_inline(body, ctx, math,
                                                  math_stats, False))
        elif ntype == "properties":
            out.append("<p>%s</p>" % _html_escape(node["lines"][0]))
        i += 1
    return "\n".join(out) + "\n" if out else ""


def _html_title_from(body, note):
    """The title of the HTML page: the text of the first h1, or the file
    name without its extension."""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", body)
    if m:
        return _strip_inline_for_id(m.group(1))
    base = note.rsplit("/", 1)[-1]
    if base.lower().endswith(".md"):
        base = base[:-3]
    return base


# the internal mark of one hard line break: the paragraph join leaves
# it between the lines and the inline renderer turns it into <br> (the
# mark never reaches the output as text)
_HARD_BREAK_MARK = "\x00"


def _ends_with_hard_break(line):
    """Whether one paragraph line breaks before the next one: the line
    ends with two blanks or with an odd run of backslashes (the last
    backslash is the break marker; an even run is an escaped
    backslash)."""
    trimmed = line.rstrip()
    if len(line) - len(trimmed) >= 2:
        return True
    run = len(trimmed) - len(trimmed.rstrip("\\"))
    return run % 2 == 1


def _paragraph_body_join(lines):
    """The body of one paragraph: the lines join with one blank, and a
    line that ends with two blanks or one backslash breaks before the
    next line (the hard line break; the marker itself renders away)."""
    out = []
    for k, line in enumerate(lines):
        if k > 0:
            out.append(_HARD_BREAK_MARK
                       if _ends_with_hard_break(lines[k - 1]) else " ")
        text = line.strip()
        if text.endswith("\\") \
                and (len(text) - len(text.rstrip("\\"))) % 2 == 1:
            text = text[:-1]
        out.append(text)
    return "".join(out)


def _html_build_document(body, title, lang, extra_style=""):
    """The full HTML document (the doctype, head with title and style, body).

    ``extra_style`` is appended right after the fixed base CSS inside the
    same ``<style>`` element (the theme override)."""
    return ("<!doctype html>\n"
            '<html lang="%s">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            "<title>%s</title>\n"
            "<style>%s%s</style>\n"
            "</head>\n"
            "<body>\n"
            "%s"
            "</body>\n"
            "</html>\n") % (_html_escape(lang, with_quote=True),
                            _html_escape(title, with_quote=True),
                            _HTML_STYLE, extra_style, body)


def _html_spelling_list(folder):
    """The actual file-name spellings of one folder (for case-insensitive
    file systems). Returns a dict mapping the casefold name to its actual
    spelling."""
    out = {}
    try:
        for entry in os.scandir(folder):
            out[entry.name.casefold()] = entry.name
    except OSError:
        pass
    return out


def _html_alias_path(out_path, base_dir):
    """The next free alias of `out_path` (appends -2, -3, ... to the stem)."""
    parent = out_path.parent
    stem = out_path.stem
    suffix = out_path.suffix
    spellings = _html_spelling_list(parent)
    counter = 2
    while True:
        candidate = "%s-%d%s" % (stem, counter, suffix)
        if candidate.casefold() not in spellings:
            return parent / candidate
        counter += 1


# ---- 0.19.0: the footnote rendering (footnotes='render'; the 'raw'
# default keeps the 0.18.0 bytes).  The pass rides the rendered body of
# one page/chapter/slide: the definition paragraphs leave the body, the
# markers resolve against them, the referenced definitions gather into
# one section at the end of the body.

_FOOTNOTE_REF_RE = re.compile(r"\[\^([A-Za-z0-9_-]+)\]")
_FOOTNOTE_DEF_LINE_RE = re.compile(
    r"^<p>\[\^([A-Za-z0-9_-]+)\]: *(.*?)</p>$")
_FOOTNOTE_CODE_SPLIT_RE = re.compile(
    r"(<pre>.*?</pre>|<code[^>]*>.*?</code>|<math[^>]*>.*?</math>)",
    re.S)
_FOOTNOTE_BACK_ARROW = "\u21a9"
_FOOTNOTE_DEF_SRC_RE = re.compile(r"^ {0,3}\[\^([A-Za-z0-9_-]+)\]:")
_QUOTE_LIST_RUN_RE = re.compile(r"^(?:[-+*]|\d{1,9}[.)])\s")
_QUOTE_LIST_RUN_RE = re.compile(r"^(?:[-+*]|\d{1,9}[.)])\s")


def _footnote_def_split(text):
    """The `footnotes='render'` source pass (0.19.1): a `[^id]:` line
    that follows a definition block opens its own paragraph - the
    renderer would otherwise fold the adjacent definitions into one
    `<p>` and the later ones would ride the first footnote's body.  An
    indented line keeps riding the previous definition as before.
    0.26.0: an indented block that follows a blank line after a
    footnote definition rides the same footnote as its own paragraph
    (the lines become further definition rows of the same id); a line
    that follows the definition directly keeps riding the first
    paragraph.  The fences, the math blocks and the other verbatim
    ranges keep their lines (the block spans ride the same parser the
    renderer rides).  Inserting an empty line only ever separates two
    definitions, so the blank-separated source and the adjacent one
    render the same."""
    lines = text.split("\n")
    protected = set()
    nodes, _lines = _parse_document(text)
    for node in nodes:
        if node["type"] in ("frontmatter", "code", "math", "comment",
                            "html"):
            protected.update(range(node["start"] - 1, node["end"]))
    # 0.26.0: the indented-code rows that a footnote definition owns
    # leave the protection (they become the footnote's paragraphs)
    cont_rows = set()
    scan_open = False
    scan_blank = False
    for idx, line in enumerate(lines):
        if _FOOTNOTE_DEF_SRC_RE.match(line):
            scan_open = True
            scan_blank = False
        elif line.strip() == "" and scan_open:
            scan_blank = True
        elif line[:1] in (" ", "\t") and scan_open and line.strip():
            if scan_blank:
                cont_rows.add(idx)
        else:
            scan_open = False
    for node in nodes:
        if node["type"] == "code" and node.get("indented"):
            for idx in range(node["start"] - 1, node["end"]):
                if idx in cont_rows:
                    protected.discard(idx)
    out = []
    in_def = False
    current_id = None
    pending_cont = False
    for idx, line in enumerate(lines):
        if idx in protected:
            out.append(line)
            in_def = False
            pending_cont = False
            continue
        m = _FOOTNOTE_DEF_SRC_RE.match(line)
        if m is not None:
            if in_def:
                out.append("")
            in_def = True
            current_id = m.group(1)
            pending_cont = False
        elif line.strip() == "" and in_def:
            pending_cont = True
        elif line[:1] in (" ", "\t") and in_def and line.strip() \
                and pending_cont:
            # 0.26.0: the indented block after a blank line rides the
            # same footnote as its own paragraph (a second definition
            # row of the same id)
            out.append("")
            out.append("[^%s]: %s" % (current_id, line.strip()))
            continue
        elif line[:1] in (" ", "\t") and in_def:
            pass  # a direct continuation keeps riding (0.19.1)
        else:
            in_def = False
            pending_cont = False
        out.append(line)
    return "\n".join(out)


_INLINE_FOOTNOTE_RE = re.compile(r"\^\[([^\]\n]+)\]")


def _inline_footnote_split(text):
    """The `footnotes='render'` source pass for the inline footnotes: a
    `^[content]` marker becomes an anonymous `[^auto-N]` reference and
    its content joins the definitions at the end of the note.  The
    auto numbers skip the ids the note already carries, the content
    stays verbatim, and the verbatim ranges (frontmatter, code, math,
    comment, html) keep their text.  A `^` that does not open a
    one-line `[…]` pair stays as written."""
    used = set(_FOOTNOTE_REF_RE.findall(text))
    used.update(m.group(1) for m in
                (_FOOTNOTE_DEF_SRC_RE.match(line)
                 for line in text.split("\n")) if m is not None)
    protected = set()
    nodes, _lines = _parse_document(text)
    for node in nodes:
        if node["type"] in ("frontmatter", "code", "math", "comment",
                            "html"):
            protected.update(range(node["start"] - 1, node["end"]))
    lines = text.split("\n")
    defs = []
    counter = 0
    out = []
    for idx, line in enumerate(lines):
        if idx in protected:
            out.append(line)
            continue
        pieces = []
        pos = 0
        while True:
            m = _INLINE_FOOTNOTE_RE.search(line, pos)
            if m is None:
                break
            pieces.append(line[pos:m.start()])
            counter += 1
            while ("auto-%d" % counter) in used:
                counter += 1
            auto = "auto-%d" % counter
            used.add(auto)
            pieces.append("[^%s]" % auto)
            defs.append("[^%s]: %s" % (auto, m.group(1)))
            pos = m.end()
        pieces.append(line[pos:])
        out.append("".join(pieces))
    if defs:
        out.append("")
        out.extend(defs)
    return "\n".join(out)


class _FootnoteRun:
    """The footnote state of one render-mode pass: the definitions the
    body carries (the first one wins per id), the number each referenced
    definition took (the first-reference order, 1-based) and the
    undefined reference count (every marker without a definition)."""

    __slots__ = ("defs", "numbers", "undefined")

    def __init__(self):
        self.defs = {}
        self.numbers = {}
        self.undefined = 0


def _footnote_refs_html(text, run):
    """One non-code chunk of the body: a `[^id]` marker that rides a
    definition becomes the sup link (the number rides the first
    reference order; only the first marker carries the `id` attribute),
    a marker without one stays literal and counts as undefined."""
    out = []
    last = 0
    for m in _FOOTNOTE_REF_RE.finditer(text):
        fid = m.group(1)
        if fid not in run.defs:
            run.undefined += 1
            continue
        out.append(text[last:m.start()])
        last = m.end()
        if fid in run.numbers:
            out.append('<sup class="fnref"><a href="#fn-%s">%d</a></sup>'
                       % (fid, run.numbers[fid]))
        else:
            run.numbers[fid] = len(run.numbers) + 1
            out.append('<sup class="fnref"><a id="fnref-%s" href="#fn-%s">'
                       "%d</a></sup>" % (fid, fid, run.numbers[fid]))
    out.append(text[last:])
    return "".join(out)


def _footnote_render_pass(body):
    """The `footnotes='render'` pass over one rendered body fragment.

    The definition paragraphs (`<p>[^id]: …</p>` - the indented
    continuation lines ride the same paragraph, so they belong to the
    footnote) leave the body; the references take their numbers in the
    first-reference order, a re-reference shares the number without its
    own `id` attribute, a marker without a definition stays as written.
    The referenced definitions gather into one
    `<section class="footnotes">` at the end of the body in number
    order, each one's inline formatting rendered, closed with the back
    arrow.  A definition no marker refers to is not output.  Returns
    (body, counts) - the counts dict carries `rendered`, `undefined`
    and `unused`.  Deterministic; the code, the inline math and the
    rendered MathML never lose a marker."""
    run = _FootnoteRun()
    kept = []
    last_def_id = None
    for line in body.split("\n"):
        m = _FOOTNOTE_DEF_LINE_RE.match(line)
        if m is None:
            kept.append(line)
            last_def_id = None
            continue
        if m.group(1) not in run.defs:
            run.defs[m.group(1)] = [m.group(2)]
        elif last_def_id == m.group(1):
            # 0.26.0: the adjacent definition rows of one footnote
            # gather as its further paragraphs
            run.defs[m.group(1)].append(m.group(2))
        else:
            kept.append(line)  # a repeated definition stays a paragraph
        last_def_id = m.group(1)
    body = "\n".join(kept)
    chunks = _FOOTNOTE_CODE_SPLIT_RE.split(body)
    for idx in range(0, len(chunks), 2):
        chunks[idx] = _footnote_refs_html(chunks[idx], run)
    body = "".join(chunks)
    # the footnote bodies carry inline formatting - and their own
    # references may ride further definitions, so the bodies resolve
    # until no new reference numbers appear (a reference that only a
    # footnote body carries still draws its definition)
    done = set()
    while True:
        pending = [fid for fid in run.numbers if fid not in done]
        if not pending:
            break
        for fid in pending:
            done.add(fid)
            run.defs[fid] = [
                _footnote_refs_html(p, run) for p in run.defs[fid]]
    if run.numbers:
        items = []
        for fid in run.numbers:
            paras = run.defs[fid]
            if len(paras) == 1:
                items.append('<li id="fn-%s">%s <a href="#fnref-%s">%s</a></li>'
                             % (fid, paras[0], fid,
                                _FOOTNOTE_BACK_ARROW))
            else:
                items.append('<li id="fn-%s">%s <a href="#fnref-%s">%s</a></li>'
                             % (fid,
                                "".join("<p>%s</p>" % p for p in paras),
                                fid, _FOOTNOTE_BACK_ARROW))
        body = body + ('<section class="footnotes"><ol>%s</ol></section>'
                       % "".join(items)) + "\n"
    counts = {"rendered": len(run.numbers),
              "undefined": run.undefined,
              "unused": len(run.defs) - len(run.numbers)}
    return body, counts


def _page_size_rule(paper, orientation):
    """The `@page` rule one export page carries for the print paper and
    the orientation (an empty string when neither value is given).  The
    rule rides the very end of the page's <style> element, after the
    theme override and the other fixed strings."""
    words = []
    if paper is not None:
        words.append(_EXPORT_PAPER_LABEL[paper])
    if orientation is not None:
        words.append(orientation)
    if not words:
        return ""
    return "@page{size:%s}" % " ".join(words)


def _page_margin_rule(margin):
    """The `@page` margin rule one export page carries for the print
    margin (an empty string when no value is given).  The rule rides the
    very end of the page's <style> element, behind the sheet rule."""
    if margin is None:
        return ""
    return "@page{margin:%dmm}" % _EXPORT_MARGIN_MM[margin]


def export_html(vault, note, out_dir, *, on_exists="error", lang="ja",
                include_frontmatter=False, math="raw", toc=False,
                aliases=False, embeds="expand", theme="default",
                footnotes="render", highlight="none", paper=None,
                orientation=None, margin=None, diagrams=False):
    """Render one note to a self-contained HTML file.

    The output path is `out_dir / note` with the `.md` suffix replaced by
    `.html` (the folder structure is preserved). `on_exists` is ``error``
    (the default, returns `output_exists`), ``overwrite`` or ``alias``
    (appends `-2`, `-3`, ... to the stem). `out_dir` inside the vault is
    `output_inside_vault`. The original `.md` file is not touched. The
    same input always produces byte-identical output.

    ``math`` is ``"raw"`` (default) or ``"mathml"`` (converts LaTeX to
    MathML; with ``mathml`` the return value also carries the ``math``
    summary). ``toc=True`` inserts a table of contents after the first
    heading (when there are 2+ entries). With ``aliases=True``, a
    name-only link that no file name matches falls back to the frontmatter
    ``aliases`` values, so an alias link points at the page of the owning
    note (the written display text is kept). ``embeds`` is ``"keep"``
    (default) or ``"expand"``: with ``expand`` a note embed
    (``![[note]]``, ``![[note#heading]]``, ``![[note#^block]]``) that
    fills a whole paragraph is inlined as ``<div class="embed-note">``,
    nested embeds expand up to depth 3, and cycles, deeper embeds and
    missing fragments keep the ``<span class="embed">`` form. The
    return value carries ``embeds`` with the same keys and the same
    counting as `export_vault` (the two attachment states, the four
    expansion states with ``expand``).
    ``theme`` is ``"default"`` (the fixed style), ``"dark"`` or
    ``"print"``: a fixed override is appended right after the base CSS
    (any other value is ``invalid_arguments``).
    ``footnotes`` is ``"raw"`` (the default, the 0.18.0 bytes) or
    ``"render"``: the ``[^id]`` markers become superscript links, the
    ``[^id]: text`` definitions gather into one ``<section
    class="footnotes">`` at the end of the body, and the return value
    carries ``footnotes`` (``rendered``, ``undefined``, ``unused``).
    ``highlight`` is ``"none"`` (the default, the 0.20.0 bytes) or
    ``"syntax"``: a fenced code block whose first info word names one
    of the ``HIGHLIGHT_LANGUAGES`` languages wraps its tokens in the
    fixed ``<span class="tok-X">`` forms, the token colors ride the
    ``<style>`` element, and the return value carries ``highlight``
    (``blocks``, ``languages``, ``plain``).  A paragraph that begins
    with ``<`` renders like every other paragraph (the ``<p>`` fences,
    the inline formatting, and the escaped ``<``).
    An inline ``%%…%%`` comment renders away in every mode.
    ``paper`` (``a4``, ``a5``, ``b5``, ``letter``) and ``orientation``
    (``portrait``, ``landscape``) name the print sheet: when a value is
    given the export appends one ``@page`` rule at the very end of the
    ``<style>`` element (``@page{size:A4 landscape}`` with both, the
    sheet with ``paper`` only, the direction with ``orientation``
    only), so the browser print and the PDF export pick it; the margins
    stay untouched (the ``print`` theme's own ``@page`` margin rule
    stays and both rules apply), and any theme combines with any
    sheet.  ``margin`` (``narrow``, ``normal``, ``wide``) names the
    print margin: when a value is given one ``@page{margin:Xmm}`` rule
    (``narrow`` is 10mm, ``normal`` 18mm, ``wide`` 25mm) rides the very
    end of the ``<style>`` element, behind the sheet rule (the order is
    the size rule, then the margin rule), so the later rule wins over
    the print theme's own margin.  An unknown word (``paper``,
    ``orientation`` or ``margin``) is ``invalid_arguments``; without
    the values the 0.22.0 bytes stay.
    """
    if on_exists not in EXPORT_HTML_ON_EXISTS:
        return _error_dict("export-html", "invalid_option")
    if theme not in EXPORT_THEMES:
        return _error_dict("export-html", "invalid_arguments")
    if footnotes not in EXPORT_FOOTNOTES:
        return _error_dict("export-html", "invalid_arguments")
    if highlight not in EXPORT_HIGHLIGHT:
        return _error_dict("export-html", "invalid_arguments")
    if paper is not None and paper not in EXPORT_PAPER:
        return _error_dict("export-html", "invalid_arguments")
    if orientation is not None and orientation not in EXPORT_ORIENTATION:
        return _error_dict("export-html", "invalid_arguments")
    if margin is not None and margin not in EXPORT_MARGIN:
        return _error_dict("export-html", "invalid_arguments")
    if math not in ("raw", "mathml"):
        return _error_dict("export-html", "invalid_option")
    if embeds not in EXPORT_SITE_EMBEDS:
        return _error_dict("export-html", "invalid_option")
    root = Path(vault)
    if not root.exists():
        return _error_dict("export-html", "input_not_found")
    if not root.is_dir():
        return _error_dict("export-html", "not_a_directory")
    note_path = root.joinpath(*note.split("/"))
    if not note_path.exists() or not note_path.is_file():
        return _error_dict("export-html", "input_not_found")
    out_root = Path(out_dir)
    out_root_abs = os.path.abspath(out_root)
    vault_root_abs = os.path.abspath(root)
    if out_root_abs == vault_root_abs or \
            out_root_abs.startswith(vault_root_abs + os.sep):
        return _error_dict("export-html", "output_inside_vault")
    data = _read_note_bytes(note_path, DEFAULT_MAX_FILE_BYTES)[0]
    if data is None:
        return _error_dict("export-html", "input_not_found")
    text, decode_reason = _decode_policy(data)
    if decode_reason is not None:
        return _error_dict("export-html", "input_not_found")
    text = _normalize_text(text)
    body_text = text
    frontmatter_html = ""
    region = _frontmatter_region(text.split("\n"))
    if region is not None:
        lines = text.split("\n")
        fm_lines = lines[region[0]:region[1] + 1]
        body_text = "\n".join(lines[region[1] + 1:])
        if include_frontmatter:
            fm_raw = "\n".join(fm_lines)
            fm_escaped = _html_escape(fm_raw)
            frontmatter_html = '<pre class="frontmatter">%s</pre>\n' % fm_escaped
    # Set up a rendering context so embeds resolve
    loaded = _load_vault(vault)
    selected = {note}
    heading_ids = {}
    for n in loaded["notes"]:
        if n["rel"] == note:
            heading_ids[note] = _compute_heading_id_map(n["headings"])
            break
    ctx = _HtmlInlineCtx(loaded["index"], selected, heading_ids,
                         EXPORT_SITE_IMAGE_EXTS, aliases=aliases,
                         embeds=embeds,
                         note_text={n["rel"]: "\n".join(n["lines"])
                                    for n in loaded["notes"]})
    ctx.source_rel = note
    ctx.embed_chain = [note]
    ctx.diagram_seq = 0
    # 0.28.0: with --diagrams the mermaid fences render to the inline
    # SVG figures (the words follow the export language)
    ctx.diagrams = diagrams
    ctx.diagram_lang = "en" if lang == "en" else "ja"
    math_stats = _new_math_stats() if math == "mathml" else None
    if footnotes == "render":
        body_text = _inline_footnote_split(body_text)
        body_text = _footnote_def_split(body_text)
    # 0.20.0: the block markers carry away and name their elements
    # (the scan doubles as the anchor map of this page)
    body_text, markers, anchors = _block_marker_strip(body_text)
    ctx.block_anchors[note] = anchors
    ctx.block_markers = markers
    hl_stats = _new_highlight_stats() if highlight == "syntax" else None
    body = render_html_body(body_text, ctx=ctx, math=math,
                            math_stats=math_stats,
                            highlight=(highlight
                                       if highlight == "syntax" else None),
                            highlight_stats=hl_stats)
    ctx.block_markers = {}
    body = frontmatter_html + body
    # Table of contents
    if toc:
        toc_html = _build_toc(body, lang)
        if toc_html:
            body = _insert_toc(body, toc_html)
    fn_counts = None
    if footnotes == "render":
        body, fn_counts = _footnote_render_pass(body)
    title = _html_title_from(body, note)
    document = _html_build_document(
        body, title, lang,
        _THEME_OVERRIDES[theme]
        + (_FOOTNOTES_CSS
           if '<section class="footnotes">' in body else "")
        + (_CALLOUT_FOLD_CSS
           if '<details class="callout"' in body else "")
        + (_HIGHLIGHT_CSS[theme] if highlight == "syntax" else "")
        + _page_size_rule(paper, orientation)
        + _page_margin_rule(margin))
    rel_out = note
    if rel_out.lower().endswith(".md"):
        rel_out = rel_out[:-3]
    rel_out = rel_out + ".html"
    out_path = out_root.joinpath(*rel_out.split("/"))
    if out_path.exists() or (out_path.parent.exists() and
                             out_path.name.casefold() in
                             _html_spelling_list(out_path.parent)):
        if on_exists == "error":
            return _error_dict("export-html", "output_exists")
        elif on_exists == "alias":
            out_path = _html_alias_path(out_path, out_path.parent)
        # overwrite: keep out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(document.encode("utf-8"))
    rel_out_str = out_path.relative_to(out_root).as_posix()
    result = {"notes_version": NOTES_VERSION, "command": "export-html",
              "path": rel_out_str, "exit_code": 0}
    if math == "mathml":
        result["math"] = math_stats
    if fn_counts is not None:
        result["footnotes"] = fn_counts
    if hl_stats is not None:
        result["highlight"] = _highlight_result(hl_stats)
    result["embeds"] = dict(ctx.embed_counts)
    if embeds == "expand":
        result["embeds"].update(ctx.embed_expand_counts)
    return result


def _build_toc(body, lang):
    """Build a table of contents nav from the headings in `body`.

    Returns the HTML string, or empty string if fewer than 2 entries.
    The first heading, if it is an h1, is excluded (it is the title).
    """
    headings = []
    for m in re.finditer(r'<h(\d) id="([^"]*)">(.*?)</h\1>', body):
        level = int(m.group(1))
        hid = m.group(2)
        text = re.sub(r'<[^>]+>', '', m.group(3))
        headings.append((level, hid, text))
    if not headings:
        return ""
    # Exclude the first heading if it is h1 (title)
    start = 0
    if headings[0][0] == 1:
        start = 1
    entries = headings[start:]
    if len(entries) < 2:
        return ""
    heading_word = "目次" if lang == "ja" else "Contents"
    lines = ['<nav class="toc">', '<p>%s</p>' % heading_word, "<ul>"]
    prev_level = entries[0][0]
    in_nested = False
    for level, hid, text in entries:
        if level > prev_level and not in_nested:
            lines.append("<ul>")
            in_nested = True
        elif level <= prev_level and in_nested:
            lines.append("</ul>")
            lines.append("</li>")
            in_nested = False
        elif in_nested:
            pass  # stay nested
        lines.append('<li><a href="#%s">%s</a>' % (hid, text))
        prev_level = level
    if in_nested:
        lines.append("</ul>")
        lines.append("</li>")
    # Close remaining <li> tags
    # Actually each entry opens a <li> — we need to close them.
    # Let me redo this more carefully.
    lines = ['<nav class="toc">', '<p>%s</p>' % heading_word, "<ul>"]
    i = 0
    while i < len(entries):
        level, hid, text = entries[i]
        # Check if next entry is deeper (nested)
        if i + 1 < len(entries) and entries[i + 1][0] > level:
            lines.append('<li><a href="#%s">%s</a>' % (hid, text))
            lines.append("<ul>")
            # Add nested entries
            i += 1
            while i < len(entries) and entries[i][0] > level:
                lines.append('<li><a href="#%s">%s</a></li>' %
                             (entries[i][1], entries[i][2]))
                i += 1
            lines.append("</ul>")
            lines.append("</li>")
        else:
            lines.append('<li><a href="#%s">%s</a></li>' % (hid, text))
            i += 1
    lines.append("</ul>")
    lines.append("</nav>")
    return "\n".join(lines)


def _insert_toc(body, toc_html):
    """Insert the TOC after the first h1 heading, or at the start."""
    m = re.search(r'(<h1[^>]*>.*?</h1>\n)', body)
    if m:
        pos = m.end()
        return body[:pos] + toc_html + "\n" + body[pos:]
    return toc_html + "\n" + body


def _error_dict(command, word):
    return {"notes_version": NOTES_VERSION, "command": command,
            "error": word, "exit_code": 2}


def _compute_heading_id_map(heading_texts):
    """Map fold_key(heading_text) → first heading_id, in heading order.

    The first occurrence of each folded heading text wins (a duplicate
    heading gets a `-2`, `-3`, ... suffix in the body, but a link to that
    heading points at the first occurrence).
    """
    seen = set()
    out = {}
    for text in heading_texts:
        hid = _html_heading_id(text, seen)
        key = _fold_key(text)
        if key not in out:
            out[key] = hid
    return out


def _export_site_select(loaded, roots, hops, direction, component,
                        where, exclude, aliases=False,
                        command="export-site"):
    """The selection phase of export_vault (and export_epub).

    Returns (selected_set, error_dict). When roots is None the selection
    starts from every readable note; otherwise the roots must each be a
    readable note (else invalid_option). The component, hops, direction,
    where and exclude filters follow the pack_vault logic. With `aliases`,
    broken name-only links fall back to the frontmatter `aliases` values,
    so an alias link expands the selection like any resolved link.
    """
    notes_by_rel = {n["rel"]: n for n in loaded["notes"]}
    if roots is None:
        root_set = set(notes_by_rel.keys())
    else:
        root_set = set()
        for r in roots:
            if r not in notes_by_rel:
                return None, _error_dict(command, "invalid_option")
            root_set.add(r)
    if not root_set:
        return None, _error_dict(command, "invalid_option")

    rows = _resolved_rows(loaded, aliases=aliases)
    outgoing = {}
    incoming = {}
    for src, _l, _lt, dst in rows:
        if src == dst:
            continue
        outgoing.setdefault(src, set()).add(dst)
        incoming.setdefault(dst, set()).add(src)

    selected = set(root_set)
    if component:
        all_paths = sorted(notes_by_rel.keys())
        adjacency = {}
        for src, dsts in outgoing.items():
            adjacency.setdefault(src, set()).update(dsts)
            for d in dsts:
                adjacency.setdefault(d, set()).add(src)
        for d, srcs in incoming.items():
            adjacency.setdefault(d, set()).update(srcs)
            for s in srcs:
                adjacency.setdefault(s, set()).add(d)
        components = _weak_components(all_paths, adjacency)
        new_selected = set()
        for r in root_set:
            for comp in components:
                if r in comp:
                    new_selected.update(comp)
                    break
        selected = new_selected

    frontier = set(selected)
    for _ in range(hops):
        new_frontier = set()
        for path in frontier:
            if direction in ("out", "both"):
                for tgt in outgoing.get(path, ()):
                    if tgt not in selected:
                        selected.add(tgt)
                        new_frontier.add(tgt)
            if direction in ("in", "both"):
                for src in incoming.get(path, ()):
                    if src not in selected:
                        selected.add(src)
                        new_frontier.add(src)
        frontier = new_frontier
        if not frontier:
            break

    if where:
        specs = []
        for text in where:
            word, arg, reason = _parse_predicate(text)
            if reason is not None:
                return None, _error_dict(command, "invalid_option")
            specs.append((word, arg))
        matchers, _rows = _predicate_matchers(loaded, specs,
                                              aliases=aliases)
        selected = {rel for rel in selected
                    if rel in notes_by_rel and
                    all(match(notes_by_rel[rel]) for match in matchers)}

    if exclude:
        selected -= set(exclude)
    if not selected:
        return None, _error_dict(command, "invalid_option")
    return selected, None


_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _valid_calendar_date(text):
    """Whether ``YYYY-MM-DD`` names a real calendar day (leap years
    included)."""
    y, m, d = int(text[0:4]), int(text[5:7]), int(text[8:10])
    if m < 1 or m > 12 or d < 1:
        return False
    limit = _DAYS_IN_MONTH[m - 1]
    if m == 2 and y % 4 == 0 and (y % 100 != 0 or y % 400 == 0):
        limit = 29
    return d <= limit


def _note_date(rel, frontmatter):
    """The ``(year, month, day)`` of one note, or None.

    The frontmatter ``date`` comes first (``2026-11-28``, a quoted form,
    ``2026-11-28T09:30`` and ``2026-11-28 09:30`` are read, the date part
    only; a present but unusable value means no date, without falling
    back). Otherwise the file stem ``YYYY-MM-DD``. A date that is not a
    real calendar day is no date."""
    raw = frontmatter.get("date")
    if raw:
        text = raw.split(" ")[0]
        if "t" in text:
            text = text.split("t")[0]
        if _DATE_RE.fullmatch(text) and _valid_calendar_date(text):
            return (int(text[0:4]), int(text[5:7]), int(text[8:10]))
        return None
    stem = rel.rsplit("/", 1)[-1]
    if stem.lower().endswith(".md"):
        stem = stem[:-3]
    if _DATE_RE.fullmatch(stem) and _valid_calendar_date(stem):
        return (int(stem[0:4]), int(stem[5:7]), int(stem[8:10]))
    return None


def export_vault(vault, out_dir, *, roots=None, hops=1, direction="both",
                 component=False, where=None, exclude=None,
                 on_exists="error", lang="ja", include_frontmatter=False,
                 copy_attachments=True, math="raw", toc=False,
                 aliases=False, embeds="expand", tag_pages=False,
                 date_pages=False, theme="default", footnotes="render",
                 highlight="none", paper=None, orientation=None,
                 margin=None, diagrams=False):
    """Export an entire vault (or a selection) as interlinked static HTML.

    One ``X.html`` is written per selected ``X.md`` (same rendering as
    ``export_html``, plus link rewriting), a ``sitemap.html`` lists every
    page, and every attachment referenced by an embed of a selected note
    is copied byte-identical to the same relative path. The selection
    reuses the ``pack_vault`` logic; ``roots=None`` selects the whole
    vault. ``on_exists`` is ``error`` (the default) or ``overwrite``
    (``alias`` is refused with ``invalid_arguments``); ``out_dir`` must
    sit outside the vault. The return carries the page and attachment
    counts, the link and embed state counts, the sorted file list, and a
    stable ``manifest_sha256``. The same selection always produces the
    same output. With ``aliases=True``, a name-only link that no file name
    matches falls back to the frontmatter ``aliases`` values: the link
    counts and the backlinks follow the resolution, an alias link points
    at the page of the owning note, and the selection expansion follows it
    like any resolved link. With ``embeds='expand'``, a note embed that
    fills a whole paragraph is inlined as ``<div class="embed-note">`
    (nested embeds up to depth 3; cycles, deeper embeds and missing
    fragments keep the span form), and the ``embeds`` return value gains
    the ``expanded``, ``cycle``, ``depth_limit`` and ``fragment_missing``
    counts. With ``math='mathml'``, the return value also carries the
    ``math`` summary of all pages. With ``tag_pages=True``, a
    ``tags/index.html`` and one ``tags/NAME.html`` page per tag of the
    selected notes are added (the same tag rules as ``tags_vault``), every
    tagged note page carries a ``<nav class="note-tags">`` before the
    backlinks nav, the sitemap links the tag index, and the return value
    carries ``tag_pages`` (the number of tag pages without the index).
    With ``date_pages=True``, a ``dates/index.html`` and one
    ``dates/YYYY-MM.html`` page per month of the dated selected notes are
    added (the frontmatter ``date`` first, else a ``YYYY-MM-DD`` file
    stem), every dated note page carries a ``<nav class="note-date">``
    before the tag nav, the sitemap links the date index, and the return
    value carries ``date_pages`` (the number of month pages without the
    index). ``theme`` is ``"default"`` (the fixed style), ``"dark"`` or
    ``"print"``: a fixed override is appended right after the base CSS on
    every page (any other value is ``invalid_arguments``).
    ``footnotes`` is ``"raw"`` (the default, the 0.18.0 bytes) or
    ``"render"``: the ``[^id]`` markers become superscript links, each
    note's ``[^id]: text`` definitions gather into one ``<section
    class="footnotes">`` at the end of its body (before the site
    navs), the return value carries ``footnotes`` (``rendered``,
    ``undefined``, ``unused``, summed over every selected note), and the
    footnote CSS rides every page's ``<style>``. An inline ``%%…%%``
    comment renders away on every page. ``highlight`` is ``"none"``
    (the default, the 0.20.0 bytes) or ``"syntax"``: the fenced code of
    the ``HIGHLIGHT_LANGUAGES`` languages wraps its tokens in the fixed
    ``<span class="tok-X">`` forms on every page, the token colors ride
    every page's ``<style>``, and the return value carries ``highlight``
    (``blocks``, ``languages``, ``plain``, summed over every selected
    note, the expanded embeds included). ``paper`` (``a4``, ``a5``,
    ``b5``, ``letter``) and ``orientation`` (``portrait``,
    ``landscape``) name the print sheet: when a value is given every
    page (the sitemap and the tag and date pages included) appends one
    ``@page`` rule at the very end of its ``<style>`` element, so the
    browser print and the PDF export pick it; the margins stay
    untouched (the ``print`` theme's own ``@page`` margin rule stays
    and both rules apply).  ``margin`` (``narrow``, ``normal``,
    ``wide``) names the print margin: when a value is given every page
    appends one ``@page{margin:Xmm}`` rule (``narrow`` is 10mm,
    ``normal`` 18mm, ``wide`` 25mm) at the very end of its
    ``<style>`` element, behind the sheet rule (the order is the size
    rule, then the margin rule).  An unknown word (``paper``,
    ``orientation`` or ``margin``) is ``invalid_arguments``; without
    the values the 0.22.0 bytes stay.
    """
    if on_exists == "alias":
        return _error_dict("export-site", "invalid_arguments")
    if on_exists not in EXPORT_SITE_ON_EXISTS:
        return _error_dict("export-site", "invalid_option")
    if math not in ("raw", "mathml"):
        return _error_dict("export-site", "invalid_option")
    if embeds not in EXPORT_SITE_EMBEDS:
        return _error_dict("export-site", "invalid_option")
    if theme not in EXPORT_THEMES:
        return _error_dict("export-site", "invalid_arguments")
    if footnotes not in EXPORT_FOOTNOTES:
        return _error_dict("export-site", "invalid_arguments")
    if highlight not in EXPORT_HIGHLIGHT:
        return _error_dict("export-site", "invalid_arguments")
    if paper is not None and paper not in EXPORT_PAPER:
        return _error_dict("export-site", "invalid_arguments")
    if orientation is not None and orientation not in EXPORT_ORIENTATION:
        return _error_dict("export-site", "invalid_arguments")
    if margin is not None and margin not in EXPORT_MARGIN:
        return _error_dict("export-site", "invalid_arguments")
    if direction not in PACK_DIRECTIONS:
        return _error_dict("export-site", "invalid_option")
    if hops < 0 or not isinstance(hops, int) or isinstance(hops, bool):
        return _error_dict("export-site", "invalid_option")
    root = Path(vault)
    if not root.exists():
        return _error_dict("export-site", "input_not_found")
    if not root.is_dir():
        return _error_dict("export-site", "not_a_directory")
    out_root = Path(out_dir)
    out_root_abs = os.path.abspath(out_root)
    vault_root_abs = os.path.abspath(root)
    if out_root_abs == vault_root_abs or \
            out_root_abs.startswith(vault_root_abs + os.sep):
        return _error_dict("export-site", "output_inside_vault")

    loaded = _load_vault(vault)
    notes_by_rel = {n["rel"]: n for n in loaded["notes"]}

    # sitemap collision: a note named sitemap.md or an attachment named
    # sitemap.html would collide with the generated sitemap.
    for note in loaded["notes"]:
        if note["rel"].lower() == "sitemap.md":
            return _error_dict("export-site", "output_collision")
    for att in loaded["attachments"]:
        if att["rel"].lower() == "sitemap.html":
            return _error_dict("export-site", "output_collision")

    selected, err = _export_site_select(loaded, roots, hops, direction,
                                        component, where, exclude,
                                        aliases=aliases)
    if err is not None:
        return err
    selected_list = _fold_sorted(selected)

    # the tags of the selected notes (the same reading tags_vault uses)
    tag_word = EXPORT_SITE_TAG_HEADINGS.get(
        lang, EXPORT_SITE_TAG_HEADINGS["ja"])
    tag_notes = {}
    if tag_pages:
        for rel in selected_list:
            for key in notes_by_rel[rel]["tag_data"]["names"]:
                tag_notes.setdefault(key, []).append(rel)
    date_word = EXPORT_SITE_DATE_HEADINGS.get(
        lang, EXPORT_SITE_DATE_HEADINGS["ja"])
    date_nav_word = EXPORT_SITE_DATE_NAV_HEADINGS.get(
        lang, EXPORT_SITE_DATE_NAV_HEADINGS["ja"])
    date_notes = {}
    if date_pages:
        for rel in selected_list:
            day = _note_date(rel, notes_by_rel[rel]["frontmatter"])
            if day is not None:
                date_notes.setdefault(day, []).append(rel)
    date_months = sorted({(y, m) for (y, m, _d) in date_notes})

    # heading ID maps per selected note (for heading fragment hrefs)
    heading_ids = {}
    for rel in selected_list:
        heading_ids[rel] = _compute_heading_id_map(
            notes_by_rel[rel]["headings"])

    # backlinks: for each selected note, the selected notes that link to it
    backlinks = {rel: set() for rel in selected}
    for note in loaded["notes"]:
        src = note["rel"]
        if src not in selected:
            continue
        for _line_no, link_type, raw_target in note["links"]:
            state, target = _resolve_one(link_type, raw_target, src,
                                         loaded["index"], aliases=aliases)
            if state == "resolved" and target in selected and target != src:
                backlinks[target].add(src)

    ctx = _HtmlInlineCtx(loaded["index"], selected, heading_ids,
                         EXPORT_SITE_IMAGE_EXTS, aliases=aliases,
                         embeds=embeds,
                         note_text={n["rel"]: "\n".join(n["lines"])
                                    for n in loaded["notes"]})
    # 0.28.0: with --diagrams the mermaid fences render to the inline
    # SVG figures (the words follow the export language)
    ctx.diagrams = diagrams
    ctx.diagram_lang = "en" if lang == "en" else "ja"
    # 0.20.0: the `blk-` anchor map of every selected page, read from
    # the loaded text (the frontmatter rides protected in the scan, so
    # the anchor set matches the rendered bodies)
    for rel in selected_list:
        _t, _m, _a = _block_marker_strip(
            "\n".join(notes_by_rel[rel]["lines"]))
        ctx.block_anchors[rel] = _a
    extra = _THEME_OVERRIDES[theme]
    extra += _HIGHLIGHT_CSS[theme] if highlight == "syntax" else ""
    page_rule = _page_size_rule(paper, orientation) \
        + _page_margin_rule(margin)
    fn_totals = {"rendered": 0, "undefined": 0, "unused": 0}
    math_stats = _new_math_stats() if math == "mathml" else None
    hl_stats = _new_highlight_stats() if highlight == "syntax" else None

    # pass 1: render each body and compute the title
    rendered = {}
    titles = {}
    for rel in selected_list:
        p = root.joinpath(*rel.split("/"))
        data, reason = _read_note_bytes(p, DEFAULT_MAX_FILE_BYTES)
        if reason is not None:
            return _error_dict("export-site", "input_not_found")
        text, decode_reason = _decode_policy(data)
        if decode_reason is not None:
            return _error_dict("export-site", "input_not_found")
        text = _normalize_text(text)
        body_text = text
        frontmatter_html = ""
        region = _frontmatter_region(text.split("\n"))
        if region is not None:
            lines = text.split("\n")
            fm_lines = lines[region[0]:region[1] + 1]
            body_text = "\n".join(lines[region[1] + 1:])
            if include_frontmatter:
                fm_raw = "\n".join(fm_lines)
                fm_escaped = _html_escape(fm_raw)
                frontmatter_html = \
                    '<pre class="frontmatter">%s</pre>\n' % fm_escaped
        ctx.source_rel = rel
        ctx.embed_chain = [rel]
        ctx.embed_depth = 0
        ctx.embed_counter = 0
        ctx.diagram_seq = 0
        if footnotes == "render":
            body_text = _inline_footnote_split(body_text)
            body_text = _footnote_def_split(body_text)
        # 0.20.0: the block markers of this body carry away before the
        # render and name their elements
        body_text, markers, _anchors = _block_marker_strip(body_text)
        ctx.block_markers = markers
        body = render_html_body(body_text, ctx=ctx, math=math,
                                math_stats=math_stats,
                                highlight=(highlight
                                           if highlight == "syntax"
                                           else None),
                                highlight_stats=hl_stats)
        ctx.block_markers = {}
        body = frontmatter_html + body
        # Table of contents
        if toc:
            toc_html = _build_toc(body, lang)
            if toc_html:
                body = _insert_toc(body, toc_html)
        if footnotes == "render":
            body, fn_counts = _footnote_render_pass(body)
            for key in fn_totals:
                fn_totals[key] += fn_counts[key]
        title = _html_title_from(body, rel)
        rendered[rel] = body
        titles[rel] = title

    # pass 2: build each document with the backlinks nav appended
    pages = {}
    backlink_heading = EXPORT_SITE_BACKLINK_HEADINGS.get(
        lang, EXPORT_SITE_BACKLINK_HEADINGS["ja"])
    for rel in selected_list:
        body = rendered[rel]
        title = titles[rel]
        if date_pages:
            day = _note_date(rel, notes_by_rel[rel]["frontmatter"])
            if day is not None:
                folder = rel.rsplit("/", 1)[0] if "/" in rel else "."
                month_href = posixpath.relpath(
                    "dates/%04d-%02d.html" % (day[0], day[1]), folder)
                date_str = "%04d-%02d-%02d" % day
                body = body + (
                    '<nav class="note-date"><p>%s</p><p><a href="%s">%s'
                    '</a></p></nav>' % (
                        _html_escape(date_nav_word),
                        _html_escape(month_href + "#" + date_str,
                                     with_quote=True),
                        _html_escape(date_str)))
        if tag_pages:
            keys = notes_by_rel[rel]["tag_data"]["names"]
            if keys:
                folder = rel.rsplit("/", 1)[0] if "/" in rel else "."
                items = ""
                for key in keys:
                    href = posixpath.relpath("tags/" + key + ".html",
                                             folder)
                    items += '<li><a href="%s">%s</a></li>' % (
                        _html_escape(href, with_quote=True),
                        _html_escape(key))
                body = body + ('<nav class="note-tags"><p>%s</p><ul>%s'
                               '</ul></nav>' % (_html_escape(tag_word),
                                               items))
        bl_sources = sorted(backlinks[rel])
        if bl_sources:
            bl_lines = ['<nav class="backlinks"><p>%s</p><ul>'
                        % _html_escape(backlink_heading)]
            for src in bl_sources:
                src_href = _url_encode_path(_relative_html_path(rel, src))
                src_title = titles.get(src, _note_name(src))
                bl_lines.append('<li><a href="%s">%s</a></li>' % (
                    _html_escape(src_href, with_quote=True),
                    _html_escape(src_title)))
            bl_lines.append("</ul></nav>")
            body = body + "".join(bl_lines)
        # 0.20.0: the foldable-callout CSS rides only the pages that
        # carry one (the other pages keep the 0.19.1 style bytes); the
        # 0.22.0 `@page` sheet rule rides the very end of the style
        page_extra = extra + (_FOOTNOTES_CSS
                              if '<section class="footnotes">' in body
                              else "") + (_CALLOUT_FOLD_CSS
                                          if '<details class="callout"'
                                          in body else "") + page_rule
        document = _html_build_document(body, title, lang, page_extra)
        rel_out = rel
        if rel_out.lower().endswith(".md"):
            rel_out = rel_out[:-3]
        rel_out = rel_out + ".html"
        pages[rel_out] = document.encode("utf-8")

    # sitemap
    sitemap_title = EXPORT_SITE_SITEMAP_TITLES.get(
        lang, EXPORT_SITE_SITEMAP_TITLES["ja"])
    sm_lines = ["<h1>%s</h1>" % _html_escape(sitemap_title), "<ul>"]
    for rel in selected_list:
        page_path = rel[:-3] + ".html" if rel.lower().endswith(".md") \
            else rel + ".html"
        title = titles.get(rel, _note_name(rel))
        sm_lines.append('<li><a href="%s">%s</a></li>' % (
            _html_escape(_url_encode_path(page_path), with_quote=True),
            _html_escape(title)))
    if tag_pages:
        sm_lines.append('<li><a href="tags/index.html">%s</a></li>' % (
            _html_escape(tag_word)))
    if date_pages:
        sm_lines.append('<li><a href="dates/index.html">%s</a></li>' % (
            _html_escape(date_word)))
    sm_lines.append("</ul>")
    sm_body = "\n".join(sm_lines) + "\n"
    sitemap_doc = _html_build_document(sm_body, sitemap_title, lang,
                                       extra + page_rule)
    pages["sitemap.html"] = sitemap_doc.encode("utf-8")

    # attachments referenced by embeds of selected notes
    attachments = {}
    for note in loaded["notes"]:
        src = note["rel"]
        if src not in selected:
            continue
        for _line_no, link_type, raw_target in note["links"]:
            # 0.26.0: the attachments a wikilink rides copy as well as
            # the ones an embed rides
            if link_type not in ("embed", "wikilink"):
                continue
            if ".." in raw_target:
                continue
            att_rel = _resolve_attachment_rel(raw_target, src,
                                              loaded["index"])
            if att_rel is not None and att_rel not in attachments:
                p = root.joinpath(*att_rel.split("/"))
                try:
                    attachments[att_rel] = p.read_bytes()
                except OSError:
                    return _error_dict("export-site", "input_not_found")

    # build the full file list and check on_exists before writing anything
    if tag_pages:
        if "index" in tag_notes:
            # the tag page of the tag named index would overwrite the
            # tags index itself
            return _error_dict("export-site", "output_collision")
        existing_paths = set(pages)
        if date_pages:
            existing_paths.add("dates/index.html")
            for (y, m) in date_months:
                existing_paths.add("dates/%04d-%02d.html" % (y, m))
        existing_paths.add("sitemap.html")
        if copy_attachments:
            existing_paths.update(attachments)
        folded_seen = {p.casefold(): p for p in existing_paths}
        for key in sorted(tag_notes):
            path = "tags/" + key + ".html"
            folded = path.casefold()
            if folded in folded_seen:
                return _error_dict("export-site", "output_collision")
            folded_seen[folded] = path
        index_lines = ["<h1>%s</h1>" % _html_escape(tag_word), "<ul>"]
        for key in sorted(tag_notes):
            index_lines.append('<li><a href="%s">%s</a> (%d)</li>' % (
                _html_escape(key + ".html", with_quote=True),
                _html_escape(key), len(tag_notes[key])))
        index_lines.append("</ul>")
        pages["tags/index.html"] = _html_build_document(
            "\n".join(index_lines) + "\n", tag_word, lang,
            extra + page_rule).encode("utf-8")
        for key in sorted(tag_notes):
            folder = "tags/" + key.rsplit("/", 1)[0] if "/" in key \
                else "tags"
            lines = ["<h1>#%s</h1>" % _html_escape(key), "<ul>"]
            for note_rel in tag_notes[key]:
                page_path = note_rel[:-3] + ".html" \
                    if note_rel.lower().endswith(".md") \
                    else note_rel + ".html"
                lines.append('<li><a href="%s">%s</a></li>' % (
                    _html_escape(_url_encode_path(
                        posixpath.relpath(page_path, folder)),
                        with_quote=True),
                    _html_escape(titles.get(note_rel,
                                            _note_name(note_rel)))))
            lines.append("</ul>")
            pages["tags/" + key + ".html"] = _html_build_document(
                "\n".join(lines) + "\n", "#" + key, lang,
                extra + page_rule).encode("utf-8")
    if date_pages:
        existing_paths = set(pages)
        existing_paths.add("sitemap.html")
        if copy_attachments:
            existing_paths.update(attachments)
        folded_seen = {p.casefold(): p for p in existing_paths}
        date_paths = ["dates/index.html"] + [
            "dates/%04d-%02d.html" % (y, m) for (y, m) in date_months]
        for path in date_paths:
            folded = path.casefold()
            if folded in folded_seen:
                return _error_dict("export-site", "output_collision")
            folded_seen[folded] = path
        index_lines = ["<h1>%s</h1>" % _html_escape(date_word), "<ul>"]
        for (y, m) in date_months:
            month = "%04d-%02d" % (y, m)
            count = sum(len(v) for (yy, mm, _dd), v in date_notes.items()
                        if (yy, mm) == (y, m))
            index_lines.append('<li><a href="%s.html">%s</a> (%d)</li>' % (
                _html_escape(month, with_quote=True),
                _html_escape(month), count))
        index_lines.append("</ul>")
        pages["dates/index.html"] = _html_build_document(
            "\n".join(index_lines) + "\n", date_word, lang,
            extra + page_rule).encode("utf-8")
        for (y, m) in date_months:
            lines = ["<h1>%04d-%02d</h1>" % (y, m)]
            for (yy, mm, dd) in sorted(k for k in date_notes if k[:2] == (y, m)):
                lines.append('<h2 id="%04d-%02d-%02d">%04d-%02d-%02d</h2>'
                             % (yy, mm, dd, yy, mm, dd))
                lines.append("<ul>")
                for note_rel in date_notes[(yy, mm, dd)]:
                    page_path = note_rel[:-3] + ".html" \
                        if note_rel.lower().endswith(".md") \
                        else note_rel + ".html"
                    lines.append('<li><a href="%s">%s</a></li>' % (
                        _html_escape(_url_encode_path(
                            posixpath.relpath(page_path, "dates")),
                            with_quote=True),
                        _html_escape(titles.get(note_rel,
                                                _note_name(note_rel)))))
                lines.append("</ul>")
            pages["dates/%04d-%02d.html" % (y, m)] = _html_build_document(
                "\n".join(lines) + "\n", "%04d-%02d" % (y, m), lang,
                extra + page_rule).encode("utf-8")
    output_files = dict(pages)
    if copy_attachments:
        for att_rel, content in attachments.items():
            output_files[att_rel] = content
    if on_exists == "error":
        for rel_out in output_files:
            out_path = out_root.joinpath(*rel_out.split("/"))
            if out_path.exists() or (out_path.parent.exists() and
                                     out_path.name.casefold() in
                                     _html_spelling_list(out_path.parent)):
                return _error_dict("export-site", "output_exists")

    # write everything
    for rel_out, content in output_files.items():
        out_path = out_root.joinpath(*rel_out.split("/"))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(content)

    # manifest (pages + attachments, sorted by path)
    files_sorted = sorted(output_files.keys())
    manifest = []
    manifest_text_parts = []
    for rel_out in files_sorted:
        content = output_files[rel_out]
        sha = hashlib.sha256(content).hexdigest()
        manifest.append({"path": rel_out, "sha256": sha})
        manifest_text_parts.append("%s\t%s\n" % (rel_out, sha))
    manifest_sha = hashlib.sha256(
        "".join(manifest_text_parts).encode("utf-8")).hexdigest()

    embeds_out = dict(ctx.embed_counts)
    if embeds == "expand":
        embeds_out.update(ctx.embed_expand_counts)
    result = {
        "notes_version": NOTES_VERSION,
        "command": "export-site",
        "pages": len(selected_list),
        "attachments": len(attachments) if copy_attachments else 0,
        "links": dict(ctx.link_counts),
        "embeds": embeds_out,
        "files": files_sorted,
        "manifest": manifest,
        "manifest_sha256": manifest_sha,
        "exit_code": 0,
    }
    if math == "mathml":
        result["math"] = math_stats
    if footnotes == "render":
        result["footnotes"] = dict(fn_totals)
    if hl_stats is not None:
        result["highlight"] = _highlight_result(hl_stats)
    if tag_pages:
        result["tag_pages"] = len(tag_notes)
    if date_pages:
        result["date_pages"] = len(date_months)
    return result


# ---- 0.17.0: the EPUB export (export_epub)
#
# `export_epub(vault, out_path, ...)` writes a selection of notes as an
# EPUB 3 book: one XHTML chapter per selected note, a nav, an OPF package
# and the referenced images, written as an uncompressed zip with fixed
# metadata. The same input always produces byte-identical output.

EXPORT_EPUB_ON_EXISTS = ("error", "overwrite", "alias")
EXPORT_EPUB_ERROR_WORDS = EXPORT_SITE_ERROR_WORDS
_EPUB_MIMETYPE = "application/epub+zip"
_EPUB_MODIFIED = "2000-01-01T00:00:00Z"
_EPUB_IMAGE_MEDIA = {"png": "image/png", "jpg": "image/jpeg",
                     "jpeg": "image/jpeg", "gif": "image/gif",
                     "svg": "image/svg+xml", "webp": "image/webp"}
# ---- 0.22.0: the cover image extensions (the vault-relative image the
# book carries as `OEBPS/cover.EXT`)
_EPUB_COVER_EXTS = frozenset(("png", "jpg", "jpeg", "gif"))
_EPUB_CONTAINER = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<container version="1.0" '
    'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
    "  <rootfiles>\n"
    '    <rootfile full-path="OEBPS/content.opf" '
    'media-type="application/oebps-package+xml"/>\n'
    "  </rootfiles>\n"
    "</container>\n")


def _html_to_xhtml(html):
    """Close the void elements and give the boolean attributes their
    values, so the export HTML becomes well-formed XML."""
    html = html.replace('<input type="checkbox" disabled checked>',
                        '<input type="checkbox" disabled="disabled" '
                        'checked="checked"/>')
    html = html.replace('<input type="checkbox" disabled>',
                        '<input type="checkbox" disabled="disabled"/>')
    html = re.sub(r"<img ([^>]*?)>", r"<img \1/>", html)
    html = html.replace("<hr>", "<hr/>")
    # 0.20.0: the fold state of a details callout is a bare attribute
    # in the HTML form and a valued one in the XHTML form
    html = re.sub(r"(<details[^>]*?) open>", r'\1 open="open">', html)
    return html


def _epub_chapter_document(body, title, lang, css_href):
    """One chapter as EPUB 3 XHTML (no XML declaration, no script, no
    external resource)."""
    esc_lang = _html_escape(lang, with_quote=True)
    return ("<!DOCTYPE html>\n"
            '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="%s" '
            'lang="%s">\n'
            "<head>\n"
            '<meta charset="utf-8"/>\n'
            "<title>%s</title>\n"
            '<link rel="stylesheet" type="text/css" href="%s"/>\n'
            "</head>\n"
            "<body>\n"
            "%s"
            "</body>\n"
            "</html>\n") % (esc_lang, esc_lang,
                            _html_escape(title, with_quote=True),
                            _html_escape(css_href, with_quote=True), body)


def _epub_nav_document(title, lang, chapters, landmarks=()):
    """The EPUB nav (the toc). The chapter titles are the only note
    content it carries.  The landmarks nav rides after the toc nav (the
    cover page adds one ``cover`` landmark there)."""
    esc_lang = _html_escape(lang, with_quote=True)
    lines = ["<!DOCTYPE html>",
             '<html xmlns="http://www.w3.org/1999/xhtml" '
             'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="%s" '
             'lang="%s">' % (esc_lang, esc_lang),
             "<head>",
             '<meta charset="utf-8"/>',
             "<title>%s</title>" % _html_escape(title, with_quote=True),
             "</head>",
             "<body>",
             '<nav epub:type="toc">',
             "<ol>"]
    for href, text in chapters:
        lines.append('<li><a href="%s">%s</a></li>' % (
            _html_escape(href, with_quote=True), _html_escape(text)))
    lines += ["</ol>", "</nav>"]
    if landmarks:
        lines += ['<nav epub:type="landmarks">', "<ol>"]
        for epub_type, href, text in landmarks:
            lines.append('<li><a epub:type="%s" href="%s">%s</a></li>' % (
                epub_type, _html_escape(href, with_quote=True),
                _html_escape(text)))
        lines += ["</ol>", "</nav>"]
    lines += ["</body>", "</html>"]
    return "\n".join(lines) + "\n"


def _epub_cover_page_document(lang, cover_ext):
    """The cover page: one XHTML chapter that carries the cover image
    only (the image rides the page box, no external resource)."""
    esc_lang = _html_escape(lang, with_quote=True)
    return ("<!DOCTYPE html>\n"
            '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="%s" '
            'lang="%s">\n'
            "<head>\n"
            '<meta charset="utf-8"/>\n'
            "<title>Cover</title>\n"
            '<link rel="stylesheet" type="text/css" href="style.css"/>\n'
            "</head>\n"
            "<body>\n"
            '<img src="cover.%s" alt="" '
            'style="max-width:100%%;max-height:100vh"/>\n'
            "</body>\n"
            "</html>\n") % (esc_lang, esc_lang, cover_ext)


def _cover_image_bytes_ok(ext, data):
    """Whether the image bytes carry the magic head the extension names
    (a file whose content does not match its extension is refused with
    `invalid_arguments`, like a wrong extension or a path outside the
    vault)."""
    if ext == "png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if ext in ("jpg", "jpeg"):
        return data[:3] == b"\xff\xd8\xff"
    if ext == "gif":
        return data[:6] in (b"GIF87a", b"GIF89a")
    return False


def _epub_opf(uuid, title, lang, chapter_items, image_items, spine_ids,
              author=None, description=None, cover_ext=None,
              publisher=None, rights=None):
    """The OPF package document of the EPUB (the fixed modified date, no
    note body).  The metadata elements ride the DC order (identifier,
    title, creator, publisher, description, rights, language, modified);
    the cover rides the manifest item with the `cover-image` property
    and the legacy `meta name="cover"` form, and the cover page rides
    the `cover-page` manifest item at the head of the spine."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
             'unique-identifier="pub-id">',
             '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">',
             '    <dc:identifier id="pub-id">urn:uuid:%s</dc:identifier>'
             % uuid,
             "    <dc:title>%s</dc:title>" % _html_escape(title)]
    if author is not None:
        lines.append("    <dc:creator>%s</dc:creator>"
                     % _html_escape(author))
    if publisher is not None:
        lines.append("    <dc:publisher>%s</dc:publisher>"
                     % _html_escape(publisher))
    if description is not None:
        lines.append("    <dc:description>%s</dc:description>"
                     % _html_escape(description))
    if rights is not None:
        lines.append("    <dc:rights>%s</dc:rights>"
                     % _html_escape(rights))
    lines.append("    <dc:language>%s</dc:language>" % _html_escape(lang))
    lines.append('    <meta property="dcterms:modified">%s</meta>'
                 % _EPUB_MODIFIED)
    if cover_ext is not None:
        lines.append('    <meta name="cover" content="cover-image"/>')
    lines.append("  </metadata>")
    lines.append("  <manifest>")
    lines.append('    <item id="nav" href="nav.xhtml" '
                 'media-type="application/xhtml+xml" properties="nav"/>')
    lines.append('    <item id="css" href="style.css" media-type="text/css"/>')
    if cover_ext is not None:
        lines.append('    <item id="cover-image" href="cover.%s" '
                     'media-type="%s" properties="cover-image"/>'
                     % (cover_ext, _EPUB_IMAGE_MEDIA[cover_ext]))
        lines.append('    <item id="cover-page" href="cover.xhtml" '
                     'media-type="application/xhtml+xml"/>')
    lines.extend(chapter_items)
    lines.extend(image_items)
    lines.append("  </manifest>")
    lines.append("  <spine>")
    if cover_ext is not None:
        lines.append('    <itemref idref="cover-page"/>')
    lines.extend(spine_ids)
    lines.append("  </spine>")
    lines.append("</package>")
    return "\n".join(lines) + "\n"


def _epub_uuid(title, lang, chapters, images):
    """The deterministic UUID of the book: the SHA-256 of the metadata,
    the chapter bytes and the image bytes, shaped into a version 5 UUID."""
    h = hashlib.sha256()
    h.update(b"sieve-notes-epub\x00")
    h.update(title.encode("utf-8") + b"\x00")
    h.update(lang.encode("utf-8") + b"\x00")
    for name, data in chapters:
        h.update(name.encode("utf-8") + b"\x00" + data + b"\x00")
    for name, data in images:
        h.update(name.encode("utf-8") + b"\x00" + data + b"\x00")
    raw = bytearray(h.digest()[:16])
    raw[6] = (raw[6] & 0x0F) | 0x50
    raw[8] = (raw[8] & 0x3F) | 0x80
    text = raw.hex()
    return "%s-%s-%s-%s-%s" % (text[:8], text[8:12], text[12:16],
                               text[16:20], text[20:32])


def _epub_zip_bytes(entries):
    """The zip file bytes of the EPUB: every entry stored (uncompressed),
    with the fixed 1980 timestamp, fixed external attributes and no extra
    fields, so the bytes never depend on the OS or the zlib version."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            zf.writestr(info, data)
    return buf.getvalue()


def export_epub(vault, out_path, *, roots=None, hops=1, direction="both",
                component=False, where=None, exclude=None, title=None,
                lang="ja", include_frontmatter=False, math="raw",
                aliases=False, on_exists="error", theme="default",
                footnotes="render", highlight="none", paper=None,
                orientation=None, margin=None, author=None,
                description=None, cover=None, publisher=None, rights=None,
                diagrams=False):
    """Export a selection of notes as an EPUB 3 book.

    One XHTML chapter per selected note (the same rendering as
    ``export_vault``, made XML: the void elements are closed, the boolean
    attributes carry values, the links point at ``.xhtml`` pages, and the
    backlinks nav is omitted), a ``nav.xhtml`` toc, a ``content.opf``
    package and the image attachments the selected notes embed (other
    attachments stay text and are counted in ``attachments_skipped``).
    The selection reuses the ``export_vault`` logic; the chapter order is
    the ascending note path (NFC). ``out_path`` is the ``.epub`` file (it
    must sit outside the vault); ``on_exists`` is ``error`` (the default),
    ``overwrite`` or ``alias`` (a ``-2`` suffix on the stem). The zip
    carries every entry uncompressed with the fixed 1980 timestamp, so the
    same input always produces byte-identical output on any OS. With
    ``math='mathml'`` the return value carries the ``math`` summary of all
    chapters. ``theme`` exists for symmetry with the HTML exports; the
    EPUB carries no theme, so only ``"default"`` is accepted (any other
    value is ``invalid_arguments``). ``footnotes`` is ``"raw"`` (the
    default, the 0.18.0 bytes) or ``"render"``: the markers and the
    definitions render as in ``export_vault``, the counts sum over
    every chapter, and the book's stylesheet carries the footnote rule.
    ``highlight`` is ``"none"`` (the default, the 0.20.0 bytes) or
    ``"syntax"``: the fenced code of the ``HIGHLIGHT_LANGUAGES``
    languages wraps its tokens in the fixed ``<span class="tok-X">`
    forms, the book's stylesheet carries the token colors, and the
    return value carries ``highlight`` (``blocks``, ``languages``,
    ``plain``, summed over every chapter).  An inline ``%%…%%``
    comment renders away in every chapter.  ``paper``, ``orientation``
    and ``margin`` are not taken (a book has no print sheet) and any
    value for any of them is ``invalid_arguments``.  ``author``,
    ``description``, ``publisher`` and ``rights`` (non-empty texts; the
    surrounding spaces are stripped) ride the ``content.opf`` metadata
    as ``dc:creator``, ``dc:description``, ``dc:publisher`` and
    ``dc:rights`` (the DC order: identifier, title, creator, publisher,
    description, rights, language, modified).  ``cover`` names one
    image inside the vault (``png``, ``jpg``, ``jpeg``, ``gif``): its
    bytes ride the book as ``OEBPS/cover.EXT`` (byte-identical,
    separate from the embedded attachments), one XHTML chapter that
    carries the cover image only rides the book as ``OEBPS/cover.xhtml``
    (the manifest item ``cover-page``, the head of the spine, and one
    ``cover`` landmark in the nav), the manifest gains the
    ``cover-image`` item with the property and the legacy
    ``<meta name="cover">`` form, and the return value carries
    ``cover`` (``path`` (from the vault root), ``bytes``, and ``page``
    (always true)).  A missing file, a path outside the vault, a wrong
    extension, a content that does not match the extension, an empty
    text, and an image name that would collide with another entry are
    ``invalid_arguments``.
    """
    if theme != "default":
        return _error_dict("export-epub", "invalid_arguments")
    if footnotes not in EXPORT_FOOTNOTES:
        return _error_dict("export-epub", "invalid_arguments")
    if highlight not in EXPORT_HIGHLIGHT:
        return _error_dict("export-epub", "invalid_arguments")
    if paper is not None or orientation is not None or \
            margin is not None:
        return _error_dict("export-epub", "invalid_arguments")
    if author is not None:
        if not isinstance(author, str) or not author.strip():
            return _error_dict("export-epub", "invalid_arguments")
        author = author.strip()
    if description is not None:
        if not isinstance(description, str) or not description.strip():
            return _error_dict("export-epub", "invalid_arguments")
        description = description.strip()
    if publisher is not None:
        if not isinstance(publisher, str) or not publisher.strip():
            return _error_dict("export-epub", "invalid_arguments")
        publisher = publisher.strip()
    if rights is not None:
        if not isinstance(rights, str) or not rights.strip():
            return _error_dict("export-epub", "invalid_arguments")
        rights = rights.strip()
    cover_ext = None
    if cover is not None:
        if not isinstance(cover, str) or not cover.strip():
            return _error_dict("export-epub", "invalid_arguments")
        cover = cover.strip()
        if cover.startswith("/") or "\\" in cover or \
                any(seg in ("", ".", "..") for seg in cover.split("/")):
            return _error_dict("export-epub", "invalid_arguments")
        stem = cover.rsplit("/", 1)[-1]
        cover_ext = stem.rsplit(".", 1)[-1].lower() if "." in stem else ""
        if cover_ext not in _EPUB_COVER_EXTS:
            return _error_dict("export-epub", "invalid_arguments")
    if on_exists not in EXPORT_EPUB_ON_EXISTS:
        return _error_dict("export-epub", "invalid_option")
    if math not in ("raw", "mathml"):
        return _error_dict("export-epub", "invalid_option")
    if direction not in PACK_DIRECTIONS:
        return _error_dict("export-epub", "invalid_option")
    if hops < 0 or not isinstance(hops, int) or isinstance(hops, bool):
        return _error_dict("export-epub", "invalid_option")
    if not str(out_path).lower().endswith(".epub") or \
            str(out_path).rstrip("/").endswith("/"):
        return _error_dict("export-epub", "invalid_arguments")
    root = Path(vault)
    if not root.exists():
        return _error_dict("export-epub", "input_not_found")
    if not root.is_dir():
        return _error_dict("export-epub", "not_a_directory")
    out_file = Path(out_path)
    out_file_abs = os.path.abspath(out_file)
    vault_root_abs = os.path.abspath(root)
    if out_file_abs == vault_root_abs or \
            out_file_abs.startswith(vault_root_abs + os.sep):
        return _error_dict("export-epub", "output_inside_vault")
    if out_file.is_dir():
        return _error_dict("export-epub", "output_exists")
    cover_bytes = None
    if cover is not None:
        cover_path = root.joinpath(*cover.split("/"))
        real_root = os.path.realpath(root)
        real_cover = os.path.realpath(cover_path)
        if real_cover != real_root and \
                not real_cover.startswith(real_root + os.sep):
            return _error_dict("export-epub", "invalid_arguments")
        if not cover_path.is_file():
            return _error_dict("export-epub", "invalid_arguments")
        try:
            cover_bytes = cover_path.read_bytes()
        except OSError:
            return _error_dict("export-epub", "invalid_arguments")
        if not _cover_image_bytes_ok(cover_ext, cover_bytes):
            return _error_dict("export-epub", "invalid_arguments")

    loaded = _load_vault(vault)
    notes_by_rel = {n["rel"]: n for n in loaded["notes"]}
    selected, err = _export_site_select(loaded, roots, hops, direction,
                                        component, where, exclude,
                                        aliases=aliases,
                                        command="export-epub")
    if err is not None:
        return err
    selected_list = _fold_sorted(selected)

    heading_ids = {}
    for rel in selected_list:
        heading_ids[rel] = _compute_heading_id_map(
            notes_by_rel[rel]["headings"])
    ctx = _HtmlInlineCtx(loaded["index"], selected, heading_ids,
                         EXPORT_SITE_IMAGE_EXTS, aliases=aliases,
                         link_ext=".xhtml", skip_attachments=True,
                         embeds="expand",
                         note_text={n["rel"]: "\n".join(n["lines"])
                                    for n in loaded["notes"]})
    # 0.28.0: with --diagrams the mermaid fences render to the inline
    # SVG figures (the words follow the export language)
    ctx.diagrams = diagrams
    ctx.diagram_lang = "en" if lang == "en" else "ja"
    # 0.20.0: the `blk-` anchor map of every chapter (the fragment
    # links of the book point at the anchors the chapters carry)
    for rel in selected_list:
        _t, _m, _a = _block_marker_strip(
            "\n".join(notes_by_rel[rel]["lines"]))
        ctx.block_anchors[rel] = _a
    fn_totals = {"rendered": 0, "undefined": 0, "unused": 0}
    math_stats = _new_math_stats() if math == "mathml" else None
    hl_stats = _new_highlight_stats() if highlight == "syntax" else None

    chapters = {}
    titles = {}
    chapter_bytes = []
    book_has_fold = False
    book_has_footnotes = False
    for rel in selected_list:
        p = root.joinpath(*rel.split("/"))
        data, reason = _read_note_bytes(p, DEFAULT_MAX_FILE_BYTES)
        if reason is not None:
            return _error_dict("export-epub", "input_not_found")
        text, decode_reason = _decode_policy(data)
        if decode_reason is not None:
            return _error_dict("export-epub", "input_not_found")
        text = _normalize_text(text)
        body_text = text
        frontmatter_html = ""
        region = _frontmatter_region(text.split("\n"))
        if region is not None:
            lines = text.split("\n")
            fm_lines = lines[region[0]:region[1] + 1]
            body_text = "\n".join(lines[region[1] + 1:])
            if include_frontmatter:
                fm_raw = "\n".join(fm_lines)
                fm_escaped = _html_escape(fm_raw)
                frontmatter_html = \
                    '<pre class="frontmatter">%s</pre>\n' % fm_escaped
        ctx.source_rel = rel
        ctx.embed_chain = [rel]
        ctx.embed_depth = 0
        ctx.embed_counter = 0
        ctx.diagram_seq = 0
        if footnotes == "render":
            body_text = _inline_footnote_split(body_text)
            body_text = _footnote_def_split(body_text)
        # 0.20.0: the block markers of this chapter carry away before
        # the render and name their elements
        body_text, markers, _anchors = _block_marker_strip(body_text)
        ctx.block_markers = markers
        body = render_html_body(body_text, ctx=ctx, math=math,
                                math_stats=math_stats,
                                highlight=(highlight
                                           if highlight == "syntax"
                                           else None),
                                highlight_stats=hl_stats)
        ctx.block_markers = {}
        body = frontmatter_html + body
        if footnotes == "render":
            body, fn_counts = _footnote_render_pass(body)
            for key in fn_totals:
                fn_totals[key] += fn_counts[key]
        page_title = _html_title_from(body, rel)
        titles[rel] = page_title
        if '<details class="callout"' in body:
            book_has_fold = True
        if '<section class="footnotes">' in body:
            book_has_footnotes = True
        name = rel[:-3] + ".xhtml" if rel.lower().endswith(".md") \
            else rel + ".xhtml"
        css_href = posixpath.relpath("style.css",
                                     posixpath.dirname(name) or ".")
        document = _epub_chapter_document(_html_to_xhtml(body), page_title,
                                          lang, css_href)
        entry = "OEBPS/" + name
        chapters[entry] = document.encode("utf-8")
        chapter_bytes.append((entry, chapters[entry]))

    images = {}
    for note in loaded["notes"]:
        src = note["rel"]
        if src not in selected:
            continue
        for _line_no, link_type, raw_target in note["links"]:
            # 0.26.0: the attachments a wikilink rides copy as well as
            # the ones an embed rides
            if link_type not in ("embed", "wikilink"):
                continue
            if ".." in raw_target:
                continue
            att_rel = _resolve_attachment_rel(raw_target, src,
                                              loaded["index"])
            if att_rel is None:
                continue
            ext = att_rel.rsplit(".", 1)[-1].lower() if "." in att_rel \
                else ""
            if ext not in EXPORT_SITE_IMAGE_EXTS:
                continue
            if att_rel not in images:
                p = root.joinpath(*att_rel.split("/"))
                try:
                    images[att_rel] = p.read_bytes()
                except OSError:
                    return _error_dict("export-epub", "input_not_found")

    oebps = dict(chapters)
    for att_rel in sorted(images):
        oebps["OEBPS/" + att_rel] = images[att_rel]
    cover_entry = None
    cover_page_entry = None
    if cover_bytes is not None:
        cover_entry = ("OEBPS/cover." + cover_ext, cover_bytes)
        cover_page_entry = ("OEBPS/cover.xhtml",
                            _epub_cover_page_document(
                                lang, cover_ext).encode("utf-8"))
    seen_names = {}
    for name in list(oebps) + ["OEBPS/content.opf", "OEBPS/nav.xhtml",
                               "OEBPS/style.css"] + \
            ([cover_entry[0], cover_page_entry[0]]
             if cover_entry is not None else []):
        folded = name.casefold()
        if folded in seen_names:
            return _error_dict("export-epub", "output_collision")
        seen_names[folded] = name

    book_title = title if title else \
        root.name or Path(os.path.abspath(root)).name
    nav_chapters = []
    for rel in selected_list:
        name = rel[:-3] + ".xhtml" if rel.lower().endswith(".md") \
            else rel + ".xhtml"
        nav_chapters.append((_url_encode_path(name), titles[rel]))
    image_list = [("OEBPS/" + a, b) for a, b in sorted(images.items())]
    uuid = _epub_uuid(book_title, lang, chapter_bytes, image_list)
    chapter_items = []
    spine_ids = []
    for i, rel in enumerate(selected_list, 1):
        name = rel[:-3] + ".xhtml" if rel.lower().endswith(".md") \
            else rel + ".xhtml"
        # 0.28.0: a chapter that carries inline SVG (a rendered diagram)
        # declares the `svg` property like the MathML chapters do
        props = []
        if b"<math" in chapters["OEBPS/" + name]:
            props.append("mathml")
        if b"<svg" in chapters["OEBPS/" + name]:
            props.append("svg")
        prop_attr = (' properties="%s"' % " ".join(props)) if props else ""
        cid = "chap%d" % i
        chapter_items.append('    <item id="%s" href="%s" '
                             'media-type="application/xhtml+xml"%s/>' % (
                                 cid,
                                 _html_escape(_url_encode_path(name),
                                              with_quote=True),
                                 prop_attr))
        spine_ids.append('    <itemref idref="%s"/>' % cid)
    image_items = []
    for i, att_rel in enumerate(sorted(images), 1):
        ext = att_rel.rsplit(".", 1)[-1].lower()
        image_items.append('    <item id="img%d" href="%s" '
                           'media-type="%s"/>' % (
                               i,
                               _html_escape(_url_encode_path(att_rel),
                                            with_quote=True),
                               _EPUB_IMAGE_MEDIA[ext]))
    opf_doc = _epub_opf(uuid, book_title, lang, chapter_items, image_items,
                        spine_ids, author=author, description=description,
                        cover_ext=cover_ext, publisher=publisher,
                        rights=rights)
    landmarks = []
    if cover_bytes is not None:
        landmarks.append(("cover", "cover.xhtml", "Cover"))
    nav_doc = _epub_nav_document(book_title, lang, nav_chapters, landmarks)
    oebps["OEBPS/content.opf"] = opf_doc.encode("utf-8")
    oebps["OEBPS/nav.xhtml"] = nav_doc.encode("utf-8")
    oebps["OEBPS/style.css"] = (_HTML_STYLE
                                + (_FOOTNOTES_CSS
                                   if book_has_footnotes else "")
                                + (_CALLOUT_FOLD_CSS
                                   if book_has_fold else "")
                                + (_HIGHLIGHT_CSS["default"]
                                   if highlight == "syntax"
                                   else "")).encode("utf-8")

    entries = [("mimetype", _EPUB_MIMETYPE.encode("ascii")),
               ("META-INF/container.xml", _EPUB_CONTAINER.encode("utf-8"))]
    if cover_entry is not None:
        # the cover image and the cover page ride right after the
        # package document and before the chapters (the books without
        # one keep the 0.21.0 name order); the rest keeps the ascending
        # name order
        rest = sorted(name for name in oebps
                      if name != "OEBPS/content.opf")
        entries.append(("OEBPS/content.opf", oebps["OEBPS/content.opf"]))
        entries.append(cover_entry)
        entries.append(cover_page_entry)
        entries.extend((name, oebps[name]) for name in rest)
    else:
        entries.extend(sorted(oebps.items()))

    if out_file.exists() or (out_file.parent.exists() and
                             out_file.name.casefold() in
                             _html_spelling_list(out_file.parent)):
        if on_exists == "error":
            return _error_dict("export-epub", "output_exists")
        if on_exists == "alias":
            out_file = _html_alias_path(out_file, out_file.parent)
        # overwrite: keep out_file
    out_file.parent.mkdir(parents=True, exist_ok=True)
    data = _epub_zip_bytes(entries)
    out_file.write_bytes(data)
    result = {
        "notes_version": NOTES_VERSION,
        "command": "export-epub",
        "chapters": len(selected_list),
        "attachments": len(images),
        "attachments_skipped": ctx.attachments_skipped,
        "links": dict(ctx.link_counts),
        "embeds": dict(ctx.embed_counts),
        "path": out_file.name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "exit_code": 0,
    }
    if math == "mathml":
        result["math"] = math_stats
    if footnotes == "render":
        result["footnotes"] = dict(fn_totals)
    if hl_stats is not None:
        result["highlight"] = _highlight_result(hl_stats)
    if cover_bytes is not None:
        result["cover"] = {"path": posixpath.normpath(cover),
                           "bytes": len(cover_bytes), "page": True}
    return result


def _dump_json(data) -> bytes:
    payload = {k: v for k, v in data.items() if k != "output_text"}
    return (json.dumps(payload, ensure_ascii=False, sort_keys=True,
                       indent=2) + "\n").encode("utf-8")


def _write_out(data) -> None:
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def _index_text(data) -> str:
    t = data["totals"]
    lines = [
        f"notes {t['notes']}",
        "links " + " ".join(f"{k}={t['links'][k]}" for k in LINK_TYPES),
        "link_states " + " ".join(f"{k}={t['link_states'][k]}"
                                  for k in LINK_STATES),
    ]
    if "alias_resolved" in t:
        lines.append(f"alias_resolved {t['alias_resolved']}")
    lines.extend([
        f"orphan_notes {t['orphan_notes']}",
        f"excluded_dirs {t['excluded_dirs']}",
        "skipped " + " ".join(f"{k}={t['skipped'][k]}"
                              for k in SKIP_REASONS),
        f"math_blocks {t['math_blocks']}",
        f"math_inline {t['math_inline']}",
    ])
    for n in data["notes"]:
        lines.append(
            f"note {n['path']} "
            + " ".join(f"{k}={n['links'][k]}" for k in LINK_STATES)
            + f" backlinks={n['backlinks']}"
            + f" collapsed={n['collapsed_blocks']}"
            + f" comments={n['comments']}"
            + f" math_blocks={n['math_blocks']}"
            + f" math_inline={n['math_inline']}")
    for row in data["broken_links"]:
        base = f"broken {row['note']}:{row['line']} {row['link_type']} " \
               f"{row['state']}"
        if "name" in row:
            base += f" {row['name']}"
        if "reason" in row:
            base += f" reason={row['reason']}"
            if "candidates" in row:
                base += " candidates=" + ",".join(row["candidates"])
        lines.append(base)
    return "\n".join(lines) + "\n"


def _blocks_text(data) -> str:
    lines = [f"dialect {data['dialect']}"]
    for b in data["blocks"]:
        lines.append(f"block {b['type']} depth={b['depth']} "
                     f"lines={b['lines'][0]}-{b['lines'][1]}")
    return "\n".join(lines) + "\n"


def _convert_text(data) -> str:
    lines = []
    for word in KEPT_WORDS:
        lines.append(f"{word} {data['kept'][word]}")
    for word in SHAPE_WORDS:
        lines.append(f"{word} {data['shape_changes'][word]}")
    if "output" in data:
        lines.append(f"output {data['output']}")
    return "\n".join(lines) + "\n"


def _tags_text(data) -> str:
    t = data["totals"]
    lines = [
        f"notes {t['notes']}",
        f"notes_with_tags {t['notes_with_tags']}",
        f"tags_distinct {t['tags_distinct']}",
        f"tag_occurrences {t['tag_occurrences']}",
        f"frontmatter_ignored {t['frontmatter_ignored']}",
        f"excluded_dirs {t['excluded_dirs']}",
        "skipped " + " ".join(f"{k}={t['skipped'][k]}"
                              for k in SKIP_REASONS),
    ]
    for tag in data["tags"]:
        lines.append(f"{tag['name']} notes={tag['notes']} "
                     f"occurrences={tag['occurrences']}")
    lines.append(f"tag_variants {t['tag_variants']}")
    with_note_lines = "note_tags" in data
    for group in data["tag_variants"]:
        lines.append("  " + " ".join(group["names"])
                     + f" notes={group['notes']}"
                     + f" occurrences={group['occurrences']}")
        if with_note_lines:
            for p in group["paths"]:
                lines.append(f"    note {p}")
    for note in data.get("note_tags", []):
        lines.append(f"note {note['path']}")
        for tag in note["tags"]:
            lines.append(f"  {tag['name']} "
                         f"occurrences={tag['occurrences']}")
    return "\n".join(lines) + "\n"


def _diagnose_text(data) -> str:
    counts = data["counts"]
    lines = [f"{k} {counts[k]}" for k in FINDING_KINDS if k in counts]
    for finding in data["findings"]:
        row = f"{finding['note']}:{finding['line']} {finding['kind']}"
        if "name" in finding:
            row += f" {finding['name']}"
        if "reason" in finding:
            row += f" {finding['reason']}"
            if finding.get("command"):
                row += f" {finding['command']}"
        if "paths" in finding:
            row += " " + ",".join(finding["paths"])
        lines.append(row)
    return "\n".join(lines) + "\n"


def _find_text(data) -> str:
    lines = [f"notes {data['totals']['notes']}"]
    for note in data["notes"]:
        lines.append(note["path"])
    return "\n".join(lines) + "\n"


def _diff_field_text(field) -> str:
    if field["field"] == "tags":
        plus = [t for t in field["b"] if t not in field["a"]]
        minus = [t for t in field["a"] if t not in field["b"]]
        return "tags " + ",".join([f"+{t}" for t in plus] +
                                   [f"-{t}" for t in minus])
    return f"{field['field']} {field['a']}->{field['b']}"


def _diff_text(data) -> str:
    t = data["totals"]
    lines = [f"{s} {t[s]}" for s in NOTE_DIFF_STATES]
    for state in ("added", "removed", "changed"):
        for row in data["notes"]:
            if row["state"] != state:
                continue
            line = f"{state} {row['path']}"
            if state == "changed":
                for field in row["fields"]:
                    line += " " + _diff_field_text(field)
            lines.append(line)
    agg = data["aggregate"]
    for st in LINK_STATES:
        pair = agg["link_states"][st]
        lines.append(f"link_states {st} {pair['a']}->{pair['b']}")
    orphan = agg["orphan_notes"]
    lines.append(f"orphan_notes {orphan['a']}->{orphan['b']}")
    return "\n".join(lines) + "\n"


def _convert_check_text(data) -> str:
    return (f"round_trip {data['round_trip']}\n"
            f"blocks_shifted {data['blocks_shifted']}\n")


def _tasks_text(data) -> str:
    t = data["totals"]
    lines = [
        f"notes {t['notes']}",
        f"notes_with_tasks {t['notes_with_tasks']}",
        f"open {t['open']}",
        f"done {t['done']}",
        f"other {t['other']}",
    ]
    return "\n".join(lines) + "\n"


def _emit_export_html(data, fmt):
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            _write_out((f"sieve-notes: error: {data['error']}\n"
                        ).encode("utf-8"))
        return
    if fmt == "json":
        _write_out(_dump_json(data))
        return
    _write_out((f"path {data['path']}\n").encode("utf-8"))


def _emit_export_site(data, fmt):
    """Print the export-site result (or a closed-vocabulary error).

    The text form is a one-line summary with the counts; the JSON form is
    the full return dict. No note content is emitted."""
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            _write_out((f"sieve-notes: error: {data['error']}\n"
                        ).encode("utf-8"))
        return
    if fmt == "json":
        _write_out(_dump_json(data))
        return
    links = data["links"]
    embeds = data["embeds"]
    link_parts = " ".join(f"{k}={links[k]}" for k in EXPORT_SITE_LINK_STATES)
    embed_parts = " ".join(f"{k}={embeds[k]}" for k in EXPORT_SITE_EMBED_STATES)
    line = (f"pages {data['pages']} attachments {data['attachments']} "
            f"links {link_parts} embeds {embed_parts} "
            f"files {len(data['files'])}")
    if "tag_pages" in data:
        line += f" tag_pages {data['tag_pages']}"
    _write_out((line + "\n").encode("utf-8"))


def _run_export_site_command(rest, fmt):
    """Parse and run the `export-site` command."""
    roots = []
    hops = 1
    direction = "both"
    component = False
    where = []
    exclude = []
    on_exists = "error"
    lang = "ja"
    include_frontmatter = False
    copy_attachments = True
    math = "raw"
    toc = False
    aliases = False
    embeds = "expand"
    tag_pages = False
    date_pages = False
    theme = "default"
    footnotes = "render"
    highlight = "none"
    paper = None
    orientation = None
    margin = None
    diagrams = False
    vault_path = None
    out_dir = None
    json_flag = False
    missing_value = False

    def _need(i):
        if i + 1 >= len(rest):
            return None
        return rest[i + 1]

    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            i += 2
            continue
        if a == "--json":
            json_flag = True
            i += 1
            continue
        if a == "--root":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            roots.append(v)
            i += 2
            continue
        if a == "--hops":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            try:
                hops = int(v)
            except ValueError:
                _write_out(_dump_json(_error_dict("export-site",
                                                   "invalid_option")))
                return 2
            i += 2
            continue
        if a == "--direction":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            direction = v
            i += 2
            continue
        if a == "--component":
            component = True
            i += 1
            continue
        if a == "--where":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            where.append(v)
            i += 2
            continue
        if a == "--exclude":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            exclude.append(v)
            i += 2
            continue
        if a == "--on-exists":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            on_exists = v
            i += 2
            continue
        if a == "--lang":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            lang = v
            i += 2
            continue
        if a == "--include-frontmatter":
            include_frontmatter = True
            i += 1
            continue
        if a == "--math":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            math = v
            i += 2
            continue
        if a == "--toc":
            toc = True
            i += 1
            continue
        if a == "--no-attachments":
            copy_attachments = False
            i += 1
            continue
        if a == "--aliases":
            aliases = True
            i += 1
            continue
        if a == "--embeds":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            embeds = v
            i += 2
            continue
        if a == "--tag-pages":
            tag_pages = True
            i += 1
            continue
        if a == "--date-pages":
            date_pages = True
            i += 1
            continue
        if a == "--footnotes":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            footnotes = v
            i += 2
            continue
        if a == "--highlight":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            highlight = v
            i += 2
            continue
        if a == "--theme":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            theme = v
            i += 2
            continue
        if a == "--paper":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            paper = v
            i += 2
            continue
        if a == "--orientation":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            orientation = v
            i += 2
            continue
        if a == "--margin":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            margin = v
            i += 2
            continue
        if a == "--diagrams":
            diagrams = True
            i += 1
            continue
        if a.startswith("--"):
            i += 1
            continue
        if vault_path is None:
            vault_path = a
        elif out_dir is None:
            out_dir = a
        i += 1

    if missing_value or vault_path is None or out_dir is None:
        _write_out(_dump_json(_error_dict("export-site", "invalid_option")))
        return 2
    out_fmt = "json" if json_flag or fmt == "json" else "text"
    data = export_vault(
        vault_path, out_dir,
        roots=roots if roots else None,
        hops=hops,
        direction=direction,
        component=component,
        where=tuple(where) if where else None,
        exclude=tuple(exclude) if exclude else None,
        on_exists=on_exists,
        lang=lang,
        include_frontmatter=include_frontmatter,
        copy_attachments=copy_attachments,
        math=math,
        toc=toc,
        aliases=aliases,
        embeds=embeds,
        tag_pages=tag_pages,
        date_pages=date_pages,
        theme=theme,
        footnotes=footnotes,
        highlight=highlight,
        paper=paper,
        orientation=orientation,
        margin=margin,
        diagrams=diagrams,
    )
    _emit_export_site(data, out_fmt)
    return data.get("exit_code", 2)


def _emit_export_epub(data, fmt):
    """Print the export-epub result (or a closed-vocabulary error).

    The text form is a one-line summary with the counts; the JSON form is
    the full return dict. No note content is emitted."""
    if data.get("error"):
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            _write_out((f"sieve-notes: error: {data['error']}\n"
                        ).encode("utf-8"))
        return
    if fmt == "json":
        _write_out(_dump_json(data))
        return
    _write_out((f"chapters {data['chapters']} attachments "
                f"{data['attachments']} attachments_skipped "
                f"{data['attachments_skipped']} path {data['path']}\n"
                ).encode("utf-8"))


def _run_export_epub_command(rest, fmt):
    """Parse and run the `export-epub` command."""
    roots = []
    hops = 1
    direction = "both"
    component = False
    where = []
    exclude = []
    on_exists = "error"
    lang = "ja"
    include_frontmatter = False
    math = "raw"
    aliases = False
    title = None
    footnotes = "render"
    highlight = "none"
    author = None
    description = None
    cover = None
    publisher = None
    rights = None
    vault_path = None
    out_file = None
    json_flag = False
    diagrams = False
    missing_value = False

    def _need(i):
        if i + 1 >= len(rest):
            return None
        return rest[i + 1]

    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            i += 2
            continue
        if a == "--json":
            json_flag = True
            i += 1
            continue
        if a == "--root":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            roots.append(v)
            i += 2
            continue
        if a == "--hops":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            try:
                hops = int(v)
            except ValueError:
                _write_out(_dump_json(_error_dict("export-epub",
                                                   "invalid_option")))
                return 2
            i += 2
            continue
        if a == "--direction":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            direction = v
            i += 2
            continue
        if a == "--component":
            component = True
            i += 1
            continue
        if a == "--where":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            where.append(v)
            i += 2
            continue
        if a == "--exclude":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            exclude.append(v)
            i += 2
            continue
        if a == "--on-exists":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            on_exists = v
            i += 2
            continue
        if a == "--lang":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            lang = v
            i += 2
            continue
        if a == "--include-frontmatter":
            include_frontmatter = True
            i += 1
            continue
        if a == "--math":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            math = v
            i += 2
            continue
        if a == "--aliases":
            aliases = True
            i += 1
            continue
        if a == "--title":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            title = v
            i += 2
            continue
        if a == "--footnotes":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            footnotes = v
            i += 2
            continue
        if a == "--highlight":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            highlight = v
            i += 2
            continue
        if a == "--author":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            author = v
            i += 2
            continue
        if a == "--description":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            description = v
            i += 2
            continue
        if a == "--cover":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            cover = v
            i += 2
            continue
        if a == "--publisher":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            publisher = v
            i += 2
            continue
        if a == "--rights":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            rights = v
            i += 2
            continue
        if a == "--out":
            v = _need(i)
            if v is None:
                missing_value = True
                break
            out_file = v
            i += 2
            continue
        if a == "--diagrams":
            diagrams = True
            i += 1
            continue
        if a.startswith("--"):
            i += 1
            continue
        if vault_path is None:
            vault_path = a
        i += 1

    if missing_value or vault_path is None or out_file is None:
        _write_out(_dump_json(_error_dict("export-epub",
                                           "invalid_option")))
        return 2
    out_fmt = "json" if json_flag or fmt == "json" else "text"
    data = export_epub(
        vault_path, out_file,
        roots=roots if roots else None,
        hops=hops,
        direction=direction,
        component=component,
        where=tuple(where) if where else None,
        exclude=tuple(exclude) if exclude else None,
        title=title,
        lang=lang,
        include_frontmatter=include_frontmatter,
        math=math,
        aliases=aliases,
        on_exists=on_exists,
        footnotes=footnotes,
        highlight=highlight,
        author=author,
        description=description,
        cover=cover,
        publisher=publisher,
        rights=rights,
        diagrams=diagrams,
    )
    _emit_export_epub(data, out_fmt)
    return data.get("exit_code", 2)


# ---------------------------------------------------------------- diet and chunks
#
# The 0.8.0 helpers: `diet_text` removes a small set of redundant characters
# (without changing any link), and `chunks` splits a note body into a list of
# token-budgeted atoms. Both reuse the existing block parser and link mask so
# the rules and the rest of the tool see the same protected ranges.

_FULLWIDTH_ALNUM_RE = re.compile(
    "[\uff21-\uff3a\uff41-\uff5a\uff10-\uff19]")


def _inline_code_spans(line):
    """Character spans of inline code on one line (delimiters included)."""
    spans = []
    i = 0
    while i < len(line):
        if line[i] == "`":
            j = line.find("`", i + 1)
            if j == -1:
                break
            spans.append((i, j + 1))
            i = j + 1
        else:
            i += 1
    return spans


def _link_spans(line):
    """Character spans of links/embeds on one line (after masking code and
    inline math). The whole `[[]]`, `![]()`, `[]()`, `(())` span is returned."""
    masked = _mask_inline_code(line)
    spans_math = _math_spans(masked)
    masked = _mask_spans(masked, spans_math)
    spans = []
    for m in _LINK_RE.finditer(masked):
        spans.append((m.start(), m.end()))
    return spans


def _extract_link_set(text):
    """The set Φ of (link_type, target, fragment, alias) tuples a diet must
    preserve. Inline code and inline math are masked first, then `_LINK_RE`
    matches; the raw target is split on `|` (alias) and `#` (fragment)."""
    result = set()
    for line in text.split("\n"):
        masked = _mask_inline_code(line)
        spans_math = _math_spans(masked)
        masked = _mask_spans(masked, spans_math)
        for m in _LINK_RE.finditer(masked):
            if m.group(1) is not None:
                raw = m.group(1)[3:-2]
                ltype = "embed"
            elif m.group(2) is not None:
                raw = m.group(2)
                ltype = "wikilink"
            elif m.group(4) is not None:
                raw = m.group(4)
                ltype = "markdown_link"
            elif m.group(6) is not None:
                raw = m.group(6)
                ltype = "markdown_link"
            elif m.group(7) is not None:
                raw = m.group(7)
                ltype = "block_ref"
            else:
                continue
            alias = None
            fragment = None
            target = raw
            if "|" in target:
                target, alias = target.split("|", 1)
            if "#" in target:
                target, fragment = target.split("#", 1)
            result.add((ltype, target, fragment, alias))
    return result


def _diet_protected_lines(text):
    """Build the set of 1-based line numbers that are entirely protected
    (frontmatter, code fence, math block, table, comment, indented code)."""
    nodes, _ = _parse_document(text)
    protected = set()
    for node in nodes:
        if node["type"] in ("frontmatter", "code", "math", "table",
                            "comment", "callout", "quote", "html"):
            for k in range(node["start"], node["end"] + 1):
                protected.add(k)
    # indented code: a line whose first character is a tab, or that starts
    # with four or more spaces, is a Markdown indented code block line and is
    # protected as a whole (its internal spacing is meaningful).
    lines = _normalize_text(text).split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    for idx, line in enumerate(lines, 1):
        if not line:
            continue
        if line[0] == "\t" or line.startswith("    "):
            protected.add(idx)
    return protected, lines


def _diet_fullwidth_alnum(text):
    """Rule 1: replace fullwidth ASCII letters and digits with their ASCII
    equivalents. Returns (new_text, changed_bool). The rule is global: it does
    not touch any protected span, because fullwidth alnum never appears inside
    a link target the diet would rewrite (the guard catches it anyway)."""
    changed = False
    out = []
    for ch in text:
        if _FULLWIDTH_ALNUM_RE.match(ch):
            out.append(chr(ord(ch) - 0xFEE0))
            changed = True
        else:
            out.append(ch)
    return "".join(out), changed


def _diet_trailing_space(text, protected_lines, lines):
    """Rule 2: strip trailing spaces and tabs from each line, but keep a
    Markdown hard break (2+ trailing spaces when the next non-blank line is
    non-empty). Lines in `protected_lines` are left untouched."""
    n = len(lines)
    out_lines = []
    changed = False
    for idx, line in enumerate(lines, 1):
        if idx in protected_lines:
            out_lines.append(line)
            continue
        # Find trailing whitespace (spaces and tabs only).
        stripped = line.rstrip(" \t")
        trailing = line[len(stripped):]
        if not trailing:
            out_lines.append(line)
            continue
        # Hard break: 2+ trailing spaces and there is a next line that is
        # non-empty (the blank line between is allowed; the break is meaningful
        # only when followed by content).
        if len(trailing) >= 2:
            # Find next non-blank line.
            has_next = False
            k = idx  # 0-based offset of next line
            while k < n:
                if lines[k].strip() != "":
                    has_next = True
                    break
                k += 1
            if has_next:
                out_lines.append(line)
                continue
        if stripped != line:
            out_lines.append(stripped)
            changed = True
        else:
            out_lines.append(line)
    if not changed:
        return text, False
    # Rebuild text: preserve the trailing newline shape of the input.
    new_text = "\n".join(out_lines)
    if text.endswith("\n"):
        new_text += "\n"
    return new_text, True


def _diet_blank_runs(text, protected_lines, lines):
    """Rule 3: collapse 2+ consecutive blank lines into 1 blank line, except
    inside protected blocks (code fences, math blocks). The protected_lines
    set already excludes those."""
    n = len(lines)
    out_lines = []
    changed = False
    i = 0
    while i < n:
        line = lines[i]
        if line.strip() == "":
            # Count the run of consecutive blank lines that are NOT protected.
            # A protected blank line (inside a code fence, etc.) breaks the
            # run and is emitted verbatim.
            run_start = i
            while i < n and lines[i].strip() == "" and (i + 1) not in protected_lines:
                i += 1
            run_len = i - run_start
            if run_len == 0:
                # The current blank line is protected; emit it as-is.
                out_lines.append(lines[i])
                i += 1
                continue
            keep = 1 if run_len >= 2 else run_len
            if keep < run_len:
                changed = True
            for _ in range(keep):
                out_lines.append("")
        else:
            out_lines.append(line)
            i += 1
    if not changed:
        return text, False
    new_text = "\n".join(out_lines)
    if text.endswith("\n"):
        new_text += "\n"
    return new_text, True


def _diet_space_runs(text, protected_lines, lines):
    """Rule 4: collapse runs of 2+ ASCII spaces/tabs within a line into 1
    space. Leading indentation and trailing whitespace are not touched (the
    latter is the job of rule 2). Protected spans (inline code, inline math,
    link spans) are kept verbatim."""
    out_lines = []
    changed = False
    for idx, line in enumerate(lines, 1):
        if idx in protected_lines:
            out_lines.append(line)
            continue
        if not line:
            out_lines.append(line)
            continue
        # Find leading whitespace.
        lead_end = 0
        while lead_end < len(line) and line[lead_end] in " \t":
            lead_end += 1
        # Find trailing whitespace.
        trail_start = len(line)
        while trail_start > lead_end and line[trail_start - 1] in " \t":
            trail_start -= 1
        # The "middle" is line[lead_end:trail_start].
        middle = line[lead_end:trail_start]
        if not middle:
            out_lines.append(line)
            continue
        # Build protected spans within the middle (inline code, inline math,
        # links). Use the original line positions.
        protect = []
        for s, e in _inline_code_spans(line):
            protect.append((s, e))
        masked = _mask_inline_code(line)
        for s, e in _math_spans(masked):
            protect.append((s, e))
        masked = _mask_spans(masked, _math_spans(masked))
        for s, e in _link_spans(line):
            protect.append((s, e))
        # Walk the middle, collapsing unprotected runs of 2+ spaces/tabs into
        # a single space.
        new_middle_chars = []
        i = lead_end
        while i < trail_start:
            # Check if i is inside a protected span.
            in_protect = False
            for s, e in protect:
                if s <= i < e:
                    in_protect = True
                    # Copy the whole protected span at once.
                    new_middle_chars.append(line[i:e])
                    i = e
                    break
            if in_protect:
                continue
            ch = line[i]
            if ch in " \t":
                # Find the run of unprotected spaces/tabs.
                run_start = i
                while i < trail_start and line[i] in " \t":
                    # Stop if we enter a protected span.
                    in_p = False
                    for s, e in protect:
                        if s <= i < e:
                            in_p = True
                            break
                    if in_p:
                        break
                    i += 1
                run_len = i - run_start
                if run_len >= 2:
                    new_middle_chars.append(" ")
                    changed = True
                else:
                    new_middle_chars.append(line[run_start:i])
            else:
                new_middle_chars.append(ch)
                i += 1
        new_middle = "".join(new_middle_chars)
        new_line = line[:lead_end] + new_middle + line[trail_start:]
        out_lines.append(new_line)
    if not changed:
        return text, False
    new_text = "\n".join(out_lines)
    if text.endswith("\n"):
        new_text += "\n"
    return new_text, True


def diet_text(text):
    """The 0.8.0 diet: a deterministic, idempotent rewrite that removes a
    small set of redundant characters without changing any link.

    The four rules are applied in order: fullwidth ASCII alnum to ASCII,
    trailing space removal (keeping hard breaks), blank-run collapse, and
    internal space-run collapse. Each rule is guarded by the link set Φ: if
    applying the rule changes Φ, the rule's output is discarded.

    The return value carries the before/after `text_metrics`, the integer
    `saved_tokens` and `saved_percent`, and an `applied` dict (1 per rule
    that actually changed the text, 0 otherwise)."""
    if not isinstance(text, str):
        return _editor_error("invalid_option")
    before = text_metrics(text)
    before_tokens = before["tokens"]

    # Helper that runs one rule with the link guard. Returns (new_text,
    # applied_flag).
    def _run_rule(rule_fn, current, *args):
        before_links = _extract_link_set(current)
        candidate, changed = rule_fn(current, *args)
        if not changed:
            return current, 0
        after_links = _extract_link_set(candidate)
        if after_links != before_links:
            return current, 0
        return candidate, 1

    current = text
    applied = {name: 0 for name in DIET_RULES}

    # Rule 1: fullwidth_alnum (no protected-span dependency).
    current, flag = _run_rule(_diet_fullwidth_alnum, current)
    applied["fullwidth_alnum"] = flag

    # Rules 2-4 need the protected line set, which depends on the current text.
    protected, lines = _diet_protected_lines(current)
    current, flag = _run_rule(_diet_trailing_space, current, protected, lines)
    applied["trailing_space"] = flag

    # Recompute protected/lines after rule 2 (line content may have changed).
    protected, lines = _diet_protected_lines(current)
    current, flag = _run_rule(_diet_blank_runs, current, protected, lines)
    applied["blank_runs"] = flag

    protected, lines = _diet_protected_lines(current)
    current, flag = _run_rule(_diet_space_runs, current, protected, lines)
    applied["space_runs"] = flag

    after = text_metrics(current)
    after_tokens = after["tokens"]
    saved_tokens = max(0, before_tokens - after_tokens)
    if before_tokens > 0:
        saved_percent = (200 * saved_tokens + before_tokens) // (2 * before_tokens)
    else:
        saved_percent = 0
    return {
        "text": current,
        "before": before,
        "after": after,
        "saved_tokens": saved_tokens,
        "saved_percent": saved_percent,
        "applied": applied,
    }


# ---- chunks -----------------------------------------------------------------

_PROTECTED_ATOM_TYPES = frozenset({
    "frontmatter", "code", "math", "table", "comment", "callout", "quote",
    "html",
})


def _line_offsets(lines):
    """Character offset of the start of each line (1-based index i maps to
    offsets[i-1]). The final entry is `len(text)` so a slice
    `text[offsets[a-1]:offsets[b]]` covers lines a..b inclusive."""
    offsets = [0]
    for line in lines[:-1]:
        offsets.append(offsets[-1] + len(line) + 1)
    offsets.append(sum(len(line) + 1 for line in lines[:-1]) +
                   (len(lines[-1]) if lines else 0))
    return offsets


def _build_atoms(text):
    """Split a normalized text into atoms. Returns a list of dicts with
    keys: `start_line`, `end_line` (1-based, inclusive), `text` (the exact
    substring of the original text). Concatenating `text` for all atoms in
    order equals the original text."""
    text = _normalize_text(text)
    lines = text.split("\n")
    # Keep the trailing '' element so a final '\n' is preserved.
    n = len(lines)
    offsets = _line_offsets(lines)

    nodes, _ = _parse_document(text)
    # _parse_document strips the trailing empty line from `lines`, so we
    # rebuild lines from text to keep it.
    nodes_sorted = sorted(nodes, key=lambda nd: nd["start"])

    # Group nodes into atoms. Walk the nodes; each atom is a maximal run of
    # consecutive non-protected nodes not separated by a blank line, possibly
    # preceded by heading nodes. Protected nodes are always single atoms.
    atoms = []  # list of (start_line, end_line)
    pending_headings = []  # list of (start_line, end_line) of heading nodes

    def _flush_pending_as_own_atom():
        if pending_headings:
            s = pending_headings[0][0]
            e = pending_headings[-1][1]
            atoms.append((s, e))
            pending_headings.clear()

    prev_end = 0  # end line of the previous node (0 = none)
    for node in nodes_sorted:
        ntype = node["type"]
        ns, ne = node["start"], node["end"]
        if ntype == "heading":
            # Headings attach to the next atom; buffer them.
            pending_headings.append((ns, ne))
            prev_end = ne
            continue
        if ntype in _PROTECTED_ATOM_TYPES:
            # Flush any pending headings as their own atom first.
            _flush_pending_as_own_atom()
            atoms.append((ns, ne))
            prev_end = ne
            continue
        # Other node (paragraph, list_item, rule, properties): decide whether
        # to start a new atom or extend the previous one.
        # An atom boundary is a blank line between two non-protected nodes.
        # If there is a blank line between prev_end and ns, start a new atom.
        has_blank_between = False
        if prev_end > 0:
            for k in range(prev_end + 1, ns):
                if 1 <= k <= n and lines[k - 1].strip() == "":
                    has_blank_between = True
                    break
        if (not atoms) or has_blank_between or pending_headings:
            # Start a new atom, attaching pending headings.
            start = ns
            if pending_headings:
                start = pending_headings[0][0]
                pending_headings.clear()
            atoms.append((start, ne))
        else:
            # Extend the previous atom.
            s, _e = atoms[-1]
            atoms[-1] = (s, ne)
        prev_end = ne

    # Any trailing headings form their own atom.
    _flush_pending_as_own_atom()

    # If there were no nodes at all (e.g. empty text), return a single atom
    # covering the whole text.
    if not atoms:
        atoms.append((1, n))

    # Extend each atom's end_line to just before the next atom's start_line
    # (so the blank lines between atoms are absorbed into the earlier atom),
    # and the last atom's end_line to the final line of the text. This keeps
    # the concatenation of atom texts byte-identical to the original.
    extended = []
    for i, (s, e) in enumerate(atoms):
        if i + 1 < len(atoms):
            next_start = atoms[i + 1][0]
            new_e = next_start - 1
        else:
            new_e = n
        extended.append((s, new_e))
    atoms = extended

    # Build atom dicts with text slices.
    result = []
    for s, e in atoms:
        s_idx = s - 1
        e_idx = e  # offsets[e] is the start of line e+1, or len(text) for the last
        if e_idx >= len(offsets):
            e_idx = len(offsets) - 1
        chunk_text = text[offsets[s_idx]:offsets[e_idx]]
        result.append({
            "start_line": s,
            "end_line": e,
            "text": chunk_text,
        })
    return result


def chunks(text, max_tokens):
    """Split a note body into a list of token-budgeted chunks.

    Each chunk is a dict with `index`, `text`, `tokens`, `oversize`,
    `start_line`, `end_line`. Atoms are derived from `_parse_document`:
    protected blocks (frontmatter, code, math, table, comment, callout,
    quote, html) are single atoms; heading nodes attach to the next atom;
    everything else is split on blank lines. Atoms are greedily packed into
    chunks; a single atom that exceeds `max_tokens` becomes its own chunk
    with `oversize=True`. Concatenating the `text` of all chunks in order
    reproduces the original text (after LF normalization)."""
    if not isinstance(text, str):
        return _editor_error("invalid_option")
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or \
            max_tokens <= 0:
        return _editor_error("invalid_option")
    atoms = _build_atoms(text)
    chunks_list = []
    current_text = ""
    current_start = None
    current_end = None
    index = 0

    def _close():
        nonlocal current_text, current_start, current_end, index
        if current_text == "" and current_start is None:
            return
        chunks_list.append({
            "index": index,
            "text": current_text,
            "tokens": estimate_tokens(current_text),
            "oversize": False,
            "start_line": current_start,
            "end_line": current_end,
        })
        index += 1
        current_text = ""
        current_start = None
        current_end = None

    for atom in atoms:
        atom_text = atom["text"]
        atom_tokens = estimate_tokens(atom_text)
        if current_text == "":
            # Start a new chunk with this atom.
            current_text = atom_text
            current_start = atom["start_line"]
            current_end = atom["end_line"]
            # If this single atom exceeds the budget, mark oversize and close.
            if atom_tokens > max_tokens:
                chunks_list.append({
                    "index": index,
                    "text": current_text,
                    "tokens": atom_tokens,
                    "oversize": True,
                    "start_line": current_start,
                    "end_line": current_end,
                })
                index += 1
                current_text = ""
                current_start = None
                current_end = None
            continue
        # Try to add this atom to the current chunk.
        candidate = current_text + atom_text
        if estimate_tokens(candidate) <= max_tokens:
            current_text = candidate
            current_end = atom["end_line"]
        else:
            _close()
            current_text = atom_text
            current_start = atom["start_line"]
            current_end = atom["end_line"]
            if atom_tokens > max_tokens:
                chunks_list.append({
                    "index": index,
                    "text": current_text,
                    "tokens": atom_tokens,
                    "oversize": True,
                    "start_line": current_start,
                    "end_line": current_end,
                })
                index += 1
                current_text = ""
                current_start = None
                current_end = None
    _close()
    return chunks_list


# ---- pack -------------------------------------------------------------------
#
# The 0.8.0 pack: select notes from a vault, format each one at a chosen
# granularity, wrap them with stable delimiters, optionally expand a template,
# and return the materials text plus a receipt that lets `pack_verify`
# reproduce the output byte-for-byte (every input that influences the output
# is recorded in the receipt; note bodies never are).

_TEMPLATES_DIR = Path(__file__).parent / "sieve_notes_data" / "templates"
_PACK_NOTE_OPEN = "%%--note"
_PACK_NOTE_CLOSE = "%%--end--%%"
_PACK_PLACEHOLDER_RE = re.compile(r"\{\{(.*?)\}\}", re.DOTALL)


def _read_template_file(path):
    """Read a template file's frontmatter and body.

    Returns (meta, body) where meta has the `name` and `description` keys and
    body is the text after the closing `---` of the frontmatter (no leading
    newline). When the file has no frontmatter, meta carries just the stem."""
    text = path.read_text(encoding="utf-8")
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            frontmatter = text[3:end]
            body = text[end + 4:]
            if body.startswith("\n"):
                body = body[1:]
            meta = {}
            for line in frontmatter.split("\n"):
                if ":" in line:
                    k, _, v = line.partition(":")
                    meta[k.strip()] = v.strip()
            if "name" not in meta:
                meta["name"] = path.stem
            if "description" not in meta:
                meta["description"] = ""
            return meta, body
    return {"name": path.stem, "description": ""}, text


def list_templates():
    """The list of available pack templates (name and description)."""
    out = []
    for name in PACK_TEMPLATE_NAMES:
        path = _TEMPLATES_DIR / f"{name}.md"
        if not path.exists():
            continue
        meta, _body = _read_template_file(path)
        out.append({"name": meta["name"], "description": meta["description"]})
    return out


def load_template(name):
    """The body of one pack template (after the frontmatter).

    Returns the body string, or the closed error dict `unknown_template`
    when the name is not in the vocabulary or the file is missing."""
    if name not in PACK_TEMPLATE_NAMES:
        return _editor_error("unknown_template")
    path = _TEMPLATES_DIR / f"{name}.md"
    if not path.exists():
        return _editor_error("unknown_template")
    _meta, body = _read_template_file(path)
    return body


def _pack_extract_sections(text, requested_headings):
    """Extract the sections of `text` whose heading text matches one of
    `requested_headings`. A section runs from its heading line to the line
    before the next heading at the same or higher level. Returns the joined
    section text, or None when a requested heading is not present."""
    nodes, _ = _parse_document(text)
    headings = []
    for node in nodes:
        if node["type"] == "heading":
            line = node["lines"][0]
            m = _HEADING_RE.match(line)
            if m:
                headings.append((node["start"], len(m.group(1)),
                                 m.group(2)))
    lines = _normalize_text(text).split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    n = len(lines)
    sections = []
    for requested in requested_headings:
        match_idx = None
        for i, (start, level, title) in enumerate(headings):
            if title == requested:
                match_idx = i
                break
        if match_idx is None:
            return None
        start, level, _title = headings[match_idx]
        end_line = n
        for j in range(match_idx + 1, len(headings)):
            next_start, next_level, _nt = headings[j]
            if next_level <= level:
                end_line = next_start - 1
                break
        sections.append("\n".join(lines[start - 1:end_line]))
    return "\n".join(sections)


def _pack_outline(text):
    """The heading lines of `text`, each followed by a newline, in order."""
    nodes, _ = _parse_document(text)
    out = []
    for node in nodes:
        if node["type"] == "heading":
            out.append(node["lines"][0] + "\n")
    return "".join(out)


def _pack_info_block(rel, note, body, out_count, in_count):
    """The fixed info-granularity block: path, title, tags, link counts and
    the text_metrics of the body."""
    headings = note.get("headings") or []
    title = headings[0] if headings else _note_name(rel)
    tag_names = sorted(set(note.get("tag_data", {}).get("names", [])))
    metrics = text_metrics(body)
    lines = [
        f"path: {rel}",
        f"title: {title}",
        f"tags: {', '.join(tag_names)}",
        f"out_links: {out_count}",
        f"in_links: {in_count}",
        f"chars: {metrics['chars']}",
        f"lines: {metrics['lines']}",
        f"bytes: {metrics['bytes']}",
        f"tokens: {metrics['tokens']}",
    ]
    return "\n".join(lines) + "\n"


def _pack_diagnostic_text(vault):
    """The diagnostic block a template substitutes at `{{context.diagnostics}}`:
    one line per finding kind with its count, then one line per finding."""
    diag = diagnose_vault(vault)
    if diag.get("error"):
        return ""
    out = [f"{k} {diag['counts'][k]}" for k in FINDING_KINDS]
    for finding in diag["findings"]:
        row = f"{finding['note']}:{finding['line']} {finding['kind']}"
        if "name" in finding:
            row += f" {finding['name']}"
        if "paths" in finding:
            row += " " + ",".join(finding["paths"])
        out.append(row)
    return "\n".join(out) + ("\n" if out else "")


def _pack_changes_text(diff):
    """The diff block a template substitutes at `{{context.changes}}`:
    the four counts first, then one line per non-same note."""
    if not diff:
        return ""
    counts = diff.get("counts", {})
    out = [f"{state} {counts.get(state, 0)}" for state in NOTE_DIFF_STATES]
    for path, state in sorted(diff.get("notes", {}).items()):
        if state != "same":
            out.append(f"{state} {path}")
    return "\n".join(out) + ("\n" if out else "")


def _pack_substitute(template_body, materials_text, note_count, note_paths,
                     diag_text, changes_text, goal, constraints, values):
    """One-pass substitution of the placeholders of `template_body`.

    Returns (substituted_text, error_word_or_None, unfilled_labels,
    empty_labels). Values from `values` are substituted as-is; no
    placeholder inside a value is re-expanded. `unfilled_labels` are
    required keys that are absent from `values` (cause `ask_missing`).
    `empty_labels` are required keys whose value is empty or blank
    (cause `placeholder_unfilled`)."""
    unfilled = []
    empty = []
    out_parts = []
    pos = 0
    for m in _PACK_PLACEHOLDER_RE.finditer(template_body):
        out_parts.append(template_body[pos:m.start()])
        label = m.group(1)
        if label == "materials":
            rep = materials_text
        elif label == "note.count":
            rep = str(note_count)
        elif label == "note.paths":
            rep = note_paths
        elif label == "context.diagnostics":
            rep = diag_text
        elif label == "context.changes":
            rep = changes_text
        elif label == "goal":
            rep = goal or ""
        elif label == "constraints":
            rep = constraints or ""
        elif label.startswith("ask:"):
            key = label[4:]
            if key not in values:
                unfilled.append(key)
                rep = ""
            else:
                rep = str(values[key])
                if not rep.strip():
                    empty.append(key)
        elif label.startswith("ask?:"):
            key = label[5:]
            rep = str(values[key]) if key in values else ""
        elif label.startswith("select:"):
            options = label[7:].split("|")
            key = label[7:]
            val = values.get(key)
            if val is not None and str(val) in options:
                rep = str(val)
            else:
                rep = ""
                for opt in options:
                    if values.get(opt):
                        rep = opt
                        break
                if not rep:
                    unfilled.append(key)
        else:
            return None, "unknown_placeholder", unfilled, empty
        out_parts.append(rep)
        pos = m.end()
    out_parts.append(template_body[pos:])
    return "".join(out_parts), None, unfilled, empty


def pack_vault(vault, *, roots=(), hops=0, direction="out", component=False,
               where=(), exclude=(), default_granularity="full",
               section_headings=None, buffers=None, template=None, values=None,
               goal=None, constraints=None, budget_tokens=None, diet=False,
               aliases=False, **kwargs):
    """Pack a selection of notes into one materials text plus a receipt.

    The selection starts at `roots`, expands to a weak component when
    `component` is set, follows resolved links for `hops` levels in the given
    `direction`, then keeps the notes that match every `where` predicate and
    drops the `exclude` paths. Each selected note is formatted at
    `default_granularity` (full, sections, outline or info), optionally run
    through `diet_text` first, wrapped with stable delimiters and joined into
    the materials text. When `template` is given, the materials text and the
    other context values replace the matching placeholders of the template
    body (one pass, no re-expansion). When `budget_tokens` is given, the
    final text is also split into token-budgeted parts. With `aliases`,
    broken name-only links fall back to the frontmatter `aliases` values
    (see `_resolve_detailed`), so an alias link expands the selection and
    its target is not a broken link of the inspection; the receipt then
    carries the flag so `pack_verify` reproduces the output.

    The return value carries the final text (with the template applied, or
    the materials text otherwise), the per-note list (path, granularity,
    sha256, bytes, tokens, source), the totals, the inspection and the
    receipt (every input that influences the output; note bodies are not in
    the receipt). On a closed-vocabulary error, the return is an error dict
    with an `error` word of `PACK_ERROR_WORDS`."""
    if direction not in PACK_DIRECTIONS:
        return _editor_error("invalid_option")
    if default_granularity not in PACK_GRANULARITIES:
        return _editor_error("invalid_option")
    if default_granularity == "sections" and not section_headings:
        return _editor_error("no_sections")
    if hops < 0 or not isinstance(hops, int) or isinstance(hops, bool):
        return _editor_error("invalid_option")
    root = Path(vault)
    if not root.exists():
        return _editor_error("input_not_found")
    if not root.is_dir():
        return _editor_error("not_a_directory")

    loaded = _load_vault(vault)
    notes_by_rel = {n["rel"]: n for n in loaded["notes"]}

    # ---- selection: roots -> component -> hops -> where -> exclude
    root_set = set()
    for r in roots:
        if r not in notes_by_rel:
            return _editor_error("bad_selection")
        root_set.add(r)
    if not root_set:
        return _editor_error("bad_selection")

    rows = _resolved_rows(loaded, aliases=aliases)
    outgoing = {}
    incoming = {}
    for src, _l, _lt, dst in rows:
        if src == dst:
            continue
        outgoing.setdefault(src, set()).add(dst)
        incoming.setdefault(dst, set()).add(src)

    selected = set(root_set)
    if component:
        all_paths = sorted(notes_by_rel.keys())
        adjacency = {}
        for src, dsts in outgoing.items():
            adjacency.setdefault(src, set()).update(dsts)
            for d in dsts:
                adjacency.setdefault(d, set()).add(src)
        for d, srcs in incoming.items():
            adjacency.setdefault(d, set()).update(srcs)
            for s in srcs:
                adjacency.setdefault(s, set()).add(d)
        components = _weak_components(all_paths, adjacency)
        new_selected = set()
        for r in root_set:
            for comp in components:
                if r in comp:
                    new_selected.update(comp)
                    break
        selected = new_selected

    frontier = set(selected)
    for _ in range(hops):
        new_frontier = set()
        for path in frontier:
            if direction in ("out", "both"):
                for tgt in outgoing.get(path, ()):
                    if tgt not in selected:
                        selected.add(tgt)
                        new_frontier.add(tgt)
            if direction in ("in", "both"):
                for src in incoming.get(path, ()):
                    if src not in selected:
                        selected.add(src)
                        new_frontier.add(src)
        frontier = new_frontier
        if not frontier:
            break

    if where:
        specs = []
        for text in where:
            word, arg, reason = _parse_predicate(text)
            if reason is not None:
                return _editor_error("invalid_option")
            specs.append((word, arg))
        matchers, _rows = _predicate_matchers(loaded, specs)
        selected = {rel for rel in selected
                    if rel in notes_by_rel and
                    all(match(notes_by_rel[rel]) for match in matchers)}

    selected -= set(exclude)
    if not selected:
        return _editor_error("bad_selection")
    selected_list = _fold_sorted(selected)

    # ---- per-note formatting
    section_headings = list(section_headings or [])
    materials_parts = []
    notes_out = []
    total_chars = 0
    total_lines = 0
    total_bytes = 0
    total_tokens = 0
    for rel in selected_list:
        note = notes_by_rel[rel]
        if buffers and rel in buffers:
            body = _normalize_text(buffers[rel])
            source = "buffer"
        else:
            p = root.joinpath(*rel.split("/"))
            data, reason = _read_note_bytes(p, DEFAULT_MAX_FILE_BYTES)
            if reason is not None:
                return _editor_error("input_not_found")
            text, decode_reason = _decode_policy(data)
            if decode_reason is not None:
                return _editor_error("input_not_found")
            body = _normalize_text(text)
            source = "disk"
        if diet:
            body = diet_text(body)["text"]

        if default_granularity == "sections":
            formatted = _pack_extract_sections(body, section_headings)
            if formatted is None:
                return _editor_error("no_sections")
        elif default_granularity == "outline":
            formatted = _pack_outline(body)
        elif default_granularity == "info":
            out_count = len(outgoing.get(rel, ()))
            in_count = len(incoming.get(rel, ()))
            formatted = _pack_info_block(rel, note, body, out_count, in_count)
        else:  # full
            formatted = body

        body_bytes = formatted.encode("utf-8")
        sha = hashlib.sha256(body_bytes).hexdigest()
        sha8 = sha[:8]
        delimiter = (f"{_PACK_NOTE_OPEN} path={rel} "
                     f"granularity={default_granularity} sha256={sha8}--%%\n")
        materials_parts.append(delimiter + formatted + "\n" +
                               _PACK_NOTE_CLOSE + "\n")
        metrics = text_metrics(formatted)
        total_chars += metrics["chars"]
        total_lines += metrics["lines"]
        total_bytes += metrics["bytes"]
        total_tokens += metrics["tokens"]
        notes_out.append({
            "path": rel,
            "granularity": default_granularity,
            "sha256": sha,
            "bytes": metrics["bytes"],
            "tokens": metrics["tokens"],
            "source": source,
        })

    materials_text = "".join(materials_parts)

    # ---- template substitution (one pass, no re-expansion)
    template_info = None
    template_body = None
    if template:
        template_body = load_template(template)
        if isinstance(template_body, dict) and "error" in template_body:
            return template_body
        template_sha = hashlib.sha256(
            template_body.encode("utf-8")).hexdigest()
        template_info = {"name": template, "sha256": template_sha}

    values = dict(values or {})
    unfilled = []
    empty_labels = []
    if template:
        note_paths_text = "\n".join(selected_list)
        diag_text = ""
        if "{{context.diagnostics}}" in template_body:
            diag_text = _pack_diagnostic_text(vault)
        changes_text = ""
        prev_receipt = values.get("_previous_receipt")
        if prev_receipt is not None and \
                "{{context.changes}}" in template_body:
            current_receipt_stub = {
                "notes": [{"path": n["path"], "sha256": n["sha256"]}
                          for n in notes_out],
            }
            changes_text = _pack_changes_text(
                pack_diff(prev_receipt, current_receipt_stub))
        substituted, error, unfilled, empty_labels = _pack_substitute(
            template_body, materials_text, len(notes_out), note_paths_text,
            diag_text, changes_text, goal or "", constraints or "", values)
        if error == "unknown_placeholder":
            return _editor_error("unknown_placeholder")
        if unfilled:
            return _editor_error("ask_missing")
        final_text = substituted
    else:
        final_text = materials_text

    # ---- budget split
    parts = None
    over_budget_indices = []
    if budget_tokens is not None:
        if (not isinstance(budget_tokens, int) or isinstance(budget_tokens, bool)
                or budget_tokens <= 0):
            return _editor_error("invalid_option")
        chunk_list = chunks(final_text, budget_tokens)
        if isinstance(chunk_list, dict) and "error" in chunk_list:
            return chunk_list
        parts = chunk_list
        for c in parts:
            if c.get("oversize"):
                over_budget_indices.append(c["index"])

    # ---- inspection
    outside_paths = set()
    for rel in selected_list:
        for tgt in outgoing.get(rel, ()):
            if tgt not in selected:
                outside_paths.add(tgt)
    broken_paths = set()
    for rel in selected_list:
        note = notes_by_rel[rel]
        for line_no, link_type, raw_target in note["links"]:
            state, _target = _resolve_one(link_type, raw_target, rel,
                                          loaded["index"], aliases=aliases)
            if state != "resolved":
                broken_paths.add(rel)
                break
    inspection = {
        "outside_reference": {"count": len(outside_paths),
                              "paths": _fold_sorted(outside_paths)},
        "broken_link": {"count": len(broken_paths),
                        "paths": _fold_sorted(broken_paths)},
        "placeholder_unfilled": {"count": len(empty_labels),
                                 "labels": list(empty_labels)},
        "over_budget": {"count": len(over_budget_indices),
                        "indices": over_budget_indices},
    }

    # ---- totals and output
    totals = {
        "notes": len(notes_out),
        "chars": total_chars,
        "lines": total_lines,
        "bytes": total_bytes,
        "tokens": total_tokens,
    }
    output_bytes = final_text.encode("utf-8")
    output_sha = hashlib.sha256(output_bytes).hexdigest()
    output_tokens = estimate_tokens(final_text)

    receipt = {
        "engine_version": NOTES_VERSION,
        "selection": {
            "roots": list(roots),
            "hops": hops,
            "direction": direction,
            "component": bool(component),
            "where": list(where),
            "exclude": list(exclude),
            **({"aliases": True} if aliases else {}),
        },
        "granularity": {n["path"]: n["granularity"] for n in notes_out},
        "section_headings": section_headings,
        "diet": bool(diet),
        "template": template_info,
        "goal": goal or "",
        "constraints": constraints or "",
        "values": values,
        "notes": [{"path": n["path"], "sha256": n["sha256"],
                   "source": n["source"]} for n in notes_out],
        "output": {"sha256": output_sha, "tokens": output_tokens},
    }

    result = {
        "text": final_text,
        "notes": notes_out,
        "totals": totals,
        "inspection": inspection,
        "receipt": receipt,
    }
    if parts is not None:
        result["parts"] = parts
    return result


def _coerce_receipt(receipt):
    """Accept a receipt as a dict or a JSON string and return a dict."""
    if isinstance(receipt, str):
        return json.loads(receipt)
    return receipt


def pack_verify(vault, receipt):
    """Re-run `pack_vault` with the parameters recorded in `receipt` and
    compare the output.

    Returns `{"result": "reproduced", "causes": []}` when every disk note's
    sha256 still matches, no buffer note was used, the template body's sha256
    still matches and the output sha256 still matches. Otherwise returns
    `{"result": "changed", "causes": [...]}` with one cause per change
    (note_changed, note_missing, template_changed, buffer_not_verifiable)."""
    receipt = _coerce_receipt(receipt)
    sel = receipt.get("selection", {})
    gran_map = receipt.get("granularity", {})
    granularities = set(gran_map.values())
    default_granularity = granularities.pop() if len(granularities) == 1 \
        else "full"
    section_headings = receipt.get("section_headings") or None
    template_info = receipt.get("template")
    values = receipt.get("values", {})
    goal = receipt.get("goal", "")
    constraints = receipt.get("constraints", "")
    diet = receipt.get("diet", False)
    aliases = sel.get("aliases", False)

    result = pack_vault(
        vault,
        roots=sel.get("roots", ()),
        hops=sel.get("hops", 0),
        direction=sel.get("direction", "out"),
        component=sel.get("component", False),
        where=sel.get("where", ()),
        exclude=sel.get("exclude", ()),
        default_granularity=default_granularity,
        section_headings=section_headings,
        buffers=None,
        template=template_info["name"] if template_info else None,
        values=dict(values),
        goal=goal,
        constraints=constraints,
        budget_tokens=None,
        diet=diet,
        aliases=aliases,
    )
    if "error" in result:
        return {"result": "changed",
                "causes": [{"type": "note_missing", "path": ""}]}

    causes = []
    receipt_notes = {n["path"]: n for n in receipt.get("notes", [])}
    result_notes = {n["path"]: n for n in result["notes"]}
    for path, r_note in receipt_notes.items():
        if r_note.get("source") == "buffer":
            causes.append({"type": "buffer_not_verifiable", "path": path})
            continue
        if path not in result_notes:
            causes.append({"type": "note_missing", "path": path})
        elif result_notes[path]["sha256"] != r_note["sha256"]:
            causes.append({"type": "note_changed", "path": path})
    if template_info:
        result_template = result["receipt"].get("template")
        if result_template and result_template["sha256"] != \
                template_info.get("sha256"):
            causes.append({"type": "template_changed", "path": ""})

    receipt_output = receipt.get("output", {})
    output_matches = (result["receipt"]["output"]["sha256"] ==
                      receipt_output.get("sha256"))
    if not causes and output_matches:
        return {"result": "reproduced", "causes": []}
    return {"result": "changed", "causes": causes}


def pack_diff(receipt_a, receipt_b):
    """Compare two receipts note by note.

    Returns `{"notes": {relpath: state, ...}, "counts": {...}}` where state
    is one of `NOTE_DIFF_STATES` (added, removed, changed, same)."""
    receipt_a = _coerce_receipt(receipt_a)
    receipt_b = _coerce_receipt(receipt_b)
    notes_a = {n["path"]: n["sha256"] for n in receipt_a.get("notes", [])}
    notes_b = {n["path"]: n["sha256"] for n in receipt_b.get("notes", [])}
    notes_out = {}
    counts = {state: 0 for state in NOTE_DIFF_STATES}
    for path in sorted(set(notes_a) | set(notes_b)):
        if path not in notes_a:
            state = "added"
        elif path not in notes_b:
            state = "removed"
        elif notes_a[path] != notes_b[path]:
            state = "changed"
        else:
            state = "same"
        notes_out[path] = state
        counts[state] += 1
    return {"notes": notes_out, "counts": counts}


# ---------------------------------------------------------------- reply check

_REPLY_QUOTE_LEVELS = ("exact", "spacing", "absent", "short")
_REPLY_MATH_LEVELS = ("exact", "spacing", "absent")
_REPLY_BRACKET_OPEN = "「"
_REPLY_BRACKET_CLOSE = "」"
_REPLY_WS_RE = re.compile(r"\s+")


def paths_from_receipt(receipt):
    """Extract the note paths from a pack receipt and return them sorted ascending.

    The receipt is the dict (or JSON string) `pack_vault` writes under the
    `receipt` key; its `notes` list carries one `{"path": ...}` per packed
    note. The paths are returned in code point order, the same order the
    vault walk produces.
    """
    if isinstance(receipt, str):
        receipt = json.loads(receipt)
    paths = [n["path"] for n in receipt.get("notes", []) if n.get("path")]
    return sorted(paths)


def _reply_hash8(text):
    """The first 8 hex chars of the UTF-8 sha256 of a string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def _reply_collapse_ws(text):
    """Collapse runs of whitespace (including newlines) to one space, then strip."""
    return _REPLY_WS_RE.sub(" ", text).strip()


def _reply_first_line(body, needle):
    """1-based line number of the first occurrence of needle in body, or None."""
    pos = body.find(needle)
    if pos == -1:
        return None
    return body.count("\n", 0, pos) + 1


def _reply_math_blocks(text):
    """The math blocks of a note body, each joined with `\\n` (no trailing newline)."""
    nodes, _ = _parse_document(text)
    blocks = []
    for node in nodes:
        if node["type"] == "math":
            blocks.append("\n".join(node["lines"]))
    return blocks


def _reply_make_quote(qtype, start, end, text, material, min_chars):
    """Build one quote result row. The quote string never leaves this function."""
    chars = len(text)
    sha8 = _reply_hash8(text)
    if chars < min_chars:
        return {
            "type": qtype,
            "start_line": start,
            "end_line": end,
            "chars": chars,
            "sha256": sha8,
            "level": "short",
            "matches": [],
        }
    exact_matches = []
    spacing_matches = []
    collapsed = _reply_collapse_ws(text)
    for path, body, _math in material:
        if text in body:
            exact_matches.append({"path": path,
                                  "line": _reply_first_line(body, text)})
        elif collapsed in _reply_collapse_ws(body):
            spacing_matches.append({"path": path})
    if exact_matches:
        exact_matches.sort(key=lambda m: m["path"])
        level = "exact"
        matches = exact_matches
    elif spacing_matches:
        spacing_matches.sort(key=lambda m: m["path"])
        level = "spacing"
        matches = spacing_matches
    else:
        level = "absent"
        matches = []
    return {
        "type": qtype,
        "start_line": start,
        "end_line": end,
        "chars": chars,
        "sha256": sha8,
        "level": level,
        "matches": matches,
    }


def _reply_make_math(start, end, text, material):
    """Build one math result row. The math string never leaves this function."""
    chars = len(text)
    sha8 = _reply_hash8(text)
    collapsed = _reply_collapse_ws(text)
    exact_matches = []
    spacing_matches = []
    for path, _body, math_blocks in material:
        if any(text == mb for mb in math_blocks):
            exact_matches.append({"path": path})
            continue
        if any(collapsed == _reply_collapse_ws(mb) for mb in math_blocks):
            spacing_matches.append({"path": path})
    if exact_matches:
        exact_matches.sort(key=lambda m: m["path"])
        level = "exact"
        matches = exact_matches
    elif spacing_matches:
        spacing_matches.sort(key=lambda m: m["path"])
        level = "spacing"
        matches = spacing_matches
    else:
        level = "absent"
        matches = []
    return {
        "start_line": start,
        "end_line": end,
        "chars": chars,
        "sha256": sha8,
        "level": level,
        "matches": matches,
    }


def reply_check(vault, reply, *, paths, buffers=None, min_chars=8):
    """Check a reply text against a vault's notes for quotes, math, and links.

    The reply is normalized to `\\n` and parsed with the document parser. For
    each blockquote and each `「…」` bracket (outside code fences and
    blockquotes) a quote row is emitted; for each display-math block a math
    row; for each wikilink outside a code fence a link row. Quote and math
    strings never appear in the result — only their sha256 (first 8 hex),
    their char count, their line range and the matches. Link target strings
    are kept (the resolved path or the raw target when broken).

    `paths` are the material notes the quotes and math are checked against.
    `buffers` overrides the on-disk body of a path (the same contract as
    `pack_vault`). A path that is neither on disk nor in `buffers` is
    skipped. The result is deterministic: same inputs in, same bytes out.
    """
    buffers = buffers or {}
    reply = _normalize_text(reply)
    sorted_paths = sorted(paths)

    loaded = _load_vault(vault)
    index = loaded["index"]
    notes_by_rel = {n["rel"]: n for n in loaded["notes"]}

    material = []          # [(path, body, math_blocks)]
    for path in sorted_paths:
        if path in buffers:
            body = _normalize_text(buffers[path])
        elif path in notes_by_rel:
            body = "\n".join(notes_by_rel[path]["lines"])
        else:
            continue
        material.append((path, body, _reply_math_blocks(body)))

    nodes, reply_lines = _parse_document(reply)
    code_lines = set()
    quote_lines = set()
    for node in nodes:
        if node["type"] == "code":
            for ln in range(node["start"], node["end"] + 1):
                code_lines.add(ln)
        elif node["type"] == "quote":
            for ln in range(node["start"], node["end"] + 1):
                quote_lines.add(ln)

    quotes_out = []
    for node in nodes:
        if node["type"] != "quote":
            continue
        stripped = []
        for line in node["lines"]:
            if line.startswith(">"):
                rest = line[1:]
                if rest.startswith(" "):
                    rest = rest[1:]
                stripped.append(rest)
            else:
                stripped.append(line)
        quotes_out.append(_reply_make_quote(
            "blockquote", node["start"], node["end"],
            "\n".join(stripped), material, min_chars))
    for idx, line in enumerate(reply_lines, 1):
        if idx in code_lines or idx in quote_lines:
            continue
        i = 0
        while i < len(line):
            if line[i] == _REPLY_BRACKET_OPEN:
                j = line.find(_REPLY_BRACKET_CLOSE, i + 1)
                if j == -1:
                    break
                quotes_out.append(_reply_make_quote(
                    "bracket", idx, idx, line[i + 1:j], material, min_chars))
                i = j + 1
            else:
                i += 1

    math_out = []
    for node in nodes:
        if node["type"] != "math":
            continue
        if any(ln in code_lines for ln in range(node["start"], node["end"] + 1)):
            continue
        math_out.append(_reply_make_math(
            node["start"], node["end"], "\n".join(node["lines"]), material))

    paths_set = set(sorted_paths)
    links_out = []
    for idx, line in enumerate(reply_lines, 1):
        if idx in code_lines:
            continue
        masked = _mask_inline_code(line)
        masked = _mask_spans(masked, _math_spans(masked))
        for m in _LINK_RE.finditer(masked):
            if m.group(2) is None:
                continue
            raw_target = m.group(2)
            state, target, reason, _candidates = _resolve_detailed(
                "wikilink", raw_target, "", index)
            in_scope = target is not None and target in paths_set
            target_out = target if target is not None else raw_target
            links_out.append({
                "start_line": idx,
                "end_line": idx,
                "target": target_out,
                "state": state,
                "reason": reason,
                "in_scope": in_scope,
                "sha256": _reply_hash8(raw_target),
            })

    totals = {
        "quotes": len(quotes_out),
        "quotes_by_level": {lvl: sum(1 for q in quotes_out if q["level"] == lvl)
                            for lvl in _REPLY_QUOTE_LEVELS},
        "math": len(math_out),
        "math_by_level": {lvl: sum(1 for q in math_out if q["level"] == lvl)
                          for lvl in _REPLY_MATH_LEVELS},
        "links": len(links_out),
        "links_by_state": {st: sum(1 for l in links_out if l["state"] == st)
                           for st in LINK_STATES},
        "links_in_scope": sum(1 for l in links_out if l["in_scope"]),
    }
    return {
        "quotes": quotes_out,
        "math": math_out,
        "links": links_out,
        "totals": totals,
    }


def _emit_reply_check(result, fmt):
    """Print the reply-check result. Quote and math strings never appear."""
    if fmt == "json":
        payload = {
            "notes_version": NOTES_VERSION,
            "command": "reply-check",
            "quotes": result["quotes"],
            "math": result["math"],
            "links": result["links"],
            "totals": result["totals"],
            "exit_code": 0,
        }
        _write_out(_dump_json(payload))
        return
    t = result["totals"]
    lines = [
        f"quotes {t['quotes']}",
        f"math {t['math']}",
        f"links {t['links']}",
    ]
    _write_out(("\n".join(lines) + "\n").encode("utf-8"))


def _run_reply_check_command(rest, fmt):
    """Parse and run the `reply-check` command."""
    paths = []
    receipt_path = None
    min_chars = 8
    vault_path = None
    reply_path = None
    missing_value = False

    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--format":
            if i + 1 >= len(rest):
                missing_value = True
                break
            i += 2
            continue
        if a == "--path":
            if i + 1 >= len(rest):
                missing_value = True
                break
            paths.append(rest[i + 1])
            i += 2
            continue
        if a == "--receipt":
            if i + 1 >= len(rest):
                missing_value = True
                break
            receipt_path = rest[i + 1]
            i += 2
            continue
        if a == "--min-chars":
            if i + 1 >= len(rest):
                missing_value = True
                break
            try:
                min_chars = int(rest[i + 1])
            except ValueError:
                _write_out(_dump_json(_error_dict("reply-check",
                                                  "invalid_option")))
                return 2
            i += 2
            continue
        if a.startswith("--"):
            i += 1
            continue
        if vault_path is None:
            vault_path = a
        elif reply_path is None:
            reply_path = a
        i += 1

    if (missing_value or vault_path is None or reply_path is None
            or (not paths and receipt_path is None)
            or (paths and receipt_path is not None)):
        _write_out(_dump_json(_error_dict("reply-check", "invalid_option")))
        return 2

    vault_root = Path(vault_path)
    if not vault_root.exists():
        _write_out(_dump_json(_error_dict("reply-check", "input_not_found")))
        return 2
    if not vault_root.is_dir():
        _write_out(_dump_json(_error_dict("reply-check", "not_a_directory")))
        return 2

    if receipt_path is not None:
        try:
            receipt_bytes = Path(receipt_path).read_bytes()
            receipt = json.loads(receipt_bytes.decode("utf-8"))
        except (OSError, ValueError):
            _write_out(_dump_json(_error_dict("reply-check",
                                              "input_not_found")))
            return 2
        paths = paths_from_receipt(receipt)
        if not paths:
            _write_out(_dump_json(_error_dict("reply-check",
                                              "invalid_option")))
            return 2

    try:
        reply_bytes = Path(reply_path).read_bytes()
    except OSError:
        _write_out(_dump_json(_error_dict("reply-check", "input_not_found")))
        return 2
    text, decode_reason = _decode_policy(reply_bytes)
    if decode_reason is not None:
        _write_out(_dump_json(_error_dict("reply-check", "input_not_found")))
        return 2
    reply = _normalize_text(text)

    result = reply_check(vault_path, reply, paths=paths, min_chars=min_chars)
    _emit_reply_check(result, fmt)
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv:
        _write_out(f"sieve-notes {__version__}\n".encode("utf-8"))
        return 0
    if "--self-check" in argv:
        code, message = _self_check()
        _write_out((message + "\n").encode("utf-8"))
        return code
    if not argv or argv[0] in ("-h", "--help"):
        _write_out(__doc__.encode("utf-8"))
        return 0 if argv else 2

    cmd = argv[0]
    rest = argv[1:]

    def need_value(args, flag):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                return None
            return args[i + 1]
        return None

    def has_flag(args, flag):
        return flag in args

    def opt_value(args, flag, default):
        v = need_value(args, flag)
        return v if v is not None else default

    def _emit(data, fmt, text_fn):
        """Print the result (or a closed-vocabulary error) in the requested format."""
        if data.get("error"):
            if fmt == "json":
                _write_out(_dump_json(data))
            else:
                _write_out((f"sieve-notes: error: {data['error']}\n"
                            ).encode("utf-8"))
            return
        if fmt == "json":
            _write_out(_dump_json(data))
        else:
            _write_out(text_fn(data).encode("utf-8"))

    fmt = opt_value(rest, "--format", "text")
    if has_flag(rest, "--json"):
        fmt = "json"
    if cmd not in ("graph", "plan", "apply", "undo", "props-apply") and \
            fmt not in ("text", "json"):
        data = _error_dict(cmd, "invalid_option")
        _emit(data, "json", None)
        return 2

    if cmd == "index":
        cleaned = []
        skip_next = False
        for a in rest:
            if skip_next:
                skip_next = False
                continue
            if a in ("--format", "--scope"):
                skip_next = True
                continue
            if a.startswith("--"):
                continue
            cleaned.append(a)
        if not cleaned:
            data = _error_dict("index", "invalid_option")
            _emit(data, fmt, None)
            return 2
        scope = opt_value(rest, "--scope", None)
        if "--scope" in rest and scope is None:
            data = _error_dict("index", "invalid_option")
            _emit(data, fmt, None)
            return 2
        vault_path = cleaned[0]
        data = index_vault(
            vault_path,
            include_hidden_dirs=has_flag(rest, "--include-hidden-dirs"),
            max_file_bytes=int(opt_value(rest, "--max-file-bytes",
                                         str(DEFAULT_MAX_FILE_BYTES))),
            max_files=int(opt_value(rest, "--max-files",
                                    str(DEFAULT_MAX_FILES))),
            no_names=has_flag(rest, "--no-names"),
            scope=scope,
            explain=has_flag(rest, "--explain"),
            aliases=has_flag(rest, "--aliases"),
        )
        code = data["exit_code"]
        if code == 0 and has_flag(rest, "--strict"):
            states = data["totals"]["link_states"]
            if any(states[s] > 0 for s in ("broken", "ambiguous",
                                           "fragment_missing")):
                code = 1
                data = dict(data)
                data["exit_code"] = 1
        _emit(data, fmt, _index_text)
        return code

    if cmd == "blocks":
        cleaned = []
        skip_next = False
        dialect = "auto"
        for a in rest:
            if skip_next:
                skip_next = False
                continue
            if a == "--format":
                skip_next = True
                continue
            if a == "--dialect":
                dialect = opt_value(rest, "--dialect", "auto")
                skip_next = True
                continue
            if a.startswith("--"):
                continue
            cleaned.append(a)
        if not cleaned:
            data = _error_dict("blocks", "invalid_option")
            _emit(data, fmt, None)
            return 2
        data = block_tree(path=cleaned[0], dialect=dialect)
        _emit(data, fmt, _blocks_text)
        return data["exit_code"]

    if cmd == "convert":
        cleaned = []
        skip_next = False
        to = None
        out_path = None
        indent = "2"
        strict = False
        check = False
        i = 0
        while i < len(rest):
            a = rest[i]
            if a == "--format":
                i += 2
                continue
            if a == "--to":
                to = rest[i + 1] if i + 1 < len(rest) else None
                i += 2
                continue
            if a == "-o":
                out_path = rest[i + 1] if i + 1 < len(rest) else None
                i += 2
                continue
            if a == "--indent":
                indent = rest[i + 1] if i + 1 < len(rest) else None
                i += 2
                continue
            if a == "--strict":
                strict = True
                i += 1
                continue
            if a == "--check":
                check = True
                i += 1
                continue
            if a.startswith("--") or a == "-o":
                i += 1
                continue
            cleaned.append(a)
            i += 1
        if not cleaned or to is None:
            data = _error_dict("convert", "invalid_option")
            _emit(data, fmt, None)
            return 2
        if check:
            if out_path is not None or strict:
                data = _error_dict("convert", "invalid_option")
                _emit(data, fmt, None)
                return 2
            data = convert_check(cleaned[0], to, indent=indent)
            _emit(data, fmt, _convert_check_text)
            return data["exit_code"]
        if out_path is None:
            data = _error_dict("convert", "invalid_option")
            _emit(data, fmt, None)
            return 2
        data = convert_file(cleaned[0], to, out_path, indent=indent,
                            strict=strict)
        _emit(data, fmt, _convert_text)
        return data["exit_code"]

    if cmd == "tags":
        cleaned = []
        skip_next = False
        with_notes = False
        no_names = False
        include_hidden = False
        for a in rest:
            if skip_next:
                skip_next = False
                continue
            if a == "--format":
                skip_next = True
                continue
            if a == "--notes":
                with_notes = True
                continue
            if a == "--no-names":
                no_names = True
                continue
            if a == "--include-hidden-dirs":
                include_hidden = True
                continue
            if a.startswith("--"):
                continue
            cleaned.append(a)
        if not cleaned:
            data = _error_dict("tags", "invalid_option")
            _emit(data, fmt, None)
            return 2
        data = tags_vault(cleaned[0], include_hidden_dirs=include_hidden,
                          no_names=no_names, with_notes=with_notes)
        _emit(data, fmt, _tags_text)
        return data["exit_code"]

    if cmd == "props" or cmd == "props-inventory":
        cleaned = []
        values = False
        with_notes = False
        top = 20
        include_hidden = False
        missing_value = False
        i = 0
        while i < len(rest):
            a = rest[i]
            if a == "--format":
                i += 2
                continue
            if a == "--values":
                values = True
                i += 1
                continue
            if a == "--notes":
                with_notes = True
                i += 1
                continue
            if cmd == "props-inventory" and a == "--top":
                if i + 1 >= len(rest):
                    missing_value = True
                    break
                try:
                    top = int(rest[i + 1])
                except ValueError:
                    top = -1
                i += 2
                continue
            if cmd == "props-inventory" and a == "--include-hidden-dirs":
                include_hidden = True
                i += 1
                continue
            if a.startswith("--"):
                i += 1
                continue
            cleaned.append(a)
            i += 1
        if len(cleaned) != 1 or missing_value:
            data = _error_dict(cmd, "invalid_option")
            _emit(data, fmt, None)
            return 2
        if cmd == "props":
            data = props_file(cleaned[0])
            _emit(data, fmt, lambda d: _props_text(d, values))
        else:
            data = props_inventory_vault(cleaned[0], top=top,
                                         include_hidden_dirs=include_hidden)
            _emit(data, fmt,
                  lambda d: _props_inventory_text(d, values, with_notes))
        return data["exit_code"]

    if cmd == "diagnose":
        cleaned = []
        checks = []
        require_keys = []
        properties = False
        properties_schema = None
        searches = False
        searches_file = None
        skip_next = False
        missing_value = False
        i = 0
        while i < len(rest):
            a = rest[i]
            if skip_next:
                skip_next = False
                i += 1
                continue
            if a in ("--format", "--max-file-bytes", "--max-files"):
                skip_next = True
                i += 1
                continue
            if a == "--checks":
                if i + 1 >= len(rest):
                    missing_value = True
                    break
                # one value per flag; a comma-separated value names
                # several checks (`--checks attachments,duplicates`)
                checks.extend(rest[i + 1].split(","))
                i += 2
                continue
            if a == "--require-key":
                if i + 1 >= len(rest):
                    missing_value = True
                    break
                require_keys.append(rest[i + 1])
                i += 2
                continue
            if a == "--properties":
                properties = True
                i += 1
                continue
            if a == "--schema":
                if i + 1 >= len(rest):
                    missing_value = True
                    break
                properties_schema = rest[i + 1]
                i += 2
                continue
            if a == "--searches":
                searches = True
                i += 1
                continue
            if a == "--searches-file":
                if i + 1 >= len(rest):
                    missing_value = True
                    break
                searches_file = rest[i + 1]
                i += 2
                continue
            if a.startswith("--"):
                i += 1
                continue
            cleaned.append(a)
            i += 1
        if not cleaned or missing_value or (properties_schema is not None
                                            and not properties) \
                or (searches_file is not None and not searches):
            data = _error_dict("diagnose", "invalid_option")
            _emit(data, fmt, None)
            return 2
        bad_checks = [c for c in checks if c not in DIAGNOSE_CHECKS]
        if bad_checks:
            data = _error_dict("diagnose", "invalid_option")
            _emit(data, fmt, None)
            return 2
        data = diagnose_vault(
            cleaned[0],
            include_hidden_dirs=has_flag(rest, "--include-hidden-dirs"),
            max_file_bytes=int(opt_value(rest, "--max-file-bytes",
                                         str(DEFAULT_MAX_FILE_BYTES))),
            max_files=int(opt_value(rest, "--max-files",
                                    str(DEFAULT_MAX_FILES))),
            no_names=has_flag(rest, "--no-names"),
            checks=tuple(checks),
            require_keys=tuple(require_keys),
            aliases=has_flag(rest, "--aliases"),
            properties=properties,
            properties_schema=properties_schema,
            searches=searches,
            searches_file=searches_file,
        )
        if data.get("error") == "invalid_properties":
            if fmt == "json":
                _write_out(_dump_json(data))
            else:
                _write_out(("sieve-notes: error: invalid_properties "
                            "key=%s reason=%s\n"
                            % (data["key"], data["reason"])).encode("utf-8"))
            return 2
        if data.get("error") in SEARCH_ERROR_WORDS:
            if fmt == "json":
                _write_out(_dump_json(data))
            else:
                row = "sieve-notes: error: %s" % data["error"]
                if "search" in data:
                    row += " search=%d" % data["search"]
                _write_out((row + "\n").encode("utf-8"))
            return 2
        code = data["exit_code"]
        if code == 0 and searches and \
                any(data["counts"].get(k, 0) for k in SEARCH_FINDING_KINDS):
            code = 1
            data = dict(data)
            data["exit_code"] = 1
        if code == 0 and has_flag(rest, "--strict"):
            if any(data["counts"].get(k, 0) for k in FINDING_KINDS):
                code = 1
                data = dict(data)
                data["exit_code"] = 1
        _emit(data, fmt, _diagnose_text)
        return code

    if cmd == "find":
        cleaned = []
        where = []
        properties = []
        search = None
        include_hidden = False
        missing_value = False
        i = 0
        while i < len(rest):
            a = rest[i]
            if a in ("--format", "--where", "--property", "--search"):
                if i + 1 >= len(rest):
                    missing_value = True
                    break
                if a == "--where":
                    where.append(rest[i + 1])
                elif a == "--property":
                    properties.append(rest[i + 1])
                elif a == "--search":
                    search = rest[i + 1]
                i += 2
                continue
            if a == "--include-hidden-dirs":
                include_hidden = True
                i += 1
                continue
            if a.startswith("--"):
                i += 1
                continue
            cleaned.append(a)
            i += 1
        if not cleaned or missing_value or (not where and not properties
                                            and search is None):
            data = _error_dict("find", "invalid_option")
            _emit(data, fmt, None)
            return 2
        data = find_vault(cleaned[0], predicates=where, properties=properties,
                          search=search, include_hidden_dirs=include_hidden)
        _emit(data, fmt, _find_text)
        return data["exit_code"]

    if cmd == "searches":
        return _run_searches_command(rest, fmt)
    if cmd == "search-run":
        return _run_search_run_command(rest, fmt)
    if cmd == "search-save":
        return _run_search_write_command(rest, fmt, "search-save")
    if cmd == "search-remove":
        return _run_search_write_command(rest, fmt, "search-remove")
    if cmd == "search-rename":
        return _run_search_write_command(rest, fmt, "search-rename")

    if cmd == "diff":
        cleaned = []
        skip_next = False
        for a in rest:
            if skip_next:
                skip_next = False
                continue
            if a == "--format":
                skip_next = True
                continue
            if a.startswith("--"):
                continue
            cleaned.append(a)
        if len(cleaned) != 2:
            data = _error_dict("diff", "invalid_option")
            _emit(data, fmt, None)
            return 2
        data = diff_vaults(cleaned[0], cleaned[1],
                           include_hidden_dirs=has_flag(
                               rest, "--include-hidden-dirs"))
        _emit(data, fmt, _diff_text)
        return data["exit_code"]

    if cmd == "diagram":
        return _run_diagram_command(rest, fmt)
    if cmd == "graph":
        return _run_graph_command(rest)
    if cmd == "plan":
        return _run_plan_command(rest, fmt)
    if cmd == "apply":
        return _run_apply_command(rest, fmt)
    if cmd == "props-apply":
        return _run_props_apply_command(rest, fmt)
    if cmd == "undo":
        return _run_undo_command(rest, fmt)
    if cmd == "pack":
        return _run_pack_command(rest, fmt)
    if cmd == "templates":
        return _run_templates_command(rest, fmt)
    if cmd == "diet":
        return _run_diet_command(rest, fmt)
    if cmd == "chunks":
        return _run_chunks_command(rest, fmt)
    if cmd == "reply-check":
        return _run_reply_check_command(rest, fmt)
    if cmd == "rename":
        return _run_rename_command(rest, fmt)
    if cmd == "tasks":
        return _run_tasks_command(rest, fmt)
    if cmd == "attachments":
        return _run_attachments_command(rest, fmt)
    if cmd == "export-html":
        return _run_export_html_command(rest, fmt)
    if cmd == "export-site":
        return _run_export_site_command(rest, fmt)
    if cmd == "export-slides":
        return _run_export_slides_command(rest, fmt)
    if cmd == "export-epub":
        return _run_export_epub_command(rest, fmt)

    _write_out(_dump_json(_error_dict(cmd, "invalid_option")))
    return 2


# ---------------------------------------------------------- export slides
EXPORT_SLIDES_ON_EXISTS = ("error", "overwrite", "alias")
EXPORT_SLIDES_SPEAKER_NOTES = ("keep", "hide", "split")
EXPORT_SLIDES_SPLIT = ("hr", "h1", "h2")
EXPORT_SLIDES_ERROR_WORDS = ("input_not_found", "not_a_directory",
                             "output_inside_vault", "output_exists",
                             "empty_note", "invalid_option")

_SLIDES_EXTRA = (
    "body{max-width:none;margin:0;padding:0}"
    "main.slides{max-width:none;margin:0;padding:0}"
    ".slide{position:relative;min-height:100vh;display:flex;"
    "flex-direction:column;justify-content:center;"
    "scroll-snap-align:start;padding:32px 48px;"
    "box-sizing:border-box}"
    "html{scroll-snap-type:y mandatory;scroll-behavior:smooth}"
    ".slide-no{position:absolute;bottom:8px;right:16px;color:#999;"
    "font-size:14px}"
    "@page{size:A4 landscape;margin:0}"
    "@media print{body{margin:0;padding:0}"
    ".slide{break-after:page;min-height:100vh;"
    "page-break-after:always}"
    ".slide:last-child{break-after:auto;page-break-after:auto}}"
)
_SLIDES_STYLE = _HTML_STYLE + _SLIDES_EXTRA


def _strip_comments(text):
    """Remove the `%%`...`%%` comment blocks from the text.

    0.19.0: the block handling only.  The inline `%%…%%` pairs are no
    longer stripped here - the inline renderer removes them with the
    same rule the link and the tag scans mask with, so a pair inside a
    code span stays and a lone `%%` stays (the 0.18.0 inline loop cut
    both, against the export rule the other exports follow)."""
    result = []
    in_block = False
    for line in text.split("\n"):
        if in_block:
            if "%%" in line:
                idx = line.index("%%")
                rest = line[idx + 2:]
                in_block = False
                if rest.strip():
                    result.append(rest)
            continue
        stripped = line.strip()
        if stripped.startswith("%%") and "%%" not in stripped[2:]:
            in_block = True
            continue
        result.append(line)
    return "\n".join(result)


def _split_slides(text, split):
    """Split note body text into slide chunks.

    Returns a list of text chunks (one per slide). Empty/blank-only chunks
    are dropped. `split` is 'hr', 'h1', or 'h2'.
    """
    nodes, _ = _parse_document(text)
    if not nodes:
        stripped = text.strip()
        return [text] if stripped else []

    if split == "hr":
        chunks = []
        current = []
        for node in nodes:
            if node["type"] == "rule":
                if current:
                    chunk_text = "\n".join(
                        _node_lines(text, current))
                    if chunk_text.strip():
                        chunks.append(chunk_text)
                    current = []
            else:
                current.append(node)
        if current:
            chunk_text = "\n".join(_node_lines(text, current))
            if chunk_text.strip():
                chunks.append(chunk_text)
        return chunks

    level = 1 if split == "h1" else 2
    chunks = []
    current = []
    for node in nodes:
        if node["type"] == "heading":
            heading_level = _heading_level(node["lines"][0])
            if heading_level is not None and heading_level <= level:
                if current:
                    chunk_text = "\n".join(_node_lines(text, current))
                    if chunk_text.strip():
                        chunks.append(chunk_text)
                    current = []
        current.append(node)
    if current:
        chunk_text = "\n".join(_node_lines(text, current))
        if chunk_text.strip():
            chunks.append(chunk_text)
    return chunks


def _heading_level(line):
    """The heading level (1-6) of a line, or None if it is not a heading."""
    m = re.match(r"^(#{1,6})\s", line)
    return len(m.group(1)) if m else None


def _node_lines(text, nodes):
    """The original text lines covered by `nodes`."""
    if not nodes:
        return []
    lines = text.split("\n")
    start = nodes[0]["start"]
    end = nodes[-1]["end"]
    return lines[start - 1:end]


def export_slides(vault, path, out_dir, *, split="hr",
                  on_exists="error", lang="ja", copy_attachments=True,
                  math="raw", toc=None, aliases=False, theme="default",
                  speaker_notes="keep", footnotes="render",
                  highlight="none", paper=None, orientation=None,
                  margin=None):
    """Render one note as a slide deck in a single HTML file.

    The note body (frontmatter and comments stripped) is split into slides
    by ``split`` (``hr``, ``h1`` or ``h2``). Each slide becomes a
    ``<section class="slide">`` with a slide number. The CSS carries
    ``scroll-snap``, ``@page`` and ``break-after`` rules so the deck
    scrolls one slide at a time and prints one slide per page. No script
    or external resource is included. With ``aliases=True``, a name-only
    link that no file name matches falls back to the frontmatter
    ``aliases`` values, so an alias link points at the page of the owning
    note (the written display text is kept). ``theme`` is ``"default"``
    (the fixed style), ``"dark"`` or ``"print"``: the theme override sits
    between the base CSS and the slide rules (any other value is
    ``invalid_arguments``). ``speaker_notes`` is ``"keep"`` (speaker
    callouts stay in the slides), ``"hide"`` (they are removed) or
    ``"split"`` (they are removed and written to ``NAME.notes.html``, one
    ``<section class="slide-notes">`` per slide that carries them); with
    ``hide`` and ``split`` the return value carries ``speaker_notes``
    (``slides_with_notes``, ``notes``), and ``split`` also
    ``notes_path`` and ``notes_sha256``. ``footnotes`` is ``"raw"`` (the
    default, the 0.18.0 bytes) or ``"render"``: the ``[^id]`` markers
    become superscript links and the ``[^id]: text`` definitions gather
    at the end of the slide that referenced them (the numbers restart
    per slide), the return value carries ``footnotes`` (``rendered``,
    ``undefined``, ``unused``, summed over the slides), and the footnote
    CSS sits between the theme override and the slide rules. An inline
    ``%%…%%`` comment renders away in every mode. ``highlight`` is
    ``"none"`` (the default, the 0.20.0 bytes) or ``"syntax"``: the
    fenced code of the ``HIGHLIGHT_LANGUAGES`` languages wraps its
    tokens in the fixed ``<span class="tok-X">`` forms, the token
    colors sit between the theme override and the slide rules, and the
    return value carries ``highlight`` (``blocks``, ``languages``,
    ``plain``, summed over the slides).  ``paper`` and ``orientation``
    are not taken: the slide paper is fixed (``A4 landscape``) and any
    value for either is ``invalid_arguments``.  ``margin`` is not
    taken either (the slide layout carries no print margin) and any
    value is ``invalid_arguments``.
    """
    if toc is not None:
        return _error_dict("export-slides", "invalid_arguments")
    if paper is not None or orientation is not None:
        return _error_dict("export-slides", "invalid_arguments")
    if margin is not None:
        return _error_dict("export-slides", "invalid_arguments")
    if theme not in EXPORT_THEMES:
        return _error_dict("export-slides", "invalid_arguments")
    if speaker_notes not in EXPORT_SLIDES_SPEAKER_NOTES:
        return _error_dict("export-slides", "invalid_arguments")
    if footnotes not in EXPORT_FOOTNOTES:
        return _error_dict("export-slides", "invalid_arguments")
    if highlight not in EXPORT_HIGHLIGHT:
        return _error_dict("export-slides", "invalid_arguments")
    if split not in EXPORT_SLIDES_SPLIT:
        return _error_dict("export-slides", "invalid_option")
    if on_exists not in EXPORT_SLIDES_ON_EXISTS:
        return _error_dict("export-slides", "invalid_option")
    root = Path(vault)
    if not root.exists():
        return _error_dict("export-slides", "input_not_found")
    if not root.is_dir():
        return _error_dict("export-slides", "not_a_directory")
    note_path = root.joinpath(*path.split("/"))
    if not note_path.exists() or not note_path.is_file():
        return _error_dict("export-slides", "input_not_found")
    out_root = Path(out_dir)
    out_root_abs = os.path.abspath(out_root)
    vault_root_abs = os.path.abspath(root)
    if out_root_abs == vault_root_abs or \
            out_root_abs.startswith(vault_root_abs + os.sep):
        return _error_dict("export-slides", "output_inside_vault")

    data = _read_note_bytes(note_path, DEFAULT_MAX_FILE_BYTES)[0]
    if data is None:
        return _error_dict("export-slides", "input_not_found")
    text, decode_reason = _decode_policy(data)
    if decode_reason is not None:
        return _error_dict("export-slides", "input_not_found")
    text = _normalize_text(text)

    # Strip frontmatter
    lines = text.split("\n")
    region = _frontmatter_region(lines)
    fm_title = None
    if region is not None:
        fm_lines = lines[region[0]:region[1] + 1]
        body_text = "\n".join(lines[region[1] + 1:])
        for fm_line in fm_lines:
            if fm_line.strip().startswith("title:"):
                fm_title = fm_line.split(":", 1)[1].strip()
    else:
        body_text = text

    # Strip comments
    body_text = _strip_comments(body_text)
    body_text = _normalize_text(body_text)

    # Split into slides
    slide_texts = _split_slides(body_text, split)
    if not slide_texts:
        return _error_dict("export-slides", "empty_note")

    # Set up the rendering context (single-note selection)
    loaded = _load_vault(vault)
    selected = {path}
    heading_ids = {}
    if path in {n["rel"] for n in loaded["notes"]}:
        for n in loaded["notes"]:
            if n["rel"] == path:
                heading_ids[path] = _compute_heading_id_map(n["headings"])
                break
    ctx = _HtmlInlineCtx(loaded["index"], selected, heading_ids,
                         EXPORT_SITE_IMAGE_EXTS, aliases=aliases,
                         embeds="expand",
                         note_text={n["rel"]: "\n".join(n["lines"])
                                    for n in loaded["notes"]})
    ctx.source_rel = path
    ctx.embed_chain = [path]
    ctx.diagram_seq = 0
    # 0.20.0: the `blk-` anchors of the deck (the self block refs point
    # at the anchors the slides carry)
    _t, _m, _a = _block_marker_strip(body_text)
    ctx.block_anchors[path] = _a

    # Render each slide
    slide_bodies = []
    math_stats = _new_math_stats() if math == "mathml" else None
    fn_totals = {"rendered": 0, "undefined": 0, "unused": 0}
    hl_stats = _new_highlight_stats() if highlight == "syntax" else None
    notes_math = _new_math_stats() if math == "mathml" else None
    notes_ctx = _HtmlInlineCtx(loaded["index"], selected, heading_ids,
                               EXPORT_SITE_IMAGE_EXTS, aliases=aliases,
                               embeds="expand",
                               note_text={n["rel"]: "\n".join(n["lines"])
                                          for n in loaded["notes"]})
    notes_ctx.source_rel = path
    notes_ctx.embed_chain = [path]
    notes_ctx.diagram_seq = 0
    speaker_sections = []
    slides_with_notes = 0
    note_count = 0
    for i, st in enumerate(slide_texts, 1):
        reduced = st
        inner_lines = []
        if speaker_notes in ("hide", "split"):
            nodes, _ = _parse_document(st)
            speakers = []
            for nd in nodes:
                if nd["type"] != "callout":
                    continue
                m = _CALLOUT_RE.match(nd["lines"][0])
                if m and m.group(1) == "speaker":
                    speakers.append(nd)
            if speakers:
                slides_with_notes += 1
                note_count += len(speakers)
                drop = set()
                for nd in speakers:
                    drop.update(range(nd["start"] - 1, nd["end"]))
                reduced = "\n".join(
                    line for idx, line in enumerate(st.split("\n"))
                    if idx not in drop)
                if speaker_notes == "split":
                    first_head = ""
                    for nd in nodes:
                        if nd["type"] == "heading":
                            if nd.get("setext"):
                                first_head = _strip_inline_for_id(
                                    " ".join(l.strip()
                                             for l in nd["lines"]))
                            else:
                                level = nd["level"]
                                first_head = _strip_inline_for_id(
                                    nd["lines"][0][level + 1:])
                            break
                    for nd in speakers:
                        rendered_callout = _html_render_callout(
                            nd, set(), notes_ctx, math, notes_math)
                        inner_lines.extend(rendered_callout[1:-1])
                    speaker_sections.append((i, first_head, inner_lines))
        if footnotes == "render":
            reduced = _inline_footnote_split(reduced)
            reduced = _footnote_def_split(reduced)
        # 0.20.0: the block markers of this slide carry away before the
        # render and name their elements
        reduced, markers, _anchors = _block_marker_strip(reduced)
        ctx.block_markers = markers
        body = render_html_body(reduced, ctx, math=math,
                                math_stats=math_stats,
                                highlight=(highlight
                                           if highlight == "syntax"
                                           else None),
                                highlight_stats=hl_stats)
        ctx.block_markers = {}
        if footnotes == "render":
            body, fn_counts = _footnote_render_pass(body)
            for key in fn_totals:
                fn_totals[key] += fn_counts[key]
        slide_bodies.append(body)

    # Determine title
    if fm_title:
        title = fm_title
    else:
        title = _html_title_from(slide_bodies[0], path)

    # Build the slide HTML
    total = len(slide_bodies)
    sections = []
    for i, body in enumerate(slide_bodies, 1):
        sections.append(
            '<section class="slide" id="slide-%d">\n%s\n'
            '<p class="slide-no">%d / %d</p>\n</section>'
            % (i, body.rstrip("\n"), i, total))
    main_html = '<main class="slides">\n%s\n</main>\n' % "\n".join(sections)

    slides_style = _HTML_STYLE + _THEME_OVERRIDES_SLIDES[theme] + \
        (_FOOTNOTES_CSS
         if any('<section class="footnotes">' in b for b in slide_bodies)
         else "") + \
        (_CALLOUT_FOLD_CSS
         if any('<details class="callout"' in b for b in slide_bodies)
         else "") + \
        (_HIGHLIGHT_CSS[theme] if highlight == "syntax" else "") + \
        _SLIDES_EXTRA
    document = ("<!doctype html>\n"
                '<html lang="%s">\n'
                "<head>\n"
                '<meta charset="utf-8">\n'
                "<title>%s</title>\n"
                "<style>%s</style>\n"
                "</head>\n"
                "<body>\n"
                "%s"
                "</body>\n"
                "</html>\n") % (_html_escape(lang, with_quote=True),
                                _html_escape(title, with_quote=True),
                                slides_style, main_html)

    # Determine output path
    note_stem = path
    if note_stem.lower().endswith(".md"):
        note_stem = note_stem[:-3]
    note_stem = note_stem.rsplit("/", 1)[-1]
    out_name = note_stem + ".slides.html"
    out_path = out_root / out_name
    notes_name = note_stem + ".notes.html"
    notes_out_path = out_root / notes_name

    # Check on_exists (the notes file only exists with split)
    spellings = (_html_spelling_list(out_root)
                 if out_root.exists() else {})
    out_paths = [out_path]
    if speaker_notes == "split":
        out_paths.append(notes_out_path)
    if any(p.exists() or p.name.casefold() in spellings
           for p in out_paths):
        if on_exists == "error":
            return _error_dict("export-slides", "output_exists")
        elif on_exists == "alias":
            if speaker_notes == "split":
                k = 2
                while True:
                    slides_k = "%s.slides-%d.html" % (note_stem, k)
                    notes_k = "%s.notes-%d.html" % (note_stem, k)
                    if slides_k.casefold() not in spellings and \
                            notes_k.casefold() not in spellings:
                        out_path = out_root / slides_k
                        notes_out_path = out_root / notes_k
                        break
                    k += 1
            else:
                out_path = _html_alias_path(out_path, out_path.parent)
        # overwrite: keep the paths

    # Collect attachments to copy (scan note links for embed references)
    att_to_copy = []
    if copy_attachments:
        att_set = {a["rel"] for a in loaded["attachments"]}
        notes_by_rel = {n["rel"]: n for n in loaded["notes"]}
        if path in notes_by_rel:
            note_data = notes_by_rel[path]
            for line_no, link_type, raw_target in note_data.get("links", []):
                if link_type != "embed":
                    continue
                att_rel = _resolve_attachment_rel(
                    raw_target, path, loaded["index"])
                if att_rel is not None and att_rel in att_set:
                    if att_rel not in att_to_copy:
                        att_to_copy.append(att_rel)

    # Write everything
    out_root.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(document.encode("utf-8"))
    notes_bytes = None
    if speaker_notes == "split":
        notes_title_word = ("発表者ノート" if lang == "ja"
                            else "Speaker notes")
        lines = ["<h1>%s</h1>" % _html_escape(notes_title_word)]
        for (i, first_head, inner_lines) in speaker_sections:
            lines.append('<section class="slide-notes" id="notes-%d">' % i)
            head = "%d / %d" % (i, total)
            if first_head:
                head += " " + first_head
            lines.append("<h2>%s</h2>" % _html_escape(head))
            lines.extend(inner_lines)
            lines.append("</section>")
        notes_doc = _html_build_document(
            "\n".join(lines) + "\n", notes_title_word, lang,
            _THEME_OVERRIDES[theme])
        notes_bytes = notes_doc.encode("utf-8")
        notes_out_path.write_bytes(notes_bytes)
    for att_rel in att_to_copy:
        src = root.joinpath(*att_rel.split("/"))
        dst = out_root.joinpath(*att_rel.split("/"))
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())

    html_sha = hashlib.sha256(document.encode("utf-8")).hexdigest()
    rel_out = out_path.relative_to(out_root).as_posix()
    link_counts = dict(ctx.link_counts)
    embed_counts = dict(ctx.embed_counts)

    result = {
        "notes_version": NOTES_VERSION,
        "command": "export-slides",
        "path": rel_out,
        "slides": total,
        "split": split,
        "attachments": len(att_to_copy),
        "links": link_counts,
        "embeds": embed_counts,
        "sha256": html_sha,
        "exit_code": 0,
        **({"math": math_stats} if math == "mathml" else {}),
    }
    if footnotes == "render":
        result["footnotes"] = dict(fn_totals)
    if hl_stats is not None:
        result["highlight"] = _highlight_result(hl_stats)
    if speaker_notes in ("hide", "split"):
        result["speaker_notes"] = {"slides_with_notes": slides_with_notes,
                                   "notes": note_count}
    if speaker_notes == "split":
        result["notes_path"] = notes_out_path.name
        result["notes_sha256"] = hashlib.sha256(notes_bytes).hexdigest()
    return result


def _run_export_slides_command(rest, fmt):
    """Parse and run the `export-slides` command."""
    vault_path = None
    note = None
    out_dir = None
    split = "hr"
    on_exists = "error"
    lang = "ja"
    copy_attachments = True
    math = "raw"
    aliases = False
    theme = "default"
    speaker_notes = "keep"
    footnotes = "render"
    highlight = "none"
    missing_value = False
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--out":
            if i + 1 >= len(rest):
                missing_value = True
                break
            out_dir = rest[i + 1]
            i += 2
            continue
        if a == "--split":
            if i + 1 >= len(rest):
                missing_value = True
                break
            split = rest[i + 1]
            i += 2
            continue
        if a == "--on-exists":
            if i + 1 >= len(rest):
                missing_value = True
                break
            on_exists = rest[i + 1]
            i += 2
            continue
        if a == "--lang":
            if i + 1 >= len(rest):
                missing_value = True
                break
            lang = rest[i + 1]
            i += 2
            continue
        if a == "--no-attachments":
            copy_attachments = False
            i += 1
            continue
        if a == "--math":
            if i + 1 >= len(rest):
                missing_value = True
                break
            math = rest[i + 1]
            i += 2
            continue
        if a == "--json":
            i += 1
            continue
        if a == "--aliases":
            aliases = True
            i += 1
            continue
        if a == "--theme":
            if i + 1 >= len(rest):
                missing_value = True
                break
            theme = rest[i + 1]
            i += 2
            continue
        if a == "--speaker-notes":
            if i + 1 >= len(rest):
                missing_value = True
                break
            speaker_notes = rest[i + 1]
            i += 2
            continue
        if a == "--footnotes":
            if i + 1 >= len(rest):
                missing_value = True
                break
            footnotes = rest[i + 1]
            i += 2
            continue
        if a == "--highlight":
            if i + 1 >= len(rest):
                missing_value = True
                break
            highlight = rest[i + 1]
            i += 2
            continue
        if a.startswith("--"):
            i += 1
            continue
        if vault_path is None:
            vault_path = a
        elif note is None:
            note = a
        i += 1
    if missing_value or vault_path is None or note is None or \
            out_dir is None or fmt not in ("text", "json"):
        _write_out(_dump_json(_error_dict("export-slides", "invalid_option")))
        return 2
    data = export_slides(vault_path, note, out_dir, split=split,
                         on_exists=on_exists, lang=lang,
                         copy_attachments=copy_attachments, math=math,
                         aliases=aliases, theme=theme,
                         speaker_notes=speaker_notes,
                         footnotes=footnotes, highlight=highlight)
    if fmt == "json":
        _write_out(_dump_json(data))
        return data.get("exit_code", 2)
    if data.get("error"):
        _write_out(_dump_json(data))
        return data.get("exit_code", 2)
    lines = [
        "slides: %d" % data["slides"],
        "split: %s" % data["split"],
        "attachments: %d" % data["attachments"],
        "path: %s" % data["path"],
    ]
    _write_out(("\n".join(lines) + "\n").encode("utf-8"))
    return data.get("exit_code", 2)


if __name__ == "__main__":
    sys.exit(main())
