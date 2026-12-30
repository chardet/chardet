# tests/test_output_names.py
from __future__ import annotations

import codecs
import itertools

import pytest

from chardet import UniversalDetector, detect, detect_all
from chardet._utils import _DECODE_CHUNK_SIZE
from chardet.output_names import (
    _COMPAT_NAMES,
    _REASSIGNED_BY_DISPLAY,
    NARROWER_DISPLAY_NAMES,
    PREFERRED_SUPERSET,
    apply_compat_names,
    apply_legacy_rename,
    apply_preferred_superset,
    avoid_yen_sign_codec,
    decodes_under_public_name,
    display_codec,
)
from chardet.registry import REGISTRY, lookup_encoding


def test_apply_preferred_superset_ascii():
    d = {"encoding": "ascii", "confidence": 1.0, "language": None}
    apply_preferred_superset(d)
    assert d["encoding"] == "cp1252"


def test_apply_preferred_superset_keeps_a_name_the_superset_cannot_decode():
    """0x81 is undefined in cp1252; ISO-8859-1 data holding it keeps its name."""
    result = {"encoding": "iso8859-1", "confidence": 0.9, "language": "fr"}
    assert apply_preferred_superset(result, b"caf\xe9 \x81")["encoding"] == "iso8859-1"
    assert apply_preferred_superset(result, b"caf\xe9")["encoding"] == "cp1252"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("똠방각하", "EUC-KR"),
        ("한국어", "CP949"),
        ("광東", "CP949"),  # A4 D4 across two characters
    ],
)
def test_prefer_superset_preserves_korean_syllables(title: str, expected: str) -> None:
    """CP949 reads the eight bytes EUC-KR writes for 똠 as four characters."""
    source = f'# coding: euc-kr\ntitle = "{title}"\n'
    data = source.encode("euc_kr")
    encoding = detect(data, prefer_superset=True)["encoding"]
    assert encoding == expected
    assert data.decode(encoding) == source


def test_apply_preferred_superset_without_data_remaps_unconditionally():
    """No data to check against: the remap is the caller's opt-in, as before."""
    result = {"encoding": "iso8859-1", "confidence": 0.9, "language": "fr"}
    assert apply_preferred_superset(result)["encoding"] == "cp1252"


def test_apply_preferred_superset_no_match():
    d = {"encoding": "utf-8", "confidence": 1.0, "language": None}
    apply_preferred_superset(d)
    assert d["encoding"] == "utf-8"


def test_apply_preferred_superset_none():
    d = {"encoding": None, "confidence": 0.0, "language": None}
    apply_preferred_superset(d)
    assert d["encoding"] is None


def test_apply_legacy_rename_is_alias_of_apply_preferred_superset():
    """``apply_legacy_rename`` is the deprecated alias for the same function."""
    assert apply_legacy_rename is apply_preferred_superset


def test_compat_names_maps_codec_to_display() -> None:
    """_COMPAT_NAMES maps codec names to 5.x/6.x display names."""
    # 5.x compat entries
    assert _COMPAT_NAMES["big5hkscs"] == "Big5"
    assert _COMPAT_NAMES["cp855"] == "IBM855"
    assert _COMPAT_NAMES["euc_jis_2004"] == "EUC-JP"
    assert _COMPAT_NAMES["iso2022_jp_2"] == "ISO-2022-JP"
    assert _COMPAT_NAMES["shift_jis_2004"] == "SHIFT_JIS"
    # Windows codepage entries
    assert _COMPAT_NAMES["cp1252"] == "Windows-1252"
    assert _COMPAT_NAMES["cp1251"] == "Windows-1251"
    # ISO entries
    assert _COMPAT_NAMES["iso8859-1"] == "ISO-8859-1"
    # Codec names that match 5.x output have no entry
    assert "ascii" not in _COMPAT_NAMES
    assert "utf-8" not in _COMPAT_NAMES


