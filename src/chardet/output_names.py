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
    name stands, being the one that does.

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
    if superset is None:
        return result
    if include_encodings is not None and superset not in include_encodings:
        return result
    if exclude_encodings is not None and superset in exclude_encodings:
        return result
    # A rebound table may name a codec the registry does not list.
    info = REGISTRY.get(superset)
    if info is not None and not info.era & encoding_era:
        return result
    if data is None or decodes_without_error(data, superset):
        result["encoding"] = superset
    return result


# Deprecated alias — kept for external consumers.
apply_legacy_rename = apply_preferred_superset


#: Internal names whose display name resolves to a *narrower* Python codec.
#: ``EUC-JP`` is ``euc_jp``, which lacks the JIS X 0213 rows that
#: ``euc_jis_2004`` validated; ``SHIFT_JIS``, ``Big5`` and ``ISO-2022-JP``
#: narrow ``shift_jis_2004``, ``big5hkscs`` and ``iso2022_jp_2`` the same
#: way.  A test pins this set to what :mod:`codecs` reports, so a new
#: mapping cannot narrow silently.
NARROWER_DISPLAY_NAMES: frozenset[str] = frozenset(
    {"big5hkscs", "euc_jis_2004", "iso2022_jp_2", "shift_jis_2004"}
)

#: Lead bytes of the rows a narrowing display codec *reassigns* rather than
#: drops.  ``big5`` takes every byte pair ``big5hkscs`` takes in the 0xC6 and
#: 0xC7 rows and returns a different character for 243 of them, because Big5
#: put the ETen kana and Cyrillic block where HKSCS puts its own symbols:
#: 0xC6 0xA1 is U+2460 CIRCLED DIGIT ONE to ``big5hkscs`` and U+30FE KATAKANA
#: VOICED ITERATION MARK to ``big5``.  A clean decode says nothing about
#: that, so a window holding one of these bytes is held to
#: :func:`_reads_alike`; one holding neither cannot disagree and keeps the
#: single decode.  Entries only for pairs that agree on all 128 ASCII bytes,
#: which leaves out ``shift_jis_2004``: ``shift_jis`` reads 0x5C and 0x7E as
#: the ASCII characters they are, which is the reading a ``Shift_JIS`` label
#: means, so there the display name is the better of the two.  A test derives
#: both the table and the exclusion from the codecs.
_REASSIGNED_LEAD_BYTES: dict[str, bytes] = {"big5hkscs": b"\xc6\xc7"}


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
    """Return whether *display* reads *data* as the characters *encoding* does.

    Asked of a window that holds a lead byte from
    :data:`_REASSIGNED_LEAD_BYTES`, where a clean decode is not evidence of
    anything: both codecs take the bytes and hand back different text.

    Both decoders are fed the same chunks and their output is compared as
    it arrives, so the transient ``str`` stays bounded the way
    :func:`~chardet._utils.decodes_without_error` keeps it bounded.
    ``final=False`` leaves an incomplete sequence at the end deferred, as
    the tolerant decode does; the two decoders can defer different amounts
    of it, so each round compares only the output both have produced and
    carries the rest.

    :param data: The bytes the caller will decode.
    :param encoding: The internal codec name of the result.
    :param display: The codec the public name resolves to.
    :returns: ``True`` if both codecs read *data* as the same characters.
    """
    internal_decoder = codecs.getincrementaldecoder(encoding)()
    display_decoder = codecs.getincrementaldecoder(display)()
    internal_text = ""
    display_text = ""
    try:
        for pos in range(0, len(data), _DECODE_CHUNK_SIZE):
            chunk = data[pos : pos + _DECODE_CHUNK_SIZE]
            internal_text += internal_decoder.decode(chunk, final=False)
            display_text += display_decoder.decode(chunk, final=False)
            shared = min(len(internal_text), len(display_text))
            if internal_text[:shared] != display_text[:shared]:
                return False
            internal_text = internal_text[shared:]
            display_text = display_text[shared:]
    except UnicodeError:
        return False
    return internal_text == display_text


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
        decode-safety flip asks: whether the caller's ``.decode()`` raises,
        and nothing more, since a candidate whose display codec reassigns a
        row is still reported under its internal name and still decodes.
        ``False`` when *encoding* already passed the tolerant validity
        check: then only the display codec is checked, tolerating a cut
        sequence at the end as validity does, and a window holding a
        reassigned row's lead byte is checked by :func:`_reads_alike`
        instead, that decode answering both questions at once.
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
    reassigned = _REASSIGNED_LEAD_BYTES.get(encoding)
    if reassigned is not None and any(lead in data for lead in reassigned):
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
    display codec decodes it, and reads it the same way where that is a
    separate question (:func:`decodes_under_public_name`); otherwise the
    internal name stands, which Python's codecs accept as is.  Without
    *data* the rename is unconditional, as before.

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
