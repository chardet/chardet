"""Internal shared utilities for chardet."""

from __future__ import annotations

import codecs
import encodings.utf_8
import encodings.utf_8_sig
from collections.abc import Callable

#: Default maximum number of bytes to examine during detection.
DEFAULT_MAX_BYTES: int = 200_000

#: Evidence cap: how much of the examination window the candidate-filtering,
#: validation, and probing stages consume before their answer is considered
#: converged (ADR-0006).  Exhaustive checks (BOM, magic, UTF-8, ASCII,
#: binary, escape presence) take no cap.  Must stay >= DEFAULT_MAX_BYTES so
#: every call using the default window is provably unaffected; a test
#: asserts the invariant.
EVIDENCE_CAP_BYTES: int = 256 * 1024

#: Chunk size for whole-window validity decodes.  Large enough that
#: per-chunk overhead vanishes, small enough that the transient decoded
#: ``str`` stays bounded regardless of input size.
_DECODE_CHUNK_SIZE: int = 1 << 20

#: Default minimum confidence threshold for filtering results.
MINIMUM_THRESHOLD: float = 0.20


def validate_bytes_like(byte_str: object) -> None:
    """Raise TypeError if *byte_str* cannot be detection input.

    An ``int`` is an error: ``bytes(123)`` would make up 123 null bytes.
    A ``str`` has no encoding to detect yet, and ``None`` is not data.
    Other types are left to ``bytes()`` / ``bytearray.extend``, which
    accept the buffer protocol and iterables of ints.
    """
    if byte_str is None or isinstance(byte_str, (int, str)):
        msg = f"expected a bytes-like object, not {type(byte_str).__name__}"
        raise TypeError(msg)


#: Cache of incremental-decoder classes, keyed by encoding name.
#:
#: :func:`decodes_without_error` is called for every candidate the validity
#: filter does not settle by scanning for undefined bytes (32 of the 86 under
#: :attr:`~chardet.enums.EncodingEra.ALL`), and again wherever a stage checks
#: one answer against the window; the factory lookup is a sixth of each call.
#: The class is immutable and shared; only the per-call *instance* carries
#: decoder state, so caching the class is thread-safe while caching an
#: instance would not be.
#:
#: Only successful lookups are cached, which bounds the cache by the number of
#: installed codecs.  A failed lookup returns ``False`` without storing
#: anything, so an unbounded stream of bogus names (a charset declaration in
#: markup is attacker-controlled) cannot grow it.
_INCREMENTAL_DECODERS: dict[str, Callable[..., codecs.IncrementalDecoder]] = {}

# Second-byte range of UTF-8 lead bytes whose first continuation is narrower
# than 0x80..0xBF: E0/F0 forbid overlongs, ED forbids surrogates, F4 forbids
# code points above U+10FFFF.  Any other multi-byte lead takes 0x80..0xBF.
# CPython's incremental UTF-8 decoders defer ``ED A0``..``ED BF`` with
# ``final=False`` where PyPy raises immediately; checking the deferred tail
# keeps verdicts identical across interpreters and pipeline stages.
_UTF8_SECOND_BYTE_RANGE: dict[int, tuple[int, int]] = {
    0xE0: (0xA0, 0xBF),
    0xED: (0x80, 0x9F),
    0xF0: (0x90, 0xBF),
    0xF4: (0x80, 0x8F),
}

_UTF8_DECODERS: tuple[type[codecs.IncrementalDecoder], ...] = (
    encodings.utf_8.IncrementalDecoder,
    encodings.utf_8_sig.IncrementalDecoder,
)


def is_valid_utf8_pending(pending: bytes) -> bool:
    """Return ``False`` if a deferred UTF-8 prefix can never complete validly."""
    if len(pending) >= 2:
        lo, hi = _UTF8_SECOND_BYTE_RANGE.get(pending[0], (0x80, 0xBF))
        return lo <= pending[1] <= hi
    return True


def _incremental_decoder(
    encoding: str,
) -> codecs.IncrementalDecoder | None:
    """Return a fresh incremental decoder for *encoding*, or ``None``.

    The class lookup is cached; ``None`` means the codec does not exist.
    Every decode below catches ``UnicodeError`` rather than
    ``UnicodeDecodeError`` because the utf-16/utf-32 incremental decoders
    raise a bare ``UnicodeError`` when the stream does not start with a BOM.
    """
    decoder_class = _INCREMENTAL_DECODERS.get(encoding)
    if decoder_class is None:
        try:
            decoder_class = codecs.getincrementaldecoder(encoding)
        except LookupError:
            return None
        _INCREMENTAL_DECODERS[encoding] = decoder_class
    return decoder_class()


