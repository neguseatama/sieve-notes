#!/usr/bin/env python3
"""sieve_notes.py — Sieve Notes 0.2.0 (stage 1: observation and conversion engine).

Command-line tool and library for Markdown note vaults.

- `index PATH`   : observes the relations of a vault (notes, links, backlinks,
                                      broken links, orphans) and the counts of
                                      math ranges.
- `blocks FILE`  : the block tree (closed vocabulary; note bodies are not emitted).
- `convert FILE` : document <-> outline conversion (writes a new file;
                                      the original file is never modified).
- `--self-check` : verifies the bundled small sample.

Principles: standard library only, deterministic, observation rather than judgment,
original files are never modified, closed vocabulary, exit codes 0 / 1 / 2.
Text decoding: UTF-8 with BOM, then strict UTF-8, then strict CP932, then reject;
implemented with the standard library alone.
"""

import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path

__version__ = "0.2.0"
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

DEFAULT_EXCLUDED_DIR_NAMES = frozenset({".obsidian", ".trash", "logseq",
                                        ".git"})
DEFAULT_MAX_FILE_BYTES = 5_000_000
DEFAULT_MAX_FILES = 20_000

ERROR_WORDS = ("input_not_found", "not_a_directory", "output_exists",
               "dialect_mismatch", "already_in_target", "read_failed")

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
_BULLET_RE = re.compile(r"^(\s*)-( .*)?$")
_ORDERED_RE = re.compile(r"^(\s*)(\d{1,9}[.)]) (.*)$")
_BLOCK_ID_TAIL_RE = re.compile(r"\^([A-Za-z0-9][A-Za-z0-9-]*)\s*$")
_CALLOUT_RE = re.compile(r"^>\s*\[!([A-Za-z][A-Za-z0-9-]*)\]([+-]?)")
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")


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
            else:
                indent_raw = ob.group(1)
                content = (ob.group(2)[1:] if ob.group(2) else "")
                ordered = False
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
            nodes.append(node)
            i += 1
            prev_was_para = False
            continue
        # paragraph (up to a blank line or another block). A display-math
        # open that actually closes splits the paragraph like a code fence
        # does; an unclosed `$$` stays inside the paragraph.
        block = [line]
        j = i + 1
        while j < n:
            nxt = lines[j]
            if nxt.strip() == "" or _FENCE_OPEN_RE.match(nxt) or \
                    _math_open_splits(lines, j, dollar_after) or \
                    _HEADING_RE.match(nxt) or nxt.startswith(">") or \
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


def _url_decode(path: str) -> str:
    def repl(m):
        try:
            return bytes([int(m.group(1), 16)]).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return m.group(0)
    return re.sub(r"%([0-9A-Fa-f]{2})", repl, path)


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


class _VaultIndex:
    """Result of scanning a vault (notes, attachments, and resolution inputs)."""

    def __init__(self):
        self.notes = []        # {"rel", "lines", "nodes", ...}
        self.attachments = []  # {"rel"}
        self.block_ids = {}    # id value -> [note rel]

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
            rel_no_ext = note["rel"][:-3] if note["rel"].lower().endswith(
                ".md") else note["rel"]
            if _fold_key(rel_no_ext) == key:
                hits.append(note)
        if hits:
            return hits
        # match at the end of the path (on component boundaries)
        for note in self.notes:
            rel_no_ext = note["rel"][:-3] if note["rel"].lower().endswith(
                ".md") else note["rel"]
            rel_key = _fold_key(rel_no_ext)
            if rel_key.endswith("/" + key):
                hits.append(note)
        return hits

    def resolve_attachment_target(self, path_part):
        if not path_part:
            return []
        key = _fold_key(path_part)
        hits = []
        for att in self.attachments:
            if _fold_key(att["rel"]) == key:
                hits.append(att)
        if hits:
            return hits
        for att in self.attachments:
            if _fold_key(att["rel"]).endswith("/" + key):
                hits.append(att)
        return hits

    def resolve_attachment_basename(self, base):
        key = _fold_key(base)
        return [a for a in self.attachments if _fold_key(
            a["rel"].rsplit("/", 1)[-1]) == key]

    def resolve_note_basename(self, base):
        key = _fold_key(base)
        hits = []
        for note in self.notes:
            base_rel = note["rel"].rsplit("/", 1)[-1]
            if base_rel.lower().endswith(".md"):
                base_rel = base_rel[:-3]
            if _fold_key(base_rel) == key:
                hits.append(note)
        return hits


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


