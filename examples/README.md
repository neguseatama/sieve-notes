# Examples

The three vaults in this folder are small, hand-made samples. They are not
output of a real note-taking application.

- `vault_wikilink/` — a vault in the wikilink form (aliases, headings, block
  IDs, embeds, Markdown-form relative paths, a broken link, a folded callout,
  comments, frontmatter and tags).
- `vault_outline/` — a vault in the outliner form (every top-level item is a
  `- ` bullet; `id:: <value>`, `collapsed:: true`, `((id))` block references,
  block properties and inline `%%…%%` comments).
- `vault_mixed/` — a vault that mixes both forms.

Try them:

```console
$ python sieve_notes.py index examples/vault_wikilink
$ python sieve_notes.py blocks examples/vault_outline/meeting.md
$ python sieve_notes.py convert examples/vault_mixed/overview.md --to outline -o overview-outline.md
```

The sample used by `--self-check` is not in this folder. It is bundled as
strings inside the module, so the wheel carries no data files.
