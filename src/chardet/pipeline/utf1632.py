"""Stage 1a+: UTF-16/UTF-32 detection for data without BOM.

This stage runs after BOM detection but before binary detection.
UTF-16 and UTF-32 encoded text contains characteristic null-byte patterns
that would otherwise cause binary detection to reject the data.

Note: ``from __future__ import annotations`` is intentionally omitted because
this module is compiled with mypyc, which does not support PEP 563 string
annotations.
"""

import codecs
import unicodedata

from chardet.pipeline import ASCII_TEXT_BYTES, DETERMINISTIC_CONFIDENCE, DetectionResult
from chardet.pipeline.scripts import script_sets
from chardet.pipeline.utf8 import scan_utf8

# How many bytes to sample for pattern analysis
_SAMPLE_SIZE = 4096

# How many characters of the decoded sample the text checks below read
_TEXT_SAMPLE_CHARS = 500

# A gap this close to the start of decoded text is a field in a binary header
_HEADER_CHARS = 8

# Minimum bytes needed for reliable pattern detection
_MIN_BYTES_UTF32 = 16  # 4 full code units
_MIN_BYTES_UTF16 = 10  # 5 full code units

# Whether the positional null counts below use strided slices and
# bytes.count, which run in C, instead of Python loops.  Only the interpreted
# module takes the slices; under mypyc the loops compile to native code.
# This puts two counting paths in one file.  The tests flip the flag to run
# both, but the compiled module itself is only exercised by running the
# suite against a compiled build, so check both builds when changing either.
_BYTE_SEARCH = not __file__.endswith((".so", ".pyd"))

# Minimum fraction of null bytes in the expected position for UTF-16.
# CJK-heavy UTF-16 text (Chinese, Japanese, Korean) can have as few as
# ~4.5% null bytes in the expected position, since CJK codepoints have
# non-zero high bytes.  The validation step (decode + text quality check)
# prevents false positives from binary files at this lower threshold.
_UTF16_MIN_NULL_FRACTION = 0.03

# Minimum text-quality score to accept a UTF-16 candidate when both
# endiannesses show null-byte patterns.  A score of 0.5 corresponds to
# roughly 50% letters with no ASCII bonus (or ~40% with whitespace
# present) — sufficient to distinguish real text from coincidental byte
# patterns.
_MIN_TEXT_QUALITY = 0.5

# Quality margin a byte order with the weaker null signal must win by to
# override the null pattern's choice.  Keeps noisy near-ties (e.g. two
# alphabetic decodings of similar letter density) on the side the null
# evidence favors, while letting a clear gap (real CJK vs its byte-swapped
# scatter across the BMP) flip the answer.
_QUALITY_TIE_MARGIN = 0.05

# Minimum fraction of printable characters for a decoded sample to be
# considered text rather than binary data.
_MIN_PRINTABLE_FRACTION = 0.7

# The most script changes in the middle of a word, as a share of neighboring
# letters, and the most characters that are not assigned or are for private
# use, as a share of the sample.  In 3,372 snippets of real text from 6 to 400
# characters, no right answer goes over either.  Most binary files that pass
# for UTF-16 do.
_MAX_SCRIPT_CHANGES = 0.2
_MAX_UNKNOWN = 0.05
# A Greek letter outside the Greek block
_OHM_SIGN = 0x2126
# The text-quality score of a reading over either limit.  It is below every
# other score, so the reading cannot win.  It still counts as a reading: the
# data may well be binary, so the other byte order has to clear the quality
# floor.
_SCATTERED_QUALITY = -2.0

# ASCII characters that settle the byte order when only one reading has them:
# whitespace, and the punctuation whose byte-swapped twin is rare in real text
# (``,`` is U+2C00, ``=`` is U+3D00).  Digits and brackets are left out because
# theirs are not: ``0`` is U+3000 IDEOGRAPHIC SPACE, and ``}`` is U+7D00, the
# second character of the Japanese word for "century".
_BYTE_ORDER_MARKERS: frozenset[str] = frozenset(" \t\n\r!\"'(),-./:;<=>?")

