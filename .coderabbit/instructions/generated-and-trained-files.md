---
id: generated-and-trained-files
paths:
  - "src/chardet/_unicode_scripts.py"
  - "scripts/quotation_marks.py"
  - "docs/supported-encodings.rst"
  - "docs/supported-mime-types.rst"
  - "src/chardet/models/*.bin"
  - "src/chardet/models/training_metadata.yaml"
---

Scripts write these files. Flag a change that looks made by hand, and name the
script to run instead: `scripts/generate_*.py` for the tables, and
`scripts/train.py` for the models.

`models.bin`, `idf.bin`, `rowmax.bin`, and `langnorm.bin` are one set. Flag a
pull request that changes only some of them without saying why.
