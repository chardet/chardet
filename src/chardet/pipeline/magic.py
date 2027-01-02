"""Magic number detection for binary file types.

Note: ``from __future__ import annotations`` is intentionally omitted because
this module is compiled with mypyc, which does not support PEP 563 string
annotations.
"""

import codecs
import zlib

from chardet._utils import count_deleted
from chardet.pipeline import ASCII_TEXT_BYTES, HIGH_BYTES, DetectionResult
from chardet.pipeline.ascii import ansi_sequence_spans

# (prefix_bytes, mime_type) — longest prefix first to avoid shorter prefixes
# shadowing longer ones. All entries match at offset 0.
# Formats with sub-type logic (ftyp, RIFF, FORM, ZIP) are handled separately,
# and so are BMP and DDS, whose signatures need a header check.
_MAGIC_NUMBERS: tuple[tuple[bytes, str], ...] = (
    # Images
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"MM\x00\x2a", "image/tiff"),
    (b"II\x2a\x00", "image/tiff"),
    # BigTIFF carries version 43 in place of classic TIFF's 42
    (b"MM\x00\x2b", "image/tiff"),
    (b"II\x2b\x00", "image/tiff"),
    (b"8BPS", "image/vnd.adobe.photoshop"),
    # OpenEXR: the magic number, then the version byte, always 2
    (b"\x76\x2f\x31\x01\x02", "image/x-exr"),
    (b"qoif", "image/qoi"),
    # Khronos KTX 1.1 and KTX 2.0 texture containers
    (b"\xabKTX 11\xbb\r\n\x1a\n", "image/ktx"),
    (b"\xabKTX 20\xbb\r\n\x1a\n", "image/ktx2"),
    (b"\xff\xd8\xff", "image/jpeg"),
    # JPEG XL: 12-byte container signature (must precede the 2-byte codestream)
    (
        b"\x00\x00\x00\x0c\x4a\x58\x4c\x20\x0d\x0a\x87\x0a",
        "image/jxl",
    ),
    # JPEG XL: 2-byte codestream signature
    (b"\xff\x0a", "image/jxl"),
    (
        b"\x00\x00\x01\x00",
        "image/vnd.microsoft.icon",
    ),  # ICO (not TTF — TTF is \x00\x01\x00\x00)
    (b"icns", "image/x-icns"),
    # Audio/Video
    (b"ID3", "audio/mpeg"),
    (b"MThd", "audio/midi"),
    (b"OggS", "audio/ogg"),
    (b"RF64\xff\xff\xff\xffWAVEds64", "audio/wav"),
    (b"fLaC", "audio/flac"),
    (b"\x1a\x45\xdf\xa3", "video/webm"),
    (b"FLV\x01", "video/x-flv"),
    # ASF, the container for WMV and WMA: the GUID of its header object
    (
        b"\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6\xd9\x00\xaa\x00\x62\xce\x6c",
        "application/vnd.ms-asf",
    ),
    # Archives (ZIP handled separately below for subtype detection)
    (b"\x1f\x8b", "application/gzip"),
    (b"BZh", "application/x-bzip2"),
    (b"\xfd7zXZ\x00", "application/x-xz"),
    (b"7z\xbc\xaf\x27\x1c", "application/x-7z-compressed"),
    (b"Rar!\x1a\x07\x01\x00", "application/vnd.rar"),
    (b"Rar!\x1a\x07\x00", "application/vnd.rar"),
    (b"\x28\xb5\x2f\xfd", "application/zstd"),
    # An empty ZIP starts at its end-of-central-directory record: no local
    # file header exists for the subtype scan below to find.
    (b"PK\x05\x06", "application/zip"),
    (b"\x04\x22\x4d\x18", "application/x-lz4"),
    # Snappy framed format: the stream identifier chunk, which every
    # framed stream (such as a .sz file) starts with
    (b"\xff\x06\x00\x00sNaPpY", "application/x-snappy-framed"),
    # Cabinet: the reserved field after the letters is always zero
    (b"MSCF\x00\x00\x00\x00", "application/vnd.ms-cab-compressed"),
    # A Debian package is an ar archive whose first member is "debian-binary"
    (b"!<arch>\ndebian-binary", "application/vnd.debian.binary-package"),
    (b"!<arch>\n", "application/x-archive"),
    # RPM: the file format version, 3 or 4, follows the signature
    (b"\xed\xab\xee\xdb\x03", "application/x-rpm"),
    (b"\xed\xab\xee\xdb\x04", "application/x-rpm"),
    # Documents / Data
    (b"%PDF-", "application/pdf"),
    (b"SQLite format 3\x00", "application/x-sqlite3"),
    # Microsoft Access databases (.mdb on Jet, .accdb on ACE) open with
    # the TrueType sfnt version, 00 01 00 00, so the engine string at
    # offset 4 has to be part of the signature -- and these entries have
    # to precede the font entry below, or a database reads as a font.
    (b"\x00\x01\x00\x00Standard Jet DB", "application/x-msaccess"),
    (b"\x00\x01\x00\x00Standard ACE DB", "application/x-msaccess"),
    (b"ARROW1", "application/vnd.apache.arrow.file"),
    (b"PAR1", "application/vnd.apache.parquet"),
    # NetCDF classic, 64-bit offset and 64-bit data (CDF-1, CDF-2, CDF-5).
    (b"CDF\x01", "application/x-netcdf"),
    (b"CDF\x02", "application/x-netcdf"),
    (b"CDF\x05", "application/x-netcdf"),
    (b"glTF", "model/gltf-binary"),
    # Compiled time zone data, as in /usr/share/zoneinfo (RFC 9636)
    (b"TZif", "application/tzif"),
    (b"\x00asm", "application/wasm"),
    # OLE2 compound file: .doc, .xls, .ppt, .msg, .msi
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "application/x-ole-storage"),
    (b"bplist00", "application/x-bplist"),
    # Compiled gettext catalog (.mo), little-endian and big-endian
    (b"\xde\x12\x04\x95", "application/x-gettext-translation"),
    (b"\x95\x04\x12\xde", "application/x-gettext-translation"),
    # Compiled Qt translation (.qm)
    (
        b"\x3c\xb8\x64\x18\xca\xef\x9c\x95\xcd\x21\x1c\xbf\x60\xa1\xbd\xdd",
        "application/x-qt-translation",
    ),
    # Compiled Interface Builder file: the letters also start ordinary text,
    # so the version number after them, always 1, has to match too
    (b"NIBArchive\x01\x00\x00\x00", "application/x-nib"),
    (b"\x89HDF\r\n\x1a\n", "application/vnd.hdfgroup.hdf5"),
    (b"\x93NUMPY", "application/x-numpy-data"),
    (b"GGUF", "application/x-gguf"),
    # pcap, with microsecond and then nanosecond timestamps.  The first four
    # bytes can be text too (a1 b2 c3 d4 is a bracket and a Hangul syllable in
    # EUC-KR), so the major version, 2, has to match as well.
    (b"\xd4\xc3\xb2\xa1\x02\x00", "application/vnd.tcpdump.pcap"),
    (b"\xa1\xb2\xc3\xd4\x00\x02", "application/vnd.tcpdump.pcap"),
    (b"\x4d\x3c\xb2\xa1\x02\x00", "application/vnd.tcpdump.pcap"),
    (b"\xa1\xb2\x3c\x4d\x00\x02", "application/vnd.tcpdump.pcap"),
    # Executables / Bytecode (cafebabe handled separately — shared by Java
    # class files and Mach-O fat binaries, disambiguated by bytes 4-7)
    (b"dex\n", "application/vnd.android.dex"),
    (b"\x7fELF", "application/x-elf"),
    (b"\xfe\xed\xfa\xce", "application/x-mach-binary"),
    (b"\xfe\xed\xfa\xcf", "application/x-mach-binary"),
    (b"\xce\xfa\xed\xfe", "application/x-mach-binary"),
    (b"\xcf\xfa\xed\xfe", "application/x-mach-binary"),
    (b"MZ", "application/vnd.microsoft.portable-executable"),
    # Fonts
    (b"wOFF", "font/woff"),
    (b"wOF2", "font/woff2"),
    (b"OTTO", "font/otf"),
    (b"ttcf", "font/collection"),
    (b"\x00\x01\x00\x00", "font/ttf"),
)

