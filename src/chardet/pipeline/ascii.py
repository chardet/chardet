"""Stage 1c: Pure ASCII detection (with null-separator tolerance).

Note: ``from __future__ import annotations`` is intentionally omitted because
this module is compiled with mypyc, which does not support PEP 563 string
annotations.
"""

import re

from chardet._utils import count_deleted
from chardet.pipeline import ASCII_TEXT_BYTES, DetectionResult

# Allowed bytes in ASCII text: printable ASCII plus all C0 whitespace
# (\t, \n, \v, \f, \r), matching ``binary.py``'s non-binary whitespace set.
# Vertical tab (0x0B) and form feed (0x0C) stay out of ``ASCII_TEXT_BYTES``
# because ``magic.py`` treats them as non-text control bytes in its 64-byte
# header gate and ``utf1632.py`` keeps them out of its null-separator guard
# (they appear as high bytes in Oriya and Telugu UTF-16 code units).
_ASCII_ALLOWED_BYTES: bytes = ASCII_TEXT_BYTES + b"\x0b\x0c"

# Maximum fraction of null bytes to still classify data as ASCII.
# Null-separated CLI output (find -print0, git ls-tree -z) typically has
# 1-3.5% nulls.  5% covers all realistic cases.  The UTF-16 stage runs
# first and its null-separator guard rejects any all-ASCII data with
# fewer nulls than real UTF-16 carries, so nothing accepted here can
# have been claimed as UTF-16.
_MAX_NULL_FRACTION = 0.05

_ESC = 0x1B
_BEL = 0x07
_BS = 0x08
_EOF = b"\x1a"

# Backspaces that go back over text: nroff writes bold as ``N\bN`` and
# underlined as ``_\bN`` (``man ls > ls.txt`` on macOS and the BSDs), and
# progress displays write ``10%\b\b\b20%``.  They follow a printable byte,
# and more text follows them unless the examination window ends there.
_ASCII_BACKSPACES = re.compile(rb"(?<=[\x20-\x7e])\x08+(?=[\t-\r\x20-\x7e]|\Z)")


def _ansi_sequence_end(data: bytes, start: int) -> int:
    """Return the end index of the ANSI escape sequence at *start*.

    *start* indexes an ESC byte.  The return value is one past the last
    byte of the sequence, or -1 if the bytes at *start* do not form one.
    A sequence cut off by the end of *data* counts as a sequence: the
    examination window can end inside one, and what is present is still
    the start of a sequence rather than a stray control byte.

    The shapes are the ECMA-48 ones terminal output uses: CSI
    (``ESC [`` parameters, intermediates, final byte), the string
    sequences OSC/DCS/SOS/PM/APC (``ESC ]``/``P``/``X``/``^``/``_`` up to
    BEL or ST), and the shorter nF/Fe sequences (``ESC ( B`` designates
    ASCII, ``ESC M`` is reverse index).  ``ESC $`` is not one of them: it
    designates a multi-byte character set, so the bytes after it are ISO-2022
    text that the escape stage could not decode, not ASCII.
    """
    n = len(data)
    if start + 1 >= n:
        return n
    second = data[start + 1]
    if second == 0x5B:  # CSI: ESC [
        i = start + 2
        while i < n and 0x30 <= data[i] <= 0x3F:
            i += 1
        while i < n and 0x20 <= data[i] <= 0x2F:
            i += 1
        if i >= n:
            return n
        return i + 1 if 0x40 <= data[i] <= 0x7E else -1
    if second in b"]PX^_":  # String sequence, ended by BEL or ST (ESC \)
        i = start + 2
        while i < n:
            byte = data[i]
            if byte == _BEL:
                return i + 1
            if byte == _ESC:
                if i + 1 >= n:
                    return n
                return i + 2 if data[i + 1] == 0x5C else -1
            if byte < 0x20 or byte == 0x7F:
                return -1
            i += 1
        return n
    if second == 0x24:  # ESC $ switches to a multi-byte set: not ASCII text
        return -1
    # nF/Fe: intermediates (0x20-0x2F) then a final byte (0x30-0x7E).
    i = start + 1
    while i < n and 0x20 <= data[i] <= 0x2F:
        i += 1
    if i >= n:
        return n
    return i + 1 if 0x30 <= data[i] <= 0x7E else -1


