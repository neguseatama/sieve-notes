# Supported formats and sources

The formats that Sieve Notes 0.36.0 covers, with their sources (official
documentation). Formats are described by the name of the format itself. A
format that could not be confirmed in official documentation is listed under
"Not covered" and is not implemented in this version.

## Supported formats

| Format | Source (official documentation) |
|---|---|
| Internal links `[[note]]`, aliases `[[note\|alias]]`, headings `[[note#section]]`, block IDs `[[note#^id]]`, embeds `![[file]]` and their image sizes `![[file\|200]]` (`\|200x100`), Markdown-form relative-path links `[text](path)` | Internal links — https://obsidian.md/help/links |
| The standard Markdown rendering forms: Setext headings (`=====` is level 1, `-----` is level 2), the closing `#` run of an ATX heading, the title of a markdown link and image (`"…"`, `'…'`, `(…)`), the `<a b.md>` destination form, the backslash escapes (`\*`, `\#`, ...), the escaped pipe `\|` of a table cell, the indented code blocks (four spaces or a tab), the ordered `start` attribute and the `*` / `+` bullet markers | CommonMark Spec — https://spec.commonmark.org |
| Callouts (including folded `> [!faq]-` and default-open `+`) | Callouts — https://obsidian.md/help/callouts |
| Comments `%%…%%` (inline and block) and HTML comments `<!--…-->` | Comments in Obsidian Flavored Markdown — https://help.obsidian.md/syntax |
| Math (inline `$…$`, display `$$…$$`) — observed as ranges and counts; the formulas are not interpreted or rendered | Math — https://help.obsidian.md/syntax |
| Tags (`#tag`, nested `#a/b`, the `tags` list in frontmatter) — observed as names and counts (the `tags` command, the `tag:` predicate of `plan`); a tag is a mark, its content is not interpreted | Tags — https://obsidian.md/help/tags |
| Properties (frontmatter: YAML between `---` lines) | Properties — https://obsidian.md/help/properties |
| Vault and the settings folder `.obsidian/` | How Obsidian stores data — https://obsidian.md/help/data-storage |
| Attachment locations (default, a given folder, the note's own folder, a subfolder of it) | Attachments — https://obsidian.md/help/attachments |
| Page references `[[page name]]`, block references `((block-uuid))`, properties `property:: value` | Markdown / Properties — https://docs.logseq.com (sources: `pages/Markdown.md` and `pages/Properties.md` in https://github.com/logseq/docs) |
| Graph folders `journals`, `pages`, `assets` and the settings file `logseq/config.edn` | https://docs.logseq.com (sources: `pages/How to create a Logseq graph using existing Markdown files.md` and `pages/config edn file.md` in the same repository) |
| Outliner-form hierarchy (nesting with the Tab key) | What is indentation and why does it matter? — https://docs.logseq.com |

## Not covered

1. **The indentation characters of outliner-form files.** The official
   description covers the Tab key operation and does not state the
   indentation characters inside the file. This version defaults to two
   spaces per level; `--indent tab|2|4` changes it (see `docs/convert.md`).
2. **The org-mode form (`.org`).** Only `.md` files are covered.
3. **`{{embed …}}`.** It is documented officially, but it is outside the
   closed link vocabulary of this version (wikilink, embed, markdown_link,
   block_ref), so it is not counted.
4. **Inline `key:: value` properties in the wikilink form.** Its official
   documentation covers frontmatter only. `key:: value` is adopted as
   documented in the official documentation of the outliner form (the
   resolution of `((id))` in `docs/resolution.md` follows the same).
5. **Logseq tags (`#[[several words]]` and `tags:: a, b`).** Only the
   `#tag` form of the official tag documentation and the frontmatter
   `tags` list are observed; the other two spellings of the outliner form
   are not (a `tags::` line carries no `#tag` mark).

Obsidian and Logseq are trademarks of their respective owners. This project is not affiliated with or endorsed by them.