# The same entries grouped by first byte, each group in table order.  Only
# the group for the file's first byte is tried, so a new entry costs nothing
# for files that start with another byte.
_MAGIC_BY_FIRST_BYTE: dict[int, list[tuple[bytes, str]]] = {}
for _entry in _MAGIC_NUMBERS:
    _MAGIC_BY_FIRST_BYTE.setdefault(_entry[0][0], []).append(_entry)

# Signatures of four printable bytes or fewer ("MZ", "ID3", "OTTO") can
# also be the first word of a text file.  Real files in these formats put
# a null or other control byte in the fixed header fields right after the
# signature, so one of these counts only when the first _TEXT_GATE_BYTES
# of the window hold such a byte.  Otherwise the stage gives no answer and
# the later stages decide.
_TEXT_PLAUSIBLE_PREFIXES: frozenset[bytes] = frozenset(
    prefix
    for prefix, _mime in _MAGIC_NUMBERS
    if len(prefix) <= 4 and not prefix.translate(None, ASCII_TEXT_BYTES)
)
# The bytes that gate looks for: every ASCII byte outside ASCII_TEXT_BYTES,
# which is the C0 controls other than tab, LF and CR, plus DEL.  Text can
# still hold one (the ASCII stage allows sparse nulls, and the binary stage
# counts vertical tab and form feed as text), which is why the gate reads
# only the start of the window.
_NON_TEXT_ASCII: bytes = bytes(range(0x80)).translate(None, ASCII_TEXT_BYTES)
# Same bytes minus the ISO-2022 shift and escape controls (SO, SI, ESC).
# Escape-encoded text starting with a short printable prefix like "ID3" or
# "MZ" carries those bytes legitimately, while real binary files in those
# formats put nulls or other controls in their headers.
_NON_ESCAPE_BINARY_ASCII: bytes = _NON_TEXT_ASCII.translate(None, b"\x0e\x0f\x1b")
# How much of the window the gate reads.  In 1,383 real files with these
# signatures the first such byte is within the first 5 bytes, and bzip2
# always has one within the first 15 (the high bits of the first block's
# origPtr).  64 also reaches the end of the DOS header, whose e_lfanew field
# (bytes 60 to 63) has a null in its high byte even when every field before
# it happens to be printable.  Reading no further keeps the check
# constant-time and lets text with a later form feed or null through.
_TEXT_GATE_BYTES = 64

# Longer signatures that can be the first word of a text about the format.
# Real files have a control byte in the same place: in the image size or the
# aspect ratio (GIF), the length of the first message (Arrow), and the object
# references, string lengths or trailer (property list).
_TEXT_PLAUSIBLE_WORDS: frozenset[bytes] = frozenset(
    (b"GIF87a", b"GIF89a", b"ARROW1", b"bplist00")
)
# A shorter window may end before that byte, so it keeps the signature.
_MIN_WORD_WINDOW = 16
# Where the first member's header ends in an ar archive, with "`\n".
_AR_HEADER_END = 66

# The sync word every frame of AC-3 and Enhanced AC-3 audio starts with.
_AC3_SYNC = b"\x0b\x77"

# Signatures whose bytes are also the first characters of plausible UTF-16
# or UTF-32 text.  Every other signature would need the text to open with a
# control character, a private-use one, or an unlikely run of CJK.  The zlib
# ones start with an ideograph in UTF-16-LE too, but are left out because text
# does not decompress.
_WIDE_TEXT_PREFIXES: tuple[bytes, ...] = (
    b"\xff\x0a",  # U+FF0A FULLWIDTH ASTERISK in UTF-16-BE
    b"\x1f\x8b",  # a CJK ideograph in UTF-16-LE, Greek in UTF-16-BE
    b"MZ",  # a CJK ideograph in either byte order
    _AC3_SYNC,  # a CJK ideograph in UTF-16-LE, one of the most common
)

# The ICO and TrueType signatures are one letter in UTF-32 only.  In UTF-16
# each is two characters, one of them U+0000, which no text starts with.
_UTF32_TEXT_PREFIXES: tuple[bytes, ...] = (
    b"\x00\x00\x01\x00",  # U+0100, the Latvian capital A, in UTF-32-BE
    b"\x00\x01\x00\x00",  # the same letter in UTF-32-LE
)

# Matroska and WebM share the EBML signature; the DocType element of the EBML
# header (RFC 8794) tells them apart.  42 82 is its ID and 88 its length.
_EBML_SIGNATURE = b"\x1a\x45\xdf\xa3"
_MATROSKA_DOCTYPE = b"\x42\x82\x88matroska"
_EBML_HEADER_SCAN = 64

# The JPEG 2000 family shares one signature box.  The ftyp box after it
# names the format in its brand, at offset 20.
_JPEG2000_SIGNATURE = b"\x00\x00\x00\x0cjP  \r\n\x87\n"
_JPEG2000_BRAND_OFFSET = 20
_JPEG2000_BRANDS: dict[bytes, str] = {
    b"jpx ": "image/jpx",
    b"jpm ": "image/jpm",
    b"mjp2": "video/mj2",
}

# RFC 4047 registers the first 30 bytes. Since they are all printable,
# also require BITPIX at the start of the second 80-byte header card.
_FITS_SIGNATURE = b"SIMPLE  =                    T"
_FITS_CARD_SIZE = 80
_FITS_CARD_BYTES = bytes(range(32, 127))

# pcapng opens with four line-ending bytes, which text can do too.  The
# byte-order mark at offset 8 settles it.
_PCAPNG_SIGNATURE = b"\n\r\r\n"
_PCAPNG_BYTE_ORDER_OFFSET = 8
_PCAPNG_BYTE_ORDERS: tuple[bytes, ...] = (b"\x4d\x3c\x2b\x1a", b"\x1a\x2b\x3c\x4d")

