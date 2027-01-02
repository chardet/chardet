# tests/test_escape.py
"""Tests for escape-sequence-based encoding detection."""

from __future__ import annotations

import base64
import time

import pytest

from chardet import detect
from chardet._unicode_scripts import SCRIPTS
from chardet.pipeline.escape import (
    _RECOMMENDED_SCRIPTS,
    _has_valid_hz_regions,
    _has_valid_utf7_sequences,
    _is_email_subaddress,
    _is_embedded_in_base64,
    _is_valid_utf7_b64,
    _plausible_lone_unit,
    _source_map_mappings_end,
    detect_escape_encoding,
)


def test_iso_2022_jp_esc_dollar_b() -> None:
    data = b"Hello \x1b$B$3$s$K$A$O\x1b(B World"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2"
    assert result.confidence == 0.95


def test_iso_2022_jp_esc_dollar_at() -> None:
    data = b"Hello \x1b$@$3$s$K$A$O\x1b(B World"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2"


def test_iso_2022_kr() -> None:
    data = b"\x1b$)C\x0e\x21\x21\x0f"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_kr"
    assert result.confidence == 0.95


def test_hz_gb_2312() -> None:
    data = b"Hello ~{CEDE~} World"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "hz"
    assert result.confidence == 0.95


def test_hz_gb_2312_needs_both_markers() -> None:
    # Only shift-in without shift-out should not match
    data = b"Hello ~{CEDE World"
    result = detect_escape_encoding(data)
    assert result is None


def test_hz_gb_2312_rejects_english_with_tildes() -> None:
    # English text containing ~{ and ~} must NOT be detected as HZ-GB-2312
    data = b"The formula ~{x + y~} is simple."
    result = detect_escape_encoding(data)
    assert result is None


def test_hz_gb_2312_rejects_odd_length_region() -> None:
    # Odd-length region between markers is not valid GB2312 pairs
    data = b"~{ABC~}"
    result = detect_escape_encoding(data)
    assert result is None


def test_hz_gb_2312_rejects_empty_region() -> None:
    data = b"~{~}"
    result = detect_escape_encoding(data)
    assert result is None


def test_hz_gb_2312_rejects_bytes_outside_range() -> None:
    # Bytes outside 0x21-0x7E (e.g., space 0x20) are not valid GB2312
    data = b"~{ a ~}"
    result = detect_escape_encoding(data)
    assert result is None


def test_plain_ascii_returns_none() -> None:
    data = b"Hello World"
    result = detect_escape_encoding(data)
    assert result is None


def test_random_bytes_returns_none() -> None:
    data = bytes(range(256))
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_basic() -> None:
    # "Hello, 世界" encoded as UTF-7
    data = "Hello, 世界".encode("utf-7")
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "utf-7"
    assert result.confidence == 0.95


def test_utf7_shifted_sequence() -> None:
    # UTF-7 with explicit +<Base64>- regions
    data = b"Hello +AGkAbgB0AGUAbgBzAGU-"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "utf-7"


def test_utf7_literal_plus() -> None:
    # +- is the UTF-7 escape for literal '+', not a shifted sequence
    data = b"2+- 2 = 4"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_plain_ascii_with_plus() -> None:
    # A stray + in ASCII text should not trigger UTF-7 detection
    data = b"C++ is a programming language"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_empty_shift() -> None:
    # +- followed by nothing is just a literal plus, not UTF-7
    data = b"price: 10+- tax"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_url_with_plus() -> None:
    data = b"https://www.google.com/search?q=hello+ABC-DEF"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_short_base64_in_text() -> None:
    data = b"x+ABC-y"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_mime_boundary() -> None:
    data = b"--boundary+ABCdef123-end"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_cpp_version() -> None:
    """C++20, C++11, etc. should not trigger UTF-7 (Guard A)."""
    data = b"#include <ranges>  // C++20 feature\nint main() { return 0; }\n"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_pem_base64() -> None:
    """PEM certificate base64 blobs should not trigger UTF-7 (Guard B)."""
    data = (
        b"-----BEGIN CERTIFICATE-----\n"
        b"MIICpDCCAYwCCQDU+pQ4pHgSpDANBgkqhkiG9w0BAQsFADAUMRIwEAYDVQQDDAls\n"
        b"b2NhbGhvc3QwHhcNMjMwNTI5MTI0ODQ3WhcNMjQwNTI4MTI0ODQ3WjAUMRIwEAYD\n"
        b"VQQDDAlsb2NhbGhvc3QwggEiMA0GCSqGSIb3DQEBAQUAA4IBDwAwggEKAoIBAQC+\n"
        b"7e1RRz+BI/kHMBbOz+FN5bEwMmJ2KKQGXN+yTDaj8bKRMqgJ7MJifi3eFmFnqYg\n"
        b"-----END CERTIFICATE-----\n"
    )
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_multi_paragraph_document() -> None:
    """A longer UTF-7 document with multiple shifted sequences must still be detected."""
    parts = [
        "From: sender@example.com\r\n",
        "Subject: Meeting notes\r\n",
        "\r\n",
        "Meeting at 3pm.\r\n",
        "Topic: 日本語テスト.\r\n",
        "Attendees: Müller, René, 田中.\r\n",
        "\r\n",
        "Please review the 資料 before Thursday.\r\n",
        "Best regards,\r\n",
        "André\r\n",
    ]
    data = "".join(parts).encode("utf-7")
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "utf-7"


