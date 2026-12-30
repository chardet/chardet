"""Public-API encoding-name remapping.

Two output transforms applied to detection results before they cross the
public API:

* :func:`apply_preferred_superset` -- when the ``prefer_superset`` API option
  is enabled, replaces detected ISO/subset encoding names with their
  Windows/CP supersets that modern software actually uses
  (e.g., ISO-8859-1 -> Windows-1252).

* :func:`apply_compat_names` -- when the default ``compat_names=True`` mode
  is enabled, maps internal Python codec names to the names chardet 5.x/6.x
  returned, preserving backward compatibility for callers that compare
  encoding strings directly.

Both transforms operate in-place on a :class:`~chardet.pipeline.DetectionDict`
and return the same dict for fluent chaining.
"""

from __future__ import annotations

import codecs

from chardet._utils import (
    _DECODE_CHUNK_SIZE,
    decodes_completely,
    decodes_without_error,
)
from chardet.enums import EncodingEra
from chardet.pipeline import DetectionDict
from chardet.registry import REGISTRY

# Preferred superset name for each encoding, used by the ``prefer_superset``
# API option.  When enabled, detected encoding names are replaced with the
# Windows/CP superset that modern software actually uses (browsers, editors,
# etc. treat these ISO subsets as their Windows counterparts).
# Every pair is a true superset: the two codecs agree on each printable
# byte both define, and the WHATWG Encoding Standard merges the same labels.
# ISO-8859-2, -5, -6, -7, -8 and -13 are absent on purpose.  Their Windows
# look-alikes put some characters on different bytes (nearly all of them
# for ISO-8859-5 and cp1251), browsers keep them apart, and an ISO-8859-8
# answer is how visual-order Hebrew is told from logical-order Windows-1255.
# This is a *selection*, not the codec fact: the registry owns which
# superset each encoding has (``EncodingInfo.superset``), and this table is
# the subset of those pairs the option applies.  It is public through
# ``UniversalDetector.LEGACY_MAP``, so changing a pair changes
# ``prefer_superset=True`` output (ADR-0007).  ``iso8859-11`` is an alias of
# the registry's ``tis-620``, which the pipeline reports instead.
# Values are lowercase codec names, like the keys: this table only swaps one
# codec for another.  Display casing ("Windows-1252") is a separate step that
# :data:`_COMPAT_NAMES` applies afterwards, and a display-cased value here
# would reach it under a name it cannot map and no codec accepts.
PREFERRED_SUPERSET: dict[str, str] = {
    "ascii": "cp1252",
    "euc_kr": "cp949",
    "iso8859-1": "cp1252",
    "iso8859-9": "cp1254",
    "iso8859-11": "cp874",
    "tis-620": "cp874",
}


# Mapping from Python codec names to chardet 5.x/6.x compatible display names.
# Only entries where codec name differs from the compat output are listed.
# Encodings where codec name == compat name (e.g., "ascii", "utf-8") and
# encodings new to v7 have no entry — the codec name passes through unchanged.
_COMPAT_NAMES: dict[str, str] = {
    # 5.x compat — these encodings existed in chardet 5.x with different names
    "big5hkscs": "Big5",
    "cp855": "IBM855",
    "cp866": "IBM866",
    "cp874": "CP874",
    "cp932": "CP932",
    "cp949": "CP949",
    "euc_jis_2004": "EUC-JP",
    "euc_kr": "EUC-KR",
    "gb18030": "GB18030",
    "hz": "HZ-GB-2312",
    "iso2022_jp_2": "ISO-2022-JP",
    "iso2022_kr": "ISO-2022-KR",
    "iso8859-1": "ISO-8859-1",
    "iso8859-2": "ISO-8859-2",
    "iso8859-5": "ISO-8859-5",
    "iso8859-6": "ISO-8859-6",
    "iso8859-7": "ISO-8859-7",
    "iso8859-8": "ISO-8859-8",
    "iso8859-9": "ISO-8859-9",
    "iso8859-13": "ISO-8859-13",
    "johab": "Johab",
    "koi8-r": "KOI8-R",
    "mac-cyrillic": "MacCyrillic",
    "mac-roman": "MacRoman",
    "shift_jis_2004": "SHIFT_JIS",
    "tis-620": "TIS-620",
    "utf-16": "UTF-16",
    "utf-32": "UTF-32",
    "utf-8-sig": "UTF-8-SIG",
    "cp1250": "Windows-1250",
    "cp1251": "Windows-1251",
    "cp1252": "Windows-1252",
    "cp1253": "Windows-1253",
    "cp1254": "Windows-1254",
    "cp1255": "Windows-1255",
    "cp1256": "Windows-1256",
    "cp1257": "Windows-1257",
    # 6.x compat — new in chardet 6.x with different names
    "kz1048": "KZ1048",
    "mac-greek": "MacGreek",
    "mac-iceland": "MacIceland",
    "mac-latin2": "MacLatin2",
    "mac-turkish": "MacTurkish",
}