# DICOM Part 10 files carry a 128-byte preamble, the "DICM" prefix, and
# then the File Meta Information, whose elements are all in group 0002.
# Checking the group too keeps a text file that happens to hold "DICM" at
# offset 128 from matching.  The group length element should come first, but
# some files leave it out.
_DICOM_OFFSET = 128
_DICOM_SIGNATURE = b"DICM\x02\x00"

# MATLAB MAT-files, level 5 and 7.3, open with 124 bytes of text ("MATLAB 5.0
# MAT-file, Platform: ...").  The version and the endian indicator after it
# are the bytes that text does not have.
_MATLAB_SIGNATURE = b"MATLAB "
_MATLAB_VERSION_OFFSET = 124
_MATLAB_VERSIONS: tuple[bytes, ...] = (
    b"\x00\x01IM",
    b"\x01\x00MI",
    b"\x00\x02IM",
    b"\x02\x00MI",
)

# TAR archives have "ustar" at offset 257
_TAR_OFFSET = 257
_TAR_SIGNATURES: tuple[bytes, ...] = (b"ustar\x00", b"ustar ")
_TAR_HEADER_SIZE = 512
_TAR_CHECKSUM_OFFSET = 148
_TAR_CHECKSUM_SIZE = 8

# ICC color profiles have "acsp" at offset 36.  Text can have those letters
# there too, so check the major version at offset 8: 2, 4 or 5 so far.
_ICC_OFFSET = 36
_ICC_SIGNATURE = b"acsp"
_ICC_MAX_MAJOR_VERSION = 5

# Signatures that are taken for a file name when a valid TAR header follows.
# "MZ" has its own check, and no ordinary file name holds the newline in
# "dex\n".
_FILE_NAME_PREFIXES: tuple[bytes, ...] = tuple(
    sorted(_TEXT_PLAUSIBLE_PREFIXES - {b"MZ", b"dex\n"})
)
# Where a DOS header keeps e_lfanew, the offset of the PE header.
_E_LFANEW_OFFSET = 60

# RIFF container subtypes — determined by bytes 8-11.  RIFX is the same
# container with big-endian numbers, and WAV files use it.
_RIFF_SIGNATURES: tuple[bytes, ...] = (b"RIFF", b"RIFX")
_RIFF_SUBTYPES: dict[bytes, str] = {
    b"WEBP": "image/webp",
    b"WAVE": "audio/wav",
    b"AVI ": "video/x-msvideo",
}

# FORM container subtypes (same layout as RIFF: 4-byte tag, 4-byte size, 4-byte type)
_FORM_SUBTYPES: dict[bytes, str] = {
    b"AIFF": "audio/aiff",
    b"AIFC": "audio/aiff",
    # DjVu: a page, a document, and what its pages share
    b"DJVU": "image/vnd.djvu",
    b"DJVM": "image/vnd.djvu",
    b"DJVI": "image/vnd.djvu",
}
# DjVu puts these letters in front of the container.
_DJVU_PREFIX = b"AT&T"

# DirectDraw Surface: "DDS " followed by the 124-byte DDS_HEADER size.
_DDS_SIGNATURE = b"DDS \x7c\x00\x00\x00"

# BMP: "BM", the rest of the 14-byte file header, then a DIB header that
# starts with its own size (little-endian uint32).  The two-letter
# signature also starts ordinary text ("BMW", "BMI"), so the DIB header
# size must name a known variant too, as file(1) checks it: OS/2 1.x (12),
# OS/2 2.x (16, 24, 48, 64), and Windows (40, 52, 56, 108, 124).  Text
# cannot match, because each size is one byte followed by three NULs.
_BMP_SIGNATURE = b"BM"
_BMP_DIB_SIZE_OFFSET = 14
_BMP_DIB_HEADER_SIZES: frozenset[int] = frozenset(
    {12, 16, 24, 40, 48, 52, 56, 64, 108, 124}
)

# Blender (.blend) has two headers.  Before 5.0: "BLENDER", a
# pointer-size byte ("-" for 64-bit, "_" for 32-bit), a byte-order byte
# ("v" little-endian, "V" big-endian), and the version as three digits
# ("402" for 4.2).  From 5.0: "BLENDER", the header size as two digits
# ("17"), "-", the file format version as two digits ("01"), "v", and
# the version as four digits ("0500" for 5.0).  Either way the first data
# block follows, its code four uppercase letters or digits ("REND",
# "GLOB").  The signature alone starts ordinary text about Blender, so
# the whole header has to match.
_BLENDER_SIGNATURE = b"BLENDER"

# ZIP-based format detection — scan the first 4 KB for local file headers
# and classify based on entry filenames or content.  Many ZIP generators
# set the data-descriptor flag on every entry, making sequential header
# walking impossible without decompression.  Instead we search for
# PK\x03\x04 signatures and inspect the filename/content fields.
_ZIP_SIGNATURE = b"PK\x03\x04"
_ZIP_SCAN_LIMIT = 4096

