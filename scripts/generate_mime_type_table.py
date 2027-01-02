#!/usr/bin/env python
"""Generate the supported MIME types RST table.

Extracts MIME types by calling detect_magic() with known signatures
rather than importing private constants from the mypyc-compiled module.
"""

from __future__ import annotations

from chardet.pipeline.magic import detect_magic

# The JPEG 2000 signature box, and the start of the ftyp box up to its brand.
_JPEG2000 = b"\x00\x00\x00\x0cjP  \r\n\x87\n\x00\x00\x00\x14ftyp"

# (test_data, expected_mime, description, category)
# Each entry is minimal data that triggers the corresponding detection path.
_KNOWN_FORMATS: list[tuple[bytes, str, str]] = [
    # ftyp-based
    (b"\x00\x00\x00\x1cftyp" + b"avif" + b"\x00" * 16, "ftyp brand (avif)", "Images"),
    (b"\x00\x00\x00\x1cftyp" + b"heic" + b"\x00" * 16, "ftyp brand (heic)", "Images"),
    (
        b"\x00\x00\x00\x1cftyp" + b"hevc" + b"\x00" * 16,
        "ftyp brand (hevc)",
        "Images",
    ),
    (b"\x00\x00\x00\x1cftyp" + b"mif1" + b"\x00" * 16, "ftyp brand (mif1)", "Images"),
    (
        b"\x00\x00\x00\x1cftyp" + b"msf1" + b"\x00" * 16,
        "ftyp brand (msf1)",
        "Images",
    ),
    (b"\x00\x00\x00\x18ftypcrx " + b"\x00" * 12, "ftyp brand (crx)", "Images"),
    (b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 20, "ftyp brand (M4A)", "Audio"),
    (b"\x00\x00\x00\x14ftypqt  " + b"\x00" * 8, "ftyp brand (qt)", "Video"),
    (b"\x00\x00\x00\x18ftypisom" + b"\x00" * 12, "ftyp brand (isom)", "Video"),
    (
        b"\x00\x00\x00\x18ftyp3gp6" + b"\x00" * 12,
        "ftyp brand (3gp4 through 3gp9)",
        "Video",
    ),
    (
        b"\x00\x00\x00\x18ftyp3g2a" + b"\x00" * 12,
        "ftyp brand (3g2a through 3g2c)",
        "Video",
    ),
    # RIFF
    (b"RIFF\x00\x00\x00\x00WEBP", "RIFF subtype (WEBP)", "Images"),
    (b"RIFF\x00\x00\x00\x00WAVE", "RIFF subtype (WAVE)", "Audio"),
    (b"RIFF\x00\x00\x00\x00AVI ", "RIFF subtype (AVI)", "Video"),
    # EBML
    (b"\x1a\x45\xdf\xa3\x8b\x42\x82\x88matroska", "EBML DocType (matroska)", "Video"),
    # FORM
    (b"FORM\x00\x00\x00\x00AIFF", "FORM subtype (AIFF)", "Audio"),
    # Magic numbers - Images
    (b"\x89PNG\r\n\x1a\n" + b"\x00" * 8, "Magic (89 50 4e 47)", "Images"),
    (b"\xff\xd8\xff" + b"\x00" * 8, "Magic (ff d8 ff)", "Images"),
    (b"GIF89a" + b"\x00" * 8, "Magic (GIF89a)", "Images"),
    (
        b"BM" + b"\x00" * 12 + b"\x28\x00\x00\x00",
        "Magic (42 4d, known DIB header size)",
        "Images",
    ),
    (b"MM\x00\x2a" + b"\x00" * 8, "Magic (4d 4d 00 2a)", "Images"),
    (b"II\x2a\x00" + b"\x00" * 8, "Magic (49 49 2a 00)", "Images"),
    (b"8BPS" + b"\x00" * 8, "Magic (38 42 50 53)", "Images"),
    (b"DDS \x7c\x00\x00\x00", "Magic (44 44 53 20 7c 00 00 00)", "Images"),
    (b"\x76\x2f\x31\x01\x02" + b"\x00" * 8, "Magic (76 2f 31 01 02)", "Images"),
    (b"qoif" + b"\x00" * 8, "Magic (71 6f 69 66)", "Images"),
    (
        b"\xabKTX 11\xbb\r\n\x1a\n" + b"\x00" * 8,
        "Magic (ab 4b 54 58 20 31 31 bb 0d 0a 1a 0a)",
        "Images",
    ),
    (
        b"\xabKTX 20\xbb\r\n\x1a\n" + b"\x00" * 8,
        "Magic (ab 4b 54 58 20 32 30 bb 0d 0a 1a 0a)",
        "Images",
    ),
    (
        b"\x00\x00\x00\x0c\x4a\x58\x4c\x20\x0d\x0a\x87\x0a" + b"\x00" * 8,
        "Magic (00 00 00 0c 4a 58 4c 20)",
        "Images",
    ),
    (b"\xff\x0a" + b"\x00" * 8, "Magic (ff 0a)", "Images"),
    (b"\x00\x00\x01\x00" + b"\x00" * 8, "Magic (00 00 01 00)", "Images"),
    (b"icns" + b"\x00" * 8, "Magic (69 63 6e 73)", "Images"),
    (_JPEG2000 + b"jp2 ", "JPEG 2000 signature box", "Images"),
    (b"AT&TFORM\x00\x00\x00\x00DJVU", "AT&TFORM subtype (DJVU, DJVM, DJVI)", "Images"),
    (_JPEG2000 + b"jpx ", "JPEG 2000 ftyp brand (jpx)", "Images"),
    (_JPEG2000 + b"jpm ", "JPEG 2000 ftyp brand (jpm)", "Images"),
    (_JPEG2000 + b"mjp2", "JPEG 2000 ftyp brand (mjp2)", "Video"),
    # Magic numbers - Audio/Video
    (b"ID3" + b"\x00" * 10, "Magic (49 44 33)", "Audio"),
    (b"MThd" + b"\x00" * 10, "Magic (4d 54 68 64)", "Audio"),
    (bytes.fromhex("fff1508000fffc") * 2, "ADTS frame headers (ff f1/f9)", "Audio"),
    (
        bytes.fromhex("0b7700000040") + b"\x00" * 122,
        "Frame headers (0b 77, version 8)",
        "Audio",
    ),
    (bytes.fromhex("0b7700020080"), "Frame headers (0b 77, version 16)", "Audio"),
    (b"OggS" + b"\x00" * 10, "Magic (4f 67 67 53)", "Audio"),
    (
        b"OggS\x00\x02" + b"\x00" * 20 + b"\x01\x07\x80theora",
        "Ogg stream header (Theora)",
        "Video",
    ),
    (b"fLaC" + b"\x00" * 10, "Magic (66 4c 61 43)", "Audio"),
    (b"\x1a\x45\xdf\xa3" + b"\x00" * 8, "Magic (1a 45 df a3)", "Video"),
    (b"FLV\x01" + b"\x00" * 8, "Magic (46 4c 56 01)", "Video"),
    (
        bytes.fromhex("3026b2758e66cf11a6d900aa0062ce6c"),
        "Magic (30 26 b2 75 8e 66 cf 11)",
        "Video",
    ),
    # Magic numbers - Archives
    (b"PK\x03\x04" + b"\x00" * 26, "Magic (50 4b 03 04)", "Archives & Containers"),
    (
        bytes.fromhex("789c030000000001"),
        "Magic (78 01/5e/9c/da), and the data decompresses",
        "Archives & Containers",
    ),
    (b"\x1f\x8b" + b"\x00" * 10, "Magic (1f 8b)", "Archives & Containers"),
    (b"BZh" + b"\x00" * 10, "Magic (42 5a 68)", "Archives & Containers"),
    (
        b"\xfd7zXZ\x00" + b"\x00" * 8,
        "Magic (fd 37 7a 58 5a 00)",
        "Archives & Containers",
    ),
    (
        b"7z\xbc\xaf\x27\x1c" + b"\x00" * 8,
        "Magic (37 7a bc af 27 1c)",
        "Archives & Containers",
    ),
    (b"Rar!\x1a\x07\x00" + b"\x00" * 8, "Magic (52 61 72 21)", "Archives & Containers"),
    (b"\x28\xb5\x2f\xfd" + b"\x00" * 8, "Magic (28 b5 2f fd)", "Archives & Containers"),
    (b"\x04\x22\x4d\x18" + b"\x00" * 8, "Magic (04 22 4d 18)", "Archives & Containers"),
    (
        b"\xff\x06\x00\x00sNaPpY",
        "Magic (ff 06 00 00 73 4e 61 50 70 59)",
        "Archives & Containers",
    ),
    (b"MSCF" + b"\x00" * 8, "Magic (4d 53 43 46)", "Archives & Containers"),
    (b"!<arch>\n" + b"\x00" * 8, "Magic (!<arch>)", "Archives & Containers"),
    (
        b"!<arch>\ndebian-binary",
        "Magic (!<arch>, first member debian-binary)",
        "Archives & Containers",
    ),
    (
        b"\xed\xab\xee\xdb\x03" + b"\x00" * 8,
        "Magic (ed ab ee db)",
        "Archives & Containers",
    ),
    (
        b"\x00" * 257 + b"ustar\x00" + b"\x00" * 8,
        "ustar at offset 257",
        "Archives & Containers",
    ),
    # Magic numbers - Documents & Data
    (
        b"SIMPLE  =                    T".ljust(80) + b"BITPIX  = ",
        "FITS header (SIMPLE and BITPIX)",
        "Documents & Data",
    ),
    (
        b"\x00" * 128 + b"DICM\x02\x00\x00\x00UL\x04\x00\xc4\x00\x00\x00",
        "DICM at offset 128",
        "Documents & Data",
    ),
    (
        b"MATLAB 5.0 MAT-file".ljust(124) + b"\x00\x01IM",
        "MATLAB header text and version at offset 124",
        "Documents & Data",
    ),
    (b"%PDF-" + b"\x00" * 8, "Magic (25 50 44 46)", "Documents & Data"),
    (
        b"SQLite format 3\x00" + b"\x00" * 8,
        "Magic (53 51 4c 69 74 65)",
        "Documents & Data",
    ),
    (
        b"\x00\x01\x00\x00Standard Jet DB\x00\x01\x00\x00\x00" + b"\x00" * 8,
        "Magic (00 01 00 00, Standard Jet DB or Standard ACE DB)",
        "Documents & Data",
    ),
    (b"ARROW1" + b"\x00" * 8, "Magic (41 52 52 4f 57 31)", "Documents & Data"),
    (b"PAR1" + b"\x00" * 8, "Magic (50 41 52 31)", "Documents & Data"),
    (
        b"CDF\x01" + b"\x00" * 12,
        "Magic (43 44 46 followed by 01, 02, or 05)",
        "Documents & Data",
    ),
    (b"glTF" + b"\x00" * 8, "Magic (67 6c 54 46)", "Documents & Data"),
    (b"TZif2" + b"\x00" * 15, "Magic (54 5a 69 66)", "Documents & Data"),
    (
        b"\x00" * 8 + b"\x04" + b"\x00" * 27 + b"acsp",
        "acsp at offset 36, version at offset 8",
        "Documents & Data",
    ),
    (b"\x00asm" + b"\x00" * 8, "Magic (00 61 73 6d)", "Documents & Data"),
    (
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
        "Magic (d0 cf 11 e0 a1 b1 1a e1)",
        "Documents & Data",
    ),
    (b"bplist00", "Magic (bplist00)", "Documents & Data"),
    (b"\xde\x12\x04\x95" + b"\x00" * 8, "Magic (de 12 04 95)", "Documents & Data"),
    (
        bytes.fromhex("3cb86418caef9c95cd211cbf60a1bddd"),
        "Magic (3c b8 64 18 ca ef 9c 95)",
        "Documents & Data",
    ),
    (b"NIBArchive\x01\x00\x00\x00", "Magic (NIBArchive)", "Documents & Data"),
    (b"\x89HDF\r\n\x1a\n", "Magic (89 48 44 46)", "Documents & Data"),
    (b"\x93NUMPY", "Magic (93 4e 55 4d 50 59)", "Documents & Data"),
    (b"GGUF" + b"\x00" * 8, "Magic (47 47 55 46)", "Documents & Data"),
    (
        b"BLENDER-v402REND" + b"\x00" * 8,
        "Magic (BLENDER, pointer size, byte order, version, block code)",
        "Documents & Data",
    ),
    (b"\xd4\xc3\xb2\xa1\x02\x00\x04\x00", "Magic (d4 c3 b2 a1)", "Documents & Data"),
    (
        b"\n\r\r\n\x1c\x00\x00\x00\x4d\x3c\x2b\x1a",
        "Magic (0a 0d 0d 0a, byte-order mark at offset 8)",
        "Documents & Data",
    ),
    # Magic numbers - Executables
    (b"dex\n" + b"\x00" * 8, "Magic (64 65 78 0a)", "Executables & Bytecode"),
    (b"\x7fELF" + b"\x00" * 8, "Magic (7f 45 4c 46)", "Executables & Bytecode"),
    (
        b"\xfe\xed\xfa\xce" + b"\x00" * 8,
        "Magic (fe ed fa ce/cf)",
        "Executables & Bytecode",
    ),
    (
        b"\xca\xfe\xba\xbe\x00\x00\x00\x02" + b"\x00" * 8,
        "Magic (ca fe ba be, nfat_arch <= 20)",
        "Executables & Bytecode",
    ),
    (
        b"\xca\xfe\xba\xbe\x00\x00\x00\x37" + b"\x00" * 8,
        "Magic (ca fe ba be, version >= 45)",
        "Executables & Bytecode",
    ),
    (b"MZ" + b"\x00" * 12, "Magic (4d 5a)", "Executables & Bytecode"),
    # Magic numbers - Fonts
    (b"wOFF" + b"\x00" * 8, "Magic (77 4f 46 46)", "Fonts"),
    (b"wOF2" + b"\x00" * 8, "Magic (77 4f 46 32)", "Fonts"),
    (b"OTTO" + b"\x00" * 8, "Magic (4f 54 54 4f)", "Fonts"),
    (b"ttcf" + b"\x00" * 8, "Magic (74 74 63 66)", "Fonts"),
    (b"\x00\x01\x00\x00" + b"\x00" * 8, "Magic (00 01 00 00)", "Fonts"),
]