def ansi_sequence_spans(data: bytes) -> list[tuple[int, int]] | None:
    """Return the spans of the ANSI escape sequences in *data*.

    Colored terminal output (``grep --color``, a CI log, ``ls --color``)
    is ASCII text carrying ESC sequences; the ESC and the BEL that ends
    an OSC hyperlink are the only bytes in it that read as binary.  This
    locates every sequence so callers can judge the text around them.

    :param data: The raw byte data to examine.
    :returns: ``(start, end)`` spans, empty when there is no ESC, or
        ``None`` when an ESC does not start a well-formed sequence.
    """
    spans: list[tuple[int, int]] = []
    pos = data.find(_ESC)
    while pos != -1:
        end = _ansi_sequence_end(data, pos)
        if end == -1:
            return None
        spans.append((pos, end))
        pos = data.find(_ESC, end)
    return spans


def detect_ascii(data: bytes) -> DetectionResult | None:
    r"""Return an ASCII result if all bytes are printable ASCII plus common whitespace.

    Tolerates sparse null bytes (``\x00``) up to ``_MAX_NULL_FRACTION`` of
    the data, returning confidence 0.99 instead of 1.0 to distinguish from
    pure ASCII.  ANSI escape sequences and backspaces between text are
    tolerated the same way: the text around them must still be ASCII, and
    the answer is 0.99.

    :param data: The raw byte data to examine.
    :returns: A :class:`DetectionResult` for ASCII, or ``None``.
    """
    if not data:
        return None
    # Non-ASCII data can never pass: the disallowed set includes every high
    # byte.  ``isascii`` answers that in one allocation-free C scan, so
    # large non-ASCII inputs skip the counting pass entirely.
    if not data.isascii():
        return None
    if data.endswith(_EOF):
        if detect_ascii(data.rstrip(_EOF)) is None:
            return None
        return DetectionResult(encoding="ascii", confidence=0.99, language=None)
    if _ESC in data:
        spans = ansi_sequence_spans(data)
        if spans is None:
            return None
        # Judge the text the sequences decorate.  Removing them can only
        # shrink the denominator of the null fraction, never grow it, so
        # the sparse-null tolerance is not loosened by their presence.
        text = bytearray()
        pos = 0
        for start, end in spans:
            text += data[pos:start]
            pos = end
        text += data[pos:]
        if not text:
            return None
        if detect_ascii(bytes(text)) is None:
            return None
        return DetectionResult(encoding="ascii", confidence=0.99, language=None)
    if _BS in data:
        # As above: the text without them must be ASCII.  A backspace in
        # any other place disqualifies the data.
        without = _ASCII_BACKSPACES.sub(b"", data)
        if _BS in without or detect_ascii(without) is None:
            return None
        return DetectionResult(encoding="ascii", confidence=0.99, language=None)
    # Count rather than materialize the remainder: on a large all-ASCII
    # window the deletion translate would allocate an input-sized buffer
    # just to hand back an empty result.
    # _ASCII_ALLOWED_BYTES is the *allowed* set, so what the deletion leaves is
    # the disallowed bytes: count them as the complement.
    disallowed = len(data) - count_deleted(data, _ASCII_ALLOWED_BYTES)
    if disallowed == 0:
        return DetectionResult(encoding="ascii", confidence=1.0, language=None)
    null_count = data.count(0)
    # Any disallowed byte that is not a null disqualifies the data.
    if disallowed != null_count:
        return None
    # All non-allowed bytes are nulls — accept if sparse enough
    null_fraction = null_count / len(data)
    if null_fraction <= _MAX_NULL_FRACTION:
        return DetectionResult(encoding="ascii", confidence=0.99, language=None)
    return None