def test_compat_names_covers_windows_and_iso_families() -> None:
    """Regression guard for the seven previously missing entries.

    cp1250/1256/1257, cp874 and iso8859-2/6/13 were absent from _COMPAT_NAMES,
    so the default ``compat_names=True`` path leaked their internal codec
    spelling instead of the 5.x/6.x display name.
    """
    assert _COMPAT_NAMES["cp1250"] == "Windows-1250"
    assert _COMPAT_NAMES["cp1256"] == "Windows-1256"
    assert _COMPAT_NAMES["cp1257"] == "Windows-1257"
    assert _COMPAT_NAMES["cp874"] == "CP874"
    assert _COMPAT_NAMES["iso8859-2"] == "ISO-8859-2"
    assert _COMPAT_NAMES["iso8859-6"] == "ISO-8859-6"
    assert _COMPAT_NAMES["iso8859-13"] == "ISO-8859-13"


def test_compat_names_covers_cp932() -> None:
    """Regression guard for the previously missing cp932 entry.

    cp932 was absent from _COMPAT_NAMES, so the default ``compat_names=True``
    path leaked the internal ``cp932`` codec name instead of the 5.x/6.x
    display name ``CP932`` used by its siblings (e.g. shift_jis_2004).
    """
    assert _COMPAT_NAMES["cp932"] == "CP932"


def test_every_preferred_superset_target_has_compat_name() -> None:
    """Every ``prefer_superset`` target must have a ``_COMPAT_NAMES`` entry.

    Otherwise the superset remap leaves a raw codec name on the default path.
    """
    leaked = sorted(
        target for target in PREFERRED_SUPERSET.values() if target not in _COMPAT_NAMES
    )
    assert not leaked, f"prefer_superset targets missing compat names: {leaked}"


def test_narrower_display_names_match_codecs() -> None:
    """The set of narrowing renames is exactly what the codec registry says."""
    narrower = set()
    for internal, display in _COMPAT_NAMES.items():
        try:
            display_codec = codecs.lookup(display).name
        except LookupError:
            continue  # a display name that is not a Python codec cannot narrow
        if display_codec != codecs.lookup(internal).name:
            narrower.add(internal)
    assert narrower == set(NARROWER_DISPLAY_NAMES)


def test_compat_rename_skipped_when_display_codec_cannot_decode() -> None:
    jp = "日本語".encode("euc_jis_2004") + "①".encode("euc_jis_2004")
    result = apply_compat_names({"encoding": "euc_jis_2004"}, jp)
    assert result["encoding"] == "euc_jis_2004"
    jp.decode(result["encoding"])


def test_compat_rename_applied_when_display_codec_decodes() -> None:
    jp = "日本語".encode("euc_jp")
    assert apply_compat_names({"encoding": "euc_jis_2004"}, jp)["encoding"] == "EUC-JP"


def test_compat_rename_unconditional_without_data() -> None:
    assert apply_compat_names({"encoding": "euc_jis_2004"})["encoding"] == "EUC-JP"


def test_compat_rename_ignores_non_narrowing_names() -> None:
    assert (
        apply_compat_names({"encoding": "cp1252"}, b"\x81")["encoding"]
        == "Windows-1252"
    )


def test_preferred_superset_is_the_frozen_selection() -> None:
    """The ``prefer_superset`` selection is public via ``LEGACY_MAP``.

    Adding or dropping a pair changes ``prefer_superset=True`` output, so
    it is pinned here (ADR-0007).
    """
    assert PREFERRED_SUPERSET == {
        "ascii": "cp1252",
        "euc_kr": "cp949",
        "iso8859-1": "cp1252",
        "iso8859-9": "cp1254",
        "iso8859-11": "cp874",
        "tis-620": "cp874",
    }


@pytest.mark.parametrize(("subset", "superset"), sorted(PREFERRED_SUPERSET.items()))
def test_preferred_superset_agrees_with_registry(subset: str, superset: str) -> None:
    """Every selected pair is a superset fact the registry also states.

    ``iso8859-11`` is an alias, so the key goes through ``lookup_encoding``.
    """
    canonical = lookup_encoding(subset)
    assert canonical is not None
    assert REGISTRY[canonical].superset == superset


def _printable_high_bytes(codec: str) -> dict[int, str]:
    """Map each byte from 0xA0 up that *codec* defines to its character."""
    table = {}
    for byte in range(0xA0, 0x100):
        try:
            table[byte] = bytes([byte]).decode(codec)
        except UnicodeDecodeError:
            continue
    return table


