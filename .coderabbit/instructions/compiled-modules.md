---
id: compiled-modules
paths:
  - "src/chardet/_kernel.py"
  - "src/chardet/models/*.py"
  - "src/chardet/pipeline/*.py"
---

Most people run chardet compiled. `pyproject.toml` lists the modules mypyc
compiles, and Cython compiles `_kernel.py`.

- Modules on the mypyc list cannot use `from __future__ import annotations`.
  Don't suggest adding it.
- A claim about speed needs timings from a compiled build, with the old and
  new versions run in turns. Pure Python timings alone don't show it.
- The same code also runs uncompiled and on PyPy, so it has to work there too.
- Keep `_kernel.py` small. Moving more code into it has made builds slower.