def _remap_encoding(result: DetectionDict, mapping: dict[str, str]) -> DetectionDict:
    """Replace the encoding name using *mapping*, modifying *result* in-place."""
    enc = result.get("encoding")
    if isinstance(enc, str):
        result["encoding"] = mapping.get(enc, enc)
    return result


def _filters_allow(
    encoding: str,
    include_encodings: frozenset[str] | None,
    exclude_encodings: frozenset[str] | None,
    encoding_era: EncodingEra,
) -> bool:
    """Return whether the caller's filters let a remap report *encoding*."""
    if include_encodings is not None and encoding not in include_encodings:
        return False
    if exclude_encodings is not None and encoding in exclude_encodings:
        return False
    # A rebound table may name a codec the registry does not list.
    info = REGISTRY.get(encoding)
    return info is None or bool(info.era & encoding_era)


def apply_preferred_superset(
    result: DetectionDict,
    data: bytes | None = None,
    *,
    include_encodings: frozenset[str] | None = None,
    exclude_encodings: frozenset[str] | None = None,
    encoding_era: EncodingEra = EncodingEra.ALL,
) -> DetectionDict:
    """Replace the encoding name with its preferred Windows/CP superset.

    Modifies the ``"encoding"`` value in *result* in-place and returns *result*
    for fluent chaining.

    The Windows code pages leave a few C1 positions undefined that their ISO
    subsets map (0x81, 0x8D, 0x8F, 0x90, 0x9D under cp1252), so the remap is
    decode-safe only for data that avoids them.  When *data* is given, the
    remap applies only if the superset decodes it; otherwise the detected
    name stands, being the one that does.  For EUC-KR, CP949 must also
    read composed Hangul syllables the same way.

    :param result: A detection result dict containing an ``"encoding"`` key.
    :param data: The bytes *result* was detected from, when known.
    :param include_encodings: Canonical encoding names (as returned by
        :func:`~chardet.registry.normalize_encodings`) allowed in the result.
        The superset is skipped when it is not one of them.
    :param exclude_encodings: Canonical encoding names forbidden in the
        result.  The superset is skipped when it is one of them.
    :param encoding_era: The eras the result may name.  The superset is
        skipped when its era is not one of them.
    :returns: The same *result* dict, modified in-place.
    """
    enc = result.get("encoding")
    if not isinstance(enc, str):
        return result
    superset = PREFERRED_SUPERSET.get(enc)
    if superset is None or not _filters_allow(
        superset, include_encodings, exclude_encodings, encoding_era
    ):
        return result
    # Python's EUC-KR codec writes some Hangul syllables as a filler
    # (A4 D4) and three jamo. CP949 reads all four separately. The bytes
    # can also straddle two ordinary characters, so compare the text.
    if enc == "euc_kr" and data is not None and b"\xa4\xd4" in data:
        if not _reads_alike(data, enc, superset):
            return result
    elif data is not None and not decodes_without_error(data, superset):
        return result
    result["encoding"] = superset
    return result


