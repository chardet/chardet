# tests/test_api.py
from __future__ import annotations

import tracemalloc
import warnings
from collections.abc import Callable

import pytest

import chardet
from chardet.detector import UniversalDetector
from chardet.enums import EncodingEra, LanguageFilter
from chardet.registry import REGISTRY, get_candidates, normalize_encodings


def test_detect_returns_dict():
    result = chardet.detect(b"Hello world")
    assert isinstance(result, dict)
    assert "encoding" in result
    assert "confidence" in result
    assert "language" in result
    assert "mime_type" in result


def test_detect_ascii():
    result = chardet.detect(b"Hello world")
    # Default should_rename_legacy=False returns chardet 5.x compat names.
    assert result["encoding"] == "ascii"
    assert result["confidence"] == 1.0


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
@pytest.mark.parametrize("compat_names", [False, True])
@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"include_encodings": ["ascii"]}, "ascii"),
        ({"exclude_encodings": ["Windows-1252"]}, "ascii"),
        (
            {
                "include_encodings": ["ascii", "Windows-1252"],
                "exclude_encodings": ["Windows-1252"],
            },
            "ascii",
        ),
        ({"include_encodings": ["ascii", "Windows-1252"]}, "cp1252"),
        ({}, "cp1252"),
    ],
    ids=["include", "exclude", "both", "allowed", "unfiltered"],
)
def test_prefer_superset_respects_encoding_filters(
    api: str,
    filters: dict[str, list[str]],
    expected: str,
    *,
    compat_names: bool,
):
    data = b"Hello world"
    if api == "stream":
        detector = UniversalDetector(
            prefer_superset=True, compat_names=compat_names, **filters
        )
        detector.feed(data)
        results = [detector.close()]
    elif api == "detect_all":
        results = chardet.detect_all(
            data, prefer_superset=True, compat_names=compat_names, **filters
        )
    else:
        results = [
            chardet.detect(
                data, prefer_superset=True, compat_names=compat_names, **filters
            )
        ]
    if compat_names and expected == "cp1252":
        expected = "Windows-1252"
    assert results
    assert all(result["encoding"] == expected for result in results)


_TURKISH_ISO_8859_9 = (
    "İstanbul, Türkiye'nin en kalabalık şehri ve ülkenin ekonomik, tarihî "
    "ve kültürel merkezidir. Şehir, Boğaziçi'nin iki yakasına yayılmıştır "
    "ve yüzyıllar boyunca birçok imparatorluğa başkentlik yapmıştır.\n"
).encode("iso8859-9")


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
@pytest.mark.parametrize(
    ("era", "expected"),
    [
        (EncodingEra.LEGACY_ISO, "iso8859-9"),
        (EncodingEra.LEGACY_ISO | EncodingEra.MODERN_WEB, "cp1254"),
        (EncodingEra.ALL, "cp1254"),
    ],
    ids=["legacy_iso", "legacy_iso_and_modern_web", "all"],
)
def test_prefer_superset_respects_encoding_era(
    api: str, era: EncodingEra, expected: str
):
    """The superset remap does not name an encoding outside encoding_era."""
    kwargs = {"encoding_era": era, "prefer_superset": True, "compat_names": False}
    if api == "stream":
        detector = UniversalDetector(**kwargs)
        detector.feed(_TURKISH_ISO_8859_9)
        results = [detector.close()]
    elif api == "detect_all":
        results = chardet.detect_all(_TURKISH_ISO_8859_9, **kwargs)
    else:
        results = [chardet.detect(_TURKISH_ISO_8859_9, **kwargs)]
    assert results[0]["encoding"] == expected
    assert all(REGISTRY[result["encoding"]].era & era for result in results)


_HEBREW = (
    "ירושלים היא עיר הבירה של מדינת ישראל והעיר הגדולה ביותר בה. "
    "העיר שוכנת בהרי יהודה, בין הים התיכון לבין ים המלח, והיא אחת "
    "הערים העתיקות בעולם. תושבים רבים מגיעים אליה מכל רחבי הארץ."
)


@pytest.mark.parametrize("prefer_superset", [False, True])
@pytest.mark.parametrize(
    ("text", "expected"),
    [(_HEBREW, "Windows-1255"), (_HEBREW[::-1], "ISO-8859-8")],
    ids=["logical", "visual"],
)
def test_hebrew_name_tells_storage_order(
    text: str, expected: str, *, prefer_superset: bool
):
    """ISO-8859-8 means visual-order Hebrew and Windows-1255 logical order.

    The two codecs read the letters alike, so the name is the only place
    the storage order shows.  ``prefer_superset`` must not rename the
    visual answer to Windows-1255, which would tell a caller to display
    the text the wrong way round.
    """
    data = text.encode("iso8859-8")
    result = chardet.detect(data, prefer_superset=prefer_superset)
    assert result["encoding"] == expected


def test_detect_utf8_bom():
    result = chardet.detect(b"\xef\xbb\xbfHello")
    assert result["encoding"] == "UTF-8-SIG"


def test_detect_utf8_multibyte():
    data = "Héllo wörld café".encode()
    result = chardet.detect(data)
    assert result["encoding"] == "utf-8"


def test_detect_empty():
    result = chardet.detect(b"")
    assert result["encoding"] == "utf-8"
    assert result["confidence"] == 0.10


def test_detect_with_encoding_era():
    data = b"Hello world"
    result = chardet.detect(data, encoding_era=EncodingEra.MODERN_WEB)
    assert result["encoding"] is not None


def test_encoding_era_excludes_legacy():
    """MODERN_WEB excludes legacy encodings; ALL includes them."""
    # Greek text that should be detected as iso-8859-7 (Legacy ISO) when
    # legacy eras are enabled, but not when restricted to MODERN_WEB.
    data = (
        "Η Αθήνα είναι η πρωτεύουσα και μεγαλύτερη πόλη της Ελλάδας. "
        "Η πόλη έχει μακρά ιστορία που εκτείνεται πάνω από τρεις χιλιετίες."
    ).encode("iso-8859-7")
    modern = chardet.detect(
        data, encoding_era=EncodingEra.MODERN_WEB, should_rename_legacy=False
    )
    legacy = chardet.detect(
        data, encoding_era=EncodingEra.ALL, should_rename_legacy=False
    )
    # With ALL, iso-8859-7 should be detected
    assert legacy["encoding"] == "ISO-8859-7"
    # With MODERN_WEB only, iso-8859-7 is not a candidate so the result
    # must be a different encoding (windows-1253 is the modern Greek encoding)
    assert modern["encoding"] != "iso-8859-7"


