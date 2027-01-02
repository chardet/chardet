from __future__ import annotations

import codecs
import gzip
import io
import plistlib
import struct
import tarfile
import zipfile
import zlib

import pytest

import chardet
from chardet.pipeline.magic import (
    _MAGIC_NUMBERS,
    _TEXT_GATE_BYTES,
    _TEXT_PLAUSIBLE_PREFIXES,
    detect_magic,
)

#: The JPEG 2000 signature box, and the start of the ftyp box up to its brand.
_JPEG2000 = b"\x00\x00\x00\x0cjP  \r\n\x87\n\x00\x00\x00\x14ftyp"


def test_fits_primary_header() -> None:
    """An empty astropy.io.fits.PrimaryHDU is 2880 printable ASCII bytes."""
    cards = (
        b"SIMPLE  =                    T / conforms to FITS standard",
        b"BITPIX  =                    8 / array data type",
        b"NAXIS   =                    0 / number of array dimensions",
        b"EXTEND  =                    T",
        b"END",
    )
    data = b"".join(card.ljust(80) for card in cards).ljust(2880)
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/fits"


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"])
def test_fits_cards_on_separate_lines(newline: bytes) -> None:
    """A text dump can put BITPIX at byte 80 after a line break."""
    first = b"SIMPLE  =                    T".ljust(80 - len(newline))
    data = first + newline + b"BITPIX  =                    8"
    assert chardet.detect(data)["encoding"] == "ascii"


def test_fits_signature_in_text() -> None:
    """A quoted first card alone is not a FITS file."""
    data = b"SIMPLE  =                    T / conforms to FITS standard\n" * 2
    assert chardet.detect(data)["encoding"] == "ascii"


