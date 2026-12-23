from __future__ import annotations

import io
import zipfile

import pytest
from utils import get_data_dir

import chardet
from chardet.detector import UniversalDetector
from chardet.pipeline.magic import detect_magic
from chardet.pipeline.markup import detect_markup_charset
from chardet.pipeline.utf1632 import detect_utf1632_patterns
from chardet.registry import REGISTRY

_ALL = frozenset(e.name for e in REGISTRY.values())


def test_markup_xml_mime_type() -> None:
    data = b'<?xml version="1.0" encoding="iso-8859-1"?><root/>'
    result = detect_markup_charset(data, _ALL)
    assert result is not None
    assert result.mime_type == "text/xml"


def test_markup_html5_mime_type() -> None:
    data = b'<meta charset="utf-8"><html><body>Hello</body></html>'
    result = detect_markup_charset(data, _ALL)
    assert result is not None
    assert result.mime_type == "text/html"


def test_markup_html4_mime_type() -> None:
    data = b'<meta http-equiv="Content-Type" content="text/html; charset=utf-8">'
    result = detect_markup_charset(data, _ALL)
    assert result is not None
    assert result.mime_type == "text/html"


def test_markup_pep263_mime_type() -> None:
    data = b"# -*- coding: utf-8 -*-\nprint('hello')\n"
    result = detect_markup_charset(data, _ALL)
    assert result is not None
    assert result.mime_type == "text/x-python"


def test_markup_css_charset_mime_type() -> None:
    data = b'@charset "utf-8";\nbody { color: red; }\n'
    result = detect_markup_charset(data, _ALL)
    assert result is not None
    assert result.mime_type == "text/css"


def test_markup_no_match_returns_none() -> None:
    result = detect_markup_charset(b"Hello, world!", _ALL)
    assert result is None


def test_detect_png_returns_mime_type() -> None:
    data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "image/png"