def test_detect_with_max_bytes():
    data = b"Hello world" * 100_000
    result = chardet.detect(data, max_bytes=100)
    assert result["encoding"] is not None
    assert result["confidence"] > 0


def test_detect_all_returns_list():
    result = chardet.detect_all(b"Hello world")
    assert isinstance(result, list)
    assert len(result) >= 1


def test_detect_all_sorted_by_confidence():
    data = "Héllo wörld".encode()
    results = chardet.detect_all(data)
    confidences = [r["confidence"] for r in results]
    assert confidences == sorted(confidences, reverse=True)


def test_detect_all_each_is_dict():
    results = chardet.detect_all(b"Hello world")
    for r in results:
        assert "encoding" in r
        assert "confidence" in r
        assert "language" in r
        assert "mime_type" in r


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"Hello world", id="ascii"),
        pytest.param("Héllo wörld café résumé".encode(), id="utf8"),
        pytest.param(b"\xef\xbb\xbfHello", id="bom"),
        pytest.param(b"\xe9\xe8\xea\xeb\xf6\xfc\xe4" * 20, id="latin"),
        pytest.param(b"", id="empty"),
    ],
)
def test_detect_all_top_result_matches_detect(data: bytes):
    """detect_all()[0] must match detect() for the same input and parameters."""
    single = chardet.detect(data)
    multi = chardet.detect_all(data)
    assert multi[0] == single, f"detect()={single}, detect_all()[0]={multi[0]}"


def test_version_exists():
    assert hasattr(chardet, "__version__")
    assert isinstance(chardet.__version__, str)
    assert len(chardet.__version__) > 0
    # Version should start with a digit (e.g., "7.0.0" or "7.0.1.dev3+g...")
    assert chardet.__version__[0].isdigit(), chardet.__version__


# --- should_rename_legacy tests ---


def test_rename_legacy_default():
    """Default (False) returns chardet 5.x compat name."""
    result = chardet.detect(b"Hello world")
    assert result["encoding"] == "ascii"


def test_rename_legacy_false():
    """Explicit False returns chardet 5.x compat name."""
    result = chardet.detect(b"Hello world", should_rename_legacy=False)
    assert result["encoding"] == "ascii"


def test_rename_legacy_true():
    """Explicit True renames regardless of era."""
    result = chardet.detect(
        b"Hello world",
        should_rename_legacy=True,
        encoding_era=EncodingEra.ALL,
    )
    assert result["encoding"] == "Windows-1252"


def test_rename_legacy_default_with_all_era():
    """Default (False) with ALL era returns compat name."""
    result = chardet.detect(b"Hello world", encoding_era=EncodingEra.ALL)
    assert result["encoding"] == "ascii"


def test_rename_legacy_detect_all():
    """should_rename_legacy applies to detect_all() results too."""
    results = chardet.detect_all(b"Hello world", should_rename_legacy=True)
    assert results[0]["encoding"] == "Windows-1252"


def test_rename_legacy_detect_all_false():
    """should_rename_legacy=False returns chardet 5.x compat names in detect_all."""
    results = chardet.detect_all(b"Hello world", should_rename_legacy=False)
    assert results[0]["encoding"] == "ascii"


def test_rename_legacy_detector():
    """UniversalDetector applies rename on close()."""
    det = UniversalDetector(should_rename_legacy=True)
    det.feed(b"Hello world, this is enough ASCII data for detection. " * 2)
    det.close()
    assert det.result["encoding"] == "Windows-1252"


def test_rename_legacy_detector_false():
    """UniversalDetector with False returns chardet 5.x compat name."""
    det = UniversalDetector(should_rename_legacy=False)
    det.feed(b"Hello world, this is enough ASCII data for detection. " * 2)
    det.close()
    assert det.result["encoding"] == "ascii"


def test_compat_names_eucjp():
    """Compat mode maps EUC-JIS-2004 back to EUC-JP."""
    text = (
        "東京は日本の首都です。人口は約1400万人で、世界最大の都市圏を形成しています。"
    )
    data = text.encode("euc_jp")
    result = chardet.detect(data, should_rename_legacy=False)
    assert result["encoding"] == "EUC-JP"


# --- ignore_threshold tests ---


def test_ignore_threshold_false_filters():
    """Default ignore_threshold=False filters low-confidence results."""
    data = "Héllo wörld café résumé".encode()
    results_all = chardet.detect_all(data, ignore_threshold=True)
    results_filtered = chardet.detect_all(data, ignore_threshold=False)
    assert len(results_filtered) <= len(results_all)
    for r in results_filtered:
        assert r["confidence"] > 0.20


def test_ignore_threshold_true_returns_all():
    """ignore_threshold=True returns all candidates."""
    data = "Héllo wörld café résumé".encode()
    results = chardet.detect_all(data, ignore_threshold=True)
    assert len(results) >= 1


def test_ignore_threshold_fallback():
    """If all results filtered, fall back to top result."""
    results = chardet.detect_all(b"", ignore_threshold=False)
    assert len(results) >= 1


# --- lang_filter DeprecationWarning test ---


def test_lang_filter_warning():
    """Non-ALL lang_filter emits DeprecationWarning."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        UniversalDetector(lang_filter=LanguageFilter.CJK)
        assert len(w) == 1
        assert issubclass(w[0].category, DeprecationWarning)
        assert "lang_filter" in str(w[0].message)


def test_lang_filter_all_no_warning():
    """ALL lang_filter does not warn."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        UniversalDetector(lang_filter=LanguageFilter.ALL)
        dep_warnings = [x for x in w if issubclass(x.category, DeprecationWarning)]
        assert len(dep_warnings) == 0


# --- max_bytes validation tests ---


def test_detect_max_bytes_bool_raises():
    with pytest.raises(ValueError, match="max_bytes"):
        chardet.detect(b"Hello", max_bytes=True)


def test_detect_max_bytes_zero_raises():
    with pytest.raises(ValueError, match="max_bytes"):
        chardet.detect(b"Hello", max_bytes=0)


