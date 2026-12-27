---
id: generated-tables
name: Generated tables updated
paths:
  - "src/chardet/pipeline/magic.py"
  - "src/chardet/pipeline/markup.py"
  - "src/chardet/pipeline/orchestrator.py"
  - "src/chardet/registry.py"
mode: warning
report: coderabbit
---

If the pull request adds, renames, or removes a MIME type, it should also
change `docs/supported-mime-types.rst`. That table is generated from the lists
in `scripts/generate_mime_type_table.py`, so a new type has to be added there
first: `_KNOWN_FORMATS` for binary files, `_ZIP_SUBTYPES` for ZIP-based ones,
or `_TEXT_MIMES` for text.

If it adds, renames, or removes an encoding, it should also change
`docs/supported-encodings.rst`.

Fail if one of these is missing, and give the command that regenerates the
table:

- `uv run python scripts/generate_mime_type_table.py > docs/supported-mime-types.rst`
- `uv run python scripts/generate_encoding_table.py > docs/supported-encodings.rst`

Pass if no MIME type or encoding changes.