# Maximum null fraction (in the candidate null-byte position) below which
# the data is checked for a null-separator pattern.  If the null fraction
# is below this AND the bytes read as null-separated ASCII or UTF-8 text, the
# candidate is rejected as a null-separator false positive rather than real
# UTF-16.
#
# When every non-null byte is printable ASCII, the two readings are easy
# to tell apart by how many code units carry a null.  UTF-16 text made of
# ASCII characters puts a null in every unit, and the only thing that
# lowers the fraction is a stretch that fell out of phase (the corpus has
# a UTF-16-BE file with one such stretch, at 0.865).  Null-separated
# records (``find -print0``, ``git ls-tree -z``) put a null in at most
# half the units once records are two characters or longer: three-byte
# ``abc\0`` records on one parity give exactly 0.5, and longer records
# give less.  Single-character records are byte-identical to UTF-16 and
# are read as UTF-16.  0.75 sits between the two shapes.
_NULL_SEPARATOR_MAX_FRACTION = 0.75

# ASCII_TEXT_BYTES plus the null byte — used by the null-separator guard
# to check whether non-null bytes are all printable ASCII.
_NULL_SEPARATOR_ALLOWED: bytes = b"\x00" + ASCII_TEXT_BYTES


def _is_null_separator_pattern(data: bytes, null_frac: float) -> bool:
    """Return True if the data looks like text with null byte separators.

    :param data: The raw byte sample to examine.
    :param null_frac: The positional null fraction for this UTF-16 candidate
        (i.e. fraction of null bytes in even positions for BE, or odd positions
        for LE) — not the total null fraction across all bytes.

    Checks two conditions:
    1. The positional null fraction is below ``_NULL_SEPARATOR_MAX_FRACTION``
    2. The non-null bytes are all printable ASCII or common whitespace, or the
       data is valid UTF-8 with at least one multi-byte character

    One accented file name is enough to put non-ASCII bytes in a path list.
    UTF-16 text rarely passes for UTF-8, because the bytes over 0x7F would
    all have to fall into valid multi-byte sequences.  Control characters are
    not let through on their own: UTF-16 box-drawing tables hold them, and
    are valid UTF-8 without a multi-byte character.

    When both conditions are met, the nulls are likely field separators
    (e.g. ``find -print0``), not UTF-16 encoding artifacts.
    """
    if null_frac >= _NULL_SEPARATOR_MAX_FRACTION:
        return False
    if not data.translate(None, _NULL_SEPARATOR_ALLOWED):
        return True
    return scan_utf8(data)[1] is not None


def detect_utf1632_patterns(data: bytes) -> DetectionResult | None:
    """Detect UTF-32 or UTF-16 encoding from null-byte patterns.

    UTF-32 is checked before UTF-16 since UTF-32 patterns are more specific.

    :param data: The raw byte data to examine.
    :returns: A :class:`DetectionResult` if a strong pattern is found, or ``None``.
    """
    sample = data[:_SAMPLE_SIZE]

    if len(sample) < _MIN_BYTES_UTF16:
        return None

    # Both pattern checks require a positive number of null bytes. Most
    # text has none: one native byte search rules out both checks exactly.
    # It pays off compiled too, where the loops still visit every byte.
    # Subclasses retain their indexing semantics through the original path.
    if type(sample) is bytes and 0 not in sample:
        return None

    # Check UTF-32 first (more specific pattern)
    result = _check_utf32(sample)
    if result is not None:
        return result

    # Then check UTF-16
    return _check_utf16(sample)