def test_detect_max_bytes_negative_raises():
    with pytest.raises(ValueError, match="max_bytes"):
        chardet.detect(b"Hello", max_bytes=-1)


def test_detect_all_max_bytes_zero_raises():
    with pytest.raises(ValueError, match="max_bytes"):
        chardet.detect_all(b"Hello", max_bytes=0)


def test_detect_all_max_bytes_negative_raises():
    with pytest.raises(ValueError, match="max_bytes"):
        chardet.detect_all(b"Hello", max_bytes=-1)


# --- chunk_size deprecation tests ---


def test_chunk_size_deprecation_warning():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        chardet.detect(b"Hello", chunk_size=1024)
        dep = [x for x in w if issubclass(x.category, DeprecationWarning)]
        assert len(dep) == 1
        assert "chunk_size" in str(dep[0].message)


def test_default_chunk_size_no_warning():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        chardet.detect(b"Hello")
        dep = [x for x in w if issubclass(x.category, DeprecationWarning)]
        assert len(dep) == 0


# --- bytearray input tests ---


def test_detect_bytearray_input():
    result = chardet.detect(bytearray(b"Hello world"))
    assert result["encoding"] is not None


def test_detect_all_bytearray_input():
    results = chardet.detect_all(bytearray(b"Hello world"))
    assert len(results) >= 1


@pytest.mark.parametrize("detect", [chardet.detect, chardet.detect_all])
def test_bytearray_cut_inside_a_character(detect: Callable[..., object]) -> None:
    """The cap can cut a character, and the answer still matches ``bytes``.

    The copy keeps one byte past ``max_bytes`` so that detection knows the
    input was cut there.
    """
    data = "mamá está".encode()
    assert detect(bytearray(data), max_bytes=4) == detect(data, max_bytes=4)


@pytest.mark.parametrize("detect", [chardet.detect, chardet.detect_all])
def test_bytearray_copy_is_bounded_by_max_bytes(detect: Callable[..., object]) -> None:
    """Only the examined part of a large ``bytearray`` is copied."""
    data = bytearray(b"plain text\n" * 500_000)
    detect(b"load the models first caf\xe9")
    tracemalloc.start()
    try:
        detect(data, max_bytes=64)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < len(data) // 2


@pytest.mark.parametrize("detect", [chardet.detect, chardet.detect_all])
@pytest.mark.parametrize("bad", [123, True, [104, 105], "Hello", None])
def test_detect_rejects_non_bytes_input(
    detect: Callable[..., object],
    bad: object,
) -> None:
    """An int is not a byte string: bytes(123) would invent 123 NUL bytes."""
    with pytest.raises(TypeError):
        detect(bad)


@pytest.mark.parametrize("detect", [chardet.detect, chardet.detect_all])
def test_detect_memoryview_input(detect: Callable[..., object]) -> None:
    data = b"Hello world"
    assert detect(memoryview(data)) == detect(data)


@pytest.mark.parametrize("detect", [chardet.detect, chardet.detect_all])
def test_detect_non_contiguous_memoryview_input(detect: Callable[..., object]) -> None:
    """A strided view cannot be cast to bytes; it is copied as it reads."""
    data = b"Hello world"
    buf = bytearray(2 * len(data))
    buf[::2] = data
    view = memoryview(buf)[::2]
    assert not view.c_contiguous
    assert detect(view) == detect(data)


@pytest.mark.parametrize("detect", [chardet.detect, chardet.detect_all])
def test_detect_bytearray_subclass_input(detect: Callable[..., object]) -> None:
    """A subclass is copied whole, so its own ``__bytes__`` decides."""

    class Tagged(bytearray):
        """A bytearray whose ``__bytes__`` ignores its contents."""

        def __bytes__(self) -> bytes:
            return b"Hello world"

    assert detect(Tagged(b"xxxx")) == detect(b"Hello world")


def test_detect_null_in_markup_charset():
    """detect() must not crash on null bytes in a charset declaration.

    Regression test for https://github.com/chardet/chardet/issues/369.
    """
    result = chardet.detect(b'<meta charset="\x00utf-8">')
    assert isinstance(result, dict)
    assert "encoding" in result


# --- New encoding tests ---


def test_detect_utf7():
    data = "Hello, 世界!".encode("utf-7")
    result = chardet.detect(data)
    assert result["encoding"] == "utf-7"


def test_detect_utf7_era_all():
    """UTF-7 should be detected with EncodingEra.ALL (includes LEGACY_REGIONAL)."""
    data = "Meeting notes: 日本語テスト and Ñoño.".encode("utf-7")
    result = chardet.detect(data, encoding_era=EncodingEra.ALL)
    assert result["encoding"] == "utf-7"


def test_detect_utf7_era_modern_web_skipped():
    """UTF-7 should NOT be detected with MODERN_WEB (disabled by browsers since ~2020)."""
    data = "Hello, 世界!".encode("utf-7")
    result = chardet.detect(data, encoding_era=EncodingEra.MODERN_WEB)
    assert result["encoding"] != "UTF-7"


def test_detect_utf7_multi_paragraph():
    """Longer UTF-7 documents with multiple shifted sequences must still be detected."""
    text = (
        "From: user@example.com\r\n"
        "Subject: Réunion\r\n"
        "\r\n"
        "Bonjour à tous,\r\n"
        "La réunion aura lieu à 14h dans la salle côté jardin.\r\n"
        "Merci de préparer les données sur les résultats financiers.\r\n"
        "Cordialement,\r\n"
        "François\r\n"
    )
    data = text.encode("utf-7")
    result = chardet.detect(data)
    assert result["encoding"] == "utf-7"


def test_detect_hz_gb_2312_era_all():
    """hz-gb-2312 should be detected with EncodingEra.ALL."""
    data = b"Hello ~{CEDE~} World"
    result = chardet.detect(data, encoding_era=EncodingEra.ALL)
    assert result["encoding"] == "HZ-GB-2312"


def test_detect_hz_gb_2312_era_modern_web_skipped():
    """hz-gb-2312 is WHATWG 'replacement' - should NOT be detected with MODERN_WEB."""
    data = b"Hello ~{CEDE~} World"
    result = chardet.detect(data, encoding_era=EncodingEra.MODERN_WEB)
    assert result["encoding"] != "hz-gb-2312"


