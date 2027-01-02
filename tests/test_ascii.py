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


@pytest.mark.parametrize(
    "data",
    [
        # SGR color sequences, as grep --color or a CI log emits them.
        b"\x1b[32mINFO\x1b[0m starting server on port 8080\n",
        b"\x1b[1;31mERROR\x1b[0m something failed in module foo\n",
        # Private-mode CSI (hide/show cursor) and an intermediate byte.
        b"\x1b[?25lhidden cursor\x1b[?25h plain text output\n",
        b"\x1b[1 qhello world plain text output here\n",
        # OSC hyperlink and window title, ended by BEL and by ST.
        b"see \x1b]8;;https://example.com\x07this link\x1b]8;;\x07 for details\n",
        b"\x1b]0;my terminal title\x1b\\hello world plain text\n",
        # DCS string sequence.
        b"\x1bPz$rgreeting\x1b\\hello world plain text output\n",
        # nF and Fe sequences: designate ASCII, reverse index.
        b"\x1b(Bhello world plain text output here\n",
        b"hello\x1bMworld plain text output here ok\n",
        # Sequences cut off by the end of the examined window.
        b"hello world plain text output here \x1b[3",
        b"hello world plain text \x1b]0;partial tit",
        b"hello world plain text output here \x1b",
        b"hello world plain text output here \x1b(",
        b"hello world plain text \x1b]0;title\x1b",
    ],
    ids=[
        "sgr",
        "sgr-bold",
        "private-mode",
        "csi-intermediate",
        "osc-hyperlink",
        "osc-title-st",
        "dcs",
        "designate-ascii",
        "reverse-index",
        "truncated-csi",
        "truncated-osc",
        "truncated-esc",
        "truncated-nf",
        "truncated-st",
    ],
)
def test_ascii_with_ansi_escape_sequences(data: bytes):
    """Colored terminal output is ASCII text at confidence 0.99."""
    assert detect_ascii(data) == DetectionResult("ascii", 0.99, None)


@pytest.mark.parametrize(
    "data",
    [
        # An ESC that starts no well-formed sequence.
        b"hello\x1b\x01world plain text output here\n",
        b"hello \x1b[\x01world plain text output here\n",
        b"hello \x1b]0;title\x01world plain text here\n",
        b"hello \x1b]0;title\x1bXworld plain text here\n",
        b"hello \x1b(\x01world plain text output here\n",
        # Sequences with no text around them carry no evidence.
        b"\x1b[31m\x1b[0m",
        # Other control bytes still disqualify the text.
        b"\x1b[31mred\x1b[0m \x01\x02\x03 plain text output\n",
        # The sparse-null tolerance is not loosened by sequences.
        b"\x1b[31mred\x1b[0m" + b"\x00" * 5,
    ],
    ids=[
        "stray-esc",
        "bad-csi-final",
        "osc-control",
        "osc-bad-st",
        "bad-nf-final",
        "only-sequences",
        "other-controls",
        "too-many-nulls",
    ],
)
def test_ascii_with_malformed_escape_sequences(data: bytes):
    """A stray ESC or other controls keep the data out of ASCII."""
    assert detect_ascii(data) is None


def test_undecodable_iso2022_text_is_not_ascii():
    """ESC $ starts a multi-byte character set, not a terminal sequence.

    The circled digits common in Japanese mail are vendor characters that
    Python's ISO-2022-JP codecs reject, so the escape stage gives no answer.
    """
    circled_one = b"\x1b$B\x2d\x21\x1b(B "
    data = (circled_one + "予算の確認\n".encode("iso2022_jp")) * 5
    assert detect_ascii(data) is None
    assert chardet.detect(data)["encoding"] is None


def test_detect_ansi_colored_log_end_to_end():
    """A colored log detects as ascii text, not as binary."""
    log = b"".join(
        b"\x1b[32mINFO\x1b[0m starting server on port 8080, "
        b"handling requests normally\n"
        for _ in range(20)
    )
    result = chardet.detect(log)
    assert result["encoding"] == "ascii"
    assert result["confidence"] == 0.99
    assert result["mime_type"] == "text/plain"


@pytest.mark.parametrize(
    "data",
    [
        # Bold and underlined, as ``man ls > ls.txt`` writes them on macOS
        b"N\x08NA\x08AM\x08ME\x08E\n     l\x08ls\x08s - list files\n",
        b"open the _\x08f_\x08i_\x08l_\x08e now\n",
        # A progress display that goes back over its own output
        b"Writing tables:  0/64\x08\x08\x08\x08\x0864/64\x08\x08\x08\x08\x08done \n",
        # Cut off by max_bytes
        b"N\x08NA\x08",
        # Together with an ANSI escape sequence
        b"\x1b[1mN\x08NA\x08A\x1b[0m\n",
    ],
)
def test_ascii_with_backspaces_between_text(data: bytes):
    assert detect_ascii(data) == DetectionResult("ascii", 0.99, None)


@pytest.mark.parametrize(
    "data",
    [
        b"\x08leading backspace",
        b"text\n\x08after a line break",
        b"text\x08\x01other control",
        b"\x08" * 20,
    ],
)
def test_ascii_with_other_backspaces(data: bytes):
    assert detect_ascii(data) is None


def test_detect_man_page_end_to_end():
    bold = "".join(f"{char}\b{char}" for char in "SYNOPSIS").encode()
    page = (bold + b"\n     ls [-l] [file ...]\n\n") * 20
    result = chardet.detect(page)
    assert result["encoding"] == "ascii"
    assert result["mime_type"] == "text/plain"


def test_trailing_ctrl_z_is_end_of_file():
    result = chardet.detect(b"Hello world, DOS text.\r\n\x1a")
    assert result["encoding"] == "ascii"


def test_trailing_ctrl_z_padding_is_end_of_file():
    result = chardet.detect(b"Hello world, DOS text.\r\n" + b"\x1a" * 40)
    assert result["encoding"] == "ascii"


def test_ctrl_z_in_the_middle_is_not_end_of_file():
    assert detect_ascii(b"Hello\x1aworld") is None


def test_only_ctrl_z_is_not_ascii():
    assert detect_ascii(b"\x1a\x1a") is None
