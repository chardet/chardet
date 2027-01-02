---
id: sample-for-a-new-format
name: Sample for a new format
paths:
  - "src/chardet/pipeline/magic.py"
mode: warning
report: coderabbit
---

This check is about pull requests that make chardet recognize a file format it
did not recognize before. See "Adding a File Format" in
`docs/contributing.rst`.

Pass if the description or a comment from the author does one of these:

- attaches or links to a real file in the format, and says where it came from
  and what its license is; or
- gives the command or the short script that writes one with a real tool.

Also pass if no new format or MIME type is added.

Otherwise fail, and ask for one of the two. Bytes typed into a test are not a
real file.
