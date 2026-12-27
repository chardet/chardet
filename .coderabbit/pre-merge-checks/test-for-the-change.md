---
id: test-for-the-change
name: Test for the change
paths:
  - "src/chardet/**"
mode: warning
report: coderabbit
---

Pass if every change in behavior has a new or changed test that would fail
without it. Also pass if behavior does not change, as in a refactor or a
speedup.

Otherwise fail, and name the behavior that has no such test. Full coverage is
not enough: CI already requires it, and a line can be covered by a test that
passes with or without the change.