@pytest.mark.parametrize(
    ("subset", "superset"),
    sorted(
        (subset, superset)
        for subset, superset in PREFERRED_SUPERSET.items()
        if not REGISTRY[lookup_encoding(subset) or subset].is_multibyte_cjk
    ),
)
def test_preferred_superset_reads_printable_bytes_alike(
    subset: str, superset: str
) -> None:
    """A selected superset reads every printable byte the way its subset does.

    The Windows code pages differ from their ISO subsets in the C1 range
    (0x80-0x9F), which is the point of the remap.  From 0xA0 up they must
    agree on every byte both define, or the remap changes the text.
    """
    below = _printable_high_bytes(subset)
    above = _printable_high_bytes(superset)
    assert {b: ch for b, ch in below.items() if above.get(b, ch) != ch} == {}


@pytest.mark.parametrize(
    ("iso", "windows"),
    [
        ("iso8859-2", "cp1250"),
        ("iso8859-5", "cp1251"),
        ("iso8859-6", "cp1256"),
        ("iso8859-7", "cp1253"),
        ("iso8859-8", "cp1255"),
        ("iso8859-13", "cp1257"),
    ],
)
def test_lookalike_windows_code_pages_are_not_supersets(iso: str, windows: str) -> None:
    """These ISO encodings move printable characters, so they are not remapped.

    Each pair shares most of a script, but some byte from 0xA0 up reads as
    a different character under the Windows code page (most of them under
    cp1251), and browsers keep each ISO encoding apart.
    """
    below = _printable_high_bytes(iso)
    above = _printable_high_bytes(windows)
    assert any(above.get(b, ch) != ch for b, ch in below.items())
    assert iso not in PREFERRED_SUPERSET
    assert REGISTRY[iso].superset is None


def test_display_codec_resolves_the_display_name() -> None:
    assert display_codec("shift_jis_2004") == "shift_jis"
    assert display_codec("euc_jis_2004") == "euc_jp"
    assert display_codec("euc_kr") == "euc_kr"
    assert display_codec("cp1252") == "cp1252"
    assert display_codec("utf-8") == "utf-8"


def test_public_name_check_skips_same_codec_display_names() -> None:
    """``Windows-1252`` is cp1252 under another spelling: no second decode."""
    assert decodes_under_public_name(b"\x81", "cp1252", complete=False)


def test_public_name_check_tolerant_ignores_the_internal_codec() -> None:
    """``complete=False`` trusts validity's tolerant check of the internal name."""
    assert decodes_under_public_name(b"\xff", "ascii", complete=False)


def test_public_name_check_rejects_a_narrower_display_codec() -> None:
    """``EUC-JP`` lacks the JIS X 0213 rows ``euc_jis_2004`` validated."""
    data = b"hello \xa2\xaf"
    assert not decodes_under_public_name(data, "euc_jis_2004", complete=False)
    assert not decodes_under_public_name(data, "euc_jis_2004", complete=True)


def test_public_name_check_complete_is_strict_on_both_names() -> None:
    jp = "日本語".encode("euc_jp")
    assert decodes_under_public_name(jp, "euc_jis_2004", complete=True)
    assert not decodes_under_public_name(jp[:-1], "euc_jis_2004", complete=True)
    assert decodes_under_public_name(jp[:-1], "euc_jis_2004", complete=False)
    assert not decodes_under_public_name(b"\xff", "ascii", complete=True)


def _reading(raw: bytes, encoding: str) -> str | None:
    """Return how *encoding* reads *raw*, or ``None`` when it cannot."""
    try:
        return raw.decode(encoding)
    except UnicodeDecodeError:
        return None