def test_utf7_mixed_ascii_and_shifted() -> None:
    """UTF-7 with interspersed ASCII and shifted blocks must be detected."""
    # Multiple short non-ASCII words spread across ASCII text
    text = "Price: 100€, shipping to München, estimated 3-5 days. Sincerely, José."
    data = text.encode("utf-7")
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "utf-7"


def test_utf7_consecutive_shifted_sequences() -> None:
    """Back-to-back shifted sequences (common in CJK text) must be detected."""
    text = "これはテストです"  # All non-ASCII
    data = text.encode("utf-7")
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "utf-7"


def test_iso2022_jp_base_returns_jp2() -> None:
    """Base ISO-2022-JP escape codes should default to iso2022-jp-2 (broadest)."""
    data = b"Hello \x1b$B$3$s$K$A$O\x1b(B World"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2"


def test_iso2022_jp_2004_codes() -> None:
    """JIS X 0213 escape codes should return iso2022-jp-2004."""
    # ESC $ ( Q designates JIS X 0213:2004 plane 1
    data = b"\x1b$B$3$s\x1b(B\x1b$(Q\x21\x21\x1b(B"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2004"


def test_iso2022_jp_2004_esc_dollar_paren_q() -> None:
    """ESC$(Q designates JIS X 0213:2000 plane 1 -> ISO-2022-JP-2004."""
    data = b"\x1b$B$3$s\x1b(B\x1b$(Q\x21\x21\x1b(B"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2004"


def test_iso2022_jp_ext_codes() -> None:
    """Half-width katakana SI/SO should return iso2022-jp-ext."""
    # ESC $ B for JIS X 0208, then SO (0x0E) / SI (0x0F) around 7-bit
    # half-width katakana (ISO-2022 streams are 7-bit)
    data = b"\x1b$B$3$s\x1b(B\x0e\x31\x32\x0f"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_ext"


def test_iso2022_jp_ext_esc_kana() -> None:
    """ESC(I (JIS X 0201 Kana designation) should trigger JP-EXT even without SI/SO."""
    data = b"\x1b$B$3$s\x1b(B\x1b(I\x31\x32\x1b(B"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_ext"


def test_iso2022_jp_ext_esc_kana_only() -> None:
    """ESC(I alone (no base sequences, no SI/SO) should detect JP-EXT."""
    data = b"\x1b(I\x31\x32\x1b(B"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_ext"


def test_iso2022_jp_jis_x_0212_entry() -> None:
    """ESC$(D (JIS X 0212-1990) alone should enter the JP branch -> JP-2."""
    data = b"\x1b$(D\x30\x21\x1b(B"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2"


@pytest.mark.parametrize(
    ("data", "expected", "language"),
    [
        ("测试".encode("iso2022_jp_2"), "测试", "zh"),  # ESC $ ( A (GB 2312)
        (b"\x1b$A2bJT\x1b(B", "测试", "zh"),  # ESC $ A (GB 2312)
        (
            "한국어 한글 테스트".encode("iso2022_jp_2"),
            "한국어 한글 테스트",
            "ko",
        ),  # ESC $ ( C (KS X 1001)
        ("测试 한글".encode("iso2022_jp_2"), "测试 한글", "ja"),  # both
        (b"caf\x1b.A\x1bNi", "café", "ja"),  # ESC . A + SS2 (ISO-8859-1)
        (b"\x1b.F\x1bNa\x1bNb\x1bNc", "αβγ", "ja"),  # ESC . F + SS2 (ISO-8859-7)
    ],
)
def test_iso2022_jp_2_rfc1554_designations(
    data: bytes, expected: str, language: str
) -> None:
    """RFC 1554 extensions unique to ISO-2022-JP-2 must be detected as iso2022_jp_2."""
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2"
    assert result.language == language
    detected = detect(data)
    assert detected["encoding"] == "iso2022_jp_2"
    assert data.decode(detected["encoding"]) == expected


