---
id: generated-tables
name: Generated tables updated
paths:
  - "src/chardet/pipeline/magic.py"
  - "src/chardet/pipeline/markup.py"
  - "src/chardet/registry.py"
mode: warning
report: coderabbit
---

If the pull request adds, renames, or removes a MIME type, it should also
change `docs/supported-mime-types.rst`. A new binary type needs an example in
`scripts/generate_mime_type_table.py`, because the table is generated from
those.

If it adds, renames, or removes an encoding, it should also change
`docs/supported-encodings.rst`.

Fail if one of these is missing, and give the command that regenerates the
table:

- `uv run python scripts/generate_mime_type_table.py > docs/supported-mime-types.rst`
- `uv run python scripts/generate_encoding_table.py > docs/supported-encodings.rst`

Pass if no MIME type or encoding changes.
