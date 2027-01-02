"""Tests for Japanese text in half-width katakana."""

from __future__ import annotations

import pytest

import chardet
from chardet.pipeline.kana import widen_kana

# The data records of a bank transfer file (Zengin format) have 120 columns.
_TRANSFERS = "\r\n".join(
    f"2{bank:04}{bank_name:<15}{branch:03}{branch_name:<15}    1{account:07}"
    f"{name:<30}{amount:010}0{'':20}7{'':8}"
    for bank, bank_name, branch, branch_name, account, name, amount in (
        (1, "ﾐｽﾞﾎ", 1, "ﾄｳｷﾖｳ", 1234567, "ｻﾄｳ ｹﾝｲﾁ", 50000),
        (5, "ﾐﾂﾋﾞｼUFJ", 341, "ｼﾝｼﾞﾕｸ", 7654321, "ｶ)ﾀﾅｶｺｳｷﾞﾖｳ", 128000),
        (9, "ﾐﾂｲｽﾐﾄﾓ", 101, "ｵｵｻｶ", 1112223, "ﾜﾀﾅﾍﾞ ﾕｳｺ", 9800),
    )
)


def _high_bytes(data: bytes) -> int:
    return sum(1 for byte in data if byte > 0x7F)


@pytest.mark.parametrize(
    "text",
    [
        _TRANSFERS,
        "ﾌﾘｶﾞﾅ,TEL\r\nｻﾄｳ ｹﾝｲﾁ,03-1234-5678\r\nｽｽﾞｷ ﾊﾅｺ,06-1234-5678\r\n",
        "ｺｶｺｰﾗ 500ML 120\nﾎﾟﾃﾄﾁｯﾌﾟｽ 150\nｱｲｽｸﾘｰﾑ 200\n",
        "ｻﾄｳ ｹﾝｲﾁ,佐藤 健一\r\nｽｽﾞｷ ﾊﾅｺ,鈴木 花子\r\n",
        "ｱﾘｶﾞﾄｳｺﾞｻﾞｲﾏｼﾀ｡",
    ],
)
def test_half_width_katakana_is_shift_jis(text: str) -> None:
    data = text.encode("cp932")
    result = chardet.detect(data, compat_names=False)
    assert result["language"] == "ja"
    assert result["encoding"] is not None
    assert data.decode(result["encoding"]) == text


def test_half_width_katakana_honors_exclude_encodings() -> None:
    result = chardet.detect(
        _TRANSFERS.encode("cp932"),
        compat_names=False,
        exclude_encodings=["cp932", "shift_jis_2004"],
    )
    assert result["encoding"] not in {"cp932", "shift_jis_2004"}


def test_half_width_katakana_is_found_among_the_shift_jis_encodings_alone() -> None:
    result = chardet.detect(
        _TRANSFERS.encode("cp932"), compat_names=False, include_encodings=["cp932"]
    )
    assert result["encoding"] == "cp932"


def test_widen_kana_joins_the_sound_marks() -> None:
    data = "ｶ)ﾔﾏﾀﾞ ﾊﾟﾝﾔ ﾄｳｷﾖｳ 佐藤".encode("cp932")
    wide = widen_kana(data, _high_bytes(data))
    assert wide == "カ)ヤマダ パンヤ トウキヨウ 佐藤".encode("cp932")