def _check_utf32(data: bytes) -> DetectionResult | None:
    """Check for UTF-32 encoding based on 4-byte unit structure.

    For valid Unicode (U+0000 to U+10FFFF = 0x0010FFFF):
    - UTF-32-BE: the first byte of each 4-byte unit is always 0x00
    - UTF-32-LE: the last byte of each 4-byte unit is always 0x00

    For BMP characters (U+0000 to U+FFFF), additionally:
    - UTF-32-BE: the second byte is also 0x00
    - UTF-32-LE: the third byte is also 0x00
    """
    # Trim to a multiple of 4 bytes (like _check_utf16 trims to even length)
    trimmed_len = len(data) - (len(data) % 4)
    if trimmed_len < _MIN_BYTES_UTF32:
        return None
    data = data[:trimmed_len]

    num_units = trimmed_len // 4

    # UTF-32-BE: first byte of each 4-byte unit must be 0x00
    native_counts = _BYTE_SEARCH and type(data) is bytes and len(data) <= _SAMPLE_SIZE
    if native_counts:
        be_first_null = data[::4].count(0)
        be_second_null = data[1::4].count(0)
    else:
        be_first_null = sum(1 for i in range(0, len(data), 4) if data[i] == 0)
        # Second byte is 0x00 for BMP characters (the vast majority of text)
        be_second_null = sum(1 for i in range(0, len(data), 4) if data[i + 1] == 0)

    if be_first_null == num_units and be_second_null / num_units > 0.5:
        try:
            text = data.decode("utf-32-be")
            if _looks_like_text(text):
                return DetectionResult(
                    encoding="utf-32-be",
                    confidence=DETERMINISTIC_CONFIDENCE,
                    language=None,
                )
        except UnicodeDecodeError:
            pass

    # UTF-32-LE: last byte of each 4-byte unit must be 0x00
    if native_counts:
        le_last_null = data[3::4].count(0)
        le_third_null = data[2::4].count(0)
    else:
        le_last_null = sum(1 for i in range(3, len(data), 4) if data[i] == 0)
        # Third byte is 0x00 for BMP characters
        le_third_null = sum(1 for i in range(2, len(data), 4) if data[i] == 0)

    if le_last_null == num_units and le_third_null / num_units > 0.5:
        try:
            text = data.decode("utf-32-le")
            if _looks_like_text(text):
                return DetectionResult(
                    encoding="utf-32-le",
                    confidence=DETERMINISTIC_CONFIDENCE,
                    language=None,
                )
        except UnicodeDecodeError:
            pass

    return None