@pytest.mark.parametrize("comment", [b"", b"No files matched the export filter"])
def test_empty_zip_archive(comment: bytes) -> None:
    """A ZIP with no members consists of its end-of-central-directory record."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.comment = comment
    data = output.getvalue()

    result = detect_magic(data)
    assert result is not None
    assert result.mime_type == "application/zip"
    assert chardet.detect(data)["mime_type"] == "application/zip"


@pytest.mark.parametrize(
    ("data", "expected_mime"),
    [
        # Images
        (b"\x89PNG\r\n\x1a\n" + b"\x00" * 8, "image/png"),
        (b"\xff\xd8\xff\xe0" + b"\x00" * 8, "image/jpeg"),
        (b"\xff\xd8\xff\xe1" + b"\x00" * 8, "image/jpeg"),
        (b"GIF87a" + b"\x00" * 8, "image/gif"),
        (b"GIF89a" + b"\x00" * 8, "image/gif"),
        (b"RIFF\x00\x00\x00\x00WEBP", "image/webp"),
        # BMP: 14-byte file header, then the DIB header size
        (b"BM" + b"\x00" * 12 + b"\x28\x00\x00\x00", "image/bmp"),
        (b"BM" + b"\x00" * 12 + b"\x0c\x00\x00\x00", "image/bmp"),
        (b"BM" + b"\x00" * 12 + b"\x7c\x00\x00\x00", "image/bmp"),
        # BMP: OS/2 2.x headers of 24 and 48 bytes
        (b"BM" + b"\x00" * 12 + b"\x18\x00\x00\x00", "image/bmp"),
        (b"BM" + b"\x00" * 12 + b"\x30\x00\x00\x00", "image/bmp"),
        (b"MM\x00\x2a" + b"\x00" * 8, "image/tiff"),
        (b"II\x2a\x00" + b"\x00" * 8, "image/tiff"),
        # BigTIFF: version 43, then the 8-byte offset size, two reserved
        # zero bytes, and the 8-byte offset of the first IFD
        (b"MM\x00\x2b\x00\x08\x00\x00" + b"\x00" * 7 + b"\x10", "image/tiff"),
        (b"II\x2b\x00\x08\x00\x00\x00\x10" + b"\x00" * 7, "image/tiff"),
        (b"8BPS" + b"\x00" * 8, "image/vnd.adobe.photoshop"),
        # OpenEXR: magic number, version 2, then the flag bytes
        (b"\x76\x2f\x31\x01\x02\x00\x00\x00" + b"\x00" * 8, "image/x-exr"),
        (b"qoif" + b"\x00" * 8, "image/qoi"),
        # Binary glTF, versions 1 and 2
        (b"glTF\x01\x00\x00\x00\x40\x00\x00\x00", "model/gltf-binary"),
        (b"glTF\x02\x00\x00\x00\x40\x00\x00\x00", "model/gltf-binary"),
        (b"\x00\x00\x01\x00" + b"\x00" * 8, "image/vnd.microsoft.icon"),
        # JPEG XL container (12-byte signature)
        (
            b"\x00\x00\x00\x0c\x4a\x58\x4c\x20\x0d\x0a\x87\x0a" + b"\x00" * 8,
            "image/jxl",
        ),
        # JPEG XL codestream (2-byte signature)
        (b"\xff\x0a" + b"\x00" * 8, "image/jxl"),
        (b"icns\x00\x00\x2c\x82TOC ", "image/x-icns"),
        # JPEG 2000 family: a shared signature box, then an ftyp box
        (_JPEG2000 + b"jp2 " + b"\x00" * 8, "image/jp2"),
        (_JPEG2000 + b"jpx " + b"\x00" * 8, "image/jpx"),
        (_JPEG2000 + b"jpm " + b"\x00" * 8, "image/jpm"),
        (_JPEG2000 + b"mjp2" + b"\x00" * 8, "video/mj2"),
        # cut off before the brand
        (_JPEG2000, "image/jp2"),
        # DjVu
        (b"AT&TFORM\x00\x00\x03\x96DJVUINFO", "image/vnd.djvu"),
        (b"AT&TFORM\x00\x00\x03\x96DJVMINFO", "image/vnd.djvu"),
        (b"AT&TFORM\x00\x00\x03\x96DJVIINFO", "image/vnd.djvu"),
        # ftyp-based images (AVIF, HEIC)
        (b"\x00\x00\x00\x1cftyp" + b"avif" + b"\x00" * 16, "image/avif"),
        (b"\x00\x00\x00\x1cftyp" + b"heic" + b"\x00" * 16, "image/heic"),
        (b"\x00\x00\x00\x1cftyp" + b"heix" + b"\x00" * 16, "image/heic"),
        # multiview and scalable HEIC still images
        (b"\x00\x00\x00\x1cftyp" + b"heim" + b"\x00" * 16, "image/heic"),
        (b"\x00\x00\x00\x1cftyp" + b"heis" + b"\x00" * 16, "image/heic"),
        # HEIC image sequences
        (b"\x00\x00\x00\x1cftyp" + b"hevc" + b"\x00" * 16, "image/heic-sequence"),
        (b"\x00\x00\x00\x1cftyp" + b"hevx" + b"\x00" * 16, "image/heic-sequence"),
        (b"\x00\x00\x00\x1cftyp" + b"hevm" + b"\x00" * 16, "image/heic-sequence"),
        (b"\x00\x00\x00\x1cftyp" + b"hevs" + b"\x00" * 16, "image/heic-sequence"),
        (b"\x00\x00\x00\x1cftyp" + b"mif1" + b"\x00" * 16, "image/heif"),
        (b"\x00\x00\x00\x1cftyp" + b"mif2" + b"\x00" * 16, "image/heif"),
        (b"\x00\x00\x00\x1cftyp" + b"msf1" + b"\x00" * 16, "image/heif-sequence"),
        # The compact layout has the codec's brand in the version field
        (b"\x00\x00\x00\x10ftypmif3avif\x00\x00\x04\x17mini", "image/avif"),
        (b"\x00\x00\x00\x10ftypmif3\x00\x00\x00\x00", "image/heif"),
        # Canon CR3 raw photo
        (b"\x00\x00\x00\x18ftypcrx \x00\x00\x00\x01crx isom", "image/x-canon-cr3"),
        # Canon Cinema RAW Light video, which has the same brand
        (
            b"\x00\x00\x00\x18ftypcrx \x00\x00\x00\x01crx isom"
            b"\x00\x00\x41\x20moov\x00\x00\x2a\x80uuid"
            b"\x85\xc0\xb6\x87\x82\x0f\x11\xe0\x81\x11\xf4\xce\x46\x2b\x6a\x48"
            b"\x00\x00\x00\x26CNCVCanonCRM0001/02.09.00/00.00.00",
            "video/mp4",
        ),
        # Audio/Video
        (b"ID3" + b"\x00" * 10, "audio/mpeg"),
        (b"MThd" + b"\x00" * 10, "audio/midi"),
        (b"\x00\x00\x00\x1cftypMSNV" + b"\x00" * 16, "video/mp4"),
        (b"\x00\x00\x00\x18ftypisom" + b"\x00" * 12, "video/mp4"),
        (b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 12, "video/mp4"),
        (b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 20, "audio/mp4"),
        (b"\x00\x00\x00\x14ftypqt  " + b"\x00" * 8, "video/quicktime"),
        # QuickTime without an ftyp box: small and large (500 MB)
        (b"\x00\x01\x7fBmoov\x00\x00\x00lmvhd", "video/quicktime"),
        (b"\x00\x0b*\x00mdatx\xf9\x08T", "video/quicktime"),
        (b"\x1d\xcde\x00mdat\xff\xd8\xff\xe0", "video/quicktime"),
        (b"OggS" + b"\x00" * 10, "audio/ogg"),
        (b"fLaC" + b"\x00" * 10, "audio/flac"),
        (b"RIFF\x00\x00\x00\x00WAVE", "audio/wav"),
        (b"RIFX\x00\x00\x1fdWAVEfmt ", "audio/wav"),
        (b"RF64\xff\xff\xff\xffWAVEds64", "audio/wav"),
        (b"RIFF\x00\x00\x00\x00AVI ", "video/x-msvideo"),
        (b"FORM\x00\x00\x00\x00AIFF", "audio/aiff"),
        (b"FORM\x00\x00\x00\x00AIFC", "audio/aiff"),
        (b"\x1a\x45\xdf\xa3" + b"\x00" * 8, "video/webm"),
        (b"FLV\x01\x05\x00\x00\x00\x09\x00\x00\x00\x00", "video/x-flv"),
        (
            bytes.fromhex("3026b2758e66cf11a6d900aa0062ce6c") + b"\x00" * 8,
            "application/vnd.ms-asf",
        ),
        # Archives
        (b"PK\x03\x04" + b"\x00" * 8, "application/zip"),
        (b"\x1f\x8b" + b"\x00" * 10, "application/gzip"),
        (b"BZh" + b"\x00" * 10, "application/x-bzip2"),
        (b"\xfd7zXZ\x00" + b"\x00" * 8, "application/x-xz"),
        (b"7z\xbc\xaf\x27\x1c" + b"\x00" * 8, "application/x-7z-compressed"),
        (b"Rar!\x1a\x07\x00" + b"\x00" * 8, "application/vnd.rar"),
        (b"Rar!\x1a\x07\x01\x00" + b"\x00" * 8, "application/vnd.rar"),
        (b"\x28\xb5\x2f\xfd" + b"\x00" * 8, "application/zstd"),
        (b"\x04\x22\x4d\x18\x68\x40\xdc" + b"\x00" * 8, "application/x-lz4"),
        # Snappy framed format: stream identifier chunk, then an
        # uncompressed chunk holding a single newline
        (
            b"\xff\x06\x00\x00sNaPpY\x01\x05\x00\x00\x00\x00\x00\x00\n",
            "application/x-snappy-framed",
        ),
        (b"MSCF" + b"\x00" * 8, "application/vnd.ms-cab-compressed"),
        (b"!<arch>\nlibx.o/         0           ", "application/x-archive"),
        (
            b"!<arch>\ndebian-binary   1700000000  ",
            "application/vnd.debian.binary-package",
        ),
        (b"\xed\xab\xee\xdb\x03\x00\x00\x00\x00\x01", "application/x-rpm"),
        (b"\xed\xab\xee\xdb\x04\x00\x00\x00\x00\x01", "application/x-rpm"),
        # TAR at offset 257
        (b"\x00" * 257 + b"ustar\x00" + b"\x00" * 8, "application/x-tar"),
        # DICOM: 128-byte preamble, "DICM", then the (0002,0000) element
        (
            b"\x00" * 128 + b"DICM\x02\x00\x00\x00UL\x04\x00\xc4\x00\x00\x00",
            "application/dicom",
        ),
        # DICOM without the group length element
        (
            b"\x00" * 128 + b"DICM\x02\x00\x01\x00OB\x00\x00\x02\x00\x00\x00\x00\x01",
            "application/dicom",
        ),
        # MATLAB: 116 bytes of text, 8 bytes for a subsystem, then the version
        # and the byte order, for level 5 and 7.3
        (
            b"MATLAB 5.0 MAT-file, Platform: GLNX86".ljust(124) + b"\x00\x01IM",
            "application/x-matlab-data",
        ),
        (
            b"MATLAB 5.0 MAT-file, Platform: SOL2".ljust(124) + b"\x01\x00MI",
            "application/x-matlab-data",
        ),
        (
            b"MATLAB 7.3 MAT-file, Platform: GLNXA64".ljust(124) + b"\x00\x02IM",
            "application/x-matlab-data",
        ),
        (
            b"MATLAB 7.3 MAT-file, Platform: SOL2".ljust(124) + b"\x02\x00MI",
            "application/x-matlab-data",
        ),
        (b"\x00" * 257 + b"ustar " + b"\x00" * 8, "application/x-tar"),
        # Documents / Data
        (b"%PDF-" + b"\x00" * 8, "application/pdf"),
        (b"SQLite format 3\x00" + b"\x00" * 8, "application/x-sqlite3"),
        (
            b"\x00\x01\x00\x00Standard Jet DB\x00\x01\x00\x00\x00" + b"\x00" * 8,
            "application/x-msaccess",
        ),
        (
            b"\x00\x01\x00\x00Standard ACE DB\x00\x01\x00\x00\x02" + b"\x00" * 8,
            "application/x-msaccess",
        ),
        (b"ARROW1" + b"\x00" * 8, "application/vnd.apache.arrow.file"),
        (b"PAR1" + b"\x00" * 8, "application/vnd.apache.parquet"),
        # TZif, versions 1 and 2
        (b"TZif" + b"\x00" * 20 + b"\x00\x00\x00\x01", "application/tzif"),
        (b"TZif2" + b"\x00" * 19 + b"\x00\x00\x00\x04", "application/tzif"),
        # ICC profiles, version 2.3 for a monitor and 4.1 for a printer
        (
            (
                b"\x00\x00\x1b\x0alcms\x02\x30\x00\x00mntrRGB XYZ "
                b"\x07\xd4\x00\x08\x00\x0d\x00\x0c\x00\x12\x00\x06acspMSFT"
            ),
            "application/vnd.iccprofile",
        ),
        (
            (
                b"\x00\x0a\xf8\x90APPL\x04\x10\x00\x00prtrCMYKLab "
                b"\x07\xd7\x00\x07\x00\x1b\x00\x0b\x00\x0b\x00\x1dacspMSFT"
            ),
            "application/vnd.iccprofile",
        ),
        (b"\x00asm" + b"\x00" * 8, "application/wasm"),
        (
            b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 16,
            "application/x-ole-storage",
        ),
        (plistlib.dumps({"a": 1}, fmt=plistlib.FMT_BINARY), "application/x-bplist"),
        # gettext catalogs: signature, format revision, number of strings
        (struct.pack("<3I", 0x950412DE, 0, 2), "application/x-gettext-translation"),
        (struct.pack(">3I", 0x950412DE, 0, 2), "application/x-gettext-translation"),
        (b"NIBArchive" + struct.pack("<2I", 1, 9), "application/x-nib"),
        (b"\x89HDF\r\n\x1a\n" + b"\x00" * 8, "application/vnd.hdfgroup.hdf5"),
        (b"\x93NUMPY\x01\x00v\x00{'descr': '<f8'", "application/x-numpy-data"),
        (b"GGUF" + struct.pack("<I2Q", 3, 1, 2), "application/x-gguf"),
        # Blender: signature, pointer size, byte order, version, first block
        (b"BLENDER-v402REND" + b"\x00" * 32, "application/x-blender"),
        (b"BLENDER_V280GLOB" + b"\x00" * 32, "application/x-blender"),
        # Blender 5.0+: 17-byte header, format version, four-digit version
        (b"BLENDER17-01v0500REND" + b"\x00" * 32, "application/x-blender"),
        # pcap: signature, then version 2.4, in both byte orders and with
        # microsecond and nanosecond timestamps
        (struct.pack("<I2H", 0xA1B2C3D4, 2, 4), "application/vnd.tcpdump.pcap"),
        (struct.pack(">I2H", 0xA1B2C3D4, 2, 4), "application/vnd.tcpdump.pcap"),
        (struct.pack("<I2H", 0xA1B23C4D, 2, 4), "application/vnd.tcpdump.pcap"),
        (struct.pack(">I2H", 0xA1B23C4D, 2, 4), "application/vnd.tcpdump.pcap"),
        # pcapng: block type, block length, byte-order mark
        (struct.pack("<3I", 0x0A0D0D0A, 28, 0x1A2B3C4D), "application/x-pcapng"),
        (struct.pack(">3I", 0x0A0D0D0A, 28, 0x1A2B3C4D), "application/x-pcapng"),
        # Executables / Bytecode
        (b"dex\n" + b"\x00" * 8, "application/vnd.android.dex"),
        (b"\x7fELF" + b"\x00" * 8, "application/x-elf"),
        (b"\xfe\xed\xfa\xce" + b"\x00" * 8, "application/x-mach-binary"),
        (b"\xfe\xed\xfa\xcf" + b"\x00" * 8, "application/x-mach-binary"),
        (b"\xce\xfa\xed\xfe" + b"\x00" * 8, "application/x-mach-binary"),
        (b"\xcf\xfa\xed\xfe" + b"\x00" * 8, "application/x-mach-binary"),
        (b"MZ" + b"\x00" * 12, "application/vnd.microsoft.portable-executable"),
        # Fonts
        (b"wOFF" + b"\x00" * 8, "font/woff"),
        (b"wOF2" + b"\x00" * 8, "font/woff2"),
        (b"OTTO" + b"\x00" * 8, "font/otf"),
        (b"ttcf\x00\x02\x00\x00\x00\x00\x00\x02", "font/collection"),
        (b"\x00\x01\x00\x00" + b"\x00" * 8, "font/ttf"),
        # Old Mac fonts.  The second is the start of NISC18030.ttf, whose
        # last field should be 16.
        (b"true\x00\x0c\x00\x80\x00\x03\x00\x40", "font/ttf"),
        (b"true\x00\x09\x00\x80\x00\x03\x00\x88", "font/ttf"),
    ],
    ids=lambda p: p if isinstance(p, str) else None,
)
def test_detect_magic_known_formats(data: bytes, expected_mime: str) -> None:
    result = detect_magic(data)
    assert result is not None
    assert result.encoding is None
    assert result.confidence == 1.0
    assert result.language is None
    assert result.mime_type == expected_mime


@pytest.mark.parametrize("flags", [0x100F, 0], ids=["pillow", "no flags"])
def test_detect_dds(flags: int) -> None:
    # Start of a 64-by-64 RGB texture.  Pillow sets the flags, but Microsoft
    # warns that some programs don't.
    data = b"DDS " + struct.pack("<4I", 124, flags, 64, 64)
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "image/vnd.ms-dds"


def test_dds_needs_the_header_size() -> None:
    assert detect_magic(b"DDS | DirectDraw Surface") is None
    assert detect_magic(b"DDS " + struct.pack("<I", 120)) is None


def test_dds_prefix_in_a_partial_tar_header() -> None:
    header = tarfile.TarInfo("DDS |").tobuf(format=tarfile.USTAR_FORMAT)
    # Enough to see the ustar marker, too little to verify the checksum.
    assert chardet.detect(header, max_bytes=263)["mime_type"] == "application/x-tar"


@pytest.mark.parametrize("version", [1, 2, 5])
def test_detect_classic_netcdf(version: int) -> None:
    # First 16 bytes of an empty file written by netCDF-C.
    data = b"CDF" + bytes([version]) + b"\x00" * 12
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/x-netcdf"


def test_netcdf_needs_a_known_version() -> None:
    assert detect_magic(b"CDF is a cumulative distribution function.") is None
    assert detect_magic(b"CDF\x04" + b"\x00" * 12) is None


@pytest.mark.parametrize(
    ("signature", "expected_mime"),
    [
        (b"\xabKTX 11\xbb\r\n\x1a\n", "image/ktx"),
        (b"\xabKTX 20\xbb\r\n\x1a\n", "image/ktx2"),
    ],
)
def test_detect_ktx_textures(signature: bytes, expected_mime: str) -> None:
    # 12-byte Khronos KTX 1.1 / KTX 2.0 identifier followed by header fields.
    data = signature + b"\x00" * 64
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["confidence"] == 1.0
    assert result["mime_type"] == expected_mime


def test_ktx_rejects_unknown_version_or_plain_text() -> None:
    assert detect_magic(b"\xabKTX 99\xbb\r\n\x1a\n" + b"\x00" * 64) is None
    assert detect_magic(b"KTX 20 is a GPU texture container format.\n") is None


@pytest.mark.parametrize("engine", [b"Standard Jet DB", b"Standard ACE DB"])
def test_detect_access_database_is_not_a_font(engine: bytes) -> None:
    data = b"\x00\x01\x00\x00" + engine + b"\x00\x01\x00\x00\x00" + bytes(512)
    result = chardet.detect(data)
    assert result["mime_type"] == "application/x-msaccess"
    assert result["encoding"] is None


def test_detect_magic_matroska_doctype() -> None:
    # The EBML header ``ffmpeg -f matroska`` writes.
    data = (
        b"\x1a\x45\xdf\xa3\xa3\x42\x86\x81\x01\x42\xf7\x81\x01\x42\xf2\x81\x04"
        b"\x42\xf3\x81\x08\x42\x82\x88matroska\x42\x87\x81\x04\x42\x85\x81\x02"
    )
    assert chardet.detect(data)["mime_type"] == "video/x-matroska"


def test_detect_magic_no_match() -> None:
    result = detect_magic(b"Hello, world! This is plain text.")
    assert result is None


def test_detect_magic_empty() -> None:
    result = detect_magic(b"")
    assert result is None


def test_detect_magic_truncated_png() -> None:
    """Partial PNG signature should not match."""
    result = detect_magic(b"\x89PN")
    assert result is None


def test_detect_magic_tar_too_short() -> None:
    """Data shorter than offset 257 + signature should not match TAR."""
    result = detect_magic(b"\x00" * 200 + b"ustar\x00")
    assert result is None


def _ogg_bos_page(packet: bytes) -> bytes:
    """Build an Ogg "beginning of stream" page holding one short packet."""
    header = b"OggS\x00\x02" + bytes(20)
    return header + bytes([1, len(packet)]) + packet


@pytest.mark.parametrize(
    ("packets", "expected_mime"),
    [
        ([b"\x80theora\x03\x02\x01"], "video/ogg"),
        ([b"\x01vorbis", b"\x80theora\x03\x02\x01"], "video/ogg"),
        ([b"\x01vorbis"], "audio/ogg"),
        ([b"OpusHead"], "audio/ogg"),
    ],
)
def test_detect_magic_ogg_codec(packets: list[bytes], expected_mime: str) -> None:
    data = b"".join(_ogg_bos_page(packet) for packet in packets)
    assert chardet.detect(data)["mime_type"] == expected_mime


def test_detect_magic_cafebabe_java_class() -> None:
    """Java class file: cafebabe with major version >= 45."""
    # Java 11 = major version 55 (0x0037), minor version 0
    data = b"\xca\xfe\xba\xbe\x00\x00\x00\x37" + b"\x00" * 8
    result = detect_magic(data)
    assert result is not None
    assert result.mime_type == "application/java-vm"


def test_detect_magic_cafebabe_macho_fat() -> None:
    """Mach-O fat binary: cafebabe with small nfat_arch."""
    # nfat_arch = 2 (typical universal binary)
    data = b"\xca\xfe\xba\xbe\x00\x00\x00\x02" + b"\x00" * 8
    result = detect_magic(data)
    assert result is not None
    assert result.mime_type == "application/x-mach-binary"


@pytest.mark.parametrize(
    ("header", "frame_length"),
    [
        # MPEG-1 Layer III, 128 kbit/s, 44.1 kHz: 144 * 128000 // 44100
        (bytes.fromhex("fffb90c4"), 417),
        # The same with the padding bit set, so one byte longer
        (bytes.fromhex("fffb92c4"), 418),
        # MPEG-2 Layer III, 64 kbit/s, 22.05 kHz: 72 * 64000 // 22050
        (bytes.fromhex("fff380c4"), 208),
        # MPEG-2.5 Layer III, 32 kbit/s, 11.025 kHz: 72 * 32000 // 11025
        (bytes.fromhex("ffe340c4"), 208),
    ],
)
def test_detect_magic_mp3_without_id3(header: bytes, frame_length: int) -> None:
    """An MP3 with no ID3 tag starts straight at its first frame."""
    frame = header + b"\x00" * (frame_length - len(header))
    result = detect_magic(frame + frame)
    assert result is not None
    assert result.mime_type == "audio/mpeg"
    # A window cut off inside the first frame is taken on the header.
    result = detect_magic(frame[:100])
    assert result is not None
    assert result.mime_type == "audio/mpeg"


@pytest.mark.parametrize(
    "data",
    [
        # Too short for a frame header
        bytes.fromhex("fffb90"),
        # No second frame where the first frame's length puts it
        bytes.fromhex("fffb90c4") + b"\x00" * 600,
        # A second frame at a different sample rate (48 kHz)
        bytes.fromhex("fffb90c4") + b"\x00" * 413 + bytes.fromhex("fffb94c4"),
        # Reserved version, Layer II, and an AAC (ADTS) header, whose
        # layer bits are always zero
        bytes.fromhex("ffeb90c4") + b"\x00" * 600,
        bytes.fromhex("fff490c4") + b"\x00" * 600,
        bytes.fromhex("fff15040") + b"\x00" * 600,
        # Free-format and forbidden bitrates, a reserved sample rate,
        # and a reserved emphasis
        bytes.fromhex("fffb00c4") + b"\x00" * 600,
        bytes.fromhex("fffbf0c4") + b"\x00" * 600,
        bytes.fromhex("fffb9cc4") + b"\x00" * 600,
        bytes.fromhex("fffb90c6") + b"\x00" * 600,
    ],
)
def test_detect_magic_mp3_rejects_other_data(data: bytes) -> None:
    assert detect_magic(data) is None


def _frames(header: str, length: int, count: int = 2) -> bytes:
    """Repeat an audio frame that starts with *header*."""
    return bytes.fromhex(header).ljust(length, b"\x00") * count


@pytest.mark.parametrize(
    ("header", "length", "mime"),
    [
        # Written by FFmpeg: AAC, AC-3 at 44.1 kHz, and Enhanced AC-3
        ("fff1504020fffc", 263, "audio/aac"),
        ("0b77b92f4c40", 416, "audio/ac3"),
        ("0b7700cf7287", 416, "audio/eac3"),
        # MPEG-2 AAC
        ("fff95080371ffc", 440, "audio/aac"),
        # AC-3 at 48 kHz, at 32 kHz, and a 44.1 kHz frame with a padding word
        ("0b77c59c1440", 768, "audio/ac3"),
        ("0b77c59c9440", 1152, "audio/ac3"),
        ("0b77b92f4d40", 418, "audio/ac3"),
    ],
)
def test_audio_frames(header: str, length: int, mime: str) -> None:
    """Frames that line up name the format, and so does one whole frame."""
    for count in (1, 2, 3):
        result = detect_magic(_frames(header, length, count))
        assert result is not None
        assert result.mime_type == mime
    # A second frame somewhere else, and a frame that is cut off
    assert detect_magic(_frames(header, length + 2)) is None
    assert detect_magic(_frames(header, length, 1)[:100]) is None


@pytest.mark.parametrize(
    "data",
    [
        # AAC: too short, a reserved sample rate, and a second frame with
        # another sample rate
        bytes.fromhex("fff15040"),
        _frames("fff1744020fffc", 263),
        _frames("fff1504020fffc", 263, 1) + _frames("fff1584020fffc", 263, 1),
        # AC-3: too short, a reserved sample rate, a reserved size, and a
        # version nobody uses
        bytes.fromhex("0b77c59c"),
        _frames("0b77c59cd440", 768),
        _frames("0b77c59c2640", 768),
        _frames("0b77c59c1450", 768),
    ],
)
def test_audio_frames_reject_other_data(data: bytes) -> None:
    assert detect_magic(data) is None


@pytest.mark.parametrize(
    ("text", "encoding"),
    [
        # An MP3 frame header in Windows-1251
        (
            "является обычным текстом на русском языке. Это простой текст.",
            "Windows-1251",
        ),
        ("явка обязательна", "Windows-1251"),
        # "яс" is an AAC sync word in Windows-1251, and the first character of
        # the last two is the AC-3 one in UTF-16-LE.
        ("ясно, что это обычный текст на русском языке.", "Windows-1251"),
        ("看过这本书的人都说写得很好，我也想看。2026\n", "utf-16-le"),
        ("看著臺北的夜景，心情就好了起來。2026\n", "utf-16-le"),
    ],
)
def test_text_that_starts_like_an_audio_frame(text: str, encoding: str) -> None:
    result = chardet.detect(text.encode(encoding))
    assert result["encoding"] == encoding
    assert result["mime_type"] == "text/plain"


def test_utf16_text_as_long_as_an_audio_frame() -> None:
    """The second and third characters read as a frame size of 160 bytes."""
    note = "看你老是加班到很晚，要注意休息。\nMeeting: 2026-01-01 12:00, room 204"
    data = f"{note:79}\n".encode("utf-16-le")
    assert len(data) == 160
    assert chardet.detect(data)["encoding"] == "utf-16-le"


@pytest.mark.parametrize("level", [1, 5, 6, 9])  # one for each header
@pytest.mark.parametrize("size", [0, 20, 3000, 100_000])
def test_zlib_stream(level: int, size: int) -> None:
    """A whole stream, as in a loose Git object, or the start of a long one."""
    text = "".join(
        f"line {i} of a file that is {i * i % 97} long\n" for i in range(3000)
    )
    data = zlib.compress(text[:size].encode(), level)
    assert chardet.detect(data) == {
        "encoding": None,
        "confidence": 1.0,
        "language": None,
        "mime_type": "application/zlib",
    }


def test_zlib_rejects_other_data() -> None:
    whole = zlib.compress(b"a short line of text that compresses a little")
    # A wrong checksum, and something after the stream, as in a disk image
    assert detect_magic(whole[:-1] + bytes([whole[-1] ^ 1])) is None
    assert detect_magic(whole + b"more data") is None
    # A stream that ends where the check stops reading, and more data
    stored = zlib.compress(b"\0" * 4085, 0)
    assert len(stored) == 4096
    assert detect_magic(stored + b"more data") is None
    # Too little of a stream to tell
    assert detect_magic(whole[:30]) is None


def test_text_that_decompresses_is_not_zlib() -> None:
    """Some text is valid compressed data for as long as it goes on."""
    data = b"x^sp;" + b"&nbsp;" * 40
    zlib.decompressobj().decompress(data)
    assert chardet.detect(data)["encoding"] == "ascii"


def test_small_zlib_stream_of_a_big_file() -> None:
    """A whole stream counts however short it is for what it holds."""
    data = zlib.compress(bytes(100_000))
    assert len(data) < 128
    assert chardet.detect(data)["mime_type"] == "application/zlib"
    # More data after a stream that holds a lot
    assert detect_magic(zlib.compress(bytes(1 << 20)) + b"koly" * 200) is None


@pytest.mark.parametrize(("signature", "mime_type"), _MAGIC_NUMBERS)
def test_every_signature_in_the_table_is_found(
    signature: bytes, mime_type: str
) -> None:
    """No entry is hidden by an earlier one or by the checks before the table."""
    result = detect_magic(signature + b"\x00" * 64)
    assert result is not None
    assert result.mime_type == mime_type


def test_detect_magic_ftyp_text_false_positive() -> None:
    """Text containing 'ftyp' at offset 4 should not match as MP4.

    ASCII bytes 0-3 produce a box_size (big-endian uint32) much larger
    than the data length, so the bounds check rejects it.
    """
    result = detect_magic(b"The ftypeface was bold and strong")
    assert result is None


@pytest.mark.parametrize(
    "data",
    [
        b"BMW makes cars.\n",
        b"MZ is a postcode area.\n",
        b"ID3 tags hold the title.\n",
        b"OTTO von Bismarck\n",
        b"OggS and fLaC are containers.\n",
        "BMW fährt schnell.\n".encode(),
        "BMW fährt schnell.\n".encode("cp1252"),
        b"BZh is where a bzip2 stream starts.\n",
        b"MThd opens a MIDI file.\n",
        b"PAR1 results are in.\n",
        b"wOFF is the WOFF tag.\n",
        b"wOF2 is the WOFF2 tag.\n",
        b"8BPS opens a PSD file.\n",
        b"qoif opens a QOI file.\n",
        b"dex\nfiles hold Android bytecode.\n",
        b"RF64 extends WAVE for large recordings.\n",
        b"fLaC is lossless audio.\n",
        b"icns files hold Mac icons.\n",
        b"ttcf opens a font collection.\n",
        b"GGUF files hold model weights.\n",
        b"FLV was the Flash video format.\n",
        b"MSCF opens a Cabinet file.\n",
        b"NIBArchive files hold Mac interfaces.\n",
        b"\n\r\r\nMangled line endings.\n",
        # The first four bytes match a pcap file's
        "〔촬영〕 서울에서\n".encode("euc-kr"),
        "悦病\n".encode("gb18030"),
    ],
)
def test_detect_magic_short_signature_on_text_rejected(data: bytes) -> None:
    """A short printable signature is a word when the window is plain text."""
    assert detect_magic(data) is None


@pytest.mark.parametrize(
    ("data", "encoding"),
    [
        # Voyager carries the song. This line only carries its title.
        (b"ID3 title: \x1b[01;31m\x1b[KIzlel e Delyo Haydutin\x1b[m\x1b[K\n", "ascii"),
        ("OTTO \x1b[31mMüller\x1b[0m\n".encode(), "utf-8"),
        (b"MZ \x1b]8;;https://example.org\x07link\x1b]8;;\x07\n", "ascii"),
    ],
)
def test_short_signature_in_terminal_output(data: bytes, encoding: str) -> None:
    result = chardet.detect(data)
    assert result["encoding"] == encoding
    assert result["mime_type"] == "text/plain"


@pytest.mark.parametrize("suffix", [b"\x1b[31mred\x1b[0m\x00", b"\x1b\x01"])
def test_short_signature_with_other_controls(suffix: bytes) -> None:
    result = detect_magic(b"ID3" + suffix)
    assert result is not None
    assert result.mime_type == "audio/mpeg"


@pytest.mark.parametrize(
    ("text", "encoding"),
    [
        ("GIF89a is the header of an animated image.\n", "ascii"),
        ("GIF87a\nGIF89a\nPNG\nJPEG\n", "ascii"),
        ("GIF89a, GIF87a and PNG are image formats.\n", "ascii"),
        ("%PDF-specific settings\n\\pdfcompresslevel=9\n", "ascii"),
        ("ARROW1 is the magic string of an Arrow file.\n", "ascii"),
        ("ARROW1 is the magic \u2014 see the Arrow docs for details.", "utf-8"),
        ("bplist00 opens a binary property list.\n", "ascii"),
        ("x^2 + y^2 = z^2\n", "ascii"),
        ("x^n\n", "ascii"),
        ("x^2 is how you write a square. " * 30, "ascii"),
        ("AT&TFORM 1099 is a tax document\n", "ascii"),
        ("bplist00 f\u00fcr Anf\u00e4nger, kurz erkl\u00e4rt.\n", "cp1252"),
        (
            "!<arch>\nis how an ar archive starts, explained at some length"
            " in this document.\n",
            "ascii",
        ),
    ],
)
def test_long_signature_at_the_start_of_a_text(text: str, encoding: str) -> None:
    """A text about a format can start with the format's signature."""
    data = text.encode(encoding)
    assert detect_magic(data) is None
    result = chardet.detect(data)
    assert result["mime_type"] == "text/plain"
    assert result["encoding"] is not None
    assert data.decode(result["encoding"]) == text