@pytest.mark.parametrize(
    ("text", "encoding"),
    [
        # No letter in the lower half of the katakana bytes
        ("привет как дела", "koi8-r"),
        # Ukrainian has one letter there, over and over
        ("СОВІСТІ І РІВНІ В ГІДНОСТІ", "cp1251"),
        # Accented letters inside words
        ("HLASOVÁNÍ A ZACHOVÁVÁNÍM", "cp852"),
        # Consonants in the place of the punctuation
        ("ทุกคนมีสิทธิในการศึกษา", "tis-620"),
        # Too short to tell
        ("특별한", "cp949"),
        # From here on, real text that only one of the rules turns down.
        # Few letters from the lower half, and few from the upper one
        ("Нова вкладка", "iso8859-5"),
        ("ΣΕΛΉΝΗ ΕΊΝΑΙ", "iso8859-7"),
        # Mostly in full width
        ("アイスクリーム アンパン カレーパン ｱｲｽｸﾘｰﾑ ﾊﾟﾝﾀ", "cp932"),
        # A sound mark after a kana that takes none, voiced and semi-voiced
        ("ВНУТРІШНЯ ПОМИЛКА: Хибна команда %c", "iso8859-5"),
        ("這次再不好好學", "gb18030"),
        # A small YO after a small TSU
        ("就為學好英文而痛苦著", "big5"),
        # A small vowel
        ("ΠΙΣΤΕΎΕΤΕ ΌΤΙ", "mac_greek"),
        # A prolonged sound mark at the start of a word
        ("ΑΠΌ ΤΟ ΌΝΕΙΡΟ. ΕΊΜΑΙ", "mac_greek"),
        # A stop at the start of a word
        ("ΜΠΟΡΕΊΤΕ ΝΑ ΓΡΆΨΕΤΕ Ό,ΤΙ", "mac_greek"),
        # Kanji inside a katakana word
        ("黑衣黑褲黑襪子", "gb18030"),
        # A private use character
        ("索票方式及觀影規則", "gb18030"),
        # Too much punctuation
        ("ΜΙΑ ΚΑΛΎΤΕΡΗ ΕΞΉΓΗΣΗ; ΝΟΜΊΖΩ,", "mac_greek"),
        # Full-width Japanese in EUC-JP
        ("領収証", "euc_jp"),
        ("日本語の文章です。", "cp932"),
    ],
)
def test_widen_kana_leaves_other_text_alone(text: str, encoding: str) -> None:
    data = text.encode(encoding)
    assert widen_kana(data, _high_bytes(data)) is None


def test_widen_kana_accepts_a_cut_in_the_last_character() -> None:
    data = "ｻﾄｳ ｹﾝｲﾁ 佐藤健一\r\nﾜﾀﾅﾍﾞ ﾕｳｺ 渡辺裕子".encode("cp932")
    assert widen_kana(data[:-1], _high_bytes(data[:-1])) is not None


@pytest.mark.parametrize(
    ("text", "encoding"),
    [
        ("切换窗口,关闭窗口,100\r\n", "gb18030"),
        ("선교게시판 선교게시판", "cp949"),
        ("不動産価格", "euc_jis_2004"),
    ],
)
def test_two_byte_text_that_spells_katakana_keeps_its_encoding(
    text: str, encoding: str
) -> None:
    """Read as CP932, these are well-spelled katakana, but in even runs only."""
    data = text.encode(encoding)
    assert widen_kana(data, _high_bytes(data)) is None
    assert chardet.detect(data, compat_names=False)["encoding"] == encoding


def test_widen_kana_needs_eleven_letters() -> None:
    eleven = "ｱｲｽｸﾘｰﾑ ﾊﾟﾝﾀ".encode("cp932")
    assert widen_kana(eleven, _high_bytes(eleven)) is not None
    ten = "ｱｲｽｸﾘｰﾑ ﾊﾟﾝ".encode("cp932")
    assert widen_kana(ten, _high_bytes(ten)) is None


@pytest.mark.parametrize("text", ["ﾅﾆﾇﾈﾉ ﾊﾋﾌﾍ ﾎﾏﾐﾑﾒ", "ｱｲｳｴｵ ｶｷｸｹ ｺｻｼｽｾ"])
def test_widen_kana_needs_both_ends_of_the_range(text: str) -> None:
    data = text.encode("cp932")
    assert widen_kana(data, _high_bytes(data)) is None


def test_half_width_katakana_counts_for_half_its_score() -> None:
    data = _TRANSFERS.encode("cp932")
    wide = widen_kana(data, _high_bytes(data))
    assert wide is not None
    confidence = chardet.detect(data, compat_names=False)["confidence"]
    wide_confidence = chardet.detect(wide, compat_names=False)["confidence"]
    assert confidence == pytest.approx(wide_confidence / 2, rel=0.1)