# Filename prefix → MIME type (checked against each entry's filename)
_ZIP_FILENAME_PREFIXES: tuple[tuple[bytes, str], ...] = (
    # Office Open XML
    (b"xl/", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    (
        b"word/",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ),
    (
        b"ppt/",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ),
)

# These are complete entry names, not directory prefixes.  A backup such as
# AndroidManifest.xml.bak is not the APK's manifest.
_ZIP_FILENAMES: dict[bytes, str] = {
    # EPUB
    b"META-INF/container.xml": "application/epub+zip",
}

# An AndroidManifest.xml at the root names an Android package, but not
# which kind: an installable APK and a library archive (.aar) both hold
# one, so the manifest verdict waits for the rest of the scan.  The
# library layout holds classes.jar (and, from recent Gradle plugins, the
# AAR metadata entry) where an APK holds compiled code and resources
# (classes*.dex, resources.arsc).  R.txt is weaker evidence: it is part
# of the library layout, but an APK can also carry one at its root, so
# it only decides when no APK marker is in the scan window.  There is no
# registered MIME type for the library archive, so it keeps the generic
# ZIP answer rather than borrowing the APK's.
_ANDROID_MANIFEST = b"AndroidManifest.xml"
_APK_MIME = "application/vnd.android.package-archive"
_AAR_MARKERS: frozenset[bytes] = frozenset(
    {
        b"classes.jar",
        b"META-INF/com/android/build/gradle/aar-metadata.properties",
    }
)

# The kinds from _android_entry_kind that settle which family a ZIP is in.
_PACKAGE_MANIFESTS: frozenset[str] = frozenset({"manifest", "jar"})


def _android_entry_kind(name: bytes) -> str | None:
    """Name the Android or Java package marker an entry is, if it is one."""
    if name in _AAR_MARKERS:
        return "aar"
    if name == b"R.txt":
        return "r_txt"
    if name == b"resources.arsc" or (
        name.startswith(b"classes") and name.endswith(b".dex")
    ):
        return "apk"
    if name == _ANDROID_MANIFEST:
        return "manifest"
    if name == b"META-INF/MANIFEST.MF":
        return "jar"
    return None


def _android_package_mime(kinds: set[str]) -> str:
    """Name the package type from the markers the whole scan found.

    A library marker decides for the library layout; an APK marker outweighs
    a lone R.txt.  R.txt with neither marker in the window cannot be told
    apart from a library archive whose classes.jar starts past the limit, so
    it keeps the library answer.
    """
    if "manifest" not in kinds:
        return "application/java-archive" if "jar" in kinds else "application/zip"
    if "aar" in kinds:
        return "application/zip"
    if "r_txt" in kinds and "apk" not in kinds:
        return "application/zip"
    return _APK_MIME


# OpenDocument MIME types recognized in the "mimetype" entry content.
_OPENDOCUMENT_MIMES: frozenset[bytes] = frozenset(
    {
        b"application/vnd.oasis.opendocument.text",
        b"application/vnd.oasis.opendocument.text-template",
        b"application/vnd.oasis.opendocument.text-master",
        b"application/vnd.oasis.opendocument.text-master-template",
        b"application/vnd.oasis.opendocument.text-web",
        b"application/vnd.oasis.opendocument.spreadsheet",
        b"application/vnd.oasis.opendocument.spreadsheet-template",
        b"application/vnd.oasis.opendocument.presentation",
        b"application/vnd.oasis.opendocument.presentation-template",
        b"application/vnd.oasis.opendocument.graphics",
        b"application/vnd.oasis.opendocument.graphics-template",
        b"application/vnd.oasis.opendocument.chart",
        b"application/vnd.oasis.opendocument.chart-template",
        b"application/vnd.oasis.opendocument.image",
        b"application/vnd.oasis.opendocument.image-template",
        b"application/vnd.oasis.opendocument.formula",
        b"application/vnd.oasis.opendocument.formula-template",
        b"application/vnd.oasis.opendocument.base",
    }
)

# MP4/MOV/HEIC ftyp box — "ftyp" at offset 4
_FTYP_MARKER = b"ftyp"
_FTYP_OFFSET = 4
# Real ftyp boxes run to a few dozen bytes.  The cap leaves room for a
# window cut off inside the box, and is still far below the size that ASCII
# text in bytes 0-3 would claim.
_FTYP_MAX_TRUNCATED_BOX_SIZE = 1024
# Brand → MIME type for image ftyp brands.  The HEIC and HEIF brands are
# the ones the IANA media type registrations name: image/heic covers the
# multiview (heim) and scalable (heis) still-image brands as well as
# heic/heix, and the sequence brands have their own media types.  mif2 is
# newer than those registrations; MP4RA lists it as a HEIF brand like mif1.
_FTYP_AVIF_BRANDS: frozenset[bytes] = frozenset({b"avif", b"avis"})
_FTYP_HEIC_BRANDS: frozenset[bytes] = frozenset({b"heic", b"heix", b"heim", b"heis"})
_FTYP_HEIC_SEQUENCE_BRANDS: frozenset[bytes] = frozenset(
    {b"hevc", b"hevx", b"hevm", b"hevs"}
)
_FTYP_HEIF_BRANDS: frozenset[bytes] = frozenset({b"mif1", b"mif2", b"mif3"})
# The compact layout for small images has no list of brands.  Its major brand
# is mif3, and the codec's brand goes in the version field after that.
_FTYP_COMPACT_BRAND = b"mif3"
_FTYP_HEIF_SEQUENCE_BRANDS: frozenset[bytes] = frozenset({b"msf1"})
# Canon puts the "crx " brand on CR3 photos and on Cinema RAW Light video
# (.crm).  The codec version string, at the same offset in both, differs.
_FTYP_CR3_BRAND = b"crx "
_CRM_CODEC = b"CanonCRM"
_CANON_CODEC_OFFSET = 64
_FTYP_AUDIO_BRANDS: frozenset[bytes] = frozenset({b"M4A ", b"M4B ", b"F4A "})
_FTYP_3GPP_BRANDS: frozenset[bytes] = frozenset(
    {b"3gp4", b"3gp5", b"3gp6", b"3gp7", b"3gp8", b"3gp9"}
)
_FTYP_3GPP2_BRANDS: frozenset[bytes] = frozenset({b"3g2a", b"3g2b", b"3g2c"})
_FTYP_QUICKTIME_BRANDS: frozenset[bytes] = frozenset({b"qt  "})

# QuickTime files older than the ftyp box start with the movie's index or
# with its data.  The size in bytes 0-3 starts with a control character.  Text
# with one of these words at offset 4 does not, unless it is a color code:
# "new_mdat.bin", or "foo" and "mdat.c" in a list separated by nulls.
_QUICKTIME_ATOMS: frozenset[bytes] = frozenset({b"moov", b"mdat"})

# Old Mac TrueType fonts start with "true", which is also a word.
_MAC_TRUETYPE_SIGNATURE = b"true"

# How much of the data to search for a PDF's header after a BOM or white
# space, which PDF readers skip.
_PDF_HEADER_SCAN = 1024

# Java class file vs Mach-O fat binary — both start with \xca\xfe\xba\xbe.
# Bytes 4-7 disambiguate: Mach-O fat stores nfat_arch (big-endian uint32,
# typically 2-5), while Java class stores minor_version (uint16) +
# major_version (uint16, 45+ for Java 1.1 through modern Java).
_CAFEBABE = b"\xca\xfe\xba\xbe"
_CAFEBABE_MAX_FAT_ARCHES = 20  # no real fat binary exceeds this


def _zip64_compressed_size(extra: bytes) -> int | None:
    """Read the ZIP64 compressed size from a local header's extra fields."""
    offset = 0
    while offset + 4 <= len(extra):
        field_id = int.from_bytes(extra[offset : offset + 2], "little")
        field_size = int.from_bytes(extra[offset + 2 : offset + 4], "little")
        start = offset + 4
        end = start + field_size
        if end > len(extra):
            return None
        if field_id == 0x0001:
            # A local ZIP64 extra field holds both sizes, uncompressed first.
            if field_size < 16:
                return None
            return int.from_bytes(extra[start + 8 : start + 16], "little")
        offset = end
    return None


def _classify_zip(data: bytes) -> str:
    """Classify a ZIP file by scanning entry filenames and content.

    Scans for local file header signatures within the first
    ``_ZIP_SCAN_LIMIT`` bytes.  For each entry, checks the filename
    against known format markers, and for ``mimetype`` entries reads
    the uncompressed content to detect EPUB and OpenDocument formats.

    **Limitation:** when an entry has the data-descriptor flag (bit 3)
    set, the compressed size in the header is 0 and we cannot skip past
    the entry content.  The scan may find spurious PK local file header
    signatures inside compressed data.  In practice deflate output rarely produces
    valid ZIP local file headers with recognizable filenames, so false
    positives are unlikely.
    """
    scan = data[:_ZIP_SCAN_LIMIT]
    offset = 0
    android_kinds: set[str] = set()
    while True:
        idx = scan.find(_ZIP_SIGNATURE, offset)
        if idx == -1 or len(scan) < idx + 30:
            break
        name_len = int.from_bytes(scan[idx + 26 : idx + 28], "little")
        extra_len = int.from_bytes(scan[idx + 28 : idx + 30], "little")
        name_start = idx + 30
        if len(scan) < name_start + name_len:
            break
        name = scan[name_start : name_start + name_len]
        flags = int.from_bytes(scan[idx + 6 : idx + 8], "little")
        # Android markers may appear in any order, so the manifest
        # verdict waits for the whole scan.  A signed APK can also have
        # a JAR manifest, before or after any Android markers.  Once either
        # manifest is seen, no other subtype may claim the archive.
        kind = _android_entry_kind(name)
        if kind is not None:
            android_kinds.add(kind)
        elif android_kinds.isdisjoint(_PACKAGE_MANIFESTS):
            # Check filename prefixes
            for prefix, mime in _ZIP_FILENAME_PREFIXES:
                if name.startswith(prefix):
                    return mime
            exact_mime = _ZIP_FILENAMES.get(name)
            if exact_mime is not None:
                return exact_mime
            # A wheel's metadata directory is at the archive root, not
            # nested inside a directory such as a packaged virtual
            # environment.
            directory, separator, _ = name.partition(b"/")
            if separator and directory.endswith(b".dist-info"):
                return "application/x-wheel+zip"
        # EPUB and OpenDocument store an uncompressed "mimetype" entry.
        if name == b"mimetype" and android_kinds.isdisjoint(_PACKAGE_MANIFESTS):
            compression = int.from_bytes(scan[idx + 8 : idx + 10], "little")
            if compression == 0:  # stored (uncompressed)
                content_start = name_start + name_len + extra_len
                content_len = int.from_bytes(scan[idx + 22 : idx + 26], "little")
                if content_len == 0xFFFFFFFF and not flags & 0x0008:
                    # Stored entries have equal compressed and uncompressed sizes.
                    extra = scan[name_start + name_len : content_start]
                    content_len = _zip64_compressed_size(extra) or 0
                # A streaming ZIP writer cannot patch the local sizes.
                # The descriptor signature delimits the stored MIME string.
                if flags & 0x0008 and not content_len:
                    descriptor = scan.find(b"PK\x07\x08", content_start)
                    if descriptor != -1:
                        content_len = descriptor - content_start
                if len(scan) >= content_start + content_len:
                    content = scan[content_start : content_start + content_len]
                    # EPUB puts this entry first. Its container.xml may be
                    # beyond the scan limit if a large chapter precedes it.
                    if idx == 0 and content == b"application/epub+zip":
                        return "application/epub+zip"
                    if content in _OPENDOCUMENT_MIMES:
                        return content.decode("ascii")
        # Advance past this entry's extra field and content to avoid
        # matching PK\x03\x04 that appears inside file data.  When the
        # data-descriptor flag (bit 3) is set, compressed_size in the
        # header is 0 — we still skip the extra field and hope the next
        # real header is found by the scan.
        content_size = (
            0 if flags & 0x0008 else int.from_bytes(scan[idx + 18 : idx + 22], "little")
        )
        extra_start = name_start + name_len
        extra_end = extra_start + extra_len
        if content_size == 0xFFFFFFFF:
            # ZIP64 puts the actual 64-bit size in the local header's extra
            # field, even when the entry itself is small (force_zip64).
            zip64_size = _zip64_compressed_size(scan[extra_start:extra_end])
            if zip64_size is None or zip64_size > len(scan) - extra_end:
                break
            content_size = zip64_size
        offset = extra_end + content_size
    return _android_package_mime(android_kinds)


def _has_theora_stream(data: bytes) -> bool:
    """Return whether the Ogg file *data* holds a Theora video stream.

    Every logical stream starts with a page flagged "beginning of stream",
    and all of those pages come before any other page (RFC 3533).  The first
    packet on such a page names the codec.
    """
    offset = 0
    while data[offset : offset + 4] == b"OggS" and len(data) >= offset + 27:
        if not data[offset + 5] & 0x02:
            break
        body = offset + 27 + data[offset + 26]
        if data.startswith(b"\x80theora", body):
            return True
        offset = body + sum(data[offset + 27 : body])
    return False


# An MP3 file need not carry an ID3 tag: many start straight at the first
# MPEG audio frame.  A frame header is 11 sync bits, then the version,
# layer, bitrate, sample rate, and padding that fix the frame's length.
# Layer III is MP3.  Bitrates are in kbit/s, by bitrate index minus one;
# MPEG-2 and 2.5 share the lower table and halve the length coefficient.
_MP3_BITRATES_MPEG1 = (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_MP3_BITRATES_MPEG2 = (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
_MP3_SAMPLE_RATES: dict[int, tuple[int, int, int]] = {
    0: (11025, 12000, 8000),  # MPEG-2.5
    2: (22050, 24000, 16000),  # MPEG-2
    3: (44100, 48000, 32000),  # MPEG-1
}


def _mp3_frame(data: bytes, offset: int) -> tuple[int, int, int] | None:
    """Read an MP3 frame header at *offset*.

    :returns: ``(frame_length, version, sample_rate_index)``, or ``None``
        when the four bytes there are not a Layer III header with a known
        bitrate.  Free-format streams (bitrate index 0) have no length
        the header can give, so they are left unrecognized.
    """
    if len(data) < offset + 4:
        return None
    first, second, third, fourth = data[offset : offset + 4]
    version = (second >> 3) & 0x03
    layer = (second >> 1) & 0x03
    bitrate_index = third >> 4
    sample_rate_index = (third >> 2) & 0x03
    if (
        first != 0xFF
        or second & 0xE0 != 0xE0
        or version == 1  # reserved
        or layer != 1  # Layer III only; Layer I/II are .mp1/.mp2
        or bitrate_index in (0, 15)  # free format / forbidden
        or sample_rate_index == 3  # reserved
        or fourth & 0x03 == 2  # reserved emphasis
    ):
        return None
    bitrates = _MP3_BITRATES_MPEG1 if version == 3 else _MP3_BITRATES_MPEG2
    bitrate = bitrates[bitrate_index - 1] * 1000
    sample_rate = _MP3_SAMPLE_RATES[version][sample_rate_index]
    coefficient = 144 if version == 3 else 72
    length = coefficient * bitrate // sample_rate + ((third >> 1) & 0x01)
    return length, version, sample_rate_index


def _is_mp3(data: bytes, non_text_ascii: bytes) -> bool:
    """Return whether *data* starts with MP3 frames.

    Text can look like a frame header: the Russian for "is" starts with
    ``ff e2 eb ff`` in Windows-1251.  A frame has control bytes near its
    start and text does not.

    One header is only four bytes, and other binary data can hold those
    by chance, so when the window reaches past the first frame, a second
    header of the same version and sample rate must start exactly where
    the first frame ends.  A window cut off inside the first frame, or
    just after it, has nothing more to check and is taken on the header.
    """
    first = _mp3_frame(data, 0)
    if first is None or not _has_binary_header(data, non_text_ascii):
        return False
    length, version, sample_rate_index = first
    if len(data) < length + 4:
        return True
    second = _mp3_frame(data, length)
    return (
        second is not None and second[1] == version and second[2] == sample_rate_index
    )


def _is_aac(data: bytes, non_text_ascii: bytes) -> bool:
    """Return whether *data* starts with AAC audio in ADTS frames.

    The sync word is also "яс" in Windows-1251, so the first frame has to end
    where the data does, or where a frame with the same settings starts.
    """
    if (
        len(data) < 7
        or data[0] != 0xFF
        or data[1] & 0xF6 != 0xF0  # the rest of the sync word, and layer 0
        or (data[2] >> 2) & 0x0F > 12  # reserved sample rate
        or not _has_binary_header(data, non_text_ascii)
    ):
        return False
    length = (data[3] & 0x03) << 11 | data[4] << 3 | data[5] >> 5
    return length > 0 and (length == len(data) or data.startswith(data[:3], length))


# AC-3 and Enhanced AC-3 share a sync word and have the version at the same
# place.  AC-3 gives a bitrate, in kbit/s by half the frame size code, and the
# bytes in a frame are that many times 4 at 48 kHz and 6 at 32 kHz.
_AC3_BITRATES = (
    32, 40, 48, 56, 64, 80, 96, 112, 128, 160,
    192, 224, 256, 320, 384, 448, 512, 576, 640,
)  # fmt: skip
_AC3_VERSION = 8
_EAC3_VERSION = 16


def _ac3_frame_length(data: bytes) -> int:
    """Return the length of the AC-3 frame *data* starts with, or 0."""
    sample_rate = data[4] >> 6
    size_code = data[4] & 0x3F
    if sample_rate == 3 or size_code >= 38:  # both reserved
        return 0
    bitrate = _AC3_BITRATES[size_code >> 1]
    if sample_rate == 1:  # 44.1 kHz, where every other frame has a padding word
        return 2 * (320 * bitrate // 147 + (size_code & 1))
    return bitrate * (4 if sample_rate == 0 else 6)


def _classify_ac3(data: bytes) -> str | None:
    """Tell AC-3 from Enhanced AC-3, or return None if *data* is neither.

    The sync word is a common Chinese character in UTF-16-LE, so the first
    frame has to end where the data does or where another sync word is.
    """
    if not data.startswith(_AC3_SYNC) or len(data) < 6:
        return None
    version = data[5] >> 3
    if version == _AC3_VERSION:
        mime = "audio/ac3"
        length = _ac3_frame_length(data)
    elif version == _EAC3_VERSION:
        mime = "audio/eac3"
        length = 2 * ((data[2] & 0x07) << 8 | data[3]) + 2
    else:
        return None
    if length and (length == len(data) or data.startswith(_AC3_SYNC, length)):
        return mime
    return None


# The headers zlib writes for its four groups of compression levels.  They
# are also the start of text ("x^2"), so the data has to decompress.
_ZLIB_HEADERS: tuple[bytes, ...] = (b"x\x01", b"x^", b"x\x9c", b"x\xda")
_ZLIB_SCAN = 4096
# Random text can decompress without an error for a while.  Of 227,360 pieces
# of text behind one of the headers, 16 got this far and none got to the end.
_ZLIB_MIN_UNFINISHED = 128


def _is_zlib(data: bytes, non_text_ascii: bytes) -> bool:
    """Return whether *data* is a zlib stream, or the start of one.

    A stream that ends has passed its checksum.  Nothing may follow it: an
    Apple disk image starts with a whole stream too.  One that does not end in
    the first 4 KB is taken at its word, so the work has a limit.
    """
    stream = zlib.decompressobj()
    try:
        stream.decompress(data[:_ZLIB_SCAN])
    except zlib.error:
        return False
    if stream.eof:
        return not stream.unused_data and len(data) <= _ZLIB_SCAN
    return len(data) >= _ZLIB_MIN_UNFINISHED and _has_binary_header(
        data, non_text_ascii
    )


def _classify_checked_format(data: bytes, non_text_ascii: bytes) -> str | None:
    """Name a format whose signature is too short or too common to trust alone."""
    if data[0] == 0xFF and _is_mp3(data, non_text_ascii):
        return "audio/mpeg"
    if _is_aac(data, non_text_ascii):
        return "audio/aac"
    if data.startswith(_ZLIB_HEADERS) and _is_zlib(data, non_text_ascii):
        return "application/zlib"
    return _classify_ac3(data)


def _make_result(mime: str) -> DetectionResult:
    return DetectionResult(encoding=None, confidence=1.0, language=None, mime_type=mime)


def _has_valid_tar_header(data: bytes) -> bool:
    """Return whether *data* starts with a whole TAR header and its checksum.

    The checksum is the sum of the header's bytes with the checksum field
    itself read as spaces.  Some old writers summed the bytes as signed
    values, so that sum is accepted too, as ``tarfile`` does.
    """
    if (
        len(data) < _TAR_HEADER_SIZE
        or data[_TAR_OFFSET : _TAR_OFFSET + 6] not in _TAR_SIGNATURES
    ):
        return False
    field_end = _TAR_CHECKSUM_OFFSET + _TAR_CHECKSUM_SIZE
    try:
        checksum = int(data[_TAR_CHECKSUM_OFFSET:field_end].strip(b"\x00 "), 8)
    except ValueError:
        return False
    header = (
        data[:_TAR_CHECKSUM_OFFSET]
        + b" " * _TAR_CHECKSUM_SIZE
        + data[field_end:_TAR_HEADER_SIZE]
    )
    unsigned = sum(header)
    return checksum in (unsigned, unsigned - 256 * count_deleted(header, HIGH_BYTES))


def _has_pdf_version(data: bytes) -> bool:
    """Return whether a version like "1.7" follows the ``%PDF-`` *data* starts with."""
    return data[5:6].isdigit() and data[6:7] == b"." and data[7:8].isdigit()


def _is_late_pdf(data: bytes) -> bool:
    """Return whether *data* is a PDF behind a UTF-8 BOM or white space.

    The whole header line has to match, because text can quote a header too.
    """
    header = data[:_PDF_HEADER_SCAN].removeprefix(codecs.BOM_UTF8).lstrip()
    return (
        header.startswith(b"%PDF-")
        and _has_pdf_version(header)
        and header[8:9] in (b"\r", b"\n")
    )


def _is_mac_truetype(data: bytes) -> bool:
    """Return whether a table count and its search range follow "true".

    The search range is 16 times the largest power of two that is not above
    the count.  The two fields after it are wrong in some real fonts.
    """
    if not data.startswith(_MAC_TRUETYPE_SIGNATURE) or len(data) < 8:
        return False
    tables = int.from_bytes(data[4:6], "big")
    search_range = int.from_bytes(data[6:8], "big")
    return tables > 0 and search_range == 16 << (tables.bit_length() - 1)


def _signature_may_be_file_name(data: bytes) -> bool:
    """Return whether the signature *data* starts with may be a file name.

    Asked only when a valid TAR header follows.  That header does not prove
    the file is only a TAR: the bytes it needs are free in many formats, so
    an executable can carry one and still run.  The TAR answer therefore
    wins only over a signature that cannot hold up on its own.
    """
    if data.startswith(_FILE_NAME_PREFIXES):
        return True
    if data.startswith(b"MZ"):
        # A PE's e_lfanew is never zero, and is always zero under a member
        # name shorter than 60 bytes.  A name of 64 bytes or more fills the
        # DOS header with text, which the text gate would reject anyway.
        return (
            data[_E_LFANEW_OFFSET : _E_LFANEW_OFFSET + 4] == b"\x00" * 4
            or count_deleted(data[:_TEXT_GATE_BYTES], _NON_TEXT_ASCII) == 0
        )
    if data.startswith(b"%PDF-"):
        return not _has_pdf_version(data)
    return False


def _has_binary_header(data: bytes, non_text_ascii: bytes) -> bool:
    """Check for control bytes outside terminal sequences after a short signature."""
    header = data[:_TEXT_GATE_BYTES]
    controls = count_deleted(header, non_text_ascii)
    if not controls:
        return False
    spans = ansi_sequence_spans(header)
    if not spans:
        return True
    # A lone ESC at the edge of the header is not evidence of a sequence.
    return controls > sum(
        count_deleted(header[start:end], non_text_ascii)
        for start, end in spans
        if end - start > 1
    )


def _is_word_in_text(prefix: bytes, data: bytes, non_text_ascii: bytes) -> bool:
    """Return whether text follows a printable signature longer than four bytes."""
    if prefix == b"%PDF-":
        # A PDF has its version here.  Some are damaged, but none is a word.
        return data[5:6].isalpha()
    if prefix == b"!<arch>\n":
        # The header is text in real archives too, but has a fixed end.
        if data[_AR_HEADER_END : _AR_HEADER_END + 1] in (b"", b"`"):
            return False
    elif prefix not in _TEXT_PLAUSIBLE_WORDS or len(data) < _MIN_WORD_WINDOW:
        return False
    return not _has_binary_header(data, non_text_ascii)


def _classify_ftyp(data: bytes) -> str:
    """Name the format of an ISO media file by the brand in its ftyp box."""
    brand = data[8:12]
    if brand in _FTYP_AVIF_BRANDS or (
        brand == _FTYP_COMPACT_BRAND and data[12:16] in _FTYP_AVIF_BRANDS
    ):
        return "image/avif"
    if brand in _FTYP_HEIC_BRANDS:
        return "image/heic"
    if brand in _FTYP_HEIC_SEQUENCE_BRANDS:
        return "image/heic-sequence"
    if brand in _FTYP_HEIF_BRANDS:
        return "image/heif"
    if brand in _FTYP_HEIF_SEQUENCE_BRANDS:
        return "image/heif-sequence"
    if brand == _FTYP_CR3_BRAND and not data.startswith(
        _CRM_CODEC, _CANON_CODEC_OFFSET
    ):
        return "image/x-canon-cr3"
    if brand in _FTYP_AUDIO_BRANDS:
        return "audio/mp4"
    if brand in _FTYP_3GPP_BRANDS:
        return "video/3gpp"
    if brand in _FTYP_3GPP2_BRANDS:
        return "video/3gpp2"
    if brand in _FTYP_QUICKTIME_BRANDS:
        return "video/quicktime"
    return "video/mp4"


def _detect_magic(data: bytes, non_text_ascii: bytes) -> DetectionResult | None:
    """Check *data* for known binary file magic numbers."""
    if not data:
        return None

    # A TAR starts with its first member's name, which can itself begin with
    # MZ, ID3, or another signature below.
    if _has_valid_tar_header(data) and _signature_may_be_file_name(data):
        return _make_result("application/x-tar")

    # Check ftyp box (MP4/MOV/HEIC/AVIF) — "ftyp" at offset 4.
    # Bytes 0-3 are the box size (big-endian uint32), at least 8.  The upper
    # bound check prevents false positives on text (ASCII bytes 0-3 produce
    # huge box sizes like 0x54686520 for "The ").  The box need not fit in
    # the window: a file prefix or a small max_bytes can cut it off after
    # the brand at bytes 8-11, which is all the classification reads.
    box_type = data[_FTYP_OFFSET : _FTYP_OFFSET + 4]
    if box_type == _FTYP_MARKER and len(data) >= 12:
        box_size = int.from_bytes(data[:4], "big")
        if 8 <= box_size <= max(len(data), _FTYP_MAX_TRUNCATED_BOX_SIZE):
            return _make_result(_classify_ftyp(data))
    elif (
        box_type in _QUICKTIME_ATOMS
        and data[0] < 0x20
        and _has_binary_header(data[:4], non_text_ascii)
    ):
        return _make_result("video/quicktime")

    # EBML container — the DocType separates Matroska from WebM
    if (
        data.startswith(_EBML_SIGNATURE)
        and _MATROSKA_DOCTYPE in data[:_EBML_HEADER_SCAN]
    ):
        return _make_result("video/x-matroska")

    # RIFF container — check subtype at bytes 8-11
    if data[:4] in _RIFF_SIGNATURES and len(data) >= 12:
        subtype = _RIFF_SUBTYPES.get(data[8:12])
        if subtype is not None:
            return _make_result(subtype)

    # Ogg container — Theora makes it a video file
    if _has_theora_stream(data):
        return _make_result("video/ogg")

    # FORM container (AIFF, DjVu) — same layout as RIFF
    form = data[:16].removeprefix(_DJVU_PREFIX)
    if form[:4] == b"FORM":
        subtype = _FORM_SUBTYPES.get(form[8:12])
        if subtype is not None:
            return _make_result(subtype)

    # ZIP-based format detection
    if data.startswith(_ZIP_SIGNATURE):
        return _make_result(_classify_zip(data))

    # Java class file vs Mach-O fat binary (both \xca\xfe\xba\xbe)
    if data[:4] == _CAFEBABE and len(data) >= 8:
        nfat_arch = int.from_bytes(data[4:8], "big")
        if nfat_arch <= _CAFEBABE_MAX_FAT_ARCHES:
            return _make_result("application/x-mach-binary")
        return _make_result("application/java-vm")

    # JPEG 2000 family — the ftyp brand tells the formats apart
    if data.startswith(_JPEG2000_SIGNATURE):
        brand = data[_JPEG2000_BRAND_OFFSET : _JPEG2000_BRAND_OFFSET + 4]
        return _make_result(_JPEG2000_BRANDS.get(brand, "image/jp2"))

    # Text dumps can put BITPIX at the right offset too, but a FITS card
    # contains only printable ASCII, with no line ending between cards.
    if (
        data.startswith(_FITS_SIGNATURE)
        and data.startswith(b"BITPIX  = ", _FITS_CARD_SIZE)
        and not data[:_FITS_CARD_SIZE].translate(None, _FITS_CARD_BYTES)
    ):
        return _make_result("application/fits")

    # pcapng — the first block's type and byte-order mark
    if data.startswith(_PCAPNG_SIGNATURE) and data.startswith(
        _PCAPNG_BYTE_ORDERS, _PCAPNG_BYTE_ORDER_OFFSET
    ):
        return _make_result("application/x-pcapng")

    # A TAR member named "DDS |" matches the signature, but has padding where
    # an image has its flags, height and width.  The flags alone can be zero:
    # not every program sets them.
    if data.startswith(_DDS_SIGNATURE) and data[8:20] != b"\x00" * 12:
        return _make_result("image/vnd.ms-dds")

    # Fixed-offset magic numbers (all at offset 0)
    for prefix, mime in _MAGIC_BY_FIRST_BYTE.get(data[0], ()):
        if data.startswith(prefix):
            if prefix in _TEXT_PLAUSIBLE_PREFIXES and not _has_binary_header(
                data, non_text_ascii
            ):
                return None
            if _is_word_in_text(prefix, data, non_text_ascii):
                return None
            return _make_result(mime)

    # Audio with no tag to match above, and zlib — the first bytes are also
    # text, so what follows them has to fit
    checked_mime = _classify_checked_format(data, non_text_ascii)
    if checked_mime is not None:
        return _make_result(checked_mime)

    # TAR archive — "ustar" at offset 257
    if len(data) >= _TAR_OFFSET + 6:
        tar_sig = data[_TAR_OFFSET : _TAR_OFFSET + 6]
        if tar_sig in _TAR_SIGNATURES:
            return _make_result("application/x-tar")

    # ICC profile — "acsp" at offset 36 and a known major version at offset 8
    if (
        data.startswith(_ICC_SIGNATURE, _ICC_OFFSET)
        and data[8] <= _ICC_MAX_MAJOR_VERSION
    ):
        return _make_result("application/vnd.iccprofile")

    # DICOM — "DICM" after the 128-byte preamble.  A preamble that holds a
    # TIFF header, so that image viewers can open the file, is a TIFF above.
    if data.startswith(_DICOM_SIGNATURE, _DICOM_OFFSET):
        return _make_result("application/dicom")

    # MATLAB MAT-file — the version and byte order after the header text
    if data.startswith(_MATLAB_SIGNATURE) and data.startswith(
        _MATLAB_VERSIONS, _MATLAB_VERSION_OFFSET
    ):
        return _make_result("application/x-matlab-data")

    # BMP — the signature alone matches text, so check the DIB header size.
    # It comes after TAR: a tar whose first member name is 15 bytes long and
    # starts with "BM" puts the name's last byte and three NULs at offset
    # 14, which can read as a DIB header size ("l" is 108, "4" is 52).
    if data.startswith(_BMP_SIGNATURE) and len(data) >= _BMP_DIB_SIZE_OFFSET + 4:
        dib_size = int.from_bytes(
            data[_BMP_DIB_SIZE_OFFSET : _BMP_DIB_SIZE_OFFSET + 4], "little"
        )
        if dib_size in _BMP_DIB_HEADER_SIZES:
            return _make_result("image/bmp")

    # TrueType from old Macs — "true" is a word, so check the table count
    if _is_mac_truetype(data):
        return _make_result("font/ttf")

    # PDF — after a BOM or white space, where the table above does not look
    if _is_late_pdf(data):
        return _make_result("application/pdf")

    # Blender — the signature alone matches text, so check the whole
    # header (either layout, see _BLENDER_SIGNATURE) and the block code
    # that follows it.
    if data.startswith(_BLENDER_SIGNATURE) and (
        (
            len(data) >= 16
            and data[7:8] in (b"-", b"_")
            and data[8:9] in (b"v", b"V")
            and data[9:12].isdigit()
            and data[12:16].isalnum()
            and data[12:16].upper() == data[12:16]
        )
        or (
            len(data) >= 21
            and data[7:9] == b"17"
            and data[9:10] == b"-"
            and data[10:12].isdigit()
            and data[12:13] == b"v"
            and data[13:17].isdigit()
            and data[17:21].isalnum()
            and data[17:21].upper() == data[17:21]
        )
    ):
        return _make_result("application/x-blender")

    return None


def detect_magic(data: bytes) -> DetectionResult | None:
    """Check *data* for known binary file magic numbers.

    :param data: The raw byte data to examine.
    :returns: A :class:`DetectionResult` with ``encoding=None`` and the
        identified MIME type, or ``None`` if no magic number matches.
    """
    return _detect_magic(data, _NON_TEXT_ASCII)


def _is_gzip_header(data: bytes) -> bool:
    """Check for a whole gzip member header (RFC 1952), not just ``1f 8b``.

    The two magic bytes alone can start UTF-16 text.  A deflate method (8),
    clear reserved flag bits, and a deflate XFL value (0, 2 or 4) cannot all
    be met by chance in ordinary text.
    """
    return (
        data.startswith(b"\x1f\x8b\x08")
        and len(data) >= 10
        and data[3] & 0xE0 == 0
        and data[8] in (0, 2, 4)
    )


def detect_magic_over_wide_text(data: bytes, encoding: str) -> DetectionResult | None:
    """Check data that reads as BOM-less UTF-16 or UTF-32 for a signature.

    The null bytes in a small PNG, GIF or ZIP can look like UTF-16, and most
    16-bit values are assigned characters, so such a file decodes without an
    error.  A signature is the better evidence, except for the few that
    ordinary UTF-16 or UTF-32 text can start with.

    :param data: The raw byte data to examine.
    :param encoding: The UTF-16 or UTF-32 name the data reads as.
    :returns: The :func:`detect_magic` result, or ``None`` when there is no
        signature or the text reading should stand.
    """
    if data.startswith(_WIDE_TEXT_PREFIXES) and not _is_gzip_header(data):
        return None
    if encoding.startswith("utf-32") and data.startswith(_UTF32_TEXT_PREFIXES):
        return None
    return detect_magic(data)


def detect_magic_over_escape_text(data: bytes) -> DetectionResult | None:
    """Check data that reads as escape-encoded text or signed UTF-7 for a signature.

    A TAR archive holding an ISO-2022, HZ-GB-2312, or UTF-7 file (or whose
    first member starts with ``+/v8``), an ASCII PDF, an empty ZIP with an
    escape comment, or a 7-bit binary header can contain valid escape
    sequences and decode cleanly under that codec.  A signature is the better
    evidence, except for short printable prefixes whose only control bytes in
    the header are the ISO-2022 shift and escape controls themselves.

    :param data: The raw byte data to examine.
    :returns: The file-signature result, or ``None`` when there is no
        signature or the text reading should stand.
    """
    return _detect_magic(data, _NON_ESCAPE_BINARY_ASCII)