def test_detect_iso_2022_kr_era_all():
    """iso-2022-kr should be detected with EncodingEra.ALL."""
    data = b"\x1b$)C\x0e\x21\x21\x0f"
    result = chardet.detect(data, encoding_era=EncodingEra.ALL)
    assert result["encoding"] == "ISO-2022-KR"


def test_detect_iso_2022_kr_era_modern_web_skipped():
    """iso-2022-kr is WHATWG 'replacement' - should NOT be detected with MODERN_WEB."""
    data = b"\x1b$)C\x0e\x21\x21\x0f"
    result = chardet.detect(data, encoding_era=EncodingEra.MODERN_WEB)
    assert result["encoding"] != "iso-2022-kr"


def test_detect_iso_2022_jp_era_modern_web_still_works():
    """ISO-2022-JP is NOT in WHATWG 'replacement' - should still be detected with MODERN_WEB."""
    data = b"Hello \x1b$B$3$s$K$A$O\x1b(B World"
    result = chardet.detect(data, encoding_era=EncodingEra.MODERN_WEB)
    assert result["encoding"] in {
        "ISO-2022-JP",
        "iso2022_jp_2004",
        "iso2022_jp_ext",
    }


def test_detect_cp273():
    data = "Grüße aus Deutschland".encode("cp273")
    result = chardet.detect(data, encoding_era=EncodingEra.ALL)
    assert result["encoding"] is not None
    # Should detect an EBCDIC encoding (cp273 or a close variant)
    assert result["encoding"].upper().startswith("CP")


def test_detect_hp_roman8_with_only_guillemets():
    """hp-roman8 text whose only high bytes are quotation marks stays hp-roman8."""
    data = "«Mamm, naon am eus-me !»".encode("hp-roman8")
    result = chardet.detect(data, encoding_era=EncodingEra.ALL)
    assert result["encoding"] == "hp-roman8"


def test_detect_hp_roman8():
    data = (
        "Les élèves français étudient la littérature européenne avec "
        "enthousiasme. Après les études, ils préfèrent dîner dans un "
        "café où ils discutent de philosophie et dégustent des crêpes "
        "flambées accompagnées de thé à la menthe."
    ).encode("hp-roman8")
    result = chardet.detect(data, encoding_era=EncodingEra.ALL)
    assert result["encoding"] == "hp-roman8"


# --- PEP 263 encoding declaration tests ---


def test_detect_pep263_emacs_style():
    """PEP 263 Emacs-style declaration on line 1."""
    data = b"# -*- coding: iso-8859-1 -*-\nx = '\xe9l\xe8ve'\n"
    result = chardet.detect(data, compat_names=False)
    assert result["encoding"] == "iso8859-1"
    assert result["confidence"] == 0.95


def test_detect_pep263_bare_form():
    """PEP 263 bare form: # coding=<encoding>."""
    data = b"# coding=utf-8\nx = 'hello'\n"
    result = chardet.detect(data, compat_names=False)
    assert result["encoding"] == "utf-8"
    assert result["confidence"] == 0.95


def test_detect_pep263_line2_with_shebang():
    """PEP 263 on line 2 after a shebang."""
    data = b"#!/usr/bin/env python\n# -*- coding: iso-8859-1 -*-\nx = '\xe9'\n"
    result = chardet.detect(data, compat_names=False)
    assert result["encoding"] == "iso8859-1"
    assert result["confidence"] == 0.95


def test_detect_pep263_line3_ignored():
    """PEP 263 on line 3 should be ignored (only lines 1-2 are valid)."""
    data = b"#!/usr/bin/env python\n# a comment\n# -*- coding: iso-8859-1 -*-\n"
    result = chardet.detect(data)
    # Should NOT return iso-8859-1 from PEP 263 — line 3 is too late.
    # The data is pure ASCII, so expect ascii.
    assert result["encoding"] == "ascii"


def test_detect_pep263_invalid_encoding_ignored():
    """PEP 263 with an unknown encoding name should fall through."""
    data = b"# -*- coding: not-a-real-encoding -*-\nhello world\n"
    result = chardet.detect(data)
    assert result["encoding"] == "ascii"


# --- compat_names and prefer_superset tests ---


def test_detect_compat_names_false_returns_codec_names() -> None:
    """compat_names=False returns raw internal (codec) names."""
    text = (
        "東京は日本の首都です。人口は約1400万人で、世界最大の都市圏を形成しています。"
    )
    data = text.encode("euc_jp")
    result = chardet.detect(data, compat_names=False)
    # compat_names=True would return "EUC-JP" (5.x display name);
    # compat_names=False returns the raw codec name "euc_jis_2004".
    assert result["encoding"] == "euc_jis_2004"


def test_detect_prefer_superset_remaps() -> None:
    """prefer_superset=True remaps ASCII to Windows-1252."""
    result = chardet.detect(b"Hello world", prefer_superset=True)
    assert result["encoding"] == "Windows-1252"


def test_detect_prefer_superset_false_no_remap() -> None:
    """prefer_superset=False (default) does not remap."""
    result = chardet.detect(b"Hello world", prefer_superset=False)
    assert result["encoding"] == "ascii"


def test_detect_prefer_superset_with_raw_codec_names() -> None:
    """prefer_superset=True with compat_names=False returns raw codec superset names."""
    result = chardet.detect(b"Hello world", prefer_superset=True, compat_names=False)
    assert result["encoding"] == "cp1252"


def test_detect_should_rename_legacy_deprecation() -> None:
    """should_rename_legacy emits DeprecationWarning."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        chardet.detect(b"Hello world", should_rename_legacy=True)
        dep = [x for x in w if issubclass(x.category, DeprecationWarning)]
        assert len(dep) == 1
        assert "should_rename_legacy" in str(dep[0].message)


def test_detect_all_compat_names() -> None:
    """detect_all respects compat_names parameter."""
    results = chardet.detect_all(b"Hello world", compat_names=True)
    assert results[0]["encoding"] == "ascii"


def test_detect_all_prefer_superset() -> None:
    """detect_all respects prefer_superset parameter."""
    results = chardet.detect_all(b"Hello world", prefer_superset=True)
    assert results[0]["encoding"] == "Windows-1252"


# --- UniversalDetector compat_names / prefer_superset tests ---


def test_detector_compat_names() -> None:
    """UniversalDetector respects compat_names parameter."""
    det = UniversalDetector(compat_names=True)
    det.feed(b"Hello world, this is enough ASCII data for detection. " * 2)
    det.close()
    assert det.result["encoding"] == "ascii"


def test_detector_prefer_superset() -> None:
    """UniversalDetector respects prefer_superset parameter."""
    det = UniversalDetector(prefer_superset=True)
    det.feed(b"Hello world, this is enough ASCII data for detection. " * 2)
    det.close()
    assert det.result["encoding"] == "Windows-1252"


def test_detector_should_rename_legacy_deprecation() -> None:
    """UniversalDetector's should_rename_legacy emits DeprecationWarning."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        UniversalDetector(should_rename_legacy=True)
        dep = [x for x in w if issubclass(x.category, DeprecationWarning)]
        assert len(dep) == 1
        assert "should_rename_legacy" in str(dep[0].message)