def _check_utf16(data: bytes) -> DetectionResult | None:
    """Check for UTF-16 via null-byte patterns in alternating positions.

    UTF-16 encodes each BMP character as two bytes.  For characters whose
    code-point high byte is 0x00 (Latin, digits, basic punctuation, many
    control structures), one of the two bytes in each unit will be a null.
    Even for non-Latin scripts (Arabic, CJK, Cyrillic, etc.) a significant
    fraction of code units still contain at least one null byte.

    Non-UTF-16 single-byte encodings never contain null bytes, so even a
    small null-byte fraction in alternating positions is a strong signal.

    The null pattern only establishes that the data is UTF-16-like.  Byte
    order is chosen by decoding both ways: when only one reading has ASCII
    whitespace or punctuation, that reading wins, and otherwise the
    text-quality scores decide, with the null signal breaking near-ties (see
    below).
    """
    sample_len = min(len(data), _SAMPLE_SIZE)
    sample_len -= sample_len % 2
    if sample_len < _MIN_BYTES_UTF16:  # pragma: no cover - caller checks length
        return None

    num_units = sample_len // 2

    # Count null bytes in even positions (UTF-16-BE high byte for ASCII)
    if _BYTE_SEARCH and type(data) is bytes:
        be_null_count = data[:sample_len:2].count(0)
        le_null_count = data[1:sample_len:2].count(0)
    else:
        be_null_count = sum(1 for i in range(0, sample_len, 2) if data[i] == 0)
        # Count null bytes in odd positions (UTF-16-LE high byte for ASCII)
        le_null_count = sum(1 for i in range(1, sample_len, 2) if data[i] == 0)

    be_frac = be_null_count / num_units
    le_frac = le_null_count / num_units

    le_qualified = (
        le_frac >= _UTF16_MIN_NULL_FRACTION
        and not _is_null_separator_pattern(data[:sample_len], le_frac)
    )
    be_qualified = (
        be_frac >= _UTF16_MIN_NULL_FRACTION
        and not _is_null_separator_pattern(data[:sample_len], be_frac)
    )

    if not (le_qualified or be_qualified):
        return None

    # The null-byte pattern only establishes that the data is UTF-16-like;
    # it cannot be trusted to pick the byte order on its own.  In pure-CJK
    # text with no ASCII at all, the only null bytes come from the *low*
    # byte of characters like U+4E00, which sit in the opposite parity
    # position and vote for the swapped byte order.  Decode both ways and
    # let the text decide: ASCII whitespace and punctuation first, then text
    # quality.  Sides are visited in null-signal order and a challenger must
    # win on quality by a clear margin, so noisy near-ties keep the answer
    # the null pattern chose.
    sides = [("utf-16-le", le_frac, le_qualified), ("utf-16-be", be_frac, be_qualified)]
    if be_frac > le_frac:
        sides.reverse()

    qualified_side_decoded = False
    readings: list[tuple[str, bool, str]] = []

    for encoding, _frac, qualified in sides:
        # final=False: a surrogate pair cut at the sample's end is not an error.
        decoder = codecs.getincrementaldecoder(encoding)()
        try:
            text = decoder.decode(data[:sample_len], final=False)
        except UnicodeDecodeError:
            continue
        if qualified:
            qualified_side_decoded = True
        if _looks_like_text(text):
            readings.append((encoding, qualified, text))

    # ASCII whitespace or punctuation in only one reading settles the byte
    # order.  Byte-swapped, a space reads as U+2000 EN QUAD and a line feed
    # as the unassigned U+0A00, so the wrong order of text that has spaces or
    # line breaks has none, while the letter-density score below can prefer
    # it: most swapped ASCII punctuation and digits land on CJK ideographs
    # and count as letters, and Thai's vowel and tone marks push the right
    # reading over the combining-mark cap.  Punctuation covers text without
    # spaces, such as compact JSON.  Pure CJK text, the case the quality
    # comparison exists for, normally has neither in either reading, so it
    # still goes to the comparison.  The exception is
    # U+2000 itself, which swaps to a space: text whose only separators are
    # EN QUADs can come back in the wrong order.  A sole survivor skips the
    # quality floor, so a reading with too many control or unassigned
    # characters (binary such as a 16-bit integer array) does not get to
    # settle it.
    marked = [r for r in readings if _has_byte_order_marker(r[2])]
    if len(marked) == 1 and not _has_many_controls(marked[0][2]):
        readings = marked

    best_encoding: str | None = None
    best_quality = _SCATTERED_QUALITY
    best_qualified = False
    viable = 0

    for encoding, qualified, text in readings:
        viable += 1
        quality = _text_quality(text)
        if quality > best_quality + (_QUALITY_TIE_MARGIN if viable > 1 else 0.0):
            best_quality = quality
            best_encoding = encoding
            best_qualified = qualified

    if best_encoding is None:
        return None

    if best_qualified:
        # The null pattern and the quality comparison agree.  A sole viable
        # side keeps the old single-candidate behavior (no quality floor);
        # a contested choice must look like real text on its own merits.
        accepted = viable == 1 or best_quality >= _MIN_TEXT_QUALITY
    else:
        # A side that failed the null check can win only when a
        # null-qualified side actually decoded (so the quality comparison
        # was a fair fight, e.g. real CJK beating its byte-swapped scatter)
        # and the winner clears the quality floor.  If the null-favored
        # side could not even decode, the data is corrupt in the only byte
        # order the evidence supports: report nothing rather than the swap.
        accepted = qualified_side_decoded and best_quality >= _MIN_TEXT_QUALITY
    if accepted:
        return DetectionResult(
            encoding=best_encoding,
            confidence=DETERMINISTIC_CONFIDENCE,
            language=None,
        )

    return None


def _has_byte_order_marker(text: str) -> bool:
    """Return True if *text* holds one of :data:`_BYTE_ORDER_MARKERS`."""
    return not _BYTE_ORDER_MARKERS.isdisjoint(text[:_TEXT_SAMPLE_CHARS])


def _has_many_controls(text: str) -> bool:
    """Return True if over 10% of *text* is control or unassigned characters.

    Tabs and line breaks do not count, and neither do format characters
    (category ``Cf``): Khmer marks word breaks with U+200B ZERO WIDTH SPACE,
    and right-to-left text carries direction marks.  The 10% matches the
    control cap in :func:`_text_quality`, which does count them.
    """
    sample = text[:_TEXT_SAMPLE_CHARS]
    controls = 0
    for c in sample:
        if _is_control(c):
            controls += 1
    return controls > 0.1 * len(sample)


def _is_control(c: str) -> bool:
    """Return True for a control or unassigned character, as counted above."""
    category = unicodedata.category(c)
    return category[0] == "C" and category != "Cf" and c not in "\n\r\t"


