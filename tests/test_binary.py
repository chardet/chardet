# tests/test_binary.py
from __future__ import annotations

import pytest

from chardet.pipeline.binary import is_binary


def test_empty_input_is_not_binary():
    assert is_binary(b"") is False


def test_plain_ascii_is_not_binary():
    assert is_binary(b"Hello, world!") is False


def test_text_with_newlines_tabs_is_not_binary():
    assert is_binary(b"Hello\n\tworld\r\n") is False


def test_all_null_bytes_is_binary():
    assert is_binary(b"\x00" * 100) is True


def test_high_null_concentration_is_binary():
    # >1% null bytes
    data = b"Hello" + b"\x00" * 10 + b"world" * 10
    assert is_binary(data) is True


def test_single_null_in_large_text_is_not_binary():
    # <1% null bytes
    data = b"a" * 500 + b"\x00" + b"b" * 500
    assert is_binary(data) is False


def test_control_characters_indicate_binary():
    # Bytes 0x01-0x08, 0x0E-0x1F (excluding \t=0x09, \n=0x0A, \r=0x0D)
    data = b"\x01\x02\x03\x04\x05\x06\x07\x08" * 20
    assert is_binary(data) is True


def test_few_control_chars_in_large_text_is_not_binary():
    data = b"Normal text " * 100 + b"\x01"
    assert is_binary(data) is False


def test_jpeg_header_is_binary():
    jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 50 + bytes(range(256))
    assert is_binary(jpeg) is True


def test_utf8_text_is_not_binary():
    assert is_binary("Héllo wörld".encode()) is False


def test_max_bytes_respected():
    # Binary content after max_bytes should be ignored
    text = b"clean text " * 100
    binary_tail = b"\x00" * 1000
    assert is_binary(text + binary_tail, max_bytes=len(text)) is False


def test_exactly_at_threshold_is_not_binary():
    # 1 binary byte in 100 = exactly 1%, which is NOT > 0.01
    data = b"a" * 99 + b"\x01"
    assert is_binary(data) is False


def test_just_above_threshold_is_binary():
    # 2 binary bytes in 100 = 2% > 0.01
    data = b"a" * 98 + b"\x01\x02"
    assert is_binary(data) is True


def test_ebcdic_all_padding_is_not_binary():
    """EBCDIC data that is nothing but space padding and tabs is text.

    Every byte is either the EBCDIC space (0x40) or HT (0x05), so the
    non-space denominator of the high-byte check is zero.
    """
    data = b"\x40" * 97 + b"\x05" * 3
    assert is_binary(data) is False


def test_ebcdic_whitespace_without_high_bytes_is_binary():
    """EBCDIC-style whitespace in low-byte data is a binary indicator.

    The NL bytes push the count over the threshold, but the data has almost
    no high bytes, so it cannot be EBCDIC text.
    """
    data = b"ABC" * 30 + b"\x15" * 3 + b"\x40" * 10
    assert is_binary(data) is True


def test_ebcdic_high_bytes_without_word_separators_is_binary():
    """High-byte data framed with EBCDIC newlines but no spaces is binary.

    A binary payload can pass the high-byte check, but text separates
    words: with almost no 0x40/0x05 separators it is classified binary.
    """
    data = b"\x81" * 97 + b"\x15" * 2 + b"\x05"
    assert is_binary(data) is True


def test_ebcdic_text_shape_is_not_binary():
    """High-byte data with EBCDIC spaces and newlines is EBCDIC text."""
    data = b"\x81" * 90 + b"\x40" * 8 + b"\x15" * 2
    assert is_binary(data) is False


def test_ansi_colored_legacy_text_is_not_binary():
    """ESC bytes inside ANSI sequences do not make legacy text binary."""
    data = "\x1b[32mcafé résumé naïve señor\x1b[0m plain words here ok\n".encode(
        "cp1252"
    )
    assert is_binary(data) is False


def test_ansi_sequences_do_not_excuse_other_controls():
    """Control bytes outside ANSI sequences still indicate binary."""
    data = b"\x1b[31mred\x1b[0m " + b"\x01\x02\x03" * 10 + b" plain text\n"
    assert is_binary(data) is True


def test_stray_esc_is_not_excused():
    """An ESC that starts no sequence counts as a binary indicator."""
    data = b"hello\x1b\x01world " * 10
    assert is_binary(data) is True


@pytest.mark.parametrize("encoding", ["windows-1252", "euc-jp"])
def test_overstruck_legacy_text_is_not_binary(encoding: str):
    """Backspaces between text characters do not make legacy text binary."""
    char, width = {"windows-1252": ("Ü", 1), "euc-jp": ("名", 2)}[encoding]
    bold = char.encode(encoding) + b"\x08" * width + char.encode(encoding)
    assert not is_binary((bold + b" text\n") * 20)


def test_backspaces_do_not_excuse_other_controls():
    """Other control bytes still indicate binary, and so does a stray BS."""
    assert is_binary(b"N\x08N\x01\x02 text " * 20)
    assert is_binary(b"\x01\x08\x01 text text " * 20)


def test_trailing_ctrl_z_is_not_binary():
    assert not is_binary(b"Hello world, DOS text.\r\n\x1a")


def test_ctrl_z_only_is_binary():
    assert is_binary(b"\x1a" * 8)
