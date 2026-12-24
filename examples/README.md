# Examples

The five vaults in this folder are small, hand-made samples. They are not
output of a real note-taking application.

- `vault_wikilink/` — a vault in the wikilink form (aliases, headings, block
  IDs, embeds, Markdown-form relative paths, a broken link, a folded callout,
  comments, frontmatter and tags).
- `vault_outline/` — a vault in the outliner form (every top-level item is a
  `- ` bullet; `id:: <value>`, `collapsed:: true`, `((id))` block references,
  block properties and inline `%%…%%` comments).
- `vault_mixed/` — a vault that mixes both forms.
- `vault_tags/` — a small vault for the `tags` command (inline `#tag` marks
  and frontmatter `tags` lists, nesting and a Japanese tag).
- `vault_health/` — a nine-note vault for the health findings: a three-note
  cycle, a two-note cycle, a note with a broken link, an ambiguous name and
  a missing heading, a duplicated name in two folders, and four notes that
  nothing links to.
- `vault_searches/` — the material for the saved searches: three notes
  with frontmatter and the definition file
  `.sieve-notes/searches.json` that the `searches`, `search-run` and
  `search-save` examples of `docs/searches.md` read.
- `vault_views/` — the material for the saved views: four notes with
  frontmatter and the definition files `.sieve-notes/searches.json` and
  `.sieve-notes/views.json` that the `views`, `view-run` and
  `view-export` examples of `docs/views.md` read.
- `vault_apply/` — the material for `apply` and `undo`: a CRLF note, a BOM
  note and a CP932 note whose links are rewritten byte-safely, the
  protected regions (a fence, inline code, math and a comment), the
  relative and percent-encoded link forms, a `blocked_collision` pair of
  same-named notes, and (with `rules-stop-unsupported.txt`) a link whose
  ambiguity a move would resolve, which stops the run with
  `unsupported_link`. `rules-success.txt` is the rules file of the
  successful run; every case is documented in `docs/apply.md`.

Try them:

```console
$ python sieve_notes.py index examples/vault_wikilink
$ python sieve_notes.py blocks examples/vault_outline/meeting.md
$ python sieve_notes.py convert examples/vault_mixed/overview.md --to outline -o overview-outline.md
$ python sieve_notes.py tags examples/vault_tags
$ python sieve_notes.py diagnose examples/vault_health
$ python sieve_notes.py graph examples/vault_health --format json
$ python sieve_notes.py find examples/vault_wikilink --where tag:plan
$ python sieve_notes.py apply examples/vault_apply --rules examples/vault_apply/rules-success.txt
```

The sample used by `--self-check` is not in this folder. It is bundled as
strings inside the module, so the wheel carries no data files.
