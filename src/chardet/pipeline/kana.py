"""Widen half-width katakana, so that the Japanese models can score it.

Shift_JIS writes half-width katakana as single bytes (0xA1-0xDF).  The CJK
gate looks for two-byte characters and the models were trained on text that
has next to no half-width katakana, so neither can judge such text as it is.
Bank transfer files, point-of-sale data and the reading columns of address
lists are written in it.
"""

from __future__ import annotations

import re
import unicodedata

# What a byte needs to be to read as half-width katakana in Shift_JIS.
_KANA_BYTES = bytes(range(0xA1, 0xE0))
# Share of the non-ASCII bytes that has to be in that range before the text
# is worth decoding.  Japanese text in full-width characters stays below it.
_MIN_KANA_BYTE_SHARE = 0.4
# A run of high bytes of odd length.  Chinese, Korean and EUC-JP text in
# two-byte characters has none, and a few words in half-width katakana do.
_ODD_RUN = re.compile(rb"(?<![\x80-\xff])(?:[\x80-\xff]{2})*[\x80-\xff](?![\x80-\xff])")
# A run of half-width katakana with its sound marks, prolonged sound marks
# and the half-width punctuation.
_RUN = re.compile("[\uff61-\uff9f]+")
_LETTER = re.compile("[\uff66-\uff9f]")
# What Japanese in half-width katakana does not hold.  The letters of other
# alphabets, and EUC-JP and EUC-KR text, hit these all the time when read as
# CP932, since a kana position is nothing special to them.
_MISSPELLED = re.compile(
    # a voiced or semi-voiced sound mark after a kana that does not take it
    "(?<![\uff73\uff76-\uff84\uff8a-\uff8e])\uff9e"
    "|(?<![\uff8a-\uff8e])\uff9f"
    # a small YA, YU or YO after anything but the I column, DE and FU
    "|(?<![\uff77\uff7c\uff81\uff86\uff8b\uff90\uff98\uff8c\uff83\uff9e\uff9f])[\uff6c-\uff6e]"
    # a small vowel after a kana that it does not combine with
    "|(?<![\uff73\uff78\uff7c\uff81-\uff84\uff8c\uff9e])[\uff67-\uff6b]"
    # a word that starts with a small TSU, a prolonged sound mark or an N
    "|(?<![\uff66-\uff9f])[\uff6f\uff70\uff9d]"
    # a small TSU or a prolonged sound mark after a small TSU or an N
    "|(?<=[\uff6f\uff9d])[\uff6f\uff70]"
    # a stop, a comma or a closing bracket before anything else
    "|(?<![^\\s])[\uff61\uff63-\uff65]"
    # a kanji in the middle of a katakana word
    "|(?<=[\uff66-\uff9f])[\u4e00-\u9fff]+(?=[\uff66-\uff9f])"
    # private use characters, and bytes that are no character
    "|[\ue000-\uf8ff\ufffd]"
    # katakana inside a Latin word, or a single one at its edge
    "|(?<=[A-Za-z])[\uff66-\uff9f]+(?=[A-Za-z])"
    "|(?<=[A-Za-z])[\uff66-\uff9f](?![\uff66-\uff9f])"
    "|(?<![\uff66-\uff9f])[\uff66-\uff9f](?=[A-Za-z])"
)
_MAX_MISSPELLED_SHARE = 0.02
# Half-width punctuation per kana.  Thai consonants have these bytes.
_PUNCTUATION = re.compile("[\uff61-\uff65]")
_MAX_PUNCTUATION_SHARE = 0.125
# The kana from A to SO and those from MI on are on both ends of the range.
# Japanese needs both, while the letters of a single-byte alphabet sit in
# one block (KOI8-R writes lowercase Russian in 0xC0-0xDF alone).  WO and I
# do not count, as Ukrainian and Belarusian have their dotted I there.
_LOW = re.compile("[\uff71\uff73-\uff7f]")
_HIGH = re.compile("[\uff90-\uff9f]")
_MIN_SIDE_SHARE = 0.1
# The same two ends as bytes, to turn most other text down without decoding it.
_LOW_BYTES = bytes([0xB1, *range(0xB3, 0xC0)])
_HIGH_BYTES = bytes(range(0xD0, 0xE0))
# The fewer letters there are, the more often other text spells katakana by
# chance.
_MIN_LETTERS = 11


def widen_kana(data: bytes, non_ascii_count: int) -> bytes | None:
    """Return *data* with its half-width katakana written in full width.

    :param data: Bytes that decode as CP932.
    :param non_ascii_count: How many bytes of *data* are above 0x7F.
    :returns: The CP932 bytes of the widened text, or ``None`` if *data*
        does not read as Japanese in half-width katakana.
    """
    size = len(data)
    kana_bytes = size - len(data.translate(None, _KANA_BYTES))
    # Every other high byte may lead a two-byte character that ends in one of
    # these, so this many at least are half-width.
    half_width = 2 * kana_bytes - non_ascii_count
    side_bytes = _MIN_SIDE_SHARE * half_width / (1 + _MAX_PUNCTUATION_SHARE)
    if (
        kana_bytes < _MIN_KANA_BYTE_SHARE * non_ascii_count
        or size - len(data.translate(None, _LOW_BYTES)) < side_bytes
        or size - len(data.translate(None, _HIGH_BYTES)) < side_bytes
        or not _ODD_RUN.search(data)
    ):
        return None
    # The data may end in the middle of a character.
    text = data.decode("cp932", "replace").rstrip("\ufffd")
    letters = len(_LETTER.findall(text))
    if (
        letters < _MIN_LETTERS
        or len(_MISSPELLED.findall(text)) > _MAX_MISSPELLED_SHARE * letters
        or len(_PUNCTUATION.findall(text)) > _MAX_PUNCTUATION_SHARE * letters
        or len(_LOW.findall(text)) < _MIN_SIDE_SHARE * letters
        or len(_HIGH.findall(text)) < _MIN_SIDE_SHARE * letters
    ):
        return None
    wide = _RUN.sub(lambda run: unicodedata.normalize("NFKC", run[0]), text)
    return wide.encode("cp932", "ignore")