@pytest.mark.parametrize(
    "data",
    [
        b"log: \x1b.A is the escape",
        b"log: \x1b.F is the escape",
        b"log: \x1bN is the escape",
    ],
)
def test_iso2022_jp_2_g2_designation_needs_ss2(data: bytes) -> None:
    """A G2 designation without SS2 (ESC N), or SS2 alone, is not ISO-2022-JP-2."""
    assert detect_escape_encoding(data) is None


def test_iso2022_kr_header_beats_jp_2_designation() -> None:
    """A KR stream that also holds ESC $ ( C stays ISO-2022-KR.

    Before Python 3.15.3, ``iso2022_jp_2`` decodes the same bytes without an
    error, but passes the KR shifts through and returns the Korean as ASCII
    letters.  Later codecs reject the mix, so there is nothing to detect.
    """
    text = "안녕하세요 한국어 문서입니다."
    data = text.encode("iso2022_kr") + b"\r\n\x1b$(C0!\x1b(B\r\n"
    try:
        data.decode("iso2022_kr")
    except UnicodeDecodeError:
        pytest.skip("this Python's iso2022_kr codec rejects ESC $ ( C")
    result = detect(data)
    assert result["encoding"] == "ISO-2022-KR"
    assert result["language"] == "ko"
    assert text in data.decode(result["encoding"])


@pytest.mark.parametrize("designation", [b"\x1b$A", b"\x1b$B"])
def test_iso2022_designation_in_utf8_terminal_log(designation: bytes) -> None:
    """ISO-2022 is 7-bit, so UTF-8 text with a color code is not ISO-2022."""
    data = "\x1b[32mcafé\x1b[0m sets ".encode() + designation + b" here"
    assert data.decode("iso2022_jp_2")  # the codec alone would accept it
    assert detect_escape_encoding(data) is None
    assert detect(data)["encoding"] == "utf-8"


def test_iso2022_jp_2004_without_base() -> None:
    """JIS X 0213 escape alone (no ESC$B/ESC$@/ESC(J) should detect JP-2004."""
    data = b"\x1b$(Q\x21\x21\x1b(B"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "iso2022_jp_2004"


def test_hz_close_marker_before_open_marker() -> None:
    """A ~} before the first ~{ does not stop the region scan.

    The region validator still finds the GB region after the stray marker.
    The stage itself answers ``None``, since HZ cannot decode a ``~}`` in
    ASCII mode and the answer has to decode the window; with the stray
    tilde escaped as ``~~`` the same text is HZ.
    """
    data = b"prefix ~} text ~{CEDE~}"
    assert _has_valid_hz_regions(data, len(data), len(data))
    assert detect_escape_encoding(data) is None
    result = detect_escape_encoding(b"prefix ~~ text ~{CEDE~}")
    assert result is not None
    assert result.encoding == "hz"


def test_hz_only_close_before_open() -> None:
    """Data where ~} only appears before ~{ — no valid HZ region."""
    data = b"~} some text ~{ invalid"
    result = detect_escape_encoding(data)
    assert result is None


@pytest.mark.parametrize(
    "data",
    [
        b"~~{a~~}",
        b"See ~~{key~~} for details.",
        b"~~~~{a~~~~}",
        b"~{~}~~{a~~}",
    ],
)
def test_hz_escaped_tilde_before_brace_is_not_a_shift(data: bytes) -> None:
    """An even tilde run before ``{`` is escaped literal tildes, not a GB shift."""
    assert not _has_valid_hz_regions(data, len(data), len(data))
    assert detect_escape_encoding(data) is None
    assert detect(data)["encoding"] == "ascii"


@pytest.mark.parametrize(
    "text",
    [
        "~{ hello 你好世界",
        "~{a你好",
        "~~{a你好",
        "~你好世界",
        "~~你好世界",
        "〓",
    ],
)
def test_hz_escaped_tildes_beside_gb_regions(text: str) -> None:
    """Escaped tildes in ASCII mode must not mask or break real GB regions."""
    data = text.encode("hz")
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "hz"
    detected = detect(data)
    assert detected["encoding"] == "HZ-GB-2312"
    assert data.decode(detected["encoding"]) == text


def test_utf7_short_base64_rejected() -> None:
    """UTF-7 shifted sequence with fewer than 3 base64 chars is rejected."""
    data = b"text +AB- more text"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_b64_rejects_lone_low_surrogate() -> None:
    """A low surrogate (0xDC00) without a preceding high surrogate is invalid."""
    # 0xDC00 in UTF-16BE = DC 00, base64 = "3AA"
    assert not _is_valid_utf7_b64(b"3AA")


def test_utf7_b64_rejects_consecutive_high_surrogates() -> None:
    """Two back-to-back high surrogates are invalid UTF-16BE."""
    # 0xD800 0xD801 encoded as UTF-7 base64
    assert not _is_valid_utf7_b64(b"2ADYAQ")


