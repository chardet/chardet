from __future__ import annotations

import pytest

import chardet
from chardet.pipeline import DetectionResult
from chardet.pipeline.ascii import detect_ascii
from chardet.pipeline.magic import _TEXT_GATE_BYTES


def test_pure_ascii():
    result = detect_ascii(b"Hello, world! 123")
    assert result == DetectionResult("ascii", 1.0, None)


def test_ascii_with_common_whitespace():
    result = detect_ascii(b"Hello\n\tworld\r\n")
    assert result == DetectionResult("ascii", 1.0, None)


def test_high_byte_not_ascii():
    result = detect_ascii(b"Hello \x80 world")
    assert result is None


def test_utf8_multibyte_not_ascii():
    result = detect_ascii("Héllo".encode())
    assert result is None


def test_empty_input():
    result = detect_ascii(b"")
    assert result is None


def test_single_ascii_byte():
    result = detect_ascii(b"A")
    assert result == DetectionResult("ascii", 1.0, None)


def test_all_printable_ascii():
    data = bytes(range(0x20, 0x7F))
    result = detect_ascii(data)
    assert result == DetectionResult("ascii", 1.0, None)


def test_null_byte_not_ascii():
    # 2 nulls in 10 bytes = 20% → above threshold, not ASCII
    result = detect_ascii(b"Hello\x00\x00rld")
    assert result is None


def test_ascii_with_sparse_null_separators():
    """ASCII with null separators below 5% threshold → confidence 0.99."""
    data = (
        b"master:README.md\x002\x00For support slack to #kodiak-support\n"
        b"master:support.txt\x001\x00For support slack to #kodiak-support\n"
    )
    result = detect_ascii(data)
    assert result is not None
    assert result.encoding == "ascii"
    assert result.confidence == 0.99


def test_ascii_with_null_separated_paths():
    """Find -print0 style output → ASCII at 0.99."""
    data = (
        b"/home/user/documents/report.txt\x00"
        b"/home/user/documents/notes.txt\x00"
        b"/home/user/downloads/image.png\x00"
        b"/home/user/music/song.mp3\x00"
    )
    result = detect_ascii(data)
    assert result is not None
    assert result.encoding == "ascii"
    assert result.confidence == 0.99


def test_ascii_with_null_at_boundary():
    """Exactly 5% nulls (1 in 20 bytes) is at the threshold — still ASCII."""
    result = detect_ascii(b"abcdefghij\x00klmnopqrs")  # 1/20 = 5%
    assert result is not None
    assert result.encoding == "ascii"
    assert result.confidence == 0.99


def test_ascii_with_null_just_above_boundary():
    """Just above 5% nulls → not ASCII."""
    result = detect_ascii(b"abcdefghij\x00klmnopqr")  # 1/19 = 5.26%
    assert result is None


def test_ascii_with_high_null_fraction():
    """More than 5% null bytes → not ASCII."""
    # 5 nulls in 15 bytes = 33%
    data = b"ab\x00cd\x00ef\x00gh\x00ij\x00"
    result = detect_ascii(data)
    assert result is None


def test_ascii_with_nulls_and_high_bytes():
    """Nulls mixed with non-ASCII bytes → not ASCII."""
    data = b"Hello\x00\x80World"
    result = detect_ascii(data)
    assert result is None


def test_pure_ascii_still_confidence_1():
    """Pure ASCII without nulls still returns confidence 1.0."""
    result = detect_ascii(b"Hello, world!")
    assert result == DetectionResult("ascii", 1.0, None)


@pytest.mark.parametrize(
    "data",
    [
        b"Page 1\n\x0c\nPage 2\n",
        b"Line 1\x0bLine 2\n",
        b"Tab\tLF\nVT\x0bFF\x0cCR\rSpace ",
    ],
    ids=["form-feed", "vertical-tab", "all-c0-whitespace"],
)
def test_ascii_with_form_feed_and_vertical_tab(data: bytes):
    """Form feed (0x0C) and vertical tab (0x0B) are ASCII text whitespace."""
    assert detect_ascii(data) == DetectionResult("ascii", 1.0, None)


def test_detect_ascii_with_form_feed_end_to_end():
    """Real ASCII documents with page breaks (e.g. IETF RFCs) detect as ascii."""
    rfc = (
        b"Network Working Group\n"
        b"Request for Comments: 2152\n\n"
        b"   This document defines a transformation format of Unicode.\n\n"
        b"[Page 1]\n\x0c\n"
        b"RFC 2152                         UTF-7\n\n"
        b"   The base64 alphabet is used for shifted sequences.\n"
    )
    result = chardet.detect(rfc)
    assert result["encoding"] == "ascii"
    assert result["confidence"] == 1.0
    assert result["mime_type"] == "text/plain"
    assert chardet.detect(rfc, include_encodings=["ascii"])["encoding"] == "ascii"

    detector = chardet.UniversalDetector()
    detector.feed(rfc)
    assert detector.close() == result


def test_ascii_with_form_feed_and_sparse_nulls():
    """Form feed combines with sparse null tolerance and still rejects binary controls."""
    sparse = b"page1\x0c\x00" + b"a" * 30
    assert detect_ascii(sparse) == DetectionResult("ascii", 0.99, None)
    too_many_nulls = b"page1\x0c" + b"\x00" * 5
    assert detect_ascii(too_many_nulls) is None
    with_control = b"page1\x0c\x01page2"
    assert detect_ascii(with_control) is None


def test_ascii_form_feed_preserves_magic_gate_and_utf16_guard():
    """Form feed past the 64-byte magic gate detects as ascii; UTF-16 stays UTF-16."""
    text_past_gate = b"MZ is a postcode area.".ljust(_TEXT_GATE_BYTES) + b"\x0c\n"
    assert chardet.detect(text_past_gate)["encoding"] == "ascii"

    # Telugu UTF-16-BE has high byte 0x0C and ASCII low bytes; keep it out of
    # the null-separator ASCII guard in utf1632.
    telugu_utf16be = "తెలుగు భాష పరీక్ష వాక్యం ఇది".encode("utf-16-be")
    assert b"\x0c" in telugu_utf16be
    assert chardet.detect(telugu_utf16be)["encoding"] == "utf-16-be"


def test_ascii_form_feed_still_honors_markup_declaration():
    """Explicit charset declarations still take precedence over ASCII with form feed."""
    html = b'<meta charset="iso-8859-1"><p>Page 1\x0cPage 2</p>'
    result = chardet.detect(html)
    assert result["encoding"] == "ISO-8859-1"
    assert result["mime_type"] == "text/html"
