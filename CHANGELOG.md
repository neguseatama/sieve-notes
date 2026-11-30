## [0.1.0] - 2026-11-29

### Added

- `index` observes the relations of a Markdown vault deterministically: notes, links, backlinks, broken links and orphan notes.
- `blocks` prints the structure of a note as a tree over a closed vocabulary (headings, paragraphs, lists, code, tables and more). Note bodies are not emitted.
- `convert` converts between the document form and the outliner form. It writes a new file and never modifies the original.
- `--self-check` verifies observation and conversion against a small bundled sample.