# Deprecated alias — kept for external consumers.
apply_legacy_rename = apply_preferred_superset


def _cp932_reads_ascii_backslash_or_tilde(data: bytes) -> bool:
    r"""Return whether *data* decodes as CP932 to text with a ``\`` or ``~``.

    CP932 produces those two only from the single bytes 0x5C and 0x7E, so the
    decoded text tells them apart from the same bytes inside a kanji.
    """
    if b"\\" not in data and b"~" not in data:
        return False
    decoder = codecs.getincrementaldecoder("cp932")()
    found = False
    try:
        for pos in range(0, len(data), _DECODE_CHUNK_SIZE):
            text = decoder.decode(data[pos : pos + _DECODE_CHUNK_SIZE])
            found = found or "\\" in text or "~" in text
    except UnicodeError:
        return False
    return found


def avoid_yen_sign_codec(
    result: DetectionDict,
    data: bytes,
    *,
    include_encodings: frozenset[str] | None = None,
    exclude_encodings: frozenset[str] | None = None,
    encoding_era: EncodingEra = EncodingEra.ALL,
) -> DetectionDict:
    r"""Report ``cp932`` where ``shift_jis_2004`` would garble ASCII.

    Python's ``shift_jis_2004`` codec reads 0x5C as a yen sign and 0x7E as an
    overline, so ``C:\DOS`` comes back as ``C:¥DOS``.  The default display
    name, ``SHIFT_JIS``, resolves to a codec that reads both as ASCII; with
    ``compat_names=False`` the caller would get the internal name, so this
    replaces it when the data holds one of those characters and CP932 decodes
    it.  See ADR-0008 for why this is not a general rule.

    :param result: A detection result dict containing an ``"encoding"`` key.
    :param data: The bytes *result* was detected from.
    :param include_encodings: As in :func:`apply_preferred_superset`.
    :param exclude_encodings: As in :func:`apply_preferred_superset`.
    :param encoding_era: As in :func:`apply_preferred_superset`.
    :returns: The same *result* dict, modified in-place.
    """
    if (
        result.get("encoding") == "shift_jis_2004"
        and _filters_allow("cp932", include_encodings, exclude_encodings, encoding_era)
        and _cp932_reads_ascii_backslash_or_tilde(data)
    ):
        result["encoding"] = "cp932"
    return result


#: Internal names whose display name resolves to a *narrower* Python codec.
#: ``EUC-JP`` is ``euc_jp``, which lacks the JIS X 0213 rows that
#: ``euc_jis_2004`` validated; ``SHIFT_JIS``, ``Big5`` and ``ISO-2022-JP``
#: narrow ``shift_jis_2004``, ``big5hkscs`` and ``iso2022_jp_2`` the same
#: way.  A test pins this set to what :mod:`codecs` reports, so a new
#: mapping cannot narrow silently.
NARROWER_DISPLAY_NAMES: frozenset[str] = frozenset(
    {"big5hkscs", "euc_jis_2004", "iso2022_jp_2", "shift_jis_2004"}
)

#: Encodings whose narrower display codec decodes some bytes to different
#: characters.  Python's ``big5hkscs`` follows the layout ETEN and the WHATWG
#: ``Big5`` index use for the 0xC6 and 0xC7 rows; Python's ``big5`` follows an
#: older Unicode table that orders them differently.  Both decode 0xC6 0xA1,
#: to U+2460 CIRCLED DIGIT ONE and to U+30FE KATAKANA VOICED ITERATION MARK,
#: and 243 pairs disagree that way.  A clean decode under the display codec
#: is not enough for these; :func:`_reads_alike` compares the text.
#:
#: ``shift_jis_2004`` is left out although its display codec also reads two
#: bytes differently.  There the display codec is the better reading: 0x5C
#: and 0x7E are a backslash and a tilde to ``shift_jis`` and to the web, and
#: a yen sign and an overline to ``shift_jis_2004``.  See ADR-0008.
_REASSIGNED_BY_DISPLAY: frozenset[str] = frozenset({"big5hkscs"})


