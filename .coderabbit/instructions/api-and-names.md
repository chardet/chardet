---
id: api-and-names
paths:
  - "src/chardet/**"
---

The public API stays backward compatible. Flag any change to the signature,
option names, defaults, or result keys of `detect()`, `detect_all()`, or
`UniversalDetector`. A fix may change a wrong answer or an error, but not the
interface.

Flag a new MIME type or encoding name that is not already in use elsewhere.
MIME types should come from the IANA registry, or else from libmagic, Apache
Tika, or freedesktop's shared-mime-info. Say which of them has the name, and
never suggest one you made up.
