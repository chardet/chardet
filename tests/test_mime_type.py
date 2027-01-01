from __future__ import annotations

import io
import plistlib
import struct
import tarfile
import zipfile

import pytest
from utils import get_data_dir

import chardet
from chardet.detector import UniversalDetector
from chardet.pipeline.bom import detect_bom
from chardet.pipeline.escape import detect_escape_encoding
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


def _small_ico() -> bytes:
    """Return an icon that holds a one-color 16x16 PNG."""
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000010000000100103000000253d6d"
        "2200000003504c5445000000a77a3dda0000000f4944415478da63fccfc0c440"
        "0202003201011fe03658570000000049454e44ae426082"
    )
    entry = struct.pack("<4B2H2I", 16, 16, 0, 0, 1, 8, len(png), 22)
    return struct.pack("<3H", 0, 1, 1) + entry + png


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
    "image/vnd.microsoft.icon": _small_ico(),
    "application/zip": _small_zip(),
    # The binary form of a localized .strings file.
    "application/x-bplist": plistlib.dumps(
        {
            "1.title": "Да",
            "2.title": "Нет",
            "3.title": "Отмена",
            "4.title": "Готово",
            "5.title": "Открыть",
            "6.title": "Закрыть",
            "7.title": "Сохранить",
            "8.title": "Удалить",
        },
        fmt=plistlib.FMT_BINARY,
    ),
    # What numpy.save writes for an empty float array.
    "application/x-numpy-data": b"\x93NUMPY\x01\x00v\x00"
    + b"{'descr': '<f8', 'fortran_order': False, 'shape': (0,), }".ljust(117)
    + b"\n",
    # What lrelease writes for a Hungarian translation with no messages yet.
    "application/x-qt-translation": bytes.fromhex(
        "3cb86418caef9c95cd211cbf60a1bddda7000000026875"
    ),
}


@pytest.mark.parametrize("mime_type", list(_FILES_THAT_READ_AS_UTF16))
def test_small_binary_file_is_not_utf16(mime_type: str) -> None:
    """A file signature beats the UTF-16 null pattern.

    These came back as UTF-16 text, mostly Chinese or Korean, at 0.95.
    """
    data = _FILES_THAT_READ_AS_UTF16[mime_type]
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


def _tar_with_member(
    name: str, payload: bytes, archive_format: int = tarfile.USTAR_FORMAT
) -> bytes:
    """Return a single-member TAR archive in *archive_format*."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=archive_format) as archive:
        info = tarfile.TarInfo(name=name)
        info.size = len(payload)
        archive.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


def _empty_zip_with_comment(comment: bytes) -> bytes:
    """Return an empty ZIP archive carrying *comment*."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.comment = comment
    return buffer.getvalue()


#: Valid 7-bit binary files whose bytes also pass the escape-sequence stage.
_FILES_THAT_READ_AS_ESCAPE: dict[str, tuple[bytes, str]] = {
    "tar-iso2022-jp": (
        _tar_with_member("doc.txt", "こんにちは世界".encode("iso2022_jp")),
        "application/x-tar",
    ),
    "tar-iso2022-kr": (
        _tar_with_member("doc.txt", "안녕하세요 세계".encode("iso2022_kr")),
        "application/x-tar",
    ),
    "tar-hz": (
        _tar_with_member("doc.txt", "你好世界，这是中文测试。".encode("hz")),
        "application/x-tar",
    ),
    "tar-utf7": (
        _tar_with_member("doc.txt", "Hello 世界! Café".encode("utf-7")),
        "application/x-tar",
    ),
    "tar-html-iso2022-jp": (
        _tar_with_member(
            "page.html",
            b'<meta charset="iso-8859-1">' + "こんにちは".encode("iso2022_jp"),
            archive_format=tarfile.GNU_FORMAT,
        ),
        "application/x-tar",
    ),
    "pdf-utf7": (
        b"%PDF-1.4\n1 0 obj\n(Hello +ZeVnLIqe-)\nendobj\n%%EOF\n",
        "application/pdf",
    ),
    "pdf-hz": (
        b"%PDF-1.4\n1 0 obj\n(~{Dc:C~})\nendobj\n%%EOF\n",
        "application/pdf",
    ),
    "pdf-iso2022-jp": (
        b"%PDF-1.4\n1 0 obj\n(\x1b$B$3$s$K$A$O\x1b(B)\nendobj\n%%EOF\n",
        "application/pdf",
    ),
    "empty-zip-utf7-comment": (
        _empty_zip_with_comment("Hello 世界".encode("utf-7")),
        "application/zip",
    ),
    "midi-utf7-track": (
        b"MThd\x00\x00\x00\x06\x00\x00\x00\x01\x00\x60MTrk\x00\x00\x01\x00"
        + b"Track lyric text. " * 25
        + "Hello 世界".encode("utf-7"),
        "audio/midi",
    ),
    "id3-iso2022-jp": (
        b"ID3\x03\x00\x00\x00\x00\x02\x00TIT2\x00\x00\x01\x00\x00\x00\x00"
        + b"Track title text. " * 25
        + "こんにちは".encode("iso2022_jp"),
        "audio/mpeg",
    ),
    "sqlite-utf7": (
        b"SQLite format 3\x00" + b"\x00" * 32 + "Hello 世界".encode("utf-7"),
        "application/x-sqlite3",
    ),
}


