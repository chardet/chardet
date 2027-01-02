# tests/test_utf1632.py
"""Tests for BOM-less UTF-16/UTF-32 detection."""

from __future__ import annotations

import pickle

import pytest

import chardet
from chardet._utils import decodes_without_error
from chardet.pipeline import DETERMINISTIC_CONFIDENCE, DetectionResult
from chardet.pipeline import utf1632 as utf1632_mod
from chardet.pipeline.utf1632 import (
    _MIN_BYTES_UTF16,
    _SAMPLE_SIZE,
    _looks_like_text,
    _text_quality,
    detect_utf1632_patterns,
)

# ---------------------------------------------------------------------------
# UTF-16-LE detection
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("length", [9, 10, 15, 16, 4095, 4096, 4097])
def test_null_search_matches_pattern_checks(length: int) -> None:
    samples = [b"a" * length, (bytes(range(1, 256)) * 17)[:length]]
    for pos in (0, length // 2, length - 1):
        samples.append(b"a" * pos + b"\x00" + b"a" * (length - pos - 1))
    # Real UTF-16 has nulls, so the search must let it through to the checks.
    text = "Hello, world. " * 400
    samples += [text.encode("utf-16-le")[:length], text.encode("utf-16-be")[:length]]
    results = [detect_utf1632_patterns(data) for data in samples]
    # Without the null search, the stage is the two checks in order.
    checked = []
    for data in samples:
        sample = data[:_SAMPLE_SIZE]
        too_short = len(sample) < _MIN_BYTES_UTF16
        checked.append(
            None
            if too_short
            else (utf1632_mod._check_utf32(sample) or utf1632_mod._check_utf16(sample))
        )
    assert results == checked
    found = [result.encoding if result else None for result in results]
    assert found[:-2] == [None] * (len(samples) - 2)
    utf16 = [None, None] if length < _MIN_BYTES_UTF16 else ["utf-16-le", "utf-16-be"]
    assert found[-2:] == utf16


def test_null_search_preserves_subclass_operations() -> None:
    class NoContains(bytes):
        def __contains__(self, item: object) -> bool:
            msg = "membership must not be used for subclasses"
            raise AssertionError(msg)

        def __getitem__(self, key: int | slice) -> int | NoContains:
            result = super().__getitem__(key)
            return NoContains(result) if isinstance(result, bytes) else result

    assert detect_utf1632_patterns(NoContains(b"a" * 4096)) is None


@pytest.mark.parametrize(
    "encoding", ["utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be"]
)
@pytest.mark.parametrize("length", [15, 16, 4095, 4096, 4097, 4100, 8192])
def test_native_null_counts_match_walkers(
    monkeypatch: pytest.MonkeyPatch, encoding: str, length: int
) -> None:
    text = "Hello, 世界! \U0001f642\n" * 1024
    data = text.encode(encoding)[:length]
    checks = (utf1632_mod._check_utf16, utf1632_mod._check_utf32)
    monkeypatch.setattr(utf1632_mod, "_BYTE_SEARCH", False)
    expected = [check(data) for check in checks]
    monkeypatch.setattr(utf1632_mod, "_BYTE_SEARCH", True)
    assert [check(data) for check in checks] == expected


@pytest.mark.parametrize("byte_search", [False, True])
@pytest.mark.parametrize(
    ("check", "data", "expected"),
    [
        # Nulls on one parity only, and the other byte order cannot decode
        # (a lone high surrogate), so the parity counts pick the answer.
        ("_check_utf16", b"\x00A\x4e\xd8" * 64, "utf-16-be"),
        ("_check_utf16", b"A\x00\xd8\x4e" * 64, "utf-16-le"),
        # Mostly non-BMP UTF-32: the second byte (BE) or third byte (LE) is
        # rarely null, so the BMP share check rejects the data.
        (
            "_check_utf32",
            ("\U0001f642\U0001f600\U0001f680 a" * 40).encode("utf-32-be"),
            None,
        ),
        (
            "_check_utf32",
            ("\U0001f642\U0001f600\U0001f680 a" * 40).encode("utf-32-le"),
            None,
        ),
        # CJK in UTF-32: only the first two (BE) or last two (LE) bytes are null.
        ("_check_utf32", ("世界和平 " * 40).encode("utf-32-be"), "utf-32-be"),
        ("_check_utf32", ("世界和平 " * 40).encode("utf-32-le"), "utf-32-le"),
    ],
)
def test_null_counts_read_the_right_positions(
    monkeypatch: pytest.MonkeyPatch,
    check: str,
    data: bytes,
    expected: str | None,
    *,
    byte_search: bool,
) -> None:
    monkeypatch.setattr(utf1632_mod, "_BYTE_SEARCH", byte_search)
    result = getattr(utf1632_mod, check)(data)
    assert (result.encoding if result else None) == expected


def test_utf16_le_ascii_text() -> None:
    """ASCII-range text encoded as UTF-16-LE should be detected."""
    text = "Hello, this is a test of UTF-16 LE detection."
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"
    assert result.confidence == DETERMINISTIC_CONFIDENCE
    assert result.language is None


def test_utf16_le_longer_text() -> None:
    """A longer ASCII string should still be detected as UTF-16-LE."""
    text = "The quick brown fox jumps over the lazy dog. " * 5
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"
    assert result.confidence == DETERMINISTIC_CONFIDENCE


# ---------------------------------------------------------------------------
# UTF-16-BE detection
# ---------------------------------------------------------------------------


def test_utf16_be_ascii_text() -> None:
    """ASCII-range text encoded as UTF-16-BE should be detected."""
    text = "Hello, this is a test of UTF-16 BE detection."
    data = text.encode("UTF-16-BE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-be"
    assert result.confidence == DETERMINISTIC_CONFIDENCE
    assert result.language is None


def test_utf16_be_longer_text() -> None:
    """A longer ASCII string should still be detected as UTF-16-BE."""
    text = "The quick brown fox jumps over the lazy dog. " * 5
    data = text.encode("UTF-16-BE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-be"
    assert result.confidence == DETERMINISTIC_CONFIDENCE


# ---------------------------------------------------------------------------
# UTF-32-LE detection
# ---------------------------------------------------------------------------


def test_utf32_le_ascii_text() -> None:
    """ASCII-range text encoded as UTF-32-LE should be detected."""
    text = "Hello, this is a test of UTF-32 LE detection."
    data = text.encode("UTF-32-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-le"
    assert result.confidence == DETERMINISTIC_CONFIDENCE
    assert result.language is None


def test_utf32_le_longer_text() -> None:
    """A longer ASCII string should still be detected as UTF-32-LE."""
    text = "The quick brown fox jumps over the lazy dog. " * 5
    data = text.encode("UTF-32-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-le"
    assert result.confidence == DETERMINISTIC_CONFIDENCE


# ---------------------------------------------------------------------------
# UTF-32-BE detection
# ---------------------------------------------------------------------------


def test_utf32_be_ascii_text() -> None:
    """ASCII-range text encoded as UTF-32-BE should be detected."""
    text = "Hello, this is a test of UTF-32 BE detection."
    data = text.encode("UTF-32-BE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-be"
    assert result.confidence == DETERMINISTIC_CONFIDENCE
    assert result.language is None


def test_utf32_be_longer_text() -> None:
    """A longer ASCII string should still be detected as UTF-32-BE."""
    text = "The quick brown fox jumps over the lazy dog. " * 5
    data = text.encode("UTF-32-BE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-be"
    assert result.confidence == DETERMINISTIC_CONFIDENCE


# ---------------------------------------------------------------------------
# UTF-32 is checked before UTF-16
# ---------------------------------------------------------------------------


def test_utf32_checked_before_utf16() -> None:
    """UTF-32 patterns are more specific and should be tried first.

    UTF-32-LE data has nulls in positions that could look like UTF-16 as well,
    but UTF-32 should win because it is checked first.
    """
    text = "Hello world test"
    data = text.encode("UTF-32-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-le"


# ---------------------------------------------------------------------------
# Too-short input
# ---------------------------------------------------------------------------


def test_too_short_for_utf16_returns_none() -> None:
    """Input shorter than _MIN_BYTES_UTF16 (10) should return None."""
    # 4 code units = 8 bytes, below the 10-byte minimum
    text = "Test"
    data = text.encode("UTF-16-LE")
    assert len(data) == 8
    result = detect_utf1632_patterns(data)
    assert result is None


def test_too_short_for_utf32_returns_none() -> None:
    """UTF-32 data shorter than _MIN_BYTES_UTF32 (16) should fall through.

    With 3 characters (12 bytes), UTF-32 detection should not trigger,
    but if enough bytes for UTF-16 it may still be detected as UTF-16.
    """
    text = "Tes"
    data = text.encode("UTF-32-LE")
    # 3 characters * 4 bytes = 12 bytes: too short for UTF-32 (needs 16)
    assert len(data) == 12
    result = detect_utf1632_patterns(data)
    # Should not detect as UTF-32 (below minimum), may detect as UTF-16 or None
    if result is not None:
        assert result.encoding != "utf-32-le"


def test_exactly_min_utf16_bytes() -> None:
    """Exactly _MIN_BYTES_UTF16 (10) bytes should be enough for detection."""
    text = "Hello"
    data = text.encode("UTF-16-LE")
    assert len(data) == 10
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


def test_exactly_min_utf32_bytes() -> None:
    """Exactly _MIN_BYTES_UTF32 (16) bytes should be enough for detection."""
    text = "Test"
    data = text.encode("UTF-32-LE")
    assert len(data) == 16
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-le"


# ---------------------------------------------------------------------------
# Non-UTF-16/32 data
# ---------------------------------------------------------------------------


def test_plain_ascii_returns_none() -> None:
    """Regular ASCII text has no null-byte patterns and should return None."""
    data = b"Hello, this is plain ASCII text with no special encoding."
    result = detect_utf1632_patterns(data)
    assert result is None


def test_latin1_text_returns_none() -> None:
    """Latin-1 encoded text should not be detected as UTF-16/32."""
    data = b"Caf\xe9 cr\xe8me avec des r\xe9sum\xe9s fran\xe7ais"
    result = detect_utf1632_patterns(data)
    assert result is None


def test_random_bytes_returns_none() -> None:
    """Arbitrary byte sequences without null patterns should return None."""
    # Build a byte string that has no null bytes and is long enough
    data = bytes(range(1, 256)) * 2
    assert len(data) >= 10
    result = detect_utf1632_patterns(data)
    assert result is None


# ---------------------------------------------------------------------------
# Empty input
# ---------------------------------------------------------------------------


def test_empty_input_returns_none() -> None:
    """Empty byte string should return None."""
    result = detect_utf1632_patterns(b"")
    assert result is None


def test_single_byte_returns_none() -> None:
    """A single byte is well below the minimum threshold."""
    result = detect_utf1632_patterns(b"\x00")
    assert result is None


# ---------------------------------------------------------------------------
# Alignment trimming
# ---------------------------------------------------------------------------


def test_utf16_odd_byte_count_trimmed() -> None:
    """An odd number of bytes for UTF-16 data should be trimmed to even.

    The function trims to an even length before analysis; detection should
    still work when there is a trailing stray byte.
    """
    text = "Hello, world! Test"
    data = text.encode("UTF-16-LE")
    # Append a stray byte to make the total length odd
    data_odd = data + b"\x42"
    assert len(data_odd) % 2 == 1
    result = detect_utf1632_patterns(data_odd)
    assert result is not None
    assert result.encoding == "utf-16-le"


def test_utf32_non_aligned_byte_count() -> None:
    """UTF-32 data not aligned to 4 bytes should be trimmed.

    The function trims to a multiple of 4 before analysis; detection should
    still work when there are trailing extra bytes.
    """
    text = "Hello, world! Test"
    data = text.encode("UTF-32-LE")
    # Append 1-3 stray bytes to break alignment
    data_unaligned = data + b"\x42\x43"
    assert len(data_unaligned) % 4 != 0
    result = detect_utf1632_patterns(data_unaligned)
    assert result is not None
    assert result.encoding == "utf-32-le"


def test_utf32_trimming_below_minimum_returns_none() -> None:
    """If trimming UTF-32 data to a multiple of 4 drops below the minimum.

    UTF-32 detection should not trigger.
    """
    # 15 bytes: trimmed to 12, which is below _MIN_BYTES_UTF32 (16)
    text = "Tes"
    data = text.encode("UTF-32-LE")  # 12 bytes
    data_padded = data + b"\x00\x00\x00"  # 15 bytes, trims to 12
    assert len(data_padded) == 15
    result = detect_utf1632_patterns(data_padded)
    # Should not detect as UTF-32 since trimmed length < 16
    if result is not None:
        assert result.encoding != "utf-32-le"


# ---------------------------------------------------------------------------
# CJK text in UTF-16 (non-ASCII Unicode)
# ---------------------------------------------------------------------------


def test_utf16_le_cjk_text() -> None:
    """Chinese text in UTF-16-LE should be detected.

    CJK characters have non-zero high bytes but the null-byte fraction
    threshold (_UTF16_MIN_NULL_FRACTION = 0.03) accommodates this.
    """
    # Mix of CJK and some ASCII punctuation/spaces to ensure some nulls
    text = "This document contains Chinese: \u4f60\u597d\u4e16\u754c\uff0c\u6b22\u8fce\u6765\u5230\u8fd9\u91cc\u3002"
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


def test_utf16_be_cjk_text() -> None:
    """Chinese text in UTF-16-BE should be detected."""
    text = "This document contains Chinese: \u4f60\u597d\u4e16\u754c\uff0c\u6b22\u8fce\u6765\u5230\u8fd9\u91cc\u3002"
    data = text.encode("UTF-16-BE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-be"


def test_utf16_le_japanese_text() -> None:
    """Japanese text in UTF-16-LE should be detected."""
    text = "This is Japanese text: \u3053\u3093\u306b\u3061\u306f\u4e16\u754c\u3002\u65e5\u672c\u8a9e\u306e\u30c6\u30b9\u30c8\u3067\u3059\u3002"
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


def test_utf16_le_korean_text() -> None:
    """Korean text in UTF-16-LE should be detected."""
    text = "This is Korean text: \uc548\ub155\ud558\uc138\uc694 \uc138\uacc4\uc5d0 \uc624\uc2e0 \uac83\uc744 \ud658\uc601\ud569\ub2c8\ub2e4."
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


# ---------------------------------------------------------------------------
# Mixed ASCII and non-ASCII in UTF-16
# ---------------------------------------------------------------------------


def test_utf16_le_mixed_scripts() -> None:
    """UTF-16-LE text mixing Latin, CJK, and accented characters."""
    text = (
        "Hello World. \u00c0 bient\u00f4t! "
        "\u4f60\u597d\u4e16\u754c. "
        "More English text follows here to pad the sample."
    )
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


def test_utf16_be_mixed_scripts() -> None:
    """UTF-16-BE text mixing Latin, CJK, and accented characters."""
    text = (
        "Hello World. \u00c0 bient\u00f4t! "
        "\u4f60\u597d\u4e16\u754c. "
        "More English text follows here to pad the sample."
    )
    data = text.encode("UTF-16-BE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-be"


def test_utf16_le_mostly_ascii_with_some_non_ascii() -> None:
    """Predominantly ASCII with occasional non-ASCII in UTF-16-LE."""
    text = "This is mostly ASCII text with a few accented chars: r\u00e9sum\u00e9, na\u00efve, caf\u00e9."
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


# ---------------------------------------------------------------------------
# Return type is DetectionResult
# ---------------------------------------------------------------------------


def test_result_is_detection_result_instance() -> None:
    """Successful detection should return a proper DetectionResult."""
    text = "Hello, this is a test of the return type."
    data = text.encode("UTF-16-LE")
    result = detect_utf1632_patterns(data)
    assert isinstance(result, DetectionResult)
    assert result == DetectionResult(
        encoding="utf-16-le",
        confidence=DETERMINISTIC_CONFIDENCE,
        language=None,
    )


# ---------------------------------------------------------------------------
# UTF-32 with non-ASCII Unicode
# ---------------------------------------------------------------------------


def test_utf32_le_non_ascii_text() -> None:
    """UTF-32-LE with non-ASCII BMP characters should be detected.

    BMP characters in UTF-32 have the top two bytes as zero, so the
    null-byte pattern is still very strong.
    """
    text = "Caf\u00e9 cr\u00e8me \u00e0 la fran\u00e7aise avec des r\u00e9sum\u00e9s."
    data = text.encode("UTF-32-LE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-le"


def test_utf32_be_non_ascii_text() -> None:
    """UTF-32-BE with non-ASCII BMP characters should be detected."""
    text = "Caf\u00e9 cr\u00e8me \u00e0 la fran\u00e7aise avec des r\u00e9sum\u00e9s."
    data = text.encode("UTF-32-BE")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-32-be"


# ---------------------------------------------------------------------------
# Edge case: data with many null bytes but not valid text
# ---------------------------------------------------------------------------


def test_all_null_bytes_returns_none() -> None:
    """A buffer of all null bytes should not be detected as valid text.

    While the null-byte pattern might match, the decoded text (all U+0000
    control characters) fails the _looks_like_text check.
    """
    data = b"\x00" * 64
    result = detect_utf1632_patterns(data)
    assert result is None


def test_utf32_be_decode_error() -> None:
    """UTF-32-BE pattern check passes but decode fails on invalid code point."""
    # Mix valid BMP (U+0041='A') with invalid U+110000 so pattern check passes
    # but utf-32-be decode raises UnicodeDecodeError.
    valid = b"\x00\x00\x00\x41"  # U+0041 BE
    invalid = b"\x00\x11\x00\x00"  # U+110000 BE (above max)
    data = valid * 6 + invalid * 2
    result = detect_utf1632_patterns(data)
    # BE decode fails, LE pattern doesn't match → None
    assert result is None


def test_utf32_le_decode_error() -> None:
    """UTF-32-LE pattern check passes but decode fails on invalid code point."""
    valid = b"\x41\x00\x00\x00"  # U+0041 LE
    invalid = b"\x00\x00\x11\x00"  # U+110000 LE (above max)
    data = valid * 6 + invalid * 2
    result = detect_utf1632_patterns(data)
    # LE decode fails, BE pattern doesn't match → None
    assert result is None


def test_utf16_single_candidate_decode_error() -> None:
    """UTF-16-LE single candidate with unpaired surrogate triggers decode error."""
    # Build data with nulls only in odd positions (LE pattern) but an
    # unpaired high surrogate that causes UnicodeDecodeError on decode.
    good = b"H\x00e\x00l\x00l\x00o\x00"  # UTF-16-LE "Hello"
    bad = b"\x01\xd8"  # high surrogate D801 — even byte is non-null
    more = b" \x00w\x00o\x00r\x00l\x00d\x00"  # UTF-16-LE " world"
    data = good + bad + more
    # Only LE has enough nulls (single candidate), decode raises, returns None
    result = detect_utf1632_patterns(data)
    assert result is None


def test_utf16_both_candidates_low_quality() -> None:
    """Both UTF-16 endiannesses decode but produce garbage."""
    data = b"\x01\x00\x00\x01" * 20
    result = detect_utf1632_patterns(data)
    assert result is None


def test_looks_like_text_empty_string() -> None:
    """_looks_like_text with empty string should return False."""
    assert _looks_like_text("") is False


def test_text_quality_rejects_many_combining_marks() -> None:
    """Text with >20% combining marks should get quality -1.0."""
    # U+0300 (combining grave accent) is category Mn (Mark, nonspacing)
    text = "a\u0300" * 20  # 50% marks
    quality = _text_quality(text)
    assert quality == -1.0


# ---------------------------------------------------------------------------
# UTF-16 tie-breaking: both LE and BE candidates
# ---------------------------------------------------------------------------


def test_utf16_both_candidates_tiebreak() -> None:
    """When both LE and BE show null patterns, tie-breaking picks the correct one.

    To trigger the tie-breaking path, BOTH endiannesses need >= 3% null
    bytes in their respective positions.  Mixing ASCII chars (null in odd
    positions as LE) with U+0100-range chars (null in even positions as LE)
    puts nulls in both even AND odd byte positions.
    """
    # 'A' (U+0041) in LE = 0x41 0x00: even=non-null, odd=null
    # 'Ā' (U+0100) in LE = 0x00 0x01: even=null, odd=non-null
    # Mixing them produces nulls at >= 3% in both positions.
    text = "A\u0100" * 30
    data = text.encode("utf-16-le")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding in ("utf-16-le", "utf-16-be")
    assert result.confidence == DETERMINISTIC_CONFIDENCE


def test_utf16_tiebreak_one_side_decode_error() -> None:
    """When both candidates match but one raises UnicodeDecodeError, the other wins.

    We craft data with nulls in both even and odd positions (triggering both
    candidates) but include bytes that form an unpaired surrogate in BE,
    causing BE decode to fail while LE succeeds.
    """
    # Base: alternating A (0x41,0x00) and Ā (0x00,0x01) in LE → nulls in both positions
    base = b"\x41\x00\x00\x01" * 20
    # 0xD8,0x41 in BE = U+D841 (unpaired high surrogate → decode error)
    # 0xD8,0x41 in LE = U+41D8 (valid CJK character)
    surrogate_trap = b"\xd8\x41\x00\x01"
    data = base + surrogate_trap
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


# ---------------------------------------------------------------------------
# Direct _text_quality tests
# ---------------------------------------------------------------------------


def test_text_quality_with_spaces() -> None:
    """_text_quality should give a bonus for whitespace in text > 20 chars."""
    # Text with spaces and letters, long enough (> 20 chars) to trigger space bonus
    text = "Hello World this is a test of text quality scoring"
    quality = _text_quality(text)
    # Should have letter ratio + ascii bonus + space bonus (0.1)
    assert quality > 0.5


def test_text_quality_ascii_letters() -> None:
    """_text_quality with all ASCII letters gives high score."""
    text = "abcdefghijklmnopqrstuvwxyz"
    quality = _text_quality(text)
    # letters/n = 1.0, ascii_letters/n * 0.5 = 0.5, no space bonus (n > 20 but no spaces)
    assert quality >= 1.4


def test_text_quality_rejects_many_controls() -> None:
    """_text_quality should return -1.0 for text with >10% control chars."""
    # More than 10% control characters
    text = "ab\x01\x02\x03\x04\x05\x06\x07\x08"
    quality = _text_quality(text)
    assert quality == -1.0


def test_text_quality_no_letters() -> None:
    """_text_quality with digits and punctuation but no letters gives low score."""
    text = "12345!@#$%67890^&*()"
    quality = _text_quality(text)
    # No letters, so letter ratio is 0, ascii bonus is 0
    assert quality < 0.5


# ---------------------------------------------------------------------------
# Null-separator guard: sparse nulls in ASCII should NOT trigger UTF-16
# ---------------------------------------------------------------------------


def test_null_separated_ascii_not_utf16() -> None:
    """ASCII with null byte separators should not be detected as UTF-16.

    Regression test for chardet/chardet#346.
    """
    data = (
        b"master:README.md\x002\x00For support slack to #kodiak-support\n"
        b"master:support.txt\x001\x00For support slack to #kodiak-support\n"
    )
    result = detect_utf1632_patterns(data)
    assert result is None


def test_null_separated_paths_not_utf16() -> None:
    """Find -print0 style output should not be detected as UTF-16."""
    data = (
        b"/home/user/documents/report.txt\x00"
        b"/home/user/documents/notes.txt\x00"
        b"/home/user/downloads/image.png\x00"
        b"/home/user/music/song.mp3\x00"
    )
    result = detect_utf1632_patterns(data)
    assert result is None


@pytest.mark.parametrize("repeats", [1, 4])
@pytest.mark.parametrize(
    "name", ["caf\u00e9.mp3", "\u6771\u4eac.txt", "\u043e\u0442\u0447\u0451\u0442.pdf"]
)
def test_null_separated_paths_with_a_utf8_name(name: str, repeats: int) -> None:
    """One UTF-8 name in a ``find -print0`` list does not make it UTF-16.

    A short list matters as much as a long one: two bytes of an accented
    letter are over 2% of a list of four paths.
    """
    paths = (
        b"/home/user/documents/report.txt\x00"
        b"/home/user/downloads/image.png\x00"
        b"/home/user/music/song.mp3\x00"
    ) * repeats
    data = paths + f"/home/user/{name}\x00".encode()
    assert detect_utf1632_patterns(data) is None
    assert chardet.detect(data)["encoding"] == "utf-8"


def _table(rule: str, side: str) -> str:
    """Return a small table ruled with *rule* and *side*."""
    rows = [
        "Setting   Description of the setting and its default value",
        "timeout   Seconds to wait for a reply before giving up",
        "retries   How many times a failed request is sent again",
    ]
    line = rule * 60 + "\n"
    return line + line.join(f"{side} {row:<56} {side}\n" for row in rows) + line


@pytest.mark.parametrize("encoding", ["utf-16-be", "utf-16-le"])
@pytest.mark.parametrize(("rule", "side"), [("\u2500", "\u2502"), ("\u2501", "\u2503")])
def test_utf16_ruled_table_is_not_null_separated(
    rule: str, side: str, encoding: str
) -> None:
    """A table ruled with box-drawing characters stays UTF-16.

    U+2500 is the bytes 25 00, so such a table has few enough nulls for the
    null-separator guard to look at it, and hardly any non-ASCII bytes.
    """
    data = _table(rule, side).encode(encoding)
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == encoding


def test_real_utf16_be_still_detected() -> None:
    """Real UTF-16-BE text must still be detected after the guard is added."""
    text = "The quick brown fox jumps over the lazy dog."
    data = text.encode("utf-16-be")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-be"
    assert result.confidence == DETERMINISTIC_CONFIDENCE


def test_real_utf16_le_cjk_still_detected() -> None:
    """CJK UTF-16-LE must still be detected (low null fraction but non-ASCII non-null bytes)."""
    text = "This document: \u4f60\u597d\u4e16\u754c\uff0c\u6b22\u8fce\u6765\u5230\u8fd9\u91cc\u3002"
    data = text.encode("utf-16-le")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


@pytest.mark.parametrize(
    "data",
    [
        b"file1\x00file2\x00file3\x00" * 40,
        b"abc\x00def\x00ghi\x00" * 60,
        b"ab\x00cd\x00ef\x00gh\x00" * 60,
        b"a\x00bb\x00ccc\x00dddd\x00eeeee\x00ffffff\x00" * 30,
    ],
    ids=["five-char", "three-char", "two-char", "mixed-length"],
)
def test_short_null_separated_records_are_not_utf16(data: bytes) -> None:
    """Short records put a null in up to half the code units; still not UTF-16.

    Each of these read as UTF-16-LE at full confidence, with the letter
    pairs decoding to CJK ideographs and the language coming back as
    Chinese.  The nulls exceed the ASCII stage's tolerance, so the data
    now lands in the binary stage instead.
    """
    assert detect_utf1632_patterns(data) is None
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/octet-stream"


def test_single_character_records_are_utf16() -> None:
    """One-character records are byte-identical to UTF-16-LE and read as such."""
    data = b"a\x00b\x00c\x00d\x00e\x00f\x00" * 20
    assert data == ("abcdef" * 20).encode("utf-16-le")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


def test_utf16_ascii_with_an_out_of_phase_stretch_is_still_utf16() -> None:
    """A stray odd byte knocks a stretch out of phase; the text is still UTF-16.

    Mirrors a corpus file: ASCII UTF-16-BE with a line of percent signs
    that carries one byte too many, so 61 code units in the middle show
    their null on the other parity.  The dominant parity still holds
    about 87% of the units, well above the separator guard's cutoff.
    """
    head = ("The quick brown fox jumps over the lazy dog. " * 5).encode("utf-16-be")
    tail = ("Pack my box with five dozen liquor jugs. " * 5).encode("utf-16-be")
    data = head + b" " + ("%" * 60).encode("utf-16-be") + b"\x00" + tail
    assert data.decode("utf-16-be")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-be"
    assert chardet.detect(data)["encoding"] == "utf-16-be"


# ---------------------------------------------------------------------------
# Byte-order choice for pure-CJK text with no ASCII
# ---------------------------------------------------------------------------

# Pure Chinese with no ASCII or whitespace at all.  The only null bytes in
# its UTF-16 form come from the *low* byte of U+4E00 (一), which sit in
# the opposite parity position and used to make the swapped byte order the
# sole null-pattern candidate (returned at full confidence).
_PURE_CJK_TEXT = "我一直没有埋怨过一切时间观念都是相同的"


def test_utf16_be_pure_cjk_no_ascii_keeps_byte_order() -> None:
    """Pure CJK UTF-16-BE with no ASCII must not be detected as LE."""
    data = _PURE_CJK_TEXT.encode("utf-16-be")
    # Precondition for the trap: no nulls in the true (even) parity, some
    # nulls in the false (odd) parity from U+4E00 low bytes.
    assert not any(data[i] == 0 for i in range(0, len(data), 2))
    assert any(data[i] == 0 for i in range(1, len(data), 2))
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-be"
    assert result.confidence == DETERMINISTIC_CONFIDENCE


def test_utf16_le_pure_cjk_no_ascii_keeps_byte_order() -> None:
    """Pure CJK UTF-16-LE with no ASCII must not be detected as BE."""
    data = _PURE_CJK_TEXT.encode("utf-16-le")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"
    assert result.confidence == DETERMINISTIC_CONFIDENCE


# Text whose byte-swapped reading out-scores the right one on letter
# density.  Swapped, ASCII punctuation and digits land on CJK ideographs
# (``<`` is U+3C00, ``,`` is U+2C00) and count as letters, while the right
# reading counts them as punctuation; Thai's vowel and tone marks push its
# right reading over the combining-mark cap.  Khmer's zero-width word breaks
# and Hebrew's direction marks are format characters, which are not evidence
# of binary data.  All of them carry ASCII spaces, which only the right byte
# order reads as spaces.
_SWAP_PRONE_TEXTS = {
    "greek": "Γειά σου κόσμε, τι κάνεις σήμερα;",
    "markup": "<html>\n <head>\n  <title> ISO-8859-5 </title>\n </head>\n\n <body>",
    "thai": "อีกหนึ่งการเดินทางของผมในทริปนี้ กับการไปเยือนหมู่บ้านเล็กๆ ",
    "khmer": (
        "ខ្ញុំ\u200bទៅ\u200bផ្សារ ថ្មី\u200bទិញ\u200bត្រី និង\u200bបន្លែ "
        "ហើយ\u200bត្រឡប់\u200bមក\u200bផ្ទះ វិញ"
    ),
    "hebrew": "\u200fMac \u200fזה",
}


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
@pytest.mark.parametrize("name", list(_SWAP_PRONE_TEXTS))
def test_utf16_text_with_spaces_keeps_byte_order(encoding: str, name: str) -> None:
    """Text with ASCII whitespace is never reported byte-swapped.

    A swapped space reads as U+2000 EN QUAD and a swapped line feed as the
    unassigned U+0A00, so the reading with ASCII whitespace is the right
    one.  These texts used to come back in the opposite byte order, as
    Chinese and Korean mojibake, at deterministic confidence.
    """
    data = _SWAP_PRONE_TEXTS[name].encode(encoding)
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == encoding
    assert result.confidence == DETERMINISTIC_CONFIDENCE
    assert chardet.detect(data)["encoding"] == encoding


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
@pytest.mark.parametrize(
    "text",
    [
        '{"a":1,"b":[1,2,3],"c":{"d":"e"}}',
        "Καλημέρα,Γειάσου,Ευχαριστώ.",
        "=" * 60,
    ],
    ids=["json", "greek", "ruled line"],
)
def test_utf16_punctuation_without_spaces_keeps_byte_order(
    encoding: str, text: str
) -> None:
    """ASCII punctuation settles the byte order of text with no whitespace."""
    result = detect_utf1632_patterns(text.encode(encoding))
    assert result is not None
    assert result.encoding == encoding


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_utf16_cjk_that_swaps_to_ascii_keeps_byte_order(encoding: str) -> None:
    """U+7D00 and U+3000 swap to ``}`` and ``0``, which settle nothing."""
    text = "二十一世紀の日本\u3000新しい世紀の始まり\u3000一九九九年"
    result = detect_utf1632_patterns(text.encode(encoding))
    assert result is not None
    assert result.encoding == encoding


def test_utf16_whitespace_does_not_rescue_binary() -> None:
    """A little-endian 16-bit integer array stays binary.

    Its LE reading holds a tab, but it is mostly control characters; the
    whitespace rule must not let it skip the text-quality floor.
    """
    data = (
        b"\x06\x00T\x00\xe4\x00_7I\x00]\x00\x07\x00\x03\x00\x06\x00@\x00"
        b"\xe3\x00\x02K\x02\x00A\x00<\x00\xcb\x00@\x008?\x0e!?\x00X\x13O\x00"
        b"\t\x00\x00\x00\x08\x00/\x1f\x9a\x00"
    )
    assert detect_utf1632_patterns(data) is None
    assert chardet.detect(data)["encoding"] is None


def test_utf16_en_quad_does_not_flip_cjk_byte_order() -> None:
    """CJK text holding U+2000 EN QUAD keeps its byte order.

    Swapped, U+2000 reads as an ASCII space, so here only the wrong reading
    has ASCII whitespace; it is mostly unassigned characters and must not
    win.
    """
    text = "中文測試文字，這是一段沒有空白的文字\u2000然後繼續寫下去。"
    data = text.encode("utf-16-le")
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == "utf-16-le"


# ---------------------------------------------------------------------------
# Whole-window validity: the pattern stage samples only _SAMPLE_SIZE bytes
# ---------------------------------------------------------------------------


def test_detect_utf16_undecodable_past_sample_falls_through() -> None:
    """A UTF-16 pattern in the sample but a bad unit past it must not be returned.

    detect_utf1632_patterns inspects and decodes only the first _SAMPLE_SIZE
    bytes, so a window whose head looks like clean UTF-16-LE but carries a
    lone surrogate further on still matched the pattern.  detect() must not
    report an encoding the caller cannot decode over the window it examined.
    """
    head = ("The quick brown fox jumps over the lazy dog. " * 100).encode("utf-16-le")
    head = head[:_SAMPLE_SIZE]
    tail = b"\x00\xd8" * 50  # lone high surrogates, undecodable as UTF-16-LE
    data = head + tail

    # The sample alone still matches the pattern stage.
    assert detect_utf1632_patterns(data) is not None
    assert not decodes_without_error(data, "utf-16-le")

    # Nothing else decodes a lone surrogate, so the null-heavy bytes land
    # in the binary stage and the no-match answer comes back.
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/octet-stream"


def test_detect_utf16_decodable_window_still_detected() -> None:
    """A long, fully decodable UTF-16-LE window is still reported as UTF-16."""
    data = ("UTF-16 sample text. " * 400).encode("utf-16-le")
    assert len(data) > _SAMPLE_SIZE
    assert chardet.detect(data)["encoding"] == "utf-16-le"


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
@pytest.mark.parametrize("emoji", ["\U0001f600", "\U0001f44d"])
def test_utf16_surrogate_pair_cut_by_the_sample(encoding: str, emoji: str) -> None:
    """A surrogate pair cut at the end of the sample keeps the byte order.

    The stage decodes only the first _SAMPLE_SIZE bytes, and a caller's own
    prefix can end anywhere too.  When the cut fell inside a surrogate pair,
    the true byte order failed a strict decode, so U+1F600 text came back
    byte-swapped as Chinese and U+1F44D text came back as binary.
    """
    # Ten characters of padding put a high surrogate at the end of the sample.
    data = ("x" * 10 + f"Hello world {emoji} " * 400).encode(encoding)
    with pytest.raises(UnicodeDecodeError):
        data[:_SAMPLE_SIZE].decode(encoding)

    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == encoding
    assert chardet.detect(data)["encoding"] == encoding
    assert chardet.detect(data[:_SAMPLE_SIZE])["encoding"] == encoding


_ZERO_FILLED_HEADERS: dict[str, bytes] = {
    "pickle 4": pickle.dumps([1, 2, 3], protocol=4),
    "pickle 5": pickle.dumps([1, 2, 3], protocol=5),
    # A white image of 40 x 40 pixels, saved with Pillow.
    "PCX": (
        b"\x0a\x05\x01\x08\x00\x00\x00\x00\x27\x00\x27\x00\x64\x00\x64\x00"
        + b"\x00" * 24
        + b"\xff" * 24
        + b"\x00\x03\x28\x00\x01\x00\x28\x00\x28\x00"
        + b"\x00" * 54
        + b"\xe8\xff" * 120
    ),
}


@pytest.mark.parametrize("name", _ZERO_FILLED_HEADERS)
def test_zero_filled_header_is_not_utf16(name: str) -> None:
    """Two nulls in a row before the end are a binary field, not text."""
    data = _ZERO_FILLED_HEADERS[name]
    assert detect_utf1632_patterns(data) is None
    assert chardet.detect(data)["encoding"] is None


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_utf16_null_separated_strings_ending_in_two_nulls(encoding: str) -> None:
    """Nulls between strings and at the end, as in a Windows REG_MULTI_SZ."""
    data = (
        "ひらがなとカタカナの文章です。" * 3 + "\0" + "次の文章です。" * 3 + "\0\0"
    ).encode(encoding)
    result = detect_utf1632_patterns(data)
    assert result is not None
    assert result.encoding == encoding


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be", "utf-32-le"])
@pytest.mark.parametrize(
    "line",
    [
        "12:00:01 INFO Service started on port 8080\r\n",
        "Служба запущена на порту 8080\r\n",
        "ひらがなとカタカナの文章です。\r\n",
    ],
)
def test_gap_of_nulls_in_clean_text(line: str, encoding: str) -> None:
    """A log that lost a block in a crash is still text."""
    data = (line * 10 + "\0" * 30 + line * 10).encode(encoding)
    assert chardet.detect(data)["encoding"] == encoding


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_gap_of_nulls_near_control_characters_is_binary(encoding: str) -> None:
    """Compiled terminfo entries and firmware have gaps and control bytes."""
    line = "ひらがなとカタカナの文章です。"
    data = (line * 3 + "\0" * 4 + line + "\x02" + line).encode(encoding)
    assert detect_utf1632_patterns(data) is None


# Whole files and file starts that decode as UTF-16, each from the test data.
_SCATTERED_BINARIES: dict[str, bytes] = {
    "zlib": (
        b"x\x9c\x0bI-.QHQ\xcf\xccKI\xadH,\xc9\xcc\xcfSHIU\x08\xa9(\xe1\xca())"
        b"\xb0\xd2\xd7//\xd7K,HL\xceH\xd5\xcb/J\xe7\x02\x00\x95\x1c\x10\x9f"
    ),
    "JPEG XL": (
        b"\xff\n\x00\x10\x10T\xee\xad\xa2\x08\x08\x04\x01\x00(\x00K\x12\xc5\x82"
        b"\x85\x14\x17\x0cx>"
    ),
    "AAC": b"\xff\xf1P\x80\x03\xff\xfc\xde\x04\x00Lavc57.107.100\x00B \x08\xc1\x188",
    "DjVu": (
        b"AT&TFORM\x00\x00\x00MDJVMDIRM\x00\x00\x00A\x01\x00\x08\xff\xffn\xbf\x8a2"
        b"\xf6\xda\xeb\x04\x06\xc6u\xa5\x96\x03\x84\xd7Q*T\x18\xbb1\x94'\xb3JM\x07"
        b"\xd5g\x1a(Z\xd6B\xde\x89\x88\xb1\x16\x8b\x9d\xe6$/\xb3\xa6\x05\xb3\nk\x1f"
        b"\xc0G\xa9\xdb\xef\x1c\xbdZ"
    ),
}


@pytest.mark.parametrize("name", _SCATTERED_BINARIES)
def test_scattered_scripts_are_not_utf16(name: str) -> None:
    """Bytes that decode to letters from unrelated scripts are binary."""
    data = _SCATTERED_BINARIES[name]
    assert detect_utf1632_patterns(data) is None
    assert chardet.detect(data)["encoding"] is None


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
@pytest.mark.parametrize("separator", ["\n", ", ", " / ", "|", "\u3000"])
def test_list_in_many_scripts_is_utf16(separator: str, encoding: str) -> None:
    """A language menu changes script between words, not within them."""
    names = [
        "English",
        "Русский",
        "中文",
        "日本語",
        "العربية",
        "ไทย",
        "한국어",
        "Ελληνικά",
    ]
    data = separator.join(names).encode(encoding)
    assert chardet.detect(data)["encoding"] == encoding


@pytest.mark.parametrize(
    "text",
    [
        "한국어・தமிழ்・Việt",
        "မြန်မာ|فارسی|Русский",
        # Scripts that are written together
        "東京タワーへGO、カラオケBOXとTシャツ",
        "한국어와漢字와English를섞어쓴글",
    ],
)
@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_scattered_reading_loses_to_the_other_byte_order(
    text: str, encoding: str
) -> None:
    """The wrong byte order reads as scattered scripts, so it cannot win."""
    assert chardet.detect(text.encode(encoding))["encoding"] == encoding


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_few_unknown_characters_are_still_utf16(encoding: str) -> None:
    """Text can hold an icon-font character, but not many."""
    line = "Settings \ue713 and more text about them. "
    assert chardet.detect(line.encode(encoding))["encoding"] == encoding
    many = line * 4 + "\ue713" * 10
    assert detect_utf1632_patterns(many.encode(encoding)) is None


@pytest.mark.parametrize(
    "text",
    [
        "Café\u0e44\u0e17\u0e22",
        "R = \u0661\u0660Ω ",
        "電圧ΔV=5",
        "抵抗10\u2126です",  # the ohm sign, not a capital omega
        "平均μと分散σ2\n",
        "λ은 파장이다\n",
    ],
)
@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be"])
def test_short_text_that_runs_scripts_together_is_utf16(
    text: str, encoding: str
) -> None:
    """A name without a space, a unit, and the letters of a formula."""
    assert chardet.detect(text.encode(encoding))["encoding"] == encoding