# ZIP subtypes need real ZIP headers
_ZIP_SUBTYPES: list[tuple[str, str]] = [
    (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "ZIP entry (xl/)",
    ),
    (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "ZIP entry (word/)",
    ),
    (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "ZIP entry (ppt/)",
    ),
    ("application/java-archive", "ZIP entry (META-INF/MANIFEST.MF)"),
    ("application/vnd.android.package-archive", "ZIP entry (AndroidManifest.xml)"),
    ("application/epub+zip", "ZIP mimetype entry or META-INF/container.xml"),
    ("application/x-wheel+zip", "ZIP entry (\\*.dist-info/)"),
    ("application/vnd.oasis.opendocument.text", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.text-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.text-master", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.text-master-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.text-web", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.spreadsheet", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.spreadsheet-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.presentation", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.presentation-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.graphics", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.graphics-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.chart", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.chart-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.image", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.image-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.formula", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.formula-template", "ZIP mimetype entry"),
    ("application/vnd.oasis.opendocument.base", "ZIP mimetype entry"),
]

# Text MIME types (set by pipeline stages, not magic.py)
_TEXT_MIMES: list[tuple[str, str]] = [
    ("text/plain", "Default for text encodings"),
    ("text/html", "Markup charset (HTML meta tags)"),
    ("text/xml", "Markup charset (XML declaration)"),
    ("text/css", "Markup charset (CSS ``@charset`` rule)"),
    ("text/x-python", "Markup charset (PEP 263 declaration)"),
    ("application/octet-stream", "Default for unknown binary"),
]

CATEGORY_ORDER = [
    "Images",
    "Audio",
    "Video",
    "Archives & Containers",
    "Documents & Data",
    "Executables & Bytecode",
    "Fonts",
    "Text",
]


def main() -> None:
    """Print the supported MIME types RST table to stdout."""
    entries: list[tuple[str, str, str]] = []  # (mime, method, category)
    seen: set[str] = set()

    # Verify each known format against detect_magic and collect results
    for data, method, category in _KNOWN_FORMATS:
        result = detect_magic(data)
        if result is None:
            continue
        mime = result.mime_type
        if mime and mime not in seen:
            seen.add(mime)
            entries.append((mime, method, category))

    # ZIP subtypes (can't easily test without building real ZIP headers)
    for mime, method in _ZIP_SUBTYPES:
        if mime not in seen:
            seen.add(mime)
            entries.append(
                (
                    mime,
                    method,
                    "Archives & Containers"
                    if "oasis" not in mime
                    else "Documents & Data",
                )
            )

    # Text MIME types
    for mime, method in _TEXT_MIMES:
        if mime not in seen:
            seen.add(mime)
            cat = "Text" if mime.startswith("text/") else "Documents & Data"
            entries.append((mime, method, cat))

    print("Supported MIME Types")
    print("====================")
    print()
    print(f"chardet identifies **{len(seen)} MIME types** across binary and text")
    print("content. Binary files are identified by magic number signatures;")
    print("text files get MIME types from the detection pipeline stage that")
    print("identified them, or default to ``text/plain``.")
    print()
    print(".. list-table::")
    print("   :header-rows: 1")
    print("   :widths: 40 40")
    print()
    print("   * - MIME Type")
    print("     - Detection Method")
    for mime, method, _category in sorted(entries):
        print(f"   * - ``{mime}``")
        print(f"     - {method}")
    print()


if __name__ == "__main__":
    main()