@pytest.mark.parametrize(
    ("data", "expected_mime"),
    [
        # Header, logical screen descriptor, trailer
        (b"GIF89a\x01\x00\x01\x00\x00\x00\x00;", "image/gif"),
        # Header, descriptor with a 2-color global color table, trailer
        (b"GIF87a\x01\x00\x01\x00\x80\x00\x00" + b"\x00" * 6 + b";", "image/gif"),
        # A stray byte where the first block should start
        (b"GIF89a\x0a\x00\x0a\x00\x00\x00\x00\x01,", "image/gif"),
        (b"%PDF-1.7\n1 0 obj\n(Hello)\nendobj\n%%EOF\n", "application/pdf"),
        # Damaged versions
        (b"%PDF- 1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n", "application/pdf"),
        (b"%PDF-1,4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n", "application/pdf"),
        (
            b"ARROW1\x00\x00\xff\xff\xff\xff\x08\x00\x00\x00",
            "application/vnd.apache.arrow.file",
        ),
        # The padding may hold any value
        (
            b"ARROW1\x01\x02\xff\xff\xff\xff\x08\x00\x00\x00",
            "application/vnd.apache.arrow.file",
        ),
        (
            b"!<arch>\nfile.txt/       0           0     0     100644  "
            b"4         `\ndata",
            "application/x-archive",
        ),
        (plistlib.dumps("hello", fmt=plistlib.FMT_BINARY), "application/x-bplist"),
        (
            plistlib.dumps("\u4f60\u597d" * 7, fmt=plistlib.FMT_BINARY),
            "application/x-bplist",
        ),
        # Cut off before the first byte that tells the format from text
        (b"GIF89a", "image/gif"),
        (b"%PDF-", "application/pdf"),
        (b"!<arch>\nfile.txt/       0  ", "application/x-archive"),
        (b"bplist00Uhello", "application/x-bplist"),
    ],
)
def test_long_signature_of_a_real_file(data: bytes, expected_mime: str) -> None:
    result = detect_magic(data)
    assert result is not None
    assert result.mime_type == expected_mime


