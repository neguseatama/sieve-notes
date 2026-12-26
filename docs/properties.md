# Properties: the metadata region at the top of a note

Many notes carry a metadata region at the top: a `---` block of YAML
lines or a `+++` block of TOML lines. Sieve Notes 0.36.0 reads that
region, reports the keys with a closed type list, aggregates the keys of
a vault, and rewrites single keys with `props-apply` under byte rules:
only the lines of the touched keys change, the comment of a touched line
survives, and the body never moves. The execution is undoable with the
same `undo` command that reverses `apply`.

```console
$ sieve-notes props note.md --values
format yaml
title string editable Trip plan
tags list editable [japan, 2027]
draft boolean editable true
due date editable 2027-04-02
```

## The commands

- `props FILE [--values]` — the properties of one note: the region
  format (`yaml`, `toml` or `none`) and one row per key (the key, the
  type, and whether the key can be rewritten). `--values` adds the value
  texts; without it the report carries no value text.
- `props-inventory PATH [--values] [--notes] [--top N]` — the keys of a
  vault in aggregate: the number of notes that carry a key, the types
  that were found, and the top value texts with their counts (scalar keys
  count the value, list keys count every element; the note count
  descending, ties in code point order, 20 rows per key). Every row and
  every value row carries `paths`: the vault-relative paths of the notes
  that carry the key (or the value), in code point order — the JSON
  report always carries them, the text report shows them with `--notes`.
  Keys whose spellings fold together (`Tags` and `tags`) are listed
  separately and reported in `key_variants`; the completion of a key
  name starts there.
- `props-apply PATH --ops OPS.json [--note REL]... [--where PRED]...`
  — applies a batch of ops. The default is a dry run that shows the
  changed lines of the property region per note (the body is never
  emitted); `--execute` writes and requires `--undo-log FILE` outside
  the vault, and `undo LOG` reverses the run. `--note` names a note of
  the vault, `--where` takes the predicates of `find` and `plan`; the
  two select together, and without both every note is a target. One op
  that cannot apply keeps the whole note untouched. `--format yaml|toml`
  names the region a note without properties gets when a `set` opens
  one (the default is `yaml`).
- `diagnose PATH --properties [--schema FILE]` — four property findings
  against a definition file (see below). The findings observe only;
  nothing is written and no save is refused.

The exit codes are the usual ones: `0` success, `1` the report carries
findings or rejections, `2` the usage was wrong.

## The types

The region is the leading `---` (YAML) or `+++` (TOML) block that closes
with the same delimiter before the first blank line — the same rule the
frontmatter observation uses. A region that a blank line ends earlier is
not a region. The type list is closed:

| Type | The forms the reader sees |
|---|---|
| `string` | a bare word, `"double"`, `'single'` |
| `number` | `3`, `-2`, `3.5` |
| `boolean` | `true`, `false` (lowercase) |
| `date` | `2027-01-15`, `2027-01-15T10:20:30`, with a trailing `Z`; a TOML region also reads the RFC 3339 forms |
| `list` | `[a, b]` on one line, or `key:` with `- item` lines below |
| `empty` | no value after the colon, `null`, `~` |
| `other` | the forms below |

Everything the limited parser does not carry is `other`: nested
mappings, `|` and `>` multi-line scalars, anchors, aliases and tags (`&`,
`*`, `!`), flow mappings (`{...}`), nested items inside a list, a line
with no colon, and a key that appears twice. A TOML region reports the
part from the first `[table]` heading on as one `other` span, and the
multi-line strings and arrays, the inline tables and the number forms
the grammar does not carry (`1e3`, `0x1A`, `1_000`) as `other` too — a
bare word is not a written TOML form.

| The forms an op refuses | The word the report carries |
|---|---|
| every `other` key (and a dotted key like `meta.owner`) | `not_editable` |

The shape decides the type: only lowercase `true` and `false` are
booleans (`yes`, `on`, `True` are strings), only plain integers and
decimals are numbers (`1e3`, `0x1A`, `1_000`, `+3` are strings), and
only the two date forms are dates. The value of a quoted string is
reported with one pair of quotes stripped; the escapes stay as written.

## The ops

The ops file carries `{"schema": 1, "ops": [...]}` with one op object
per step; the ops run in order, each one against the result of the
previous one. The key, the type and the value checks run before any
byte is written:

| Op | Fields | What it writes |
|---|---|---|
| `set` | `key`, `type`, `value` | the value of the key, in the declared type; a key that no note carries is added as one line before the closing delimiter |
| `remove` | `key` | the whole property (the key line and its list items) |
| `rename_key` | `key`, `new_key` | the key characters only; the value and the comment stay |
| `list_add` | `key`, `value` | one item: a block list grows at its item indent, a one-line list keeps its separator style, a new list is a block list in YAML and a one-line array in TOML |
| `list_remove` | `key`, `value` | the first item whose value text matches (one item and one separator) |

The rejection words: `not_editable`, `type_mismatch` (a list op on a key
that is no list, or `empty` in a TOML region, which has no null),
`no_properties` (an op other than `set` on a note without properties),
`key_exists` (a `rename_key` collision), `key_missing` (the key or the
item is not there).

The written forms follow the note:

- A `set` value that is safe as a plain scalar stays bare; everything
  else is double quoted with the backslash and the quote escaped. The
  safe shapes: no blank at the ends, no `: `, no ` #`, no line break, no
  YAML indicator at the start, no trailing colon, and not readable as a
  boolean, number, date or null. A TOML value is always quoted.
- The comment after the value keeps its exact spacing.
- A new list is a block list in a YAML region and a one-line array in a
  TOML region; a list that exists keeps the shape it has.
- The written lines take the line ending the note carries (LF or CRLF),
  and the byte order mark and the encoding (UTF-8 or CP932) survive.
- Same input, same ops, same bytes.

## The definition file

A vault can carry a definition of its keys at
`.sieve-notes/properties.json`. The file sits in the vault folder; it is
not a `.md` file, so the note scan never reads it as a note.

```json
{
  "schema": 1,
  "keys": {
    "status": {"type": "string", "required": true,
               "description": "the state of the note",
               "example": "draft",
               "values": ["draft", "published"]}
  }
}
```

The keys of a definition are closed: `type` (`string`, `number`,
`boolean`, `date`, `list`), `required`, `description`, `example` and
`values` (the allowed values; a list key constrains every element). An
unknown key or a wrong `type` refuses the run with exit code `2` and
names one key. `diagnose --properties` reports:

| Finding | When |
|---|---|
| `property_missing_required` | a `required` key the note does not carry |
| `property_type_mismatch` | the value has another type than the definition names |
| `property_value_not_allowed` | the value is not in `values` |
| `property_key_variant` | the note spells a defined key differently (`Tags` for `tags`) |

`--schema FILE` reads another file; without it the definition comes from
the vault. Without a definition, the report flags the keys of one note
that fold together. A key the definition does not name is free: no
finding is reported for it.