def test_universaldetector_compat_import() -> None:
    """chardet.universaldetector re-exports UniversalDetector for 6.x compat."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        from chardet.universaldetector import (  # noqa: PLC0415
            UniversalDetector as CompatUD,
        )

        dep = [x for x in w if issubclass(x.category, DeprecationWarning)]
        assert len(dep) == 1
        assert "universaldetector" in str(dep[0].message)

    assert CompatUD is UniversalDetector


def test_normalize_encodings_none_returns_none():
    assert normalize_encodings(None, "include_encodings") is None


def test_normalize_encodings_valid_names():
    result = normalize_encodings(["utf-8", "cp1252"], "include_encodings")
    assert result == frozenset({"utf-8", "cp1252"})


def test_normalize_encodings_aliases():
    result = normalize_encodings(["windows-1252", "EUC-JP"], "include_encodings")
    assert result == frozenset({"cp1252", "euc_jis_2004"})


def test_normalize_encodings_unknown_raises():
    with pytest.raises(ValueError, match="Unknown encoding 'not-real'"):
        normalize_encodings(["utf-8", "not-real"], "include_encodings")


def test_normalize_encodings_empty_iterable():
    with pytest.raises(ValueError, match="must not be empty"):
        normalize_encodings([], "include_encodings")


def test_detect_empty_include_raises():
    with pytest.raises(ValueError, match="must not be empty"):
        chardet.detect(b"Hello", include_encodings=[])


@pytest.mark.parametrize("option", ["include_encodings", "exclude_encodings"])
@pytest.mark.parametrize("bad", ["utf-8", b"utf-8", bytearray(b"utf-8")])
def test_bare_name_filter_raises_value_error(option: str, bad: str | bytes | bytearray):
    """A single name is not a filter.

    It must not be walked character by character and rejected as an
    unknown encoding named 'u' (or 117).  The suggested list holds a
    string even for bytes, because a list of bytes is rejected too.
    """
    with pytest.raises(ValueError, match=r"not a single name; pass \['utf-8'\]"):
        chardet.detect(b"Hello", **{option: bad})


@pytest.mark.parametrize("empty", ["", b""])
def test_empty_bare_name_filter_raises_as_empty(empty: str | bytes):
    with pytest.raises(ValueError, match="must not be empty"):
        chardet.detect(b"Hello", include_encodings=empty)


def test_get_candidates_include_only():
    result = get_candidates(
        EncodingEra.ALL,
        include_encodings=frozenset({"utf-8", "cp1252"}),
    )
    names = {e.name for e in result}
    assert names == {"utf-8", "cp1252"}


def test_get_candidates_exclude_only():
    result = get_candidates(
        EncodingEra.ALL,
        exclude_encodings=frozenset({"utf-8"}),
    )
    names = {e.name for e in result}
    assert "utf-8" not in names
    assert len(names) > 50


def test_get_candidates_include_and_exclude():
    result = get_candidates(
        EncodingEra.ALL,
        include_encodings=frozenset({"utf-8", "cp1252", "cp1251"}),
        exclude_encodings=frozenset({"cp1252"}),
    )
    names = {e.name for e in result}
    assert names == {"utf-8", "cp1251"}


def test_get_candidates_include_intersects_era():
    result = get_candidates(
        EncodingEra.MODERN_WEB,
        include_encodings=frozenset({"cp1252", "iso8859-1"}),
    )
    names = {e.name for e in result}
    assert names == {"cp1252"}


def test_get_candidates_all_filtered_returns_empty():
    result = get_candidates(
        EncodingEra.ALL,
        include_encodings=frozenset({"cp1252"}),
        exclude_encodings=frozenset({"cp1252"}),
    )
    assert result == ()


def test_get_candidates_none_defaults_unchanged():
    result_default = get_candidates(EncodingEra.MODERN_WEB)
    result_explicit = get_candidates(EncodingEra.MODERN_WEB, None, None)
    assert result_default == result_explicit


# --- include/exclude/fallback/empty integration tests ---


def test_detect_include_encodings_narrows():
    """include_encodings limits detection to specified encodings."""
    data = "Héllo wörld café résumé naïve".encode()
    result = chardet.detect(data, include_encodings=["cp1252"], compat_names=False)
    assert result["encoding"] == "cp1252"


def test_detect_exclude_encodings_removes():
    """exclude_encodings prevents specific encodings from being returned."""
    data = b"Hello world"
    result = chardet.detect(data, exclude_encodings=["ascii"], compat_names=False)
    assert result["encoding"] != "ascii"
    assert result["encoding"] is not None


def test_detect_exclude_bom_result():
    """Excluding utf-8-sig should suppress BOM detection and fall through."""
    data = b"\xef\xbb\xbfHello world"
    result = chardet.detect(data, exclude_encodings=["utf-8-sig"], compat_names=False)
    assert result["encoding"] == "utf-8"


def test_detect_include_filters_bom():
    """include_encodings should filter BOM results too."""
    data = b"\xef\xbb\xbfHello world"
    result = chardet.detect(data, include_encodings=["cp1252"], compat_names=False)
    assert result["encoding"] == "cp1252"


def test_detect_custom_no_match_encoding():
    """Custom no_match_encoding is used when no candidates survive."""
    data = b"\x80\x81\x82\x83\x84\x85"
    result = chardet.detect(
        data,
        include_encodings=["ascii"],
        no_match_encoding="ascii",
        compat_names=False,
    )
    # Data has non-ASCII bytes so ascii won't pass byte-validity;
    # pipeline falls back to the specified no_match_encoding.
    # "ascii" is in include_encodings so it is NOT filtered out.
    assert result["encoding"] == "ascii"


def test_detect_custom_empty_input_encoding():
    """Custom empty_input_encoding is used for empty input."""
    result = chardet.detect(b"", empty_input_encoding="ascii", compat_names=False)
    assert result["encoding"] == "ascii"


def test_detect_filtered_no_match_warns():
    """Warning emitted when no_match_encoding is filtered out."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = chardet.detect(
            b"",
            include_encodings=["cp1252"],
            compat_names=False,
        )
        # Default empty_input_encoding is utf-8, which is not in include_encodings
        user_warnings = [x for x in w if issubclass(x.category, UserWarning)]
        assert len(user_warnings) >= 1
        assert result["encoding"] is None
        assert result["confidence"] == 0.0