@pytest.mark.parametrize("case", list(_FILES_THAT_READ_AS_ESCAPE))
def test_binary_file_with_escape_bytes_is_not_escape_text(case: str) -> None:
    """A file signature beats escape-sequence detection.

    TAR archives holding 7-bit escape-encoded files, ASCII PDFs, empty ZIPs
    with escape comments, and 7-bit binary headers decode cleanly under
    escape codecs and came back as text/plain at 0.95.
    """
    data, mime_type = _FILES_THAT_READ_AS_ESCAPE[case]
    assert detect_utf1632_patterns(data) is None
    assert detect_escape_encoding(data) is not None  # still the trap it was
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["confidence"] == 1.0
    assert result["mime_type"] == mime_type


@pytest.mark.parametrize(
    ("name", "payload"),
    [
        ("+/v8-notes.txt", b"hello world\n"),
        ("+/v8-page.html", b'<meta charset="iso-8859-1"><p>hello</p>\n'),
    ],
)
def test_tar_member_starting_with_utf7_bom_is_tar(name: str, payload: bytes) -> None:
    """A TAR archive whose first member starts with ``+/v8`` is still a TAR."""
    data = _tar_with_member(name, payload)
    bom = detect_bom(data)
    assert bom is not None
    assert bom.encoding == "utf-7"
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["confidence"] == 1.0
    assert result["mime_type"] == "application/x-tar"


def test_tar_with_escape_text_consistent_across_apis() -> None:
    """detect_all and UniversalDetector agree with detect on a TAR archive."""
    data, mime_type = _FILES_THAT_READ_AS_ESCAPE["tar-iso2022-jp"]
    all_results = chardet.detect_all(data)
    assert all_results[0]["encoding"] is None
    assert all_results[0]["mime_type"] == mime_type

    detector = UniversalDetector()
    detector.feed(data[:256])
    detector.feed(data[256:])
    stream_result = detector.close()
    assert stream_result["encoding"] is None
    assert stream_result["mime_type"] == mime_type


@pytest.mark.parametrize(
    ("data", "expected_encoding", "triggers_plain_magic"),
    [
        ("ID3タグの解説".encode("iso-2022-jp"), "ISO-2022-JP", True),
        ("MZファイルの説明".encode("iso-2022-jp"), "ISO-2022-JP", True),
        ("OTTOフォント".encode("iso-2022-jp"), "ISO-2022-JP", True),
        ("MThdヘッダ".encode("iso-2022-jp"), "ISO-2022-JP", True),
        (b"ID3" + "안녕하세요 한국어".encode("iso2022_kr"), "ISO-2022-KR", True),
        (b"ID3\x1b$B$3$s\x1b(B\x0e12\x0f", "iso2022_jp_ext", True),
        ("ID3标签测试".encode("hz"), "HZ-GB-2312", False),
        ("ID3标签测试".encode("utf-7"), "utf-7", False),
    ],
)
def test_escape_text_starting_with_short_signature_stays_text(
    data: bytes, expected_encoding: str, *, triggers_plain_magic: bool
) -> None:
    """Short printable prefixes followed only by ISO-2022/HZ/UTF-7 text stay text."""
    assert (detect_magic(data) is not None) is triggers_plain_magic
    result = chardet.detect(data)
    assert result["encoding"] == expected_encoding
    assert result["mime_type"] == "text/plain"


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


_MARKED_UP_FILES = {
    "text/xml": '<?xml version="1.0"?>\n<a>ok</a>\n',
    "text/html": '<!DOCTYPE html><meta charset="utf-8"><p>ok</p>\n',
    "text/css": '@charset "utf-8";\nbody { color: red; }\n',
}


@pytest.mark.parametrize("mime_type", sorted(_MARKED_UP_FILES))
@pytest.mark.parametrize(
    ("bom", "codec", "encoding"),
    [
        (b"\xef\xbb\xbf", "utf-8", "UTF-8-SIG"),
        (b"\xff\xfe", "utf-16-le", "UTF-16"),
        (b"\xfe\xff", "utf-16-be", "UTF-16"),
        (b"\xff\xfe\x00\x00", "utf-32-le", "UTF-32"),
        (b"\x00\x00\xfe\xff", "utf-32-be", "UTF-32"),
    ],
)
def test_markup_mime_type_behind_a_bom(
    bom: bytes, codec: str, encoding: str, mime_type: str
) -> None:
    """A byte order mark names the encoding and leaves the file markup."""
    text = _MARKED_UP_FILES[mime_type]
    # An XML declaration has to name an encoding for the scan to see it.
    text = text.replace(
        '1.0"?>', f'1.0" encoding="{codec.removesuffix("-le").removesuffix("-be")}"?>'
    )
    data = bom + text.encode(codec)
    result = chardet.detect(data)
    assert result["encoding"] == encoding
    assert result["mime_type"] == mime_type
    assert chardet.detect_all(data)[0]["mime_type"] == mime_type
    detector = UniversalDetector()
    detector.feed(data)
    assert detector.close()["mime_type"] == mime_type


def test_pep263_mime_type_behind_a_bom() -> None:
    data = b"\xef\xbb\xbf# -*- coding: utf-8 -*-\nprint('hello')\n"
    result = chardet.detect(data)
    assert result["encoding"] == "UTF-8-SIG"
    assert result["mime_type"] == "text/x-python"


@pytest.mark.parametrize("codec", ["utf-8-sig", "utf-16", "utf-32"])
def test_plain_text_behind_a_bom_stays_plain(codec: str) -> None:
    data = "Nothing is declared here, not even a <p>.\n".encode(codec)
    assert chardet.detect(data)["mime_type"] == "text/plain"
