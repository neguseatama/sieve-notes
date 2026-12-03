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

Try them:

```console
$ python sieve_notes.py index examples/vault_wikilink
$ python sieve_notes.py blocks examples/vault_outline/meeting.md
$ python sieve_notes.py convert examples/vault_mixed/overview.md --to outline -o overview-outline.md
$ python sieve_notes.py tags examples/vault_tags
$ python sieve_notes.py diagnose examples/vault_health
$ python sieve_notes.py graph examples/vault_health --format json
$ python sieve_notes.py find examples/vault_wikilink --where tag:plan
```

The sample used by `--self-check` is not in this folder. It is bundled as
strings inside the module, so the wheel carries no data files.