def _small_zip() -> bytes:
    """Return a ZIP of one uncompressed file whose local header reads as UTF-16."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(zipfile.ZipInfo("a.txt"), b"id,name\n" * 10)
    return buffer.getvalue()


#: Small valid files whose null bytes also pass for BOM-less UTF-16.
_FILES_THAT_READ_AS_UTF16 = {
    # A 1x1 black RGB PNG.
    "image/png": bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753"
        "de0000000c49444154789c63606060000000040001f61738550000000049454e"
        "44ae426082"
    ),
    # An 8x8 GIF with a four-color palette, encoding only its first pixel.
    "image/gif": bytes.fromhex(
        "47494638396108000800810000ffffffffffff9999999999992c000000000800"
        "08000002024c01003b"
    ),
    "application/zip": _small_zip(),
}


@pytest.mark.parametrize("mime_type", list(_FILES_THAT_READ_AS_UTF16))
def test_small_binary_file_is_not_utf16(mime_type: str) -> None:
    """A file signature beats the UTF-16 null pattern.

    These came back as Chinese or Korean UTF-16 text at 0.95.
    """
    data = _FILES_THAT_READ_AS_UTF16[mime_type]
    assert detect_utf1632_patterns(data) is not None  # still the trap it was
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == mime_type


@pytest.mark.parametrize(
    ("text", "encoding"),
    [
        ("＊ note: the shop is closed on Monday", "utf-16-be"),  # JPEG XL
        ("Ādaži is a town near Riga", "utf-32-be"),  # ICO
        ("Ādaži is a town near Riga", "utf-32-le"),  # TrueType
        ("婍 is a rare character", "utf-16-le"),  # MZ
        ("謟 is a rare character", "utf-16-le"),  # gzip
    ],
)
def test_wide_text_that_starts_like_a_file_signature(text: str, encoding: str) -> None:
    """A few signatures are also ordinary first characters, and the text wins."""
    data = text.encode(encoding)
    assert detect_magic(data.ljust(64, b"\x00")) is not None
    assert chardet.detect(data)["encoding"] == encoding


def test_detect_jpeg_returns_mime_type() -> None:
    data = b"\xff\xd8\xff\xe0" + b"\x00" * 100
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "image/jpeg"


def test_detect_pdf_returns_mime_type() -> None:
    data = b"%PDF-1.4 " + b"\x00" * 100
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/pdf"


@pytest.mark.parametrize(
    ("data", "expected_encoding"),
    [
        (b"BMW 320i, 2019, 45000 km\n", "ascii"),
        ("BMW Group – Überblick\n".encode(), "utf-8"),
    ],
)
def test_detect_text_starting_with_bm_is_not_bmp(
    data: bytes, expected_encoding: str
) -> None:
    result = chardet.detect(data)
    assert result["encoding"] == expected_encoding
    assert result["mime_type"] == "text/plain"


def test_detect_bmp_returns_mime_type() -> None:
    # 14-byte file header, then a 40-byte BITMAPINFOHEADER
    data = b"BM" + b"\x00" * 12 + b"\x28\x00\x00\x00" + b"\x00" * 100
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "image/bmp"


def test_text_result_defaults_to_text_plain() -> None:
    result = chardet.detect(b"Hello world")
    assert result["mime_type"] == "text/plain"


def test_binary_result_defaults_to_octet_stream() -> None:
    # Control bytes that trigger binary detection but don't match any magic number.
    # Mix of control chars (no nulls to avoid UTF-16 detection) with high bytes.
    data = bytes([0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x0E, 0x0F, 0x10, 0x11]) * 20
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/octet-stream"


def test_utf8_result_has_text_plain() -> None:
    data = "Héllo wörld café".encode()
    result = chardet.detect(data)
    assert result["mime_type"] == "text/plain"


def test_empty_input_has_text_plain() -> None:
    result = chardet.detect(b"")
    assert result["mime_type"] == "text/plain"


def test_detect_all_includes_mime_type() -> None:
    data = "Héllo wörld café résumé".encode()
    results = chardet.detect_all(data, ignore_threshold=True)
    for r in results:
        assert "mime_type" in r
        assert r["mime_type"] == "text/plain"


def test_detect_all_binary_mime_type() -> None:
    data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    results = chardet.detect_all(data)
    assert results[0]["mime_type"] == "image/png"


def test_universal_detector_mime_type() -> None:
    det = UniversalDetector()
    det.feed(b"Hello world")
    result = det.close()
    assert result["mime_type"] == "text/plain"


def test_universal_detector_binary_mime_type() -> None:
    det = UniversalDetector()
    det.feed(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
    result = det.close()
    assert result["mime_type"] == "image/png"


def test_universal_detector_pre_close_mime_type() -> None:
    """Before close(), mime_type is None (placeholder result)."""
    det = UniversalDetector()
    assert det.result["mime_type"] is None


def test_none_none_files_have_correct_mime_types() -> None:
    """Binary files in None-None folder should get specific MIME types."""
    data_dir = get_data_dir()
    none_dir = data_dir / "None-None"
    if not none_dir.exists():
        pytest.skip("test data not available")

    expected_mimes = {
        "sample-1.gif": "image/gif",
        "sample-1.jpg": "image/jpeg",
        "sample-1.mp4": "video/mp4",
        "sample-1.png": "image/png",
        "sample-1.webp": "image/webp",
        "sample-1.xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "sample-2.png": "image/png",
        "sample-3.png": "image/png",
    }

    tested = 0
    for filename, expected_mime in expected_mimes.items():
        filepath = none_dir / filename
        if not filepath.exists():
            continue
        tested += 1
        data = filepath.read_bytes()
        result = chardet.detect(data)
        assert result["encoding"] is None, f"{filename}: expected binary"
        assert result["mime_type"] == expected_mime, (
            f"{filename}: expected mime_type={expected_mime}, got={result['mime_type']}"
        )
    assert tested > 0, "no test data files found in None-None directory"
