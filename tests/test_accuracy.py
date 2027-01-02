# tests/test_accuracy.py
"""Accuracy evaluation against the chardet test suite.

Each test function is independently parametrized with its own xfail set.
Run with ``pytest -n auto`` for parallel execution.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest
from utils import (
    binary_mime_type,
    collect_test_files,
    get_data_dir,
    normalize_language,
)

import chardet
from chardet.detector import UniversalDetector
from chardet.enums import EncodingEra
from chardet.evaluation import (
    is_acceptable,
    is_language_equivalent,
)
from chardet.registry import REGISTRY, lookup_encoding

# ---------------------------------------------------------------------------
# Known accuracy failures — marked xfail so they don't block CI but are
# tracked for future improvement.  Kept sorted for easy diffing.
# ---------------------------------------------------------------------------

_KNOWN_FAILURES: frozenset[str] = frozenset(
    {
        "cp437-en/culturax_00001.txt",
        "cp500-es/culturax_mC4_87070.txt",
        "cp850-en/culturax_00001.txt",
        "cp850-fi/culturax_00001.txt",
        "cp850-ms/culturax_00000.txt",
        # A 786-byte DOS readme whose ruler is 47 box-drawing double
        # lines (0xCD).  No German DOS model has seen that byte beside
        # itself, and the one bigram is 23% of the file's weight, so
        # coverage takes a quarter off every Western candidate and a Thai
        # model that reads the ruler as a run of one letter edges ahead
        # at 0.04.  No model explains the file (best cosine 0.06).
        # Exempting doubled high bytes from the evidence would fix it
        # and throw away doubled letters, which are evidence in most
        # scripts.
        "cp850-de/dos_34a448a7a1fa.txt",
        "cp858-en/culturax_00000.txt",
        "cp858-ms/culturax_00000.txt",
        "iso-8859-15-en/culturax_00002.txt",
    }
)

# Binary files in formats chardet does not name yet.  Eight of these, the JPEG
# XL one included, are so small that they also read as UTF-16 text.
_KNOWN_BINARY_FAILURES: frozenset[str] = frozenset(
    {
        "binary/application/zlib/python_best.zlib",
        "binary/application/zlib/python_default.zlib",
        "binary/application/zlib/python_fast.zlib",
        "binary/application/zlib/python_stored.zlib",
        "binary/application/zlib/tika_text.zlib",
        "binary/audio/aac/exiftool_tiny.aac",
        "binary/audio/aac/ffmpeg_adts.aac",
        "binary/audio/aac/tika_adts.aac",
        "binary/audio/ac3/ffmpeg_tone.ac3",
        "binary/audio/ac3/tika_tone.ac3",
        "binary/audio/eac3/ffmpeg_tone.eac3",
        "binary/audio/eac3/tika_tone.eac3",
        "binary/image/jxl/file-type_tiny.jxl",
        "binary/image/vnd.djvu/exiftool_page.djvu",
        "binary/image/vnd.djvu/tika_multi-page.djvu",
    }
)

# Known failures when testing with era-filtered detection.
# Some overlap with _KNOWN_FAILURES (hard files that fail either way),
# some are unique (disambiguation is harder with fewer candidates),
# and many _KNOWN_FAILURES are absent (era filtering actually helps).
_KNOWN_ERA_FILTERED_FAILURES: frozenset[str] = frozenset(
    {
        "cp500-es/culturax_mC4_87070.txt",
        "cp850-fi/culturax_00001.txt",
        # One 0xDD is the pair's whole distinguishing evidence, and the
        # rescore reads it under mac-turkish's Turkish model (a very
        # common dotless i) rather than mac-roman's Danish one — the pair
        # models disjoint languages, so the language restriction falls
        # back to comparing every variant.  The category vote does get it
        # right, but at (margin 4, 1 demotion event) it clears neither
        # half of the decisive-override gate, which needs margin 8 and 2
        # events.  Loosening either threshold to reach this file would
        # re-enable single-byte overrides across every in-band pair,
        # which is exactly what those constants exist to prevent.
        "macroman-da/culturax_mC4_83469.txt",
        # Declares iso-8859-9 but holds a 0x99 trademark sign, so it is
        # Windows-1254.  Under MODERN_WEB the declared name is filtered
        # out, the markup stage gives no answer, and the page is mostly
        # ASCII markup, so Windows-1252 edges out Windows-1254 at 0.10.
        "windows-1254-tr/cc_www.hukukwork.com_fc78ab0a611d.html",
    }
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _encoding_era(name: str | None) -> EncodingEra:
    """Look up the encoding era for a test-data encoding name."""
    if name is None:
        return EncodingEra.ALL
    canonical = lookup_encoding(name)
    if canonical is not None:
        return REGISTRY[canonical].era
    return EncodingEra.ALL


def _make_params(
    known_failures: frozenset[str],
) -> list[pytest.param]:
    """Build parametrize params from test data, marking known failures as xfail."""
    data_dir = get_data_dir()
    test_files = collect_test_files(data_dir)
    params = []
    for enc, lang, fp in test_files:
        test_id = fp.relative_to(data_dir).as_posix()
        marks = []
        if test_id in known_failures:
            marks.append(pytest.mark.xfail(reason="known accuracy gap"))
        params.append(pytest.param(enc, lang, fp, marks=marks, id=test_id))
    return params


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("expected_encoding", "language", "test_file_path"),
    _make_params(_KNOWN_FAILURES | _KNOWN_BINARY_FAILURES),
)
def test_detect(
    expected_encoding: str | None, language: str | None, test_file_path: Path
) -> None:
    """Detect encoding of a single test file and verify correctness."""
    data = test_file_path.read_bytes()
    result = chardet.detect(data, encoding_era=EncodingEra.ALL, prefer_superset=True)
    detected = result["encoding"]

    # Binary files: expect encoding=None and the MIME type their folders name
    if expected_encoding is None:
        assert detected is None, (
            f"expected binary (None), got={detected} "
            f"(confidence={result['confidence']:.2f}, file={test_file_path.name})"
        )
        assert result["mime_type"] == binary_mime_type(test_file_path)
        return

    assert is_acceptable(data, expected_encoding, detected), (
        f"expected={expected_encoding}, got={detected} "
        f"(confidence={result['confidence']:.2f}, "
        f"language={language}, file={test_file_path.name})"
    )

    # Language accuracy: warn but don't fail
    detected_language = normalize_language(result["language"])
    expected_language = language.lower()
    if detected_language is None or not is_language_equivalent(
        expected_language, detected_language
    ):
        warnings.warn(
            f"Language mismatch: expected={expected_language}, got={detected_language} "
            f"(encoding={expected_encoding}, file={test_file_path.name})",
            stacklevel=1,
        )


@pytest.mark.parametrize(
    ("expected_encoding", "language", "test_file_path"),
    _make_params(_KNOWN_ERA_FILTERED_FAILURES | _KNOWN_BINARY_FAILURES),
)
def test_detect_era_filtered(
    expected_encoding: str | None, language: str | None, test_file_path: Path
) -> None:
    """Detect encoding using only the expected encoding's own era."""
    era = _encoding_era(expected_encoding)
    data = test_file_path.read_bytes()
    result = chardet.detect(data, encoding_era=era, prefer_superset=True)
    detected = result["encoding"]

    # Binary files: expect encoding=None
    if expected_encoding is None:
        assert detected is None, (
            f"expected binary (None), got={detected} "
            f"(era={era!r}, confidence={result['confidence']:.2f}, "
            f"file={test_file_path.name})"
        )
        return

    assert is_acceptable(data, expected_encoding, detected), (
        f"expected={expected_encoding}, got={detected} "
        f"(era={era!r}, confidence={result['confidence']:.2f}, "
        f"language={language}, file={test_file_path.name})"
    )


@pytest.mark.parametrize(
    ("expected_encoding", "language", "test_file_path"),
    _make_params(frozenset()),
)
def test_detect_streaming_parity(
    expected_encoding: str | None, language: str | None, test_file_path: Path
) -> None:
    """UniversalDetector.feed/close must match chardet.detect (GH-296)."""
    data = test_file_path.read_bytes()
    direct = chardet.detect(data, encoding_era=EncodingEra.ALL)

    detector = UniversalDetector()
    detector.feed(data)
    streaming = detector.close()

    assert direct == streaming, (
        f"detect() != UniversalDetector for {test_file_path.name}: "
        f"detect={direct}, streaming={streaming}"
    )