def test_detect_binary_unaffected_by_filters():
    """Binary detection (encoding=None) is not subject to filters."""
    data = b"\x00" * 100
    result = chardet.detect(
        data,
        include_encodings=["utf-8"],
        compat_names=False,
    )
    assert result["encoding"] is None


def test_detect_all_with_include():
    """detect_all respects include_encodings."""
    data = "Héllo wörld café résumé naïve".encode()
    results = chardet.detect_all(
        data,
        include_encodings=["cp1252", "cp1251"],
        ignore_threshold=True,
        compat_names=False,
    )
    assert len(results) >= 1
    encodings = {r["encoding"] for r in results}
    assert encodings <= {"cp1252", "cp1251", None}


def test_detect_unknown_include_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        chardet.detect(b"Hello", include_encodings=["not-a-real-encoding"])


def test_detect_include_accepts_python_codec_name():
    """``euc_jp`` is how Python itself spells EUC-JP."""
    data = "東京".encode("euc_jp")
    result = chardet.detect(data, include_encodings=["euc_jp"])
    assert result["encoding"] == "EUC-JP"


def test_detect_unknown_exclude_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        chardet.detect(b"Hello", exclude_encodings=["not-a-real-encoding"])


def test_detect_unknown_no_match_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        chardet.detect(b"Hello", no_match_encoding="not-real")


def test_detect_unknown_empty_input_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        chardet.detect(b"Hello", empty_input_encoding="not-real")


# What a fallback excluded by the filters has always returned: no encoding,
# and the MIME type every result without one gets.
_NO_ENCODING = {
    "encoding": None,
    "confidence": 0.0,
    "language": None,
    "mime_type": "application/octet-stream",
}
_UNDECODABLE_AS_ASCII = b"\x80\x81\x82\x83\x84\x85"


def _run_api(api: str, data: bytes, **kwargs: object) -> dict[str, object]:
    """Run *data* through one of the three public entry points."""
    if api == "stream":
        detector = UniversalDetector(**kwargs)
        if data:
            detector.feed(data)
        return dict(detector.close())
    if api == "detect_all":
        results = chardet.detect_all(data, **kwargs)
        assert len(results) == 1
        return dict(results[0])
    return dict(chardet.detect(data, **kwargs))


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
def test_empty_input_encoding_none_reports_no_encoding(api: str):
    """``empty_input_encoding=None`` asks for no answer on empty input (#435)."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _run_api(api, b"", empty_input_encoding=None) == _NO_ENCODING


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
def test_no_match_encoding_none_reports_no_encoding(api: str):
    """``no_match_encoding=None`` asks for no answer when nothing fits (#435)."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = _run_api(
            api,
            _UNDECODABLE_AS_ASCII,
            include_encodings=["ascii"],
            no_match_encoding=None,
        )
    assert result == _NO_ENCODING


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
@pytest.mark.parametrize(
    ("name", "expected_display", "expected_raw"),
    [
        ("shift_jis", "SHIFT_JIS", "shift_jis_2004"),
        ("euc-jp", "EUC-JP", "euc_jis_2004"),
        ("big5", "Big5", "big5hkscs"),
        ("iso-2022-jp", "ISO-2022-JP", "iso2022_jp_2"),
    ],
)
def test_no_match_encoding_uses_display_name_for_narrower_codecs(
    api: str, name: str, expected_display: str, expected_raw: str
):
    """``no_match_encoding`` is display-renamed without decode-checking the sentinel."""
    result = _run_api(
        api,
        _UNDECODABLE_AS_ASCII,
        include_encodings=[name],
        no_match_encoding=name,
    )
    assert result["encoding"] == expected_display
    assert result["confidence"] == 0.10

    raw_result = _run_api(
        api,
        _UNDECODABLE_AS_ASCII,
        include_encodings=[name],
        no_match_encoding=name,
        compat_names=False,
    )
    assert raw_result["encoding"] == expected_raw


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
def test_no_match_encoding_still_avoids_the_yen_sign_codec(api: str):
    """``cp932`` replaces a ``shift_jis_2004`` sentinel when it decodes the data."""
    data = b"C:\\DOS \x80 x"
    result = _run_api(
        api,
        data,
        include_encodings=["shift_jis", "cp932"],
        no_match_encoding="shift_jis",
        compat_names=False,
    )
    assert result["encoding"] == "cp932"
    assert data.decode("cp932").startswith("C:\\DOS")


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
def test_no_match_encoding_prefer_superset_respects_filters(api: str):
    """``prefer_superset`` remaps an undecodable ``no_match_encoding`` when allowed."""
    remapped = _run_api(
        api,
        _UNDECODABLE_AS_ASCII,
        include_encodings=["euc-kr", "cp949"],
        no_match_encoding="euc-kr",
        prefer_superset=True,
    )
    assert remapped["encoding"] == "CP949"

    kept = _run_api(
        api,
        _UNDECODABLE_AS_ASCII,
        include_encodings=["euc-kr"],
        no_match_encoding="euc-kr",
        prefer_superset=True,
    )
    assert kept["encoding"] == "EUC-KR"


@pytest.mark.parametrize("option", ["empty_input_encoding", "no_match_encoding"])
def test_none_fallback_leaves_other_results_alone(option: str):
    """A ``None`` fallback changes nothing when the fallback is not reached."""
    data = "Héllo wörld café résumé naïve".encode()
    assert chardet.detect(data, **{option: None}) == chardet.detect(data)