def _has_scattered_scripts(text: str) -> bool:
    """Return True if *text* mixes scripts the way random characters do.

    The bytes of a small binary file decode to characters from all over the
    Basic Multilingual Plane, so a Thai letter can be next to a Han one and a
    Cyrillic one.  Real text keeps to one script within a word.  It can still
    change between words, as a list of languages does, so only neighboring
    letters are compared.  ASCII and Greek letters go with every script, since a
    formula can be in any language, but a pair of ASCII ones still counts as
    neighbors.
    """
    sample = text[:_TEXT_SAMPLE_CHARS]
    if sample.isascii():
        return False
    unit_scripts, script_masks = script_sets()
    neighbors = 0
    changes = 0
    unknown = 0
    previous = -1
    previous_char = ""
    for c in sample:
        code_point = ord(c)
        mask = script_masks[unit_scripts[code_point]] if code_point < 0x10000 else -1
        if mask == 0:
            unknown += 1
            mask = -1
        elif 0x370 <= code_point < 0x400 or code_point == _OHM_SIGN:
            mask = -1
        elif mask != -1 and previous != -1:
            neighbors += 1
            if not mask & previous:
                changes += 1
        elif code_point < 128 and c.isalpha() and previous_char.isalpha():
            neighbors += 1
        previous = mask
        previous_char = c
    if changes > _MAX_SCRIPT_CHANGES * neighbors:
        return True
    return unknown > _MAX_UNKNOWN * len(sample)


def _has_zero_filled_field(text: str) -> bool:
    """Return True if *text* has a run of nulls that belongs to a binary file.

    Text can use single nulls as separators and end in several.  Two in a row
    before the end are a zero-filled field if they come within the first few
    characters, as in the header of a pickle or a PCX image, or if there are
    control characters around them.  In clean text they can be a gap, such as
    a log that lost a block in a crash.
    """
    head, _, rest = text.rstrip("\0").partition("\0\0")
    if not rest:
        return False
    if len(head) < _HEADER_CHARS:
        return True
    return any(c != "\0" and _is_control(c) for c in head + rest)


def _looks_like_text(text: str) -> bool:
    """Quick check: is decoded text mostly printable characters."""
    if not text:
        return False
    if _has_zero_filled_field(text):
        return False
    sample = text[:_TEXT_SAMPLE_CHARS]
    printable = sum(1 for c in sample if c.isprintable() or c in "\n\r\t")
    return printable / len(sample) > _MIN_PRINTABLE_FRACTION


def _text_quality(text: str, limit: int = _TEXT_SAMPLE_CHARS) -> float:
    """Score how much *text* looks like real human-readable content.

    Returns a score in the range [-1.0, ~1.6).  Higher values indicate
    more natural text.  The practical maximum is 1.5 for all-ASCII-letter
    input (1.6 approaches as sample size grows with all ASCII letters plus
    whitespace).  A score of -1.0 means the content is almost certainly not
    valid text (too many control characters or combining marks).

    Scoring factors:

    * Base score: ratio of Unicode letters (category ``L*``) to sample length.
    * ASCII bonus: additional 0.5x weight for ASCII letters.  This is the
      primary signal for disambiguating endianness — correct decoding of
      Latin-heavy text produces ASCII letters, wrong decoding produces CJK.
    * Space bonus: +0.1 when the sample contains at least one whitespace
      character and is longer than 20 characters.
    * Rejection: returns -1.0 if >10% control characters or >20% combining
      marks (category ``M*``), and :data:`_SCATTERED_QUALITY` if the text
      mixes scripts the way random characters do.
    """
    sample = text[:limit]
    n = len(sample)
    if n == 0:  # pragma: no cover - callers always pass non-empty text
        return -1.0
    if _has_scattered_scripts(sample):
        return _SCATTERED_QUALITY

    letters = 0
    marks = 0
    spaces = 0
    controls = 0
    ascii_letters = 0

    for c in sample:
        cat = unicodedata.category(c)
        if cat[0] == "L":
            letters += 1
            if ord(c) < 128:
                ascii_letters += 1
        elif cat[0] == "M":
            marks += 1
        elif cat == "Zs" or c in "\n\r\t":
            spaces += 1
        elif cat[0] == "C":
            controls += 1

    # Reject data with many control characters or combining marks
    if controls / n > 0.1:
        return -1.0
    if marks / n > 0.2:
        return -1.0

    score = letters / n
    # ASCII letters strongly indicate correct endianness
    score += (ascii_letters / n) * 0.5
    # Real text usually contains some whitespace
    if n > 20 and spaces > 0:
        score += 0.1

    return score
