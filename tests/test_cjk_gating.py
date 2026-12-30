"""Tests for CJK multi-byte gating in the pipeline."""

from __future__ import annotations

from pathlib import Path

import pytest

import chardet
from chardet.enums import EncodingEra
from chardet.pipeline.orchestrator import run_pipeline

_CJK_ENCODINGS = frozenset(
    {
        "gb18030",
        "big5hkscs",
        "cp932",
        "cp949",
        "euc_jis_2004",
        "euc_kr",
        "shift_jis_2004",
        "johab",
        "hz",
        "iso2022_jp_2",
        "iso2022_kr",
    }
)


def test_ebcdic_not_detected_as_gb18030():
    """EBCDIC text (cp037) should not be misdetected as gb18030."""
    data = "Hello World, this is a test of EBCDIC encoding.".encode("cp037")
    result = run_pipeline(data, EncodingEra.ALL)
    assert result[0].encoding != "gb18030"


def test_latin_text_not_detected_as_cp932():
    """Western European text should not be misdetected as cp932/Shift_JIS."""
    data = "Héllo wörld, tëst dàta wïth äccénts.".encode("iso-8859-1")
    result = run_pipeline(data, EncodingEra.ALL)
    assert result[0].encoding != "cp932"


def test_real_cjk_still_detected():
    """Real CJK text should still be detected as a CJK encoding."""
    data = "これはテストです。日本語のテキストです。".encode("shift_jis")
    result = run_pipeline(data, EncodingEra.ALL)
    assert result[0].encoding in {"shift_jis_2004", "cp932"}


def test_real_chinese_still_detected():
    """Real Chinese text should still be detected as a CJK encoding (not gated out)."""
    data = "这是一个测试。中文文本应该被正确检测。".encode("GB18030")
    result = run_pipeline(data, EncodingEra.ALL)
    # The gate should not eliminate CJK candidates when data has real multi-byte
    # sequences.  Exact CJK differentiation (gb18030 vs cp949 vs big5) is a
    # separate concern handled by Stage 3 statistical scoring.
    assert result[0].encoding in _CJK_ENCODINGS


def test_real_korean_still_detected():
    """Real Korean text should still be detected as a CJK encoding (not gated out)."""
    data = "이것은 테스트입니다. 한국어 텍스트입니다.".encode("euc-kr")
    result = run_pipeline(data, EncodingEra.ALL)
    # The gate should not eliminate CJK candidates when data has real multi-byte
    # sequences.  Exact CJK differentiation is a separate concern.
    assert result[0].encoding in _CJK_ENCODINGS


@pytest.mark.parametrize("encoding", ["cp932", "euc_jp"])
@pytest.mark.parametrize(
    "text",
    [
        "ありがとうございます。",
        "よろしくお願いいたします。",
        "はじめにお読みください.txt",
        "ソフトウェアアップデートサーバーエラー",
    ],
)
def test_kana_text_passes_the_lead_byte_diversity_gate(
    text: str, encoding: str
) -> None:
    """All hiragana share one lead byte, and all katakana another."""
    data = text.encode(encoding)
    result = chardet.detect(data, compat_names=False)
    assert result["language"] == "ja"
    assert result["encoding"] is not None
    assert data.decode(result["encoding"]) == text


def test_repeated_kana_pair_does_not_pass_the_lead_byte_diversity_gate() -> None:
    """One pair over and over is no evidence of Japanese."""
    data = "ああああああああ".encode("euc_jp")
    result = chardet.detect(data, compat_names=False)
    assert result["encoding"] not in _CJK_ENCODINGS


def test_german_macroman_not_detected_as_cjk() -> None:
    """German mac-roman text must not be detected as cp932."""
    test_file = (
        Path(__file__).parent / "data" / "macroman-de" / "culturax_mC4_83756.txt"
    )
    if not test_file.exists():
        pytest.skip("Test data not available")
    data = test_file.read_bytes()
    result = chardet.detect(data, encoding_era=EncodingEra.ALL, compat_names=False)
    assert result["encoding"] not in _CJK_ENCODINGS, (
        f"European text falsely detected as {result['encoding']}"
    )