_CONTROL_BYTES = [b"\x00", b"\x0b", b"\x0c", b"\x1b", b"\x7f"]


@pytest.mark.parametrize("control", _CONTROL_BYTES)
def test_detect_magic_short_signature_control_byte_in_gate(control: bytes) -> None:
    """A control byte in the last byte the gate reads keeps the signature."""
    data = b"MZ is a postcode area.".ljust(_TEXT_GATE_BYTES - 1) + control + b"\n"
    result = detect_magic(data)
    assert result is not None
    assert result.mime_type == "application/vnd.microsoft.portable-executable"


@pytest.mark.parametrize("control", _CONTROL_BYTES)
def test_detect_magic_short_signature_control_byte_past_gate(control: bytes) -> None:
    """A control byte past the bytes the gate reads leaves the text as text."""
    data = b"MZ is a postcode area.".ljust(_TEXT_GATE_BYTES) + control + b"\n"
    assert detect_magic(data) is None


@pytest.mark.parametrize("signature", sorted(_TEXT_PLAUSIBLE_PREFIXES))
def test_detect_magic_bare_short_signature_is_text(signature: bytes) -> None:
    """A window holding only a short printable signature reads as text.

    Accepted on purpose: with no header bytes after it, nothing tells the
    signature apart from a word.
    """
    assert detect_magic(signature) is None