def test_reassigned_by_display_matches_codecs() -> None:
    """The set is every narrowing display codec that changes a character.

    Pairs that disagree inside ASCII are left out: there the display codec
    is the one reading the byte as the ASCII character it is.
    """
    reassigned = set()
    for internal in NARROWER_DISPLAY_NAMES:
        display = codecs.lookup(_COMPAT_NAMES[internal]).name
        if any(
            _reading(bytes([b]), internal) != _reading(bytes([b]), display)
            for b in range(0x80)
        ):
            continue
        for pair in itertools.product(range(0x80, 0x100), range(0x100)):
            readings = {_reading(bytes(pair), name) for name in (internal, display)}
            if None not in readings and len(readings) == 2:
                reassigned.add(internal)
                break
    assert reassigned == _REASSIGNED_BY_DISPLAY


def test_compat_rename_skipped_when_big5_reassigns_a_row() -> None:
    """``big5`` decodes 0xC6 0xA1 cleanly, as U+30FE instead of U+2460."""
    data = "香港".encode("big5hkscs") + b"\xc6\xa1"
    assert data.decode("big5") != data.decode("big5hkscs")
    assert not decodes_under_public_name(data, "big5hkscs", complete=False)
    result = apply_compat_names({"encoding": "big5hkscs"}, data)
    assert result["encoding"] == "big5hkscs"
    assert data.decode(result["encoding"]) == data.decode("big5hkscs")


def test_compat_rename_applied_when_big5_reads_the_window_alike() -> None:
    """Ordinary Chinese text reads the same under both names."""
    data = "香港特別行政區".encode("big5hkscs")
    assert apply_compat_names({"encoding": "big5hkscs"}, data)["encoding"] == "Big5"


def test_compat_rename_applied_when_0xc6_is_only_a_trail() -> None:
    """0xC6 as the second byte of a pair is not a disagreement."""
    data = "香港".encode("big5hkscs") + b"\xa1\xc6"
    assert 0xC6 in data
    assert data.decode("big5") == data.decode("big5hkscs")
    assert apply_compat_names({"encoding": "big5hkscs"}, data)["encoding"] == "Big5"


def test_compat_rename_skipped_when_big5_cannot_decode_past_a_reassigned_row() -> None:
    """The reads-alike comparison answers decodability too."""
    data = b"\xc6\xa1" + "乾".encode("big5hkscs") + b"\x88\x40"
    assert _reading(b"\x88\x40", "big5") is None
    assert not decodes_under_public_name(data, "big5hkscs", complete=False)
    assert (
        apply_compat_names({"encoding": "big5hkscs"}, data)["encoding"] == "big5hkscs"
    )


def test_compat_rename_tolerates_a_cut_sequence_after_a_reassigned_row() -> None:
    """A lead byte both codecs defer is not a disagreement."""
    data = b"\xc6\xa1" + "香港".encode("big5hkscs") + b"\xa4"
    assert (
        apply_compat_names({"encoding": "big5hkscs"}, data)["encoding"] == "big5hkscs"
    )
    alike = b"\xa4\x40" + "香港".encode("big5hkscs") + b"\xc6"
    assert apply_compat_names({"encoding": "big5hkscs"}, alike)["encoding"] == "Big5"


def test_compat_rename_keeps_the_ascii_reading_for_shift_jis() -> None:
    """0x5C is a backslash to ``shift_jis`` and a yen sign to ``shift_jis_2004``.

    The ASCII reading is the one a ``Shift_JIS`` label means, so that pair
    is not in the table and keeps the decode-only check.
    """
    data = "日本語".encode("shift_jis_2004") + b"\x5c"
    assert data.decode("shift_jis") != data.decode("shift_jis_2004")
    assert decodes_under_public_name(data, "shift_jis_2004", complete=False)
    assert (
        apply_compat_names({"encoding": "shift_jis_2004"}, data)["encoding"]
        == "SHIFT_JIS"
    )


def test_compat_rename_compares_text_across_a_chunk_edge() -> None:
    """A pair split between two chunks is still compared."""
    prefix = b"a" * (_DECODE_CHUNK_SIZE - 1)
    alike = prefix + "香港".encode("big5hkscs")
    assert apply_compat_names({"encoding": "big5hkscs"}, alike)["encoding"] == "Big5"
    split = prefix + b"\xc6\xa1"
    assert (
        apply_compat_names({"encoding": "big5hkscs"}, split)["encoding"] == "big5hkscs"
    )