def test_utf7_b64_rejects_high_surrogate_without_low() -> None:
    """A high surrogate followed by a non-surrogate is invalid UTF-16BE."""
    # 0xD800 0x4F60 encoded as UTF-7 base64
    assert not _is_valid_utf7_b64(b"2ABPYA")


def test_utf7_b64_rejects_trailing_high_surrogate() -> None:
    """A high surrogate at the end of the sequence with no low surrogate."""
    # 0xD800 alone encoded as UTF-7 base64
    assert not _is_valid_utf7_b64(b"2AA")


def test_utf7_b64_accepts_valid_surrogate_pair() -> None:
    """A valid surrogate pair (U+10000 = 0xD800 0xDC00) must be accepted."""
    # 0xD800 0xDC00 encoded as UTF-7 base64
    assert _is_valid_utf7_b64(b"2ADcAA")


def test_utf7_rejects_increment_operator() -> None:
    """++row in C code must not trigger UTF-7 detection (regression #332).

    The ``++`` prefix causes Guard A to skip the first ``+``, but the second
    ``+`` starts a new candidate sequence with ``row`` as Base64.  ``row``
    (3 chars) decodes to the valid code point U+AE8C, which previously
    caused a false positive.
    """
    data = b"int f() {\n  int row = 0;\n  ++row;\n}"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_triple_plus_variable() -> None:
    """+++i should not trigger UTF-7 — all consecutive pluses must be skipped."""
    data = b"for (int i = 0; i < n; +++i) {}"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_double_plus_at_end() -> None:
    """++ at end of data should not cause issues (Guard A boundary)."""
    data = b"I love C++"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_all_lowercase_base64() -> None:
    """All-lowercase base64 blocks like +foo are variable names, not UTF-7.

    UTF-7 encodes UTF-16BE, so real base64 blocks almost always contain
    uppercase letters or digits.
    """
    data = b"hello +foo world"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_sha1_git_hash() -> None:
    """SHA-1 git hash after '+' must not be detected as UTF-7 (regression #323).

    pip-tools and similar tools emit requirements lines where a VCS pin
    starts with '+', followed by a 40-character lowercase hex SHA-1 digest.
    These look superficially like a UTF-7 shifted sequence because every hex
    character is in the Base64 alphabet and 40 chars x 6 bits = 240 bits,
    which is a multiple of 16 (no padding bits to reject).  However, the
    decoded UTF-16BE contains a lone low surrogate (0xDDC6), which is invalid
    UTF-16 and proves the sequence is not real UTF-7.
    """
    data = b"+4bafdea31b1a83b6eff5dac6cedcff073cb984f6"
    result = detect_escape_encoding(data)
    assert result is None


def test_utf7_rejects_hex_hash_in_requirements_file() -> None:
    """A pure-ASCII requirements file with git VCS pins must not be UTF-7.

    Two formats are tested:
    - ``+sha1hash`` at the start of a line (the format that triggered #323)
    - ``git+https://...@sha1hash`` (common pip/uv format, also must not regress)
    """
    data = (
        b"requests==2.31.0\n"
        b"numpy==1.24.0\n"
        # Line-leading '+hash' — this is the format that triggered the bug
        b"+4bafdea31b1a83b6eff5dac6cedcff073cb984f6\n"
        # Full VCS URL form — the '+' in 'git+https' is terminated early by ':'
        b"mypackage @ git+https://github.com/org/repo@"
        b"4bafdea31b1a83b6eff5dac6cedcff073cb984f6\n"
    )
    result = detect(data)
    assert result["encoding"] != "UTF-7"


def test_embedded_base64_guard_boundary() -> None:
    """The guard fires at four preceding base64 characters, not three."""
    assert not _is_embedded_in_base64(b"abc+rest", 3)
    assert _is_embedded_in_base64(b"abcd+rest", 4)
    # Newlines are skipped rather than ending the walk, so a line-wrapped
    # run still counts.
    assert _is_embedded_in_base64(b"ab\ncd\n+rest", 6)
    # A non-base64, non-newline byte ends the walk.
    assert not _is_embedded_in_base64(b"ab cd+rest", 5)