@pytest.mark.parametrize(
    "lead",
    [b"\xef\xbb\xbf", b" ", b"\n", b"\r\n\r\n", b"\xef\xbb\xbf\r\n", b"\n" * 500],
)
@pytest.mark.parametrize("comment", [b"%\xe2\xe3\xcf\xd3\n", b""])
def test_pdf_after_bom_or_white_space(lead: bytes, comment: bytes) -> None:
    """Some programs write a BOM or blank lines first, and PDF readers skip them.

    Most PDFs have a comment with non-ASCII bytes, but it is optional.
    """
    data = lead + b"%PDF-1.4\n" + comment + b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/pdf"


@pytest.mark.parametrize(
    "text",
    [
        # A PDF header that is quoted, unfinished, or too far down
        b"\n%PDF-1.4 is the first line of an old PDF\n",
        b"\n%PDF-1.x\n",
        b"  %PDF-\n",
        b"\nA PDF starts like this:\n%PDF-1.4\n",
        b"\n" * 1100 + b"%PDF-1.4\n",
        # Words that are also signatures
        b"old_moov.mp4\nnew_mdat.bin\n",
        b"new_mdat.bin\n",
        b"\x1b[0mmoov is where a QuickTime file has its index\x1b[0m\n",
        b"true\n",
        b"true\x00false\x00" + b"true or false " * 20,
        b"RIFX is the big-endian RIFF\n",
    ],
)
def test_text_near_a_signature_stays_text(text: bytes) -> None:
    """Text that holds part of one of these signatures is still ASCII."""
    assert detect_magic(text) is None
    assert chardet.detect(text)["encoding"] == "ascii"


def test_file_list_separated_by_nulls_is_not_quicktime() -> None:
    """The null after a three-letter name is where a size ends."""
    data = b"foo\0mdat_reader_test.c\0" + b"a_much_longer_file_name.c\0" * 4
    assert chardet.detect(data)["encoding"] == "ascii"


def test_utf8_bom_only_yields_to_a_pdf() -> None:
    """Other signatures do not have to be at the start, so text can hold them."""
    data = codecs.BOM_UTF8 + b"a" * 254 + b"ustar is an archive format.\n"
    assert chardet.detect(data)["encoding"] == "UTF-8-SIG"