@pytest.mark.parametrize("api", ["detect", "detect_all", "stream"])
@pytest.mark.parametrize("option", ["empty_input_encoding", "no_match_encoding"])
@pytest.mark.parametrize("bad", [123, b"utf-8", 1.5, ("utf-8",)])
def test_non_string_fallback_raises_value_error(api: str, option: str, bad: object):
    """A fallback that is not a name fails like any other unknown name."""
    with pytest.raises(ValueError, match=f"Unknown encoding .* in {option}"):
        _run_api(api, b"Hello", **{option: bad})


@pytest.mark.parametrize("option", ["include_encodings", "exclude_encodings"])
@pytest.mark.parametrize("bad", [None, 123, b"utf-8"])
def test_non_string_filter_entry_raises_value_error(option: str, bad: object):
    with pytest.raises(ValueError, match=f"Unknown encoding .* in {option}"):
        chardet.detect(b"Hello", **{option: ["utf-8", bad]})


def test_detect_all_with_exclude():
    """detect_all respects exclude_encodings."""
    data = "Héllo wörld café résumé naïve".encode()
    results = chardet.detect_all(
        data,
        exclude_encodings=["utf-8"],
        ignore_threshold=True,
        compat_names=False,
    )
    encodings = {r["encoding"] for r in results}
    assert "utf-8" not in encodings