def _resolve_one(link_type, raw_target, source_rel, vault: _VaultIndex):
    """Resolve one link and return (state, target_note_rel|None)."""
    if link_type == "block_ref":
        target = raw_target.strip()
        if not target:
            return "broken", None
        owners = vault.block_ids.get(target, [])
        if len(owners) == 1:
            return "resolved", owners[0]
        if not owners:
            return "broken", None
        return "ambiguous", None

    kind, path_part, fragment = _classify_link_target(raw_target)
    if kind == "none":
        return "broken", None
    path_part = _normalize_link_path(path_part, source_rel)
    if _SCHEME_RE.match(path_part):
        # external URLs are not counted (a safeguard; callers exclude them)
        return "broken", None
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
            return "resolved", None       # attachment: fragment not checked
        if not hits:
            return "broken", None
        return "ambiguous", None

    # note
    if not joined:
        # the [[#section]] form: a fragment within the same note
        hits = [n for n in vault.notes if n["rel"] == source_rel]
    elif "/" in joined:
        hits = vault.resolve_note_target(joined, source_rel)
    else:
        hits = vault.resolve_note_basename(joined)
    if len(hits) == 1:
        note = hits[0]
        if fragment:
            if fragment.startswith("^"):
                bid = fragment[1:]
                if bid in note["block_ids"]:
                    return "resolved", note["rel"]
                return "fragment_missing", note["rel"]
            parts = [p for p in fragment.split("#") if p]
            headings = {_fold_key(h) for h in note["headings"]}
            if parts and all(_fold_key(p) in headings for p in parts):
                return "resolved", note["rel"]
            return "fragment_missing", note["rel"]
        return "resolved", note["rel"]
    if not hits:
        return "broken", None
    return "ambiguous", None


# ---------------------------------------------------------------- index


def _walk_vault(root: Path, include_hidden_dirs: bool):
    """Return (files, excluded_dirs, symlink_skipped).

    files are relative paths (POSIX form) in Unicode code point order.
    By default only the four folders in DEFAULT_EXCLUDED_DIR_NAMES are excluded.
    When include_hidden_dirs=True, those four folders are
    included as well.
    """
    excluded_dirs = 0
    symlink_skipped = 0
    files = []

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
    return files, excluded_dirs, symlink_skipped


def _heading_texts(nodes):
    out = []
    for node in nodes:
        if node["type"] == "heading":
            text = node.get("heading_text") or ""
            m = _HEADING_RE.match(text)
            if m:
                out.append(m.group(2))
    return out