def test_detect_magic_ftyp_ascii_prefix_rejected() -> None:
    """ASCII characters in bytes 0-3 produce box_size >> len(data)."""
    # "abcd" = 0x61626364 = ~1.6 billion, far exceeding the 16-byte input
    result = detect_magic(b"abcdftypisom" + b"\x00" * 4)
    assert result is None


@pytest.mark.parametrize(
    ("brand", "expected_mime"),
    [
        (b"isom", "video/mp4"),
        (b"avif", "image/avif"),
        (b"heic", "image/heic"),
        (b"M4A ", "audio/mp4"),
        (b"3gp4", "video/3gpp"),
        (b"3gp9", "video/3gpp"),
        (b"3g2a", "video/3gpp2"),
        (b"3g2b", "video/3gpp2"),
        (b"3g2c", "video/3gpp2"),
        (b"qt  ", "video/quicktime"),
    ],
)
def test_detect_magic_ftyp_truncated_prefix(brand: bytes, expected_mime: str) -> None:
    """A prefix cut off inside the ftyp box still names the format.

    Sniffing callers hand over the first bytes of a file, and a small
    ``max_bytes`` cuts the window the same way.  The major brand at
    bytes 8-11 is all the classification reads, so a 24-byte ftyp box
    whose compatible brands fall past the window must not lose the
    answer -- the 12-byte MP4 prefix otherwise reads as UTF-16-LE text.
    """
    data = b"\x00\x00\x00\x18ftyp" + brand
    result = detect_magic(data)
    assert result is not None
    assert result.mime_type == expected_mime
    assert chardet.detect(data)["mime_type"] == expected_mime
    assert chardet.detect(data + b"\x00" * 100, max_bytes=12)["mime_type"] == (
        expected_mime
    )


@pytest.mark.parametrize("box_size", [0, 1, 7, 1025])
def test_detect_magic_ftyp_implausible_box_size_rejected(box_size: int) -> None:
    """A size under 8, or far past both the window and any real box."""
    data = box_size.to_bytes(4, "big") + b"ftypisom" + b"\x00" * 16
    assert detect_magic(data) is None


@pytest.mark.parametrize(
    "data",
    [
        b"BM",
        b"BMI = weight / height^2\n",
        b"BMW 320i, 2019, 45000 km\n",
        # Byte 14 is a known size ("0" is 48, "l" is 108), but no NULs follow
        b"BM-2024-11-14 03:00 build log\n",
        b"BMW_export.html is ready\n",
        b"BM" + b"\x00" * 12 + b"\x29\x00\x00\x00",
    ],
)
def test_detect_magic_bmp_text_false_positive(data: bytes) -> None:
    """Text that starts with "BM" is not a BMP image.

    Without a known DIB header size at offset 14, the two-letter signature
    is just the start of a word.
    """
    assert detect_magic(data) is None


def test_detect_magic_matlab_needs_version() -> None:
    """Text about MATLAB is text, also when it is longer than the header."""
    assert detect_magic(b"MATLAB 5.0 MAT-file, Platform: GLNX86") is None
    assert detect_magic(b"MATLAB is a programming language.\n" * 8) is None


def test_detect_matlab_file_that_reads_as_utf16() -> None:
    """The nulls after the header text used to pass for UTF-16.

    This is what ``scipy.io.savemat(file, {"x": [[1, 2, 3]]})`` writes.
    """
    header = (
        b"MATLAB 5.0 MAT-file Platform: posix, Created on: Wed Dec 30 20:57:53 2026"
    )
    matrix = struct.pack(
        "<11I4s2I3q",
        *(14, 72, 6, 8, 14, 0, 5, 8, 1, 3, 0x10001),  # type, flags and shape
        b"x",
        *(12, 24),  # three int64 values follow
        *(1, 2, 3),
    )
    result = chardet.detect(header.ljust(116) + b"\x00" * 8 + b"\x00\x01IM" + matrix)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/x-matlab-data"


@pytest.mark.parametrize(
    "data",
    [
        b"BLENDER is a 3D creation suite.\n",
        b"BLENDER-v402 release notes\n",
        b"BLENDER-x402REND" + b"\x00" * 32,
        b"BLENDER-v40xREND" + b"\x00" * 32,
        b"BLENDER-v402",
        b"BLENDER17-01v0500 release notes\n",
        b"BLENDER17-01v050xREND" + b"\x00" * 32,
        b"BLENDER17-01v0500",
    ],
)
def test_detect_magic_blender_text_false_positive(data: bytes) -> None:
    """Text that starts with "BLENDER" is not a Blender file.

    A .blend header is the signature, a pointer-size byte, a byte-order
    byte, a three-digit version, and then the first data block; anything
    shorter or looser is just the start of a sentence about Blender.
    """
    assert detect_magic(data) is None


def test_detect_magic_dicom_needs_file_meta_element() -> None:
    """A bare "DICM" at offset 128 is not a DICOM file.

    A text file can hold those four letters there; a Part 10 file follows
    them with an element of group 0002.
    """
    assert detect_magic(b"a" * 128 + b"DICM and then some text\n") is None
    assert detect_magic(b"\x00" * 128 + b"DICM") is None


@pytest.mark.parametrize(
    "data",
    [
        b"TZif is the format of the files in /usr/share/zoneinfo.\n",
        b"The signature of an ICC profile is \nacsp, at offset 36.\n",
    ],
)
def test_detect_magic_tzif_and_icc_text(data: bytes) -> None:
    """Text about the formats is text."""
    assert detect_magic(data) is None


@pytest.mark.parametrize(
    "name",
    [
        b"BMW/readme.txt",
        # 15 bytes: the last one and the name field's NULs sit at offset 14
        # and read as a DIB header size ("l" is 108, "4" is 52)
        b"BMW/config.yaml",
        b"BMI_results.xml",
        b"BMX/tracks_2024",
    ],
)
def test_detect_magic_bm_tar_member_is_tar(name: bytes) -> None:
    """A TAR whose first member name starts with "BM" is still a TAR."""
    data = name.ljust(257, b"\x00") + b"ustar\x00" + b"\x00" * 8
    result = detect_magic(data)
    assert result is not None
    assert result.mime_type == "application/x-tar"


@pytest.mark.parametrize(
    "name",
    [
        "MZreadme.txt",
        "MZ" + "a" * 62,  # fills the DOS header, e_lfanew included
        "MZ" + "a" * 80 + ".txt",
        "ID3notes.txt",
        "%PDF-report.txt",
        "PAR1.csv",
        "icns/app.icns",
        "GGUF-notes.txt",
        "DDS |",  # name padding supplies the zero bytes of the DDS header size
        "new_mdat.bin",  # an old QuickTime file has "mdat" at offset 4 too
    ],
)
@pytest.mark.parametrize("archive_format", [tarfile.USTAR_FORMAT, tarfile.GNU_FORMAT])
def test_tar_member_signature_does_not_override_archive(
    name: str, archive_format: int
) -> None:
    header = tarfile.TarInfo(name).tobuf(format=archive_format)
    result = detect_magic(header)
    assert result is not None
    assert result.mime_type == "application/x-tar"


def test_tar_with_legacy_signed_checksum_takes_precedence() -> None:
    header = bytearray(
        tarfile.TarInfo("ID3-caf\u00e9.txt").tobuf(format=tarfile.USTAR_FORMAT)
    )
    header[148:156] = b" " * 8
    checksum = sum(byte if byte < 128 else byte - 256 for byte in header)
    header[148:156] = f"{checksum:06o}\0 ".encode("ascii")
    result = detect_magic(bytes(header))
    assert result is not None
    assert result.mime_type == "application/x-tar"


@pytest.mark.parametrize("checksum", [b"invalid!", b"000000\0 "])
def test_tar_marker_without_valid_checksum_does_not_override_png(
    checksum: bytes,
) -> None:
    data = bytearray(512)
    data[:8] = b"\x89PNG\r\n\x1a\n"
    data[148:156] = checksum
    data[257:263] = b"ustar\0"
    result = detect_magic(bytes(data))
    assert result is not None
    assert result.mime_type == "image/png"


def _portable_executable() -> bytes:
    data = bytearray(1024)
    data[:2] = b"MZ"
    data[60:64] = struct.pack("<I", 0x200)
    data[0x200:0x204] = b"PE\x00\x00"
    return bytes(data)


