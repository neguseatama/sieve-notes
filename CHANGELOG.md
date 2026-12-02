## [0.2.0] - 2026-12-01

### Added

- Math is observed: display math (`$$…$$`) is a `math` block in `blocks`, and `index` reports the `math_blocks` and `math_inline` counts for the whole vault and for each note. Math bodies are never emitted.

### Changed

- Links, comments and block references inside math are no longer counted; 0.1.0 counted them. The same symbols outside math are counted as before.

### Fixed

- The supported-formats list no longer claims tags (0.1.0 does not observe tags), and math is added to the list.

## [0.1.0] - 2026-11-29

### Added

- `index` observes the relations of a Markdown vault deterministically: notes, links, backlinks, broken links and orphan notes.
- `blocks` prints the structure of a note as a tree over a closed vocabulary (headings, paragraphs, lists, code, tables and more). Note bodies are not emitted.
- `convert` converts between the document form and the outliner form. It writes a new file and never modifies the original.
- `--self-check` verifies observation and conversion against a small bundled sample.