def test_detect_include_exclude_overlap():
    """Overlapping include and exclude yields encoding=None."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = chardet.detect(
            b"Hello",
            include_encodings=["ascii"],
            exclude_encodings=["ascii"],
            compat_names=False,
        )
        assert result["encoding"] is None
        assert result["confidence"] == 0.0
        user_warnings = [x for x in w if issubclass(x.category, UserWarning)]
        assert len(user_warnings) >= 1


# --- UniversalDetector include/exclude/fallback/empty tests ---


def test_detector_include_encodings():
    det = UniversalDetector(include_encodings=["cp1252"], compat_names=False)
    det.feed(b"Hello world, this is enough ASCII data for detection. " * 2)
    result = det.close()
    assert result["encoding"] == "cp1252"


def test_detector_exclude_encodings():
    det = UniversalDetector(exclude_encodings=["ascii"], compat_names=False)
    det.feed(b"Hello world, this is enough ASCII data for detection. " * 2)
    result = det.close()
    assert result["encoding"] != "ascii"
    assert result["encoding"] is not None


def test_detector_custom_empty_input_encoding():
    det = UniversalDetector(empty_input_encoding="ascii", compat_names=False)
    result = det.close()
    assert result["encoding"] == "ascii"


def test_detector_custom_no_match_encoding():
    """Custom no_match_encoding is used when no candidates survive."""
    det = UniversalDetector(
        include_encodings=["ascii"],
        no_match_encoding="ascii",
        compat_names=False,
    )
    # Data has non-ASCII bytes so ascii won't pass byte-validity;
    # pipeline falls back to the specified no_match_encoding.
    det.feed(b"\x80\x81\x82\x83\x84\x85")
    result = det.close()
    assert result["encoding"] == "ascii"


def test_detector_unknown_include_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        UniversalDetector(include_encodings=["not-real"])


def test_detector_unknown_exclude_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        UniversalDetector(exclude_encodings=["not-real"])


def test_detector_unknown_no_match_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        UniversalDetector(no_match_encoding="not-real")


def test_detector_unknown_empty_input_raises():
    with pytest.raises(ValueError, match="Unknown encoding"):
        UniversalDetector(empty_input_encoding="not-real")


def test_detect_all_custom_empty_input_encoding():
    """detect_all respects empty_input_encoding."""
    result = chardet.detect_all(b"", empty_input_encoding="ascii", compat_names=False)
    assert result[0]["encoding"] == "ascii"


def test_detect_all_custom_no_match_encoding():
    """detect_all respects no_match_encoding."""
    data = b"\x80\x81\x82\x83\x84\x85"
    results = chardet.detect_all(
        data,
        include_encodings=["ascii"],
        no_match_encoding="ascii",
        ignore_threshold=True,
        compat_names=False,
    )
    assert results[0]["encoding"] == "ascii"


# --- include_encodings accuracy preservation tests ---


@pytest.mark.parametrize(
    ("data", "include_set", "expected"),
    [
        # UTF-8 stage: multibyte UTF-8 with Latin single-byte confusables
        pytest.param(
            "Héllo wörld café résumé naïve über straße".encode(),
            ["utf-8", "cp1252", "iso8859-1"],
            "utf-8",
            id="utf8-with-latin-confusables",
        ),
        # BOM stage: UTF-8 BOM with alternatives present
        pytest.param(
            "\ufeffHello world, this is a BOM test document.".encode("utf-8-sig"),
            ["utf-8-sig", "utf-8", "cp1252"],
            "utf-8-sig",
            id="utf8-bom-with-alternatives",
        ),
        # Escape stage: ISO-2022-JP with other Japanese encodings
        pytest.param(
            "こんにちは世界、これはテストです。".encode("iso2022_jp"),
            ["iso2022_jp_2", "utf-8", "euc_jis_2004"],
            "iso2022_jp_2",
            id="iso2022-jp-with-alternatives",
        ),
        # UTF-16 stage: BOM-less UTF-16-LE with endian confusable
        pytest.param(
            "Hello world, this is a longer UTF-16 test with café.".encode("utf-16-le"),
            ["utf-16-le", "utf-16-be", "utf-8"],
            "utf-16-le",
            id="utf16-le-with-endian-confusable",
        ),
        # Statistical stage: Cyrillic (windows-1251) with Cyrillic confusables
        pytest.param(
            (
                "Привет мир, как дела? Это тестовый текст на русском языке. "
                "Москва — столица России, крупнейший город страны."
            ).encode("windows-1251"),
            ["cp1251", "cp1252", "iso8859-5", "koi8-r"],
            "cp1251",
            id="windows-1251-with-cyrillic-confusables",
        ),
        # Statistical stage: Greek with Latin confusables
        pytest.param(
            (
                "Η Αθήνα είναι η πρωτεύουσα και μεγαλύτερη πόλη της Ελλάδας. "
                "Η πόλη έχει μακρά ιστορία που εκτείνεται πάνω από τρεις χιλιετίες."
            ).encode("iso-8859-7"),
            ["iso8859-7", "cp1252", "iso8859-1"],
            "iso8859-7",
            id="greek-with-latin-confusables",
        ),
        # Structural + Statistical: Japanese Shift-JIS with CJK confusables
        pytest.param(
            (
                "これはテストです。日本語のテキスト。東京は日本の首都です。"
                "人口は約1400万人で、世界最大の都市圏を形成しています。"
            ).encode("shift_jis"),
            ["shift_jis_2004", "euc_jis_2004", "gb18030", "big5hkscs"],
            "shift_jis_2004",
            id="shift-jis-with-cjk-confusables",
        ),
        # Structural + Statistical: Chinese GB18030 with CJK confusables
        pytest.param(
            (
                "这是中文测试文本，用于检测编码。北京是中国的首都，上海是最大的城市。"
            ).encode("gb18030"),
            ["gb18030", "big5hkscs", "euc_kr"],
            "gb18030",
            id="gb18030-with-cjk-confusables",
        ),
    ],
)
def test_include_encodings_preserves_accuracy(
    data: bytes, include_set: list[str], expected: str
) -> None:
    """include_encodings must not degrade accuracy when the correct encoding is present.

    Each test case targets a different pipeline stage to ensure filtering
    does not interfere with any detection path.
    """
    result = chardet.detect(data, include_encodings=include_set, compat_names=False)
    assert result["encoding"] == expected, (
        f"expected={expected}, got={result['encoding']} "
        f"(confidence={result['confidence']:.2f})"
    )


def test_utf8_bytes_override_single_byte_declaration() -> None:
    """Valid multi-byte UTF-8 wins over a lying single-byte declaration."""
    data = (
        b'<html><head><meta charset="iso-8859-1"></head><body>'
        + "päivää tänään".encode()
        + b"</body></html>"
    )
    result = chardet.detect(data)
    assert result["encoding"] == "utf-8"
    assert result["mime_type"] == "text/html"


def test_single_byte_declaration_kept_for_real_latin1() -> None:
    """A declaration is honoured when the bytes are not valid UTF-8."""
    data = (
        b'<html><head><meta charset="iso-8859-1"></head><body>'
        + "päivää".encode("latin-1")
        + b"</body></html>"
    )
    result = chardet.detect(data)
    assert result["encoding"] == "ISO-8859-1"


def test_single_byte_declaration_kept_for_pure_ascii() -> None:
    """A declaration is honoured when the bytes are pure ASCII."""
    data = b'<html><head><meta charset="iso-8859-1"></head><body>plain</body></html>'
    result = chardet.detect(data)
    assert result["encoding"] == "ISO-8859-1"


def test_prefer_superset_never_hands_back_an_undecodable_name():
    """The remap checks the examined window before renaming (public API)."""
    data = ("caf\xe9 au lait, d\xe9j\xe0 vu. " * 40).encode("latin-1") + b"\x81 fin."
    kwargs = {"include_encodings": ["iso8859-1", "cp1252"], "prefer_superset": True}
    result = chardet.detect(data, **kwargs)
    assert result["encoding"] == "ISO-8859-1"
    assert data.decode(result["encoding"])
    for entry in chardet.detect_all(data, **kwargs):
        assert data.decode(entry["encoding"])
    detector = chardet.UniversalDetector(**kwargs)
    detector.feed(data)
    streamed = detector.close()
    assert data.decode(streamed["encoding"])
    assert chardet.detect(data[:-6], **kwargs)["encoding"] == "Windows-1252"


# ---------------------------------------------------------------------------
# The returned name decodes the window, display names included
# ---------------------------------------------------------------------------

_JP_2004 = "日本語のテキストです。これはテストです。".encode("euc_jis_2004")
_HK = "這是一個測試。中文文字。".encode("big5hkscs")


@pytest.mark.parametrize(
    ("data", "internal"),
    [
        (_JP_2004 * 60 + "①".encode("euc_jis_2004") + _JP_2004[:40], "euc_jis_2004"),
        (_HK * 60 + "嘢".encode("big5hkscs") + _HK[:40], "big5hkscs"),
        (
            b'<meta charset="euc-jp">' + _JP_2004 * 60 + "①".encode("euc_jis_2004"),
            "euc_jis_2004",
        ),
    ],
    ids=["euc-jp-statistical", "big5-statistical", "euc-jp-declared"],
)
def test_display_name_never_narrower_than_the_data(data: bytes, internal: str):
    result = chardet.detect(data)
    assert result["encoding"] == internal
    data.decode(result["encoding"])
    assert chardet.detect(data, compat_names=False)["encoding"] == internal
    for entry in chardet.detect_all(data, ignore_threshold=True):
        if entry["encoding"] is not None:
            data.decode(entry["encoding"])
    detector = UniversalDetector()
    detector.feed(data)
    detector.close()
    assert detector.result["encoding"] == internal


def test_display_name_kept_when_it_decodes():
    data = "日本語のテキストです。".encode("euc_jp") * 60
    assert chardet.detect(data)["encoding"] == "EUC-JP"


@pytest.mark.parametrize("prefix", [b"", b'<meta charset="windows-1252">'])
def test_utf8_not_reported_for_garbage_final_sequence(prefix: bytes):
    """Only a cut final sequence is tolerated, not one no byte can complete."""
    data = prefix + "café résumé naïve ".encode() * 20 + b"\xf0A"
    result = chardet.detect(data)
    assert result["encoding"] != "utf-8"
    data.decode(result["encoding"])


def test_detect_all_prefer_superset_lists_each_name_once():
    """The superset remap must not list one name at two confidences.

    ISO-8859-9 and Windows-1254 both become Windows-1254 under
    ``prefer_superset``; the entry kept is the higher-confidence one.
    """
    data = _TURKISH_ISO_8859_9
    plain = chardet.detect_all(data)
    assert [d["encoding"] for d in plain][:2] == ["ISO-8859-9", "Windows-1254"]
    ranked = chardet.detect_all(data, prefer_superset=True)
    names = [d["encoding"] for d in ranked]
    assert names[0] == "Windows-1254"
    assert len(names) == len(set(names))
    assert ranked[0]["confidence"] == plain[0]["confidence"]
    assert len(ranked) == len(plain) - 1