def count_deleted(data: bytes, table: bytes) -> int:
    """Count how many bytes of *data* a deletion *table* would remove.

    ``bytes.translate`` with a deletion table allocates an output buffer
    proportional to the input, so counting a whole large window through one
    call spikes memory by roughly the input size.  Chunking keeps the
    transient bounded at one C call per chunk, and the count is identical:
    deletion is per-byte and carries no state across the split.

    :param data: The raw byte data to scan.
    :param table: Byte values to delete.
    :returns: The number of bytes of *data* present in *table*.
    """
    if len(data) <= _DECODE_CHUNK_SIZE:
        return len(data) - len(data.translate(None, table))
    count = 0
    for pos in range(0, len(data), _DECODE_CHUNK_SIZE):
        chunk = data[pos : pos + _DECODE_CHUNK_SIZE]
        count += len(chunk) - len(chunk.translate(None, table))
    return count


def decodes_without_error(data: bytes, encoding: str) -> bool:
    """Return ``True`` if *data* decodes cleanly under *encoding*.

    Equivalent to ``data.decode(encoding, errors="strict")`` except that an
    incomplete multi-byte sequence at the *end* of *data* is accepted instead of
    raising.

    Detection input is nearly always a prefix of a larger whole.  Callers pass
    the first N bytes of a file, and chardet slices further on its own.
    For a two-byte encoding any of those cuts lands mid-character roughly half
    the time.

    A one-shot strict decode cannot tell a truncated tail from corrupt data: it
    raises either way, so the candidate is discarded and every CJK encoding can
    disappear from the candidate set over a single dangling lead byte. An
    incremental decoder with ``final=False`` defers the partial tail instead,
    while still raising on genuine corruption anywhere before it.

    Large inputs are fed in chunks and the decoded text is discarded, so a
    whole-window check never allocates a matching ``str``.  Chunking is
    transparent: the decoder carries its state across calls, so a sequence
    straddling a chunk edge decodes exactly as it would in one call.

    :param data: The raw byte data to test.
    :param encoding: Name of the codec to test *data* against.
    :returns: ``True`` if *data* decodes without error, ``False`` otherwise.
    """
    decoder = _incremental_decoder(encoding)
    if decoder is None:
        return False
    try:
        if len(data) <= _DECODE_CHUNK_SIZE:
            decoder.decode(data, final=False)
        else:
            for pos in range(0, len(data), _DECODE_CHUNK_SIZE):
                decoder.decode(data[pos : pos + _DECODE_CHUNK_SIZE], final=False)
    except UnicodeError:
        return False
    if isinstance(decoder, _UTF8_DECODERS):
        pending = decoder.getstate()[0]
        if pending and not is_valid_utf8_pending(pending):
            return False
    return True


def decodes_completely(data: bytes, encoding: str) -> bool:
    """Return ``True`` if *data* decodes under *encoding* with nothing deferred.

    The strict sibling of :func:`decodes_without_error`: ``final=True`` makes
    an incomplete multi-byte sequence at the end of *data* an error rather
    than a deferred tail.  This is the question that matters when *data* is
    the caller's entire input --- ``data.decode(encoding)`` will make exactly
    this judgment.

    :param data: The raw byte data to test.
    :param encoding: Name of the codec to test *data* against.
    :returns: ``True`` if *data* decodes completely, ``False`` otherwise.
    """
    decoder = _incremental_decoder(encoding)
    if decoder is None:
        return False
    try:
        decoder.decode(data, final=True)
    except UnicodeError:
        return False
    return True


def dangling_tail_with_ascii_prefix(data: bytes, encoding: str) -> bool:
    """Return ``True`` if *data* is ASCII text plus an incomplete tail.

    One decode pass answers both halves of the decode-safety question:
    the tolerant (``final=False``) decode yields the text before any
    deferred tail, and flushing the decoder afterwards raises exactly when
    a deferred tail existed.  True means the candidate decoded real ASCII
    characters and then hit an incomplete multi-byte sequence at the end
    --- its only *non-ASCII* evidence is the undecodable tail itself.

    Deliberately False when the tolerant decode yields nothing at all
    (the entire input is one dangling sequence): that candidate has zero
    decoded evidence, not ASCII evidence, and a clipped multi-byte
    fragment is better served by the ranking's own judgment.

    :param data: The raw byte data to test.
    :param encoding: Name of the codec to decode *data* with.
    :returns: ``True`` if *data* decodes to non-empty pure ASCII with an
        incomplete sequence deferred at the end.
    """
    decoder = _incremental_decoder(encoding)
    if decoder is None:
        return False
    try:
        text = decoder.decode(data, final=False)
    except UnicodeError:
        return False
    if not text or not text.isascii():
        return False
    if isinstance(decoder, _UTF8_DECODERS):
        pending = decoder.getstate()[0]
        if pending and not is_valid_utf8_pending(pending):
            return False
    try:
        decoder.decode(b"", final=True)
    except UnicodeError:
        return True
    return False