def test_utf7_validator_is_linear_in_base64_blobs() -> None:
    """Line-wrapped base64 must not drive the '+' scan quadratic.

    ``_is_embedded_in_base64`` skips newlines, so without an early exit at
    the fourth character every '+' in a PEM-shaped blob rescans everything
    before it.  At 128 KiB that cost 5.4s and grew as the square; the
    bound below is ~1000x the fixed cost and still catches a relapse.
    """
    unit = b"+abc123def456ghi789jkl012mno345pqr678stu901vwx234yz\n"
    blob = (unit * (131072 // len(unit) + 1))[:131072]
    start = time.perf_counter()
    _has_valid_utf7_sequences(blob, len(blob), len(blob))
    assert time.perf_counter() - start < 1.0


def test_utf7_b64_decode_is_linear_in_run_length() -> None:
    """A long base64 run must not make the UTF-16 decode quadratic.

    The decode loop never trimmed its bit buffer, so it grew to a
    run-length integer that every sextet shifted again.  ``+A+A...`` is one
    base64 run of the whole window; 200 KB of it cost 4.7s through
    ``detect()`` and grew as the square.

    A wall-clock budget cannot tell the two apart on every runner: the
    linear decode of 128 KB takes 20ms on a laptop and over a second on
    the free-threaded macOS job, which failed a 1s budget on half of one
    day's runs.  The ratio between two run lengths can.  A run 64 times
    longer takes a linear decode 64 times as long, and took the old one
    thousands of times as long.  The bound sits far from both, because one
    machine measured a linear decode at six times its expected ratio (#490).

    The two lengths are timed back to back, and one good pair in five is
    enough: a busy machine can spoil a pair, but it cannot make a quadratic
    decode look linear.

    The run timed here is Russian text, which every check accepts, so
    the whole decode runs.  ``+A+A...`` itself now stops at its second
    code unit, which shares no script with the first.
    """
    russian = "Привет".encode("utf-7")[1:-1]
    assert len(russian) == 16
    short_run = russian * 256
    long_run = russian * 256 * 64

    def seconds(run: bytes) -> float:
        start = time.perf_counter()
        assert _is_valid_utf7_b64(run)
        return time.perf_counter() - start

    seconds(short_run)  # the first call builds the script tables
    assert any(seconds(long_run) < 500 * seconds(short_run) for _ in range(5))


def test_utf7_base64_run_outrunning_the_bound_is_skipped() -> None:
    """A base64 run that reaches max_end while more follows is not judged.

    The run cannot be validated whole, so it must be skipped rather than
    judged on a truncated prefix (ADR-0006).
    """
    data = b"+" + b"AAAA" * 10
    assert _has_valid_utf7_sequences(data, max_start=10, max_end=5) is False


# ---------------------------------------------------------------------------
# Whole-window gate: a designation is evidence, the decode is the answer
# ---------------------------------------------------------------------------


def test_designation_inside_plain_text_is_not_iso2022() -> None:
    """Three bytes of a JIS designation in a log line are not ISO-2022-JP."""
    data = b"log: \x1b$B is the escape\n" + b"plain text " * 50
    assert detect_escape_encoding(data) is None
    assert detect(data)["encoding"] != "ISO-2022-JP"


def test_iso2022_jp_with_bad_byte_past_header_falls_through() -> None:
    data = "こんにちは世界".encode("iso-2022-jp") + b" plain " * 50 + b"\x80"
    assert detect_escape_encoding(data) is None
    result = detect(data)
    if result["encoding"] is not None:
        data.decode(result["encoding"])  # whatever answers must decode


def test_iso2022_kr_with_bad_byte_falls_through() -> None:
    data = b"\x1b$)C" + b"plain " * 50 + b"\x0e\x7f\x7f\x0f"
    assert detect_escape_encoding(data) is None


def test_jis_x0213_2000_designation_falls_through() -> None:
    """Python's iso2022_jp_2004 codec cannot read ESC $ ( O, so neither can the caller."""
    data = b"\x1b$(O\x21\x21\x1b(B"
    assert detect_escape_encoding(data) is None


def test_hz_with_stray_tilde_falls_through() -> None:
    data = "你好世界".encode("hz") + b" ok " * 30 + b" a~b end"
    assert detect_escape_encoding(data) is None


def _shifted(text: str) -> bytes:
    """Return the base64 of *text* as one UTF-7 shifted run, without ``+`` and ``-``.

    RFC 2152 lets an encoder keep ASCII inside a run, which Python's does
    not do, so the run is built from the UTF-16 directly.
    """
    return base64.b64encode(text.encode("utf-16-be")).rstrip(b"=")


@pytest.mark.parametrize(
    "path",
    [
        b"qt6-webengine-6.8.2+dfsg/LICENSES/Qt-GPL-exception-1.0.txt",
        b"foo-1.0+dfsg/README.md",
        b"qt6-webengine-6.8.2+dfsg/Gui.txt",
        b"pkg-1.2.3+dfsg/LICENSE/README-file.txt",
    ],
)
def test_utf7_rejects_path_under_a_plus_version_directory(path: bytes) -> None:
    """A source path like ``pkg-1.0+dfsg/LICENSES/Qt-`` is ASCII (issue #432).

    The run after the ``+`` has valid length, padding, and surrogates, but
    it decodes to code units from unrelated scripts: the first of these to
    a Han character, an unassigned code point, a Hangul syllable, a
    Georgian letter, another Han character, and a private-use code point.
    """
    assert detect_escape_encoding(path) is None
    assert detect(path)["encoding"] == "ascii"


@pytest.mark.parametrize(
    "text",
    [
        "Привет",  # Cyrillic
        "Ελληνικά",  # Greek
        "שלום",  # Hebrew
        "مرحبا",  # Arabic
        "สวัสดี",  # Thai, letters with combining marks
        "日本語のテキストとカタカナ",  # Han, Hiragana, Katakana
        "中文ㄅㄆㄇ",  # Han with Bopomofo
        "한국어漢字",  # Hangul with Han
        "ＡＶ機器の説明",  # fullwidth Latin in Japanese
        "Ｗｅｂ사이트",  # fullwidth Latin in Korean
        "Привет, мир! № 5 — «да»",  # one script with punctuation and digits
        "naïve café",  # Latin with encoded ASCII
        "😀 Привет 🎉",  # surrogate pairs beside one script
        "—",  # punctuation alone
    ],
)
def test_utf7_b64_accepts_text_that_shares_a_script(text: str) -> None:
    assert _is_valid_utf7_b64(_shifted(text))


@pytest.mark.parametrize(
    "text",
    [
        "Привет日本",  # Cyrillic with Han
        "Ελλάδα한국",  # Greek with Hangul
        "かな한글",  # kana with Hangul: no language writes both
        "ㄅㄆかな",  # Bopomofo with kana
        "Привет\ue000",  # private use
        "中\u20fc文",  # unassigned
        "日本\ufdd0",  # noncharacter
        "Кириллица with latin é",  # Cyrillic with a Latin letter
    ],
)
def test_utf7_b64_rejects_text_without_a_shared_script(text: str) -> None:
    assert not _is_valid_utf7_b64(_shifted(text))


def test_utf7_run_of_mixed_scripts_does_not_hide_a_real_run() -> None:
    """One run that fails the script check does not veto the others."""
    data = b"pkg-1.0+dfsg/LICENSES/Qt-notes: " + "Привет".encode("utf-7")
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "utf-7"


@pytest.mark.parametrize(
    "line",
    [
        b"Contact: dan+API@example.com",
        b"dan+LICENSES@example.com",
        b"<jane.doe+NEWSList@mail.example.co.uk>",
        b"To: first_last+Work-2024@example.org\n",
        b"mailto:bob+Q4Report@example.com for details.",
    ],
)
def test_utf7_rejects_email_subaddress(line: bytes) -> None:
    """``user+detail@example.com`` is an address, not a shift (issue #432).

    ``+API`` alone passes every other check: it decodes to U+00F2, one
    Latin-1 letter.
    """
    assert detect_escape_encoding(line) is None
    assert detect(line)["encoding"] == "ascii"


@pytest.mark.parametrize(
    ("data", "pos", "expected"),
    [
        (b"dan+API@example.com", 3, True),
        (b"a+b@c.d", 1, True),
        (b"+API@example.com", 0, False),  # nothing before the plus
        (b"see +API@example.com", 4, False),  # a space before the plus
        (b"dan+API example.com", 3, False),  # no @
        (b"dan+API@", 3, False),  # no domain
        (b"dan+API@example", 3, False),  # no dot in the domain
        (b"dan+API@example.", 3, False),  # nothing after the dot
        (b"dan+API@.com", 3, False),  # empty first label
        (b"dan+API", 3, False),  # ends inside the local part
        (b"dan+" + b"x" * 65 + b"@example.com", 3, False),  # past 64 bytes
        (b"dan+" + b"x" * 64 + b"@example.com", 3, True),
        (b"dan+API@" + b"x" * 64 + b".com", 3, False),  # label past 63 bytes
        (b"dan+API@" + b"x" * 63 + b".com", 3, True),
    ],
)
def test_is_email_subaddress(data: bytes, pos: int, *, expected: bool) -> None:
    assert data[pos] == ord("+")
    assert _is_email_subaddress(data, pos) is expected


def test_utf7_email_check_does_not_scan_a_long_label() -> None:
    """Each email-shaped '+' reads a bounded amount of the window.

    The scan for the dot after the first domain label ran to the end of
    the window, so 31 pluses ahead of one ``@`` and a long label read the
    label 31 times in a Python loop: 3s for a 1 MiB label.  Bounded at the
    longest label an address may have, the label costs nothing and the
    rest is one ``bytes.find``, so the budget is far from any runner.
    """
    data = b".+" * 31 + b".@" + b"a" * (1 << 20)
    start = time.perf_counter()
    assert not _has_valid_utf7_sequences(data, len(data), len(data))
    assert time.perf_counter() - start < 1.0


def test_utf7_email_shaped_run_leaves_other_runs_alone() -> None:
    """Real UTF-7 beside a plus address is still UTF-7."""
    data = "Привет".encode("utf-7") + b", dan+API@example.com"
    result = detect_escape_encoding(data)
    assert result is not None
    assert result.encoding == "utf-7"


def test_recommended_scripts_are_all_in_the_script_table() -> None:
    assert set(SCRIPTS) >= _RECOMMENDED_SCRIPTS


@pytest.mark.parametrize(
    "char",
    [
        "\u00e9",  # Latin
        "\u1ec7",  # Latin Extended Additional, a Vietnamese letter
        "\u043f",  # Cyrillic
        "\u0915",  # Devanagari
        "\u10d0",  # Georgian
        "\u2014",  # Common: em dash
        "\u20ac",  # Common: euro sign
        "\u0301",  # Inherited: combining acute
        "\u3042",  # Hiragana
        "\u4e2d",  # Han in every national set
        "\ud55c",  # Hangul syllable in KS X 1001
        "\u3131",  # Hangul compatibility jamo, also in KS X 1001
    ],
)
def test_lone_unit_accepts_characters_in_common_use(char: str) -> None:
    assert _plausible_lone_unit(ord(char))


@pytest.mark.parametrize(
    "unit",
    [
        0x0041,  # ASCII is never shifted alone
        0x2C06,  # Glagolitic, an excluded script (+LAY, issue #371)
        0x2846,  # Braille
        0x1820,  # Mongolian, excluded
        0x13A0,  # Cherokee, limited use
        0x0378,  # unassigned
        0xE000,  # private use
        0xFDD0,  # noncharacter
        0x38D1,  # Han Extension A (+ONE)
        0x5FE6,  # Han outside every national set (+X+Y)
        0x4E02,  # Han in JIS X 0212 only, three bytes in euc_jp
        0xB620,  # Hangul syllable outside KS X 1001
        0x1100,  # conjoining Hangul jamo, never written alone
    ],
)
def test_lone_unit_rejects_characters_text_rarely_holds_alone(unit: int) -> None:
    assert not _plausible_lone_unit(unit)


@pytest.mark.parametrize(
    "data",
    [
        b".B \\-crop WxH+X+Y",  # man page geometry: a Han character no set lists
        b"return _v(m1, m2, h+ONE_THIRD)",  # Han Extension A
        b"r'SCREEN)|COMMENT|FUNCTION\\s+KEY|'",  # Braille
        b"truncate -s +10M test_file",  # Hangul syllable outside KS X 1001
        b"greek capital letter kappa, U+039A",  # the same, from U+ notation
    ],
)
def test_utf7_lone_unit_in_ascii_text_is_not_a_shift(data: bytes) -> None:
    assert not _has_valid_utf7_sequences(data, len(data), len(data))
    assert detect(data)["encoding"] == "ascii"


def test_utf7_lone_vietnamese_letter_is_utf7() -> None:
    """A lone letter from Latin Extended Additional is a real shifted run."""
    data = "item \u1ec7 done".encode("utf-7")
    assert data == b"item +Hsc done"
    assert detect(data)["encoding"] == "utf-7"


@pytest.mark.parametrize(
    "mappings",
    [
        b"AAAA,MAAM,WAAW,KAAK;IACpB,KAAK,EAAE,MAAM,CAAC;AA+IjE,eAAO",  # tsc
        b"AAAA,MAAM,MAAM,GAAG,CA+BrE",  # tsc, the last segment
        b";;;;+BAEgBA;;;eAAAA",  # swc, in Next.js
    ],
)
@pytest.mark.parametrize("key", [b'"mappings":', b'"mappings" : \n '])
def test_utf7_rejects_source_map_mappings(key: bytes, mappings: bytes) -> None:
    """A ``+`` in the VLQ data of a source map is not a shift.

    ``+IjE`` decodes to an integral sign, ``+BrE`` to an Arabic letter, and
    ``+BAEgBA`` to a Cyrillic letter and a space.
    """
    data = b'{"version":3,"sources":["a.ts"],"names":[],' + key
    data += b'"' + mappings + b'"}'
    assert detect_escape_encoding(data) is None
    assert detect(data)["encoding"] == "ascii"


@pytest.mark.parametrize(
    ("data", "end"),
    [
        (b'"mappings":"AA+IjE,eAAO","x":1', 23),
        (b'"mappings"\t:\r\n"+BrE"', 19),
        (b'"mappings":"AA+IjE', 18),  # cut off by the examination window
        (b'"mappings":"AA","names":["+BrE"]', -1),  # a later string
        (b'"mapping":"AA+IjE"', -1),
        (b'"mappings":"AA +IjE"', -1),  # a space is no VLQ data
        (b'"mappings":"AA+IjE."', -1),
        (b"mappings:AA+IjE", -1),  # no quotes at all
    ],
)
def test_source_map_mappings_end(data: bytes, end: int) -> None:
    assert _source_map_mappings_end(data, data.index(b"+")) == end


@pytest.mark.parametrize(
    "text",
    [
        'The field "mappings": "Bonjour \u00e0 tous" is shown here.',
        '{"mappings": "\u00e0 bient\u00f4t"}',
    ],
)
def test_utf7_text_under_a_mappings_key_is_utf7(text: str) -> None:
    assert detect(text.encode("utf-7"))["encoding"] == "utf-7"


def test_utf7_source_map_leaves_other_runs_alone() -> None:
    """A real shifted run after the mappings still counts."""
    data = b'{"mappings":"AA+IjE,eAAO","file":"+BD8EQAQ4BDIENQRC-"}'
    assert detect(data)["encoding"] == "utf-7"
    # cut off inside the mappings, as the examination window can do
    assert detect(data[:20])["encoding"] == "ascii"


def test_utf7_source_map_check_is_linear() -> None:
    """The mappings are searched once, not once for each ``+`` in them."""
    data = b'{"mappings":"' + b";AA+IjE" * 150_000 + b'"}'
    start = time.perf_counter()
    assert not _has_valid_utf7_sequences(data, len(data), len(data))
    assert time.perf_counter() - start < 1.0


@pytest.mark.parametrize(
    "data",
    [
        b'example.com. IN NAPTR 50 50 "s" "SIP+D2U" "" _sip._udp.example.com.',
        b"  - flags: S\n    order: 10\n    service: SIP+D2U\n",  # octoDNS
        b"SIP+D2U",
    ],
)
def test_utf7_rejects_the_sip_service_of_a_naptr_record(data: bytes) -> None:
    """``SIP+D2U`` is SIP over UDP (RFC 3263), not SIP and a Tibetan letter."""
    assert detect_escape_encoding(data) is None
    assert detect(data)["encoding"] == "ascii"


def test_utf7_sip_service_leaves_other_runs_alone() -> None:
    data = "; Telefonanlage B\u00fcro\n".encode("utf-7")
    data += b'@ IN NAPTR 50 50 "s" "SIP+D2U" "" _sip._udp.example.com.\n'
    assert detect(data)["encoding"] == "utf-7"
    # the same run behind anything else is still a shift
    assert detect("the letter \u0f65".encode("utf-7"))["encoding"] == "utf-7"


@pytest.mark.parametrize(
    "b64_bytes",
    [
        b"AOkA",  # 4 chars: 24 bits (8 trailing bits)
        b"AOkAA",  # 5 chars: 30 bits (14 trailing bits)
        b"AOkBA",  # 5 chars: non-zero 4th sextet hidden behind trailing 'A'
        b"AOkAOgA",  # 7 chars: 42 bits (10 trailing bits)
        b"AOkAOgAAA",  # 9 chars: 54 bits (6 trailing bits)
        b"AOkAOgAAAA",  # 10 chars: 60 bits (12 trailing bits)
    ],
)
def test_utf7_b64_rejects_superfluous_trailing_sextets(b64_bytes: bytes) -> None:
    """RFC 2152 allows at most 4 trailing zero padding bits (one partial sextet)."""
    assert not _is_valid_utf7_b64(b64_bytes)


@pytest.mark.parametrize(
    "data",
    [
        b"x +AOkA",
        b"x +AOkAA",
        b"x +AOkAOgA",
        b"x +AOkAOgAAA",
        b"x +AOkAOgAAAA",
        b"ref +BBEA",
        b"item +TgAA",
    ],
)
def test_utf7_rejects_trailing_extra_sextet_at_eof(data: bytes) -> None:
    """An illegal trailing Base64 sextet at EOF must not be detected as UTF-7.

    ``decodes_without_error`` uses an incremental decoder with ``final=False``,
    which defers the partial trailing character at EOF; without rejecting
    ``padding_bits >= 6``, ``detect()`` reports ``utf-7`` at 0.95 confidence
    even though ``data.decode("utf-7")`` raises ``UnicodeDecodeError``.
    """
    with pytest.raises(UnicodeDecodeError):
        data.decode("utf-7")
    assert detect_escape_encoding(data) is None
    result = detect(data)
    assert result["encoding"] == "ascii"
    assert data.decode(result["encoding"]) == data.decode("ascii")
