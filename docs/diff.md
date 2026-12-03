# Comparing two vaults (`diff`)

`diff PATH_A PATH_B` compares the observations of two vaults — for example
before and after a reorganization. It is not a line diff of the bodies: two
notes whose wording changed but whose links, backlinks, folded blocks,
comments, math ranges and tags are the same are `same`. It observes both
vaults; it never writes anything.

```
sieve_notes.py diff PATH_A PATH_B [--format text|json] [--include-hidden-dirs]
```

## The four note states

| State | Meaning |
|---|---|
| `added` | the note exists only in PATH_B |
| `removed` | the note exists only in PATH_A |
| `changed` | the note exists in both and its `index` record or its tag set differs |
| `same` | the note exists in both and no observed field differs |

A note is identified by its vault-relative path. The `index` record is the
per-note row of `index`: the link counts by state, the counts by link kind,
the backlink count, the folded blocks, the comments and the math ranges.
The tag set is the set of the tag names the note carries (the same names
the `tags` command reports for the note).

## Output

The text form starts with the four counts, then lists the `added`,
`removed` and `changed` notes (path order inside each group; `same` notes
are counted only). A `changed` row carries the differing fields with their
values on both sides (`A->B`); a tag-set change lists `+name` for a tag
that only PATH_B has and `-name` for a tag that only PATH_A has:

```console
$ sieve-notes diff examples/vault_health examples/vault_health
added 0
removed 0
changed 0
same 9
link_states resolved 6->6
link_states broken 1->1
link_states ambiguous 1->1
link_states fragment_missing 1->1
orphan_notes 4->4
```

After the note rows the aggregate difference follows: one `link_states`
line per state and one `orphan_notes` line, each with the value of PATH_A
and the value of PATH_B. The field names of a `changed` row are the fixed
list `links.<state>` (four states), `links_by_type.<kind>` (four kinds),
`backlinks`, `collapsed_blocks`, `comments`, `math_blocks`, `math_inline`
and `tags`, always in that order.

The JSON form carries `totals` (the four counts), `aggregate`
(`link_states` and `orphan_notes`, each with `a` and `b`) and `notes` (one
object per note: `path`, `state`, and for a `changed` note the `fields`
list with `field`, `a`, `b`).

The exit code is 0 whenever the comparison ran — a difference is a result,
not a failure. 2 = cannot run (`input_not_found`, `not_a_directory`,
`invalid_option`).

## Not in this version

No line diff of the bodies, no similarity measure or fuzzy matching, no
three-way comparison, and no fix suggestions. The next step after reading
the difference is a `plan`, not a rewrite by this tool.
