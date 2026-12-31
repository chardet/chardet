# tests/test_internal_utils.py
"""Tests for the internal shared utilities in ``chardet._utils``."""

from __future__ import annotations

from chardet._utils import (
    _DECODE_CHUNK_SIZE,
    count_deleted,
    dangling_tail_with_ascii_prefix,
    decodes_completely,
    decodes_without_error,
    scoring_window,
)


def test_scoring_window_is_the_start():
    """Data that is short, or not ASCII at the start, is read from the start."""
    assert scoring_window(b"a\xe9" * 40, 100) == b"a\xe9" * 40
    assert scoring_window(b"\xe9" + b"a" * 200, 100) == b"\xe9" + b"a" * 99
    assert scoring_window(b"a" * 100 + b"b" * 100, 100) == b"a" * 100


def test_scoring_window_needs_varied_late_text():
    """The window moves for eight different non-ASCII bytes, not for many equal ones."""
    start = b"a" * 100
    seven = bytes(range(0xE0, 0xE7))
    assert scoring_window(start + seven * 9, 100) == start
    assert scoring_window(start + seven + b"\xe7", 100) == seven + b"\xe7"


def test_scoring_window_shortens_long_ascii_runs():
    """Runs of up to 64 ASCII bytes stay whole; longer ones keep their ends."""
    text = bytes(range(0xE0, 0xE8))
    run = bytes(range(65))
    late = text + run[:64] + text + run + text
    expected = text + run[:64] + text + run[:32] + run[33:] + text
    assert scoring_window(b"a" * 500 + late, 500) == expected
    assert scoring_window(b"a" * 100 + late, 100) == expected[:100]


def test_decodes_without_error_unknown_codec_is_false():
    assert decodes_without_error(b"hello", "not-a-codec") is False


def test_decodes_completely_unknown_codec_is_false():
    assert decodes_completely(b"hello", "not-a-codec") is False


def test_dangling_tail_unknown_codec_is_false():
    assert dangling_tail_with_ascii_prefix(b"hello", "not-a-codec") is False


def test_dangling_tail_invalid_bytes_is_false():
    """Genuine corruption before the tail is an error, not a deferred tail."""
    assert dangling_tail_with_ascii_prefix(b"\xff", "utf-8") is False


def test_count_deleted_chunked_matches_whole_pass():
    """Counting through bounded chunks must equal the one-shot count.

    Deletion is per-byte and carries no state across the chunk split, so a
    window larger than the chunk size counts identically.
    """
    data = b"a\x00" * (_DECODE_CHUNK_SIZE // 2 + 17)
    assert len(data) > _DECODE_CHUNK_SIZE
    assert count_deleted(data, b"\x00") == data.count(0)


def test_decodes_without_error_chunked_sequence_straddles_chunk_edge():
    """A multi-byte sequence crossing the chunk boundary decodes cleanly.

    The incremental decoder carries its state across chunks, so the split
    must be invisible even when it lands mid-character.
    """
    data = b"a" * (_DECODE_CHUNK_SIZE - 1) + "é".encode() + b"tail"
    assert len(data) > _DECODE_CHUNK_SIZE
    assert decodes_without_error(data, "utf-8") is True


def test_decodes_without_error_rejects_utf8_surrogate_prefixes():
    """ED A0..ED BF can never complete to valid UTF-8 on any interpreter."""
    for encoding in ("utf-8", "utf-8-sig"):
        prefix = b"\xef\xbb\xbfhello " if encoding == "utf-8-sig" else b"hello "
        for tail in (b"\xed\xa0", b"\xed\xbf"):
            assert decodes_without_error(prefix + tail, encoding) is False
        assert decodes_without_error(prefix + b"\xed\x9f", encoding) is True


def test_dangling_tail_rejects_utf8_surrogate_prefixes():
    """Surrogate prefixes are invalid UTF-8, not a valid dangling tail."""
    for tail in (b"\xed\xa0", b"\xed\xbf"):
        assert dangling_tail_with_ascii_prefix(b"hello " + tail, "utf-8") is False
    assert dangling_tail_with_ascii_prefix(b"hello \xed\x9f", "utf-8") is True