def _jar() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        # ZipInfo's date is always 1980.  Given only a name, writestr() uses the
        # current time, which ends up in the test's name, and pytest-xdist stops
        # when its workers disagree about that.
        archive.writestr(zipfile.ZipInfo("META-INF/MANIFEST.MF"), bytes(600))
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("data", "mime_type"),
    [
        (_portable_executable(), "application/vnd.microsoft.portable-executable"),
        (b"DDS " + struct.pack("<3I", 124, 0x100F, 64), "image/vnd.ms-dds"),
        (b"\x7fELF\x02\x01\x01", "application/x-elf"),
        (b"%PDF-1.7\n%", "application/pdf"),
        (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "image/png"),
        (_jar(), "application/java-archive"),
        (b"\x1f\x8b\x08\x04", "application/gzip"),
        (b"dex\n035\x00", "application/vnd.android.dex"),
    ],
)
def test_tar_header_stamped_into_another_format(data: bytes, mime_type: str) -> None:
    """A valid TAR header does not hide what the file really is.

    The bytes a TAR header needs are free in all of these formats, so a
    caller that screens uploads on ``mime_type`` must still see the
    executable.
    """
    stamped = bytearray(data.ljust(512, b"\x00"))
    stamped[257:265] = b"ustar\x0000"
    stamped[148:156] = b" " * 8
    stamped[148:156] = b"%06o\x00 " % sum(stamped[:512])
    # tarfile checks the checksum, so this raises if the stamp is not valid.
    tarfile.TarInfo.frombuf(bytes(stamped[:512]), "latin-1", "strict")
    result = detect_magic(bytes(stamped))
    assert result is not None
    assert result.mime_type == mime_type


def _make_zip_local_entry(filename: bytes, content: bytes = b"") -> bytes:
    """Build a minimal ZIP local file header + content (no compression)."""
    return (
        struct.pack(
            "<4sHHHHHIIIHH",
            b"PK\x03\x04",  # signature
            20,  # version needed
            0,  # flags
            0,  # compression (store)
            0,  # mod time
            0,  # mod date
            0,  # crc32
            len(content),  # compressed size
            len(content),  # uncompressed size
            len(filename),  # filename length
            0,  # extra field length
        )
        + filename
        + content
    )