def index_vault(path, *, include_hidden_dirs=False,
                max_file_bytes=DEFAULT_MAX_FILE_BYTES,
                max_files=DEFAULT_MAX_FILES, no_names=False):
    """Observe a vault and return a dict in the same shape as the CLI (notes_version: 1)."""
    root = Path(path)
    if not root.exists():
        return _error_dict("index", "input_not_found")
    if not root.is_dir():
        return _error_dict("index", "not_a_directory")

    files, excluded_dirs, symlink_skipped = _walk_vault(
        root, include_hidden_dirs)
    skipped = {reason: 0 for reason in SKIP_REASONS}
    skipped["symlink_skipped"] = symlink_skipped
    if len(files) > max_files:
        skipped["file_limit"] = len(files) - max_files
        files = files[:max_files]

    vault = _VaultIndex()
    notes_data = []
    for rel_path in files:
        if rel_path.lower().endswith(".md"):
            vault.notes.append({"rel": rel_path})
        else:
            vault.attachments.append({"rel": rel_path})

    notes_sorted = {n["rel"]: n for n in vault.notes}
    for rel_path in files:
        if not rel_path.lower().endswith(".md"):
            continue
        p = root.joinpath(*rel_path.split("/"))
        data, reason = _read_note_bytes(p, max_file_bytes)
        if reason == "too_large":
            skipped["too_large"] += 1
            continue
        if reason == "unreadable":
            skipped["unreadable"] += 1
            continue
        text, decode_reason = _decode_policy(data)
        if decode_reason is not None:
            skipped["unsupported_encoding"] += 1
            continue
        text = _normalize_text(text)
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines = lines[:-1]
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
        else:
            nodes, _ = _parse_document(text)
            headings = _heading_texts(nodes)
        if dialect == "outline":
            node_view = [node for node, _parent in flat]
        else:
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
        info = {"rel": rel_path, "lines": lines, "headings": headings,
                "block_ids": block_ids, "links": links,
                "collapsed": folded, "comments": comments,
                "math_blocks": math_blocks_count, "math_inline": math_inline}
        notes_sorted[rel_path].update(info)

    vault.block_ids = {}
    for note in vault.notes:
        for bid in note.get("block_ids", set()):
            vault.block_ids.setdefault(bid, []).append(note["rel"])

    link_rows = []
    per_note = {}
    for note in vault.notes:
        if "links" not in note:
            continue
        counts = {state: 0 for state in LINK_STATES}
        by_type = {lt: 0 for lt in LINK_TYPES}
        for line_no, link_type, raw_target in note["links"]:
            state, target_rel = _resolve_one(link_type, raw_target,
                                             note["rel"], vault)
            counts[state] += 1
            by_type[link_type] += 1
            if state != "resolved":
                name = raw_target.split("|", 1)[0].strip()
                row = {"note": note["rel"], "line": line_no,
                       "link_type": link_type, "state": state}
                if not no_names and name:
                    row["name"] = name
                link_rows.append(row)
            elif target_rel and target_rel != note["rel"]:
                target = notes_sorted.get(target_rel)
                if target is not None:
                    target["backlinks"] = target.get("backlinks", 0) + 1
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

    totals_links = {lt: 0 for lt in LINK_TYPES}
    totals_states = {st: 0 for st in LINK_STATES}
    totals_math_blocks = 0
    totals_math_inline = 0
    for note in vault.notes:
        if "links" not in note:
            continue
        counts, by_type = per_note[note["rel"]]
        for lt, c in by_type.items():
            totals_links[lt] += c
        for st, c in counts.items():
            totals_states[st] += c
        totals_math_blocks += note.get("math_blocks", 0)
        totals_math_inline += note.get("math_inline", 0)

    orphan_count = sum(1 for n in notes_out if n["backlinks"] == 0)
    link_rows.sort(key=lambda r: (r["note"], r["line"], r["link_type"],
                                  r["state"], r.get("name", "")))

    return {
        "notes_version": NOTES_VERSION,
        "command": "index",
        "totals": {
            "notes": len(notes_out),
            "links": totals_links,
            "link_states": totals_states,
            "orphan_notes": orphan_count,
            "excluded_dirs": excluded_dirs,
            "skipped": skipped,
            "math_blocks": totals_math_blocks,
            "math_inline": totals_math_inline,
        },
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

        def math_child_block(child):
            """A math range inside an item is restored as its own block of
            literal lines (the lines are kept as they are), so that the
            round trip reaches a fixed point."""
            block = [item_text(child)]
            for ln in item_continuation_lines(child):
                block.append(_strip_units(ln, child["depth"] + 1))
            return block

        def emit_list_lines(children, indent):
            lines_out = []
            for child in children:
                if child.get("math_display"):
                    if lines_out:
                        blocks.append(lines_out)
                        lines_out = []
                    blocks.append(math_child_block(child))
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


def write_vault_files(root: Path, files, binaries=None):
    for rel_key, text in files.items():
        p = root.joinpath(*rel_key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    for rel_key, data in (binaries or {}).items():
        p = root.joinpath(*rel_key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


# ---------------------------------------------------------------- output and CLI


def _error_dict(command, word):
    return {"notes_version": NOTES_VERSION, "command": command,
            "error": word, "exit_code": 2}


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
        f"orphan_notes {t['orphan_notes']}",
        f"excluded_dirs {t['excluded_dirs']}",
        "skipped " + " ".join(f"{k}={t['skipped'][k]}"
                              for k in SKIP_REASONS),
        f"math_blocks {t['math_blocks']}",
        f"math_inline {t['math_inline']}",
    ]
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

    fmt = opt_value(rest, "--format", "text")
    if fmt not in ("text", "json"):
        data = _error_dict(cmd, "invalid_option")
        _emit(data, "json", None)
        return 2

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

    if cmd == "index":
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
        if not cleaned:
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
            if a.startswith("--") or a == "-o":
                i += 1
                continue
            cleaned.append(a)
            i += 1
        if not cleaned or to is None or out_path is None:
            data = _error_dict("convert", "invalid_option")
            _emit(data, fmt, None)
            return 2
        data = convert_file(cleaned[0], to, out_path, indent=indent,
                            strict=strict)
        _emit(data, fmt, _convert_text)
        return data["exit_code"]

    _write_out(_dump_json(_error_dict(cmd, "invalid_option")))
    return 2


if __name__ == "__main__":
    sys.exit(main())