def test_big5_layout_follows_the_web_not_pythons_big5_codec() -> None:
    """The same characters have different bytes in the two layouts.

    The bytes alone do not say which was meant, so chardet follows the
    WHATWG index (ADR-0008).  Text written with Python's ``big5`` codec is
    read wrongly as the price.
    """
    prose = "香港特別行政區政府新聞公報：本署今日公布最新的統計數字，詳情請參閱附件。"
    digits = "①②③"
    web = (prose + digits).encode("big5hkscs")
    python_big5 = (prose + digits).encode("big5")
    assert web != python_big5
    for data in (web, python_big5):
        assert detect(data)["encoding"] == "big5hkscs"
    assert web.decode("big5hkscs").endswith(digits)
    assert not python_big5.decode("big5hkscs").endswith(digits)


def test_detect_reports_a_name_that_reads_the_hkscs_rows() -> None:
    """End to end: the reported name must not reassign the window's characters."""
    data = (
        "香港特別行政區政府新聞公報：本署今日公布最新的統計數字，詳情請參閱附件。"
    ).encode("big5hkscs") + "①②③".encode("big5hkscs")
    reported = detect(data)["encoding"]
    assert reported is not None
    assert data.decode(reported) == data.decode("big5hkscs")


_KANJI = "日本語の文章"


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ((_KANJI + "C:\\DOS").encode("cp932"), "cp932"),
        ((_KANJI + "~user").encode("cp932"), "cp932"),
        # No ASCII backslash or tilde: both codecs read the same text.
        (_KANJI.encode("cp932"), "shift_jis_2004"),
        # 0x5C and 0x7E here are the second bytes of kanji.
        ("表能ソミ".encode("cp932"), "shift_jis_2004"),
        # U+2000B is in JIS X 0213, at a position CP932 leaves undefined.
        (b"\\" + "𠀋".encode("shift_jis_2004"), "shift_jis_2004"),
    ],
    ids=["backslash", "tilde", "neither", "trail bytes", "not cp932"],
)
def test_avoid_yen_sign_codec(data: bytes, expected: str) -> None:
    """``shift_jis_2004`` is replaced only where it would garble ASCII."""
    data.decode("shift_jis_2004")
    result = avoid_yen_sign_codec({"encoding": "shift_jis_2004"}, data)
    assert result["encoding"] == expected


def test_avoid_yen_sign_codec_sees_past_the_first_chunk() -> None:
    data = b"a" * _DECODE_CHUNK_SIZE + b"\\"
    result = avoid_yen_sign_codec({"encoding": "shift_jis_2004"}, data)
    assert result["encoding"] == "cp932"


def test_avoid_yen_sign_codec_leaves_other_encodings_alone() -> None:
    assert avoid_yen_sign_codec({"encoding": "euc_kr"}, b"\\")["encoding"] == "euc_kr"


_DECLARED_SHIFT_JIS = (
    '<meta charset="shift_jis"><p>' + _KANJI * 5 + " C:\\DOS\\README</p>"
).encode("cp932")


def test_raw_shift_jis_name_keeps_the_backslash() -> None:
    """Every entry point reports a raw name that reads 0x5C as a backslash."""
    detector = UniversalDetector(compat_names=False)
    detector.feed(_DECLARED_SHIFT_JIS)
    results = [
        detect(_DECLARED_SHIFT_JIS, compat_names=False),
        detect_all(_DECLARED_SHIFT_JIS, compat_names=False)[0],
        detector.close(),
    ]
    for result in results:
        assert result["encoding"] == "cp932"
        assert "C:\\DOS" in _DECLARED_SHIFT_JIS.decode(result["encoding"])


def test_raw_shift_jis_name_respects_the_filters() -> None:
    """CP932 is not reported to a caller who ruled it out."""
    for options in (
        {"include_encodings": ["shift_jis_2004"]},
        {"exclude_encodings": ["cp932"]},
    ):
        result = detect(_DECLARED_SHIFT_JIS, compat_names=False, **options)
        assert result["encoding"] == "shift_jis_2004"


def test_default_shift_jis_name_is_unchanged() -> None:
    assert detect(_DECLARED_SHIFT_JIS)["encoding"] == "SHIFT_JIS"