class TestZipSubtypeDetection:
    """Test ZIP-based format sub-detection."""

    # --- Office Open XML ---

    def test_xlsx_detected(self) -> None:
        data = _make_zip_local_entry(b"[Content_Types].xml") + _make_zip_local_entry(
            b"xl/workbook.xml"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    def test_docx_detected(self) -> None:
        data = _make_zip_local_entry(b"[Content_Types].xml") + _make_zip_local_entry(
            b"word/document.xml"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

    def test_pptx_detected(self) -> None:
        data = _make_zip_local_entry(b"[Content_Types].xml") + _make_zip_local_entry(
            b"ppt/presentation.xml"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )

    def test_ooxml_with_rels_first(self) -> None:
        """OOXML where _rels/.rels comes before xl/ — still detected."""
        data = (
            _make_zip_local_entry(b"_rels/.rels")
            + _make_zip_local_entry(b"[Content_Types].xml")
            + _make_zip_local_entry(b"xl/workbook.xml")
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    # --- Java JAR ---

    def test_jar_detected(self) -> None:
        data = _make_zip_local_entry(
            b"META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\r\n"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/java-archive"

    # --- Android APK ---

    def test_apk_detected(self) -> None:
        data = _make_zip_local_entry(b"AndroidManifest.xml", b"\x00" * 20)
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/vnd.android.package-archive"

    @pytest.mark.parametrize(
        "entries",
        [
            ["AndroidManifest.xml", "classes.dex", "META-INF/MANIFEST.MF"],
            ["META-INF/MANIFEST.MF", "AndroidManifest.xml", "classes.dex"],
            ["classes.dex", "META-INF/MANIFEST.MF", "AndroidManifest.xml"],
        ],
    )
    def test_signed_apk_is_not_a_jar(self, entries: list[str]) -> None:
        """A signed APK stays an APK regardless of its JAR manifest's order."""
        content = {
            "AndroidManifest.xml": b"\x00" * 20,
            "classes.dex": b"dex\n035\x00" + b"\x00" * 20,
            "META-INF/MANIFEST.MF": b"Manifest-Version: 1.0\r\n",
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name in entries:
                archive.writestr(name, content[name])
        result = chardet.detect(buffer.getvalue())
        assert result["mime_type"] == "application/vnd.android.package-archive"

    @pytest.mark.parametrize(
        "entries",
        [
            # The layout the Android Gradle plugin writes: the manifest
            # first, then the library markers.
            [b"AndroidManifest.xml", b"R.txt", b"classes.jar"],
            # A library with a JAR manifest in front
            [b"META-INF/MANIFEST.MF", b"AndroidManifest.xml", b"classes.jar"],
            [b"R.txt", b"AndroidManifest.xml", b"classes.jar"],
            [b"classes.jar", b"AndroidManifest.xml"],
            # R.txt alone in the window: a library archive whose
            # classes.jar starts past the scan limit looks like this.
            [b"AndroidManifest.xml", b"R.txt"],
            [
                b"AndroidManifest.xml",
                b"META-INF/com/android/build/gradle/aar-metadata.properties",
            ],
        ],
    )
    def test_aar_is_not_an_apk(self, entries: list[bytes]) -> None:
        """An Android library archive (.aar) is not an installable APK.

        It holds the same root AndroidManifest.xml, so the manifest alone
        cannot name the package type; classes.jar and the AAR metadata
        entry only occur in the library layout.
        """
        data = b"".join(_make_zip_local_entry(name, b"\x00" * 20) for name in entries)
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"

    @pytest.mark.parametrize(
        "entries",
        [
            [b"AndroidManifest.xml", b"R.txt", b"classes.dex"],
            [b"R.txt", b"AndroidManifest.xml", b"resources.arsc"],
            [b"AndroidManifest.xml", b"R.txt", b"classes2.dex"],
        ],
    )
    def test_apk_with_root_r_txt_stays_an_apk(self, entries: list[bytes]) -> None:
        """An APK can carry a root R.txt; its dex/resources decide."""
        data = b"".join(_make_zip_local_entry(name, b"\x00" * 20) for name in entries)
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/vnd.android.package-archive"

    # --- EPUB ---

    def test_epub_detected(self) -> None:
        data = _make_zip_local_entry(
            b"mimetype", b"application/epub+zip"
        ) + _make_zip_local_entry(b"META-INF/container.xml")
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/epub+zip"

    def test_epub_via_mimetype(self) -> None:
        """A chapter before container.xml can push it past the ZIP scan limit."""
        data = (
            _make_zip_local_entry(b"mimetype", b"application/epub+zip")
            + _make_zip_local_entry(b"chapter.xhtml", b"<p>Text</p>" * 500)
            + _make_zip_local_entry(b"META-INF/container.xml")
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/epub+zip"

    def test_epub_mimetype_must_be_first(self) -> None:
        data = _make_zip_local_entry(b"notes.txt") + _make_zip_local_entry(
            b"mimetype", b"application/epub+zip"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"

    def test_epub_via_container_xml(self) -> None:
        """EPUB detected by META-INF/container.xml even without mimetype entry."""
        data = _make_zip_local_entry(b"META-INF/container.xml")
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/epub+zip"

    # --- Python wheel ---

    def test_wheel_detected(self) -> None:
        data = _make_zip_local_entry(
            b"chardet-7.0.0.dist-info/WHEEL", b"Wheel-Version: 1.0\r\n"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/x-wheel+zip"

    def test_wheel_detected_via_metadata(self) -> None:
        data = _make_zip_local_entry(
            b"chardet-7.0.0.dist-info/METADATA", b"Name: chardet\r\n"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/x-wheel+zip"

    @pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
    def test_wheel_detected_after_zip64_entry(self, compression: int) -> None:
        """A streamed wheel member can use a ZIP64 header even when it is small."""
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=compression) as archive:
            info = zipfile.ZipInfo("demo/__init__.py")
            info.compress_type = compression
            info.extra = struct.pack("<HH", 0xCAFE, 0)
            with archive.open(info, "w", force_zip64=True) as source:
                source.write(b'"""Example package."""\n')
            archive.writestr("demo-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\n")
        data = output.getvalue()
        assert chardet.detect(data)["mime_type"] == "application/x-wheel+zip"

    def test_wheel_detected_after_zip64_local_header(self) -> None:
        """A ZIP64 local header can follow an unrelated extra field."""
        payload = _make_zip_local_entry(b"xl/workbook.xml")
        extra = struct.pack(
            "<HH2sHHQQ", 0xCAFE, 2, b"ok", 1, 16, len(payload), len(payload)
        )
        header = bytearray(_make_zip_local_entry(b"data.bin"))
        header[4:6] = (45).to_bytes(2, "little")
        header[18:26] = b"\xff" * 8
        header[28:30] = len(extra).to_bytes(2, "little")
        data = bytes(header) + extra + payload
        data += _make_zip_local_entry(b"demo-1.0.dist-info/WHEEL")
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/x-wheel+zip"

    @pytest.mark.parametrize(
        "extra",
        [
            b"",
            struct.pack("<HH", 0xCAFE, 8),
            struct.pack("<HHQ", 0x0001, 8, 5),
            struct.pack("<HHQQ", 0x0001, 16, 2**64 - 1, 2**64 - 1),
        ],
    )
    def test_zip64_unavailable_entry_data_does_not_scan_payload(
        self, extra: bytes
    ) -> None:
        """Do not scan payloads with missing sizes or data extending past the window."""
        header = bytearray(_make_zip_local_entry(b"data.bin"))
        header[18:26] = b"\xff" * 8
        header[28:30] = len(extra).to_bytes(2, "little")
        data = bytes(header) + extra + _make_zip_local_entry(b"xl/workbook.xml")
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"

    def test_zip64_payload_is_not_scanned_for_entry_names(self) -> None:
        output = io.BytesIO()
        with (
            zipfile.ZipFile(output, "w") as archive,
            archive.open("data.bin", "w", force_zip64=True) as source,
        ):
            source.write(_make_zip_local_entry(b"xl/workbook.xml"))
        result = detect_magic(output.getvalue())
        assert result is not None
        assert result.mime_type == "application/zip"

    def test_nested_dist_info_is_plain_zip(self) -> None:
        """A zipped virtual environment is not a wheel archive."""
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(
                "venv/lib/python3.12/site-packages/demo-1.0.dist-info/WHEEL",
                "Wheel-Version: 1.0\n",
            )
        data = output.getvalue()
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"
        assert chardet.detect(data)["mime_type"] == "application/zip"

    # --- OpenDocument ---

    @pytest.mark.parametrize(
        "mime",
        ["application/vnd.oasis.opendocument.text", "application/epub+zip"],
    )
    def test_streamed_mimetype(self, mime: str) -> None:
        """Writing to a pipe puts the size after the stored mimetype entry."""

        class Pipe(io.BytesIO):
            def seek(self, _offset: int, _whence: int = 0, /) -> int:
                raise io.UnsupportedOperation

        output = Pipe()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr("mimetype", mime)
        data = output.getvalue()

        assert chardet.detect(data)["mime_type"] == mime
        truncated = data[: data.index(b"PK\x07\x08")]
        assert chardet.detect(truncated)["mime_type"] == "application/zip"

    @pytest.mark.parametrize("streamed", [False, True])
    def test_zip64_mimetype(self, *, streamed: bool) -> None:
        mime = b"application/vnd.oasis.opendocument.text"
        # Python 3.10's zipfile writes small sizes back into the local header
        # even with force_zip64=True. Exercise the sentinels directly.
        size = 0 if streamed else len(mime)
        extra = struct.pack("<HHQQ", 1, 16, size, size)
        header = bytearray(_make_zip_local_entry(b"mimetype"))
        header[4:6] = (45).to_bytes(2, "little")
        header[18:26] = b"\xff" * 8
        header[28:30] = len(extra).to_bytes(2, "little")
        if streamed:
            # A descriptor signature can be part of the payload itself.
            header[6:8] = (8).to_bytes(2, "little")
            data = bytes(header) + extra + mime + b"PK\x07\x08more"
            assert chardet.detect(data)["mime_type"] == "application/zip"
        else:
            data = bytes(header) + extra + mime
            assert chardet.detect(data)["mime_type"] == mime.decode("ascii")
            assert chardet.detect(data[:-1])["mime_type"] == "application/zip"

    def test_odt_detected(self) -> None:
        data = _make_zip_local_entry(
            b"mimetype", b"application/vnd.oasis.opendocument.text"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/vnd.oasis.opendocument.text"

    def test_ods_detected(self) -> None:
        data = _make_zip_local_entry(
            b"mimetype", b"application/vnd.oasis.opendocument.spreadsheet"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/vnd.oasis.opendocument.spreadsheet"

    def test_odp_detected(self) -> None:
        data = _make_zip_local_entry(
            b"mimetype", b"application/vnd.oasis.opendocument.presentation"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/vnd.oasis.opendocument.presentation"

    def test_odg_detected(self) -> None:
        data = _make_zip_local_entry(
            b"mimetype", b"application/vnd.oasis.opendocument.graphics"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/vnd.oasis.opendocument.graphics"

    @pytest.mark.parametrize(
        "kind", ["text", "spreadsheet", "presentation", "graphics"]
    )
    def test_opendocument_template(self, kind: str) -> None:
        """LibreOffice templates store their own MIME type in the ZIP."""
        mime = f"application/vnd.oasis.opendocument.{kind}-template"
        data = _make_zip_local_entry(b"mimetype", mime.encode("ascii"))
        assert chardet.detect(data)["mime_type"] == mime

    @pytest.mark.parametrize("kind", ["chart", "image", "text-master"])
    def test_opendocument_odfpy(self, kind: str) -> None:
        """Files written by odfpy store their MIME type in the first entry."""
        mime = f"application/vnd.oasis.opendocument.{kind}"
        data = _make_zip_local_entry(b"mimetype", mime.encode("ascii"))
        assert chardet.detect(data)["mime_type"] == mime

    @pytest.mark.parametrize(
        "kind",
        [
            "base",
            "chart-template",
            "formula",
            "formula-template",
            "image-template",
            "text-master-template",
            "text-web",
        ],
    )
    def test_opendocument_other_registered_types(self, kind: str) -> None:
        """The rest of the OpenDocument types that IANA lists."""
        mime = f"application/vnd.oasis.opendocument.{kind}"
        data = _make_zip_local_entry(b"mimetype", mime.encode("ascii"))
        assert chardet.detect(data)["mime_type"] == mime

    # --- False positive resistance ---

    @pytest.mark.parametrize(
        "filename",
        [
            b"META-INF/MANIFEST.MF.bak",
            b"AndroidManifest.xml.bak",
            b"META-INF/container.xml.bak",
        ],
    )
    def test_backup_marker_is_not_a_subtype(self, filename: bytes) -> None:
        """A backup of a format marker does not turn a plain ZIP into that format."""
        result = detect_magic(_make_zip_local_entry(filename, b"backup"))
        assert result is not None
        assert result.mime_type == "application/zip"

    def test_zip_pk_in_file_content_not_misclassified(self) -> None:
        """PK signature inside stored file content must not cause false match.

        A plain ZIP containing a data.bin entry whose content includes a
        fake local file header with an xl/ filename should still be
        classified as plain ZIP, not XLSX.
        """
        fake_header = _make_zip_local_entry(b"xl/workbook.xml")
        data = _make_zip_local_entry(b"data.bin", content=fake_header)
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"

    # --- Plain ZIP fallbacks ---

    def test_plain_zip(self) -> None:
        data = _make_zip_local_entry(b"readme.txt", b"hello")
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"

    def test_zip_no_matching_entries(self) -> None:
        """ZIP with only non-matching entries is plain ZIP."""
        data = _make_zip_local_entry(b"readme.txt", b"hello") + _make_zip_local_entry(
            b"data.csv", b"a,b,c"
        )
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"

    def test_truncated_zip_is_still_zip(self) -> None:
        """ZIP header with too little data is plain ZIP."""
        data = b"PK\x03\x04" + b"\x00" * 8
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"

    def test_zip_entry_name_truncated(self) -> None:
        """ZIP entry with name_len extending past end of data is plain ZIP."""
        # Build a header claiming a 100-byte filename, but only provide 5 bytes
        data = (
            struct.pack(
                "<4sHHHHHIIIHH",
                b"PK\x03\x04",
                20,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                100,  # name_len = 100
                0,
            )
            + b"xl/wo"
        )  # only 5 bytes of the "filename"
        result = detect_magic(data)
        assert result is not None
        assert result.mime_type == "application/zip"


@pytest.mark.parametrize("level", [1, 6, 9])
def test_small_gzip_file_is_not_utf16_text(level: int) -> None:
    data = gzip.compress(b"hello world\n", compresslevel=level, mtime=0)
    result = chardet.detect(data)
    assert result["encoding"] is None
    assert result["mime_type"] == "application/gzip"


def test_utf16_text_starting_with_gzip_magic_stays_text() -> None:
    text = "\u8b1f" + "plain english words follow here. " * 3
    result = chardet.detect(text.encode("utf-16-le"))
    assert result["mime_type"] == "text/plain"
    assert result["encoding"] == "utf-16-le"
