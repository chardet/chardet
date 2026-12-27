---
id: security-sensitive-changes
name: Security-sensitive changes
mode: warning
report: coderabbit
---

A failure is not an accusation. It tells the maintainer which lines to read
before approving CI.

Fail if the pull request does any of these, and name each file and line:

- Changes `.github/`, `.devcontainer/`, `.claude/`, `.coderabbit/`, or
  `.coderabbit.yaml`.
- Changes `pyproject.toml`, `uv.lock`, `prek.toml`, or `hatch_build_cython.py`.
- Changes `.readthedocs.yaml`, `docs/conf.py`, or `docs/requirements.txt`,
  which run when the documentation is built.
- Changes `CLAUDE.md`, which gives instructions to coding agents and reviewers.
- Adds code that uses the network, starts a process, reads environment
  variables or credentials, or calls `eval`, `exec`, or `pickle`.
- Adds invisible characters, bidirectional control characters, or letters that
  only look like ASCII. Readable text in other languages is normal here,
  above all in tests.
- Adds a binary file.

Pass otherwise.