def display_codec(encoding: str) -> str:
    """Return the codec that *encoding*'s display name resolves to.

    ``compat_names=True`` reports ``shift_jis_2004`` as ``SHIFT_JIS``, which
    :mod:`codecs` resolves to plain ``shift_jis``; that narrower codec is
    the one a caller decodes with.  Names without a display entry resolve
    to themselves.

    :param encoding: An internal (canonical registry) encoding name.
    :returns: The Python codec name behind the name the caller sees.
    """
    return codecs.lookup(_COMPAT_NAMES.get(encoding, encoding)).name


def _reads_alike(data: bytes, encoding: str, display: str) -> bool:
    """Return whether *encoding* and *display* decode *data* to the same text.

    An incomplete sequence at the end of *data* is tolerated, as in
    :func:`~chardet._utils.decodes_without_error`, and the chunks keep the
    decoded text bounded the same way.

    :param data: The bytes the caller will decode.
    :param encoding: The internal codec name of the result.
    :param display: The codec the public name resolves to.
    :returns: ``True`` if both codecs read *data* as the same characters.
    """
    internal_decoder = codecs.getincrementaldecoder(encoding)()
    display_decoder = codecs.getincrementaldecoder(display)()
    try:
        for pos in range(0, len(data), _DECODE_CHUNK_SIZE):
            chunk = data[pos : pos + _DECODE_CHUNK_SIZE]
            if internal_decoder.decode(chunk) != display_decoder.decode(chunk):
                return False
    except UnicodeError:
        return False
    return True


def decodes_under_public_name(data: bytes, encoding: str, *, complete: bool) -> bool:
    """Return whether *data* decodes under the name the caller will see.

    The display codec is checked only when it is narrower than *encoding*
    (:data:`NARROWER_DISPLAY_NAMES`); every other display name is the same
    codec under another spelling.

    :param data: The bytes the caller will decode.
    :param encoding: The internal codec name of the result.
    :param complete: ``True`` when *data* is the caller's whole input: then
        *encoding* itself is checked too, and both checks are strict
        (:func:`~chardet._utils.decodes_completely`), the question the
        decode-safety flip asks.  ``False`` when *encoding* already passed
        the tolerant validity check: then only the display codec is
        checked, tolerating a cut sequence at the end as validity does.
        For :data:`_REASSIGNED_BY_DISPLAY` that check also compares the
        text.
    :returns: ``True`` if the caller's decode under the public name works.
    """
    if complete:
        if not decodes_completely(data, encoding):
            return False
        return encoding not in NARROWER_DISPLAY_NAMES or decodes_completely(
            data, _COMPAT_NAMES[encoding]
        )
    if encoding not in NARROWER_DISPLAY_NAMES:
        return True
    display = _COMPAT_NAMES[encoding]
    if encoding in _REASSIGNED_BY_DISPLAY:
        return _reads_alike(data, encoding, display)
    return decodes_without_error(data, display)


def apply_compat_names(
    result: DetectionDict,
    data: bytes | None = None,
) -> DetectionDict:
    """Convert internal codec names to chardet 5.x/6.x compatible names.

    Modifies the ``"encoding"`` value in *result* in-place and returns *result*
    for fluent chaining.

    The internal name is the codec the pipeline validated the data under.
    For the names in :data:`NARROWER_DISPLAY_NAMES` the display name is a
    smaller codec, so when *data* is given the rename applies only if the
    display codec decodes it, and for ``big5hkscs`` decodes it to the same
    text; otherwise the internal name stands, which Python's codecs accept
    as is.  Without *data* the rename is unconditional, as before.

    :param result: A detection result dict containing an ``"encoding"`` key.
    :param data: The bytes *result* was detected from, when known.
    :returns: The same *result* dict, modified in-place.
    """
    enc = result.get("encoding")
    if (
        data is not None
        and isinstance(enc, str)
        and not decodes_under_public_name(data, enc, complete=False)
    ):
        return result
    return _remap_encoding(result, _COMPAT_NAMES)
