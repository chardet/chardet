---
id: realistic-input
name: Realistic input
paths:
  - "src/chardet/**"
mode: warning
report: coderabbit
---

This check is about pull requests that change what chardet detects or returns.
See "What chardet Should Fix" in `docs/contributing.rst`.

Pass if the description or a linked issue says where the input comes from: a
real file, a bug report, or the output of a common tool.

Also pass if:

- the pull request does not change results, like a refactor, a speedup, or a
  documentation fix; or
- the input was built to break a rule, the description says so, the fix is a
  few lines long, and no right answer becomes wrong.

Otherwise fail, and ask where the input comes from.
