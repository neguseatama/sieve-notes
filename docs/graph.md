# The link graph (`graph`)

`graph PATH` builds the link graph of a vault and renders it as a figure or
as text. It observes; it never modifies, moves or deletes a file. With `-o
FILE` it writes one new file (an existing file is never overwritten, exit
code 2, `output_exists`) and prints nothing; without `-o` the figure goes to
standard output.

```
sieve_notes.py graph PATH [--view links|folders|tree] [--format svg|dot|mermaid|json]
                          [-o FILE] [--scope DIR] [--depth N] [--max-nodes N] [--no-names]
                          [--include-hidden-dirs]
```

Defaults: `--view links`, `--format svg`, `--max-nodes 200`, `--depth 1`.
`--include-hidden-dirs` and the excluded folders follow `index`.

## Views

| View | Nodes | Edges |
|---|---|---|
| `links` (default) | notes | the resolved note-to-note links. Same-direction pairs are merged into one edge carrying the link count. Self links, broken, ambiguous, fragment-missing links and links to attachments are not edges |
| `folders` | folders, truncated to `--depth N` levels (notes at the root are `.`) | the resolved note-to-note links counted between the folders. Links inside one folder are not edges; they are counted in the node's `internal_links` |
| `tree` | folders and notes | containment (folder → its folders and notes). The root is `.` |

## Order and identifiers

Nodes are sorted by the normalized path (NFC, case-insensitive), ties by the
original characters. In the `tree` view the order is the walk over the tree;
inside a folder, folders come before notes. Nodes get the identifiers
`n1`, `n2`, ... in that order — the same identifiers in every format, so a
figure and its JSON can be joined. `--no-names` replaces every display name
by the identifier (the structure can be shared without the note names).

## `--scope DIR`

`DIR` is a relative path from the vault root (`.` is the root); only notes
under it are subjects. Links with exactly one endpoint inside the scope are
not edges and are counted in `totals.links_outside_scope`. A missing `DIR`
is `input_not_found`, a file is `not_a_directory`, a malformed `DIR`
(absolute, `..`, `\`) is `invalid_option`.

## Limits

When the number of nodes exceeds `--max-nodes`, nothing is emitted and the
exit code is 2 (`too_many_nodes`); it never truncates silently. `--depth`
belongs to the `folders` view; an explicit `--depth` with another view is
`invalid_option`.

## Formats

- `json` — the contract below (`notes_version: 1`); the key names are fixed.
- `dot` — Graphviz. The `links` view groups the notes of each top-level
  folder into one non-nested `subgraph cluster_…`. Labels escape `"` and `\`.
  An edge carries `label="N"` when N ≥ 2.
- `mermaid` — a `flowchart LR` body (no code fence). The `links` view groups
  the notes per top-level folder with `subgraph`. Labels are wrapped in
  `["…"]`; `"` becomes `#quot;`, `\` becomes `#92;`, `]` becomes `#93;` and
  `|` becomes `#124;`. An edge carries `|"N"|` when N ≥ 2.
- `svg` — a static picture, black on white, with `<title>` and `<desc>`:
  no `<script>`, no external references, no `foreignObject`, no absolute
  path, no time and no randomness. Folders are rounded rectangles, notes are
  ellipses. The `links` and `folders` views place the nodes on a circle in
  node order; edges are curves bent toward the center (the bend side follows
  the direction), with arrows, and the stroke width is 1 to 4 following the
  link count. The `tree` view is drawn left to right: leaves in rows,
  parents centered on their children, right-angle edges, column widths from
  the widest label (ASCII counts 1, a wide letter counts 2). All coordinates
  are integers inside the viewBox.

```json
{
  "notes_version": 1,
  "command": "graph",
  "view": "links",
  "nodes": [{"id": "n1", "path": "…", "kind": "note|folder",
             "internal_links": 0}],
  "edges": [{"from": "n1", "to": "n2", "links": 1}],
  "components": [{"id": "c1", "size": 3, "paths": ["…", "…", "…"]}],
  "cycles": [{"id": "s1", "size": 2, "paths": ["…", "…"]}],
  "isolated": ["…"],
  "totals": {"nodes": 3, "edges": 4, "links_outside_scope": 0,
             "components": 1, "cycles": 1, "isolated": 0},
  "exit_code": 0
}
```

`internal_links` appears only in the `folders` view; `tree` edges carry
`links: 1` (the containment). With `--no-names` the value of `path` is the
identifier. Rendering details (colors, zooming, clicking) are the job of the
viewer; this figure stays minimal and readable on its own.

## Components, cycles and isolated notes (`links` view, JSON)

The `links` JSON of the `graph` also reports the shape of the graph made of
the displayed edges (the resolved note-to-note links inside the scope; self
links are never edges):

- `components` — the weakly connected components. Every node belongs to
  exactly one component; a note without an edge is a component of size 1.
  The identifiers are `c1`, `c2`, ... in the order of the list: size
  descending, and at equal size the smallest path first (the same
  normalized order as the nodes). The `paths` of one component are
  ascending.
- `cycles` — the strongly connected components of size 2 or more (the
  groups of notes that can reach each other). The identifiers are `s1`,
  `s2`, ... with the same ordering; the `paths` are ascending.
- `isolated` — the paths of the notes that carry no edge, ascending. They
  are exactly the components of size 1.
- `totals` carries the counts as `components`, `cycles` and `isolated`.

With `--no-names` the paths of `components`, `cycles` and `isolated` are
identifiers, like the node paths. The other views (`folders`, `tree`) do
not carry these fields, and none of the figure formats changes.

## Exit codes

0 = emitted / 2 = cannot run (`input_not_found`, `not_a_directory`,
`invalid_option`, `too_many_nodes`, `output_exists`). There is no
`--strict`.

## Not in this version

No colors, themes, zooming or interaction (the viewer's job), no force-based
layout, and no tag observation. Nothing is planned or moved here — see
`docs/plan.md` for the placement plans.
