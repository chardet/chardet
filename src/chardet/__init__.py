"""Universal character encoding detector — 0BSD-licensed rewrite."""

from __future__ import annotations

from collections.abc import Iterable

from chardet._request import _DEFAULT_CHUNK_SIZE, DetectionRequest
from chardet._utils import DEFAULT_MAX_BYTES, MINIMUM_THRESHOLD
from chardet._version import __version__
from chardet.detector import UniversalDetector
from chardet.enums import EncodingEra, LanguageFilter
from chardet.pipeline import DetectionDict, DetectionResult

__all__ = [
    "DEFAULT_MAX_BYTES",
    "MINIMUM_THRESHOLD",
    "DetectionDict",
    "DetectionResult",
    "EncodingEra",
    "LanguageFilter",
    "UniversalDetector",
    "__version__",
    "detect",
    "detect_all",
]


def _as_bytes(byte_str: bytes | bytearray | memoryview, max_bytes: int) -> bytes:
    """Return *byte_str* as ``bytes``, copying no more than detection reads.

    A plain ``bytearray`` or a ``memoryview`` is cut to *max_bytes* plus
    one: the extra byte tells the pipeline that the input went on past
    the cap.  Subclasses are copied whole, since they can define their
    own ``__bytes__``.

    Anything else is rejected rather than passed to ``bytes()``: that
    constructor invents data for some types (``bytes(123)`` is 123 NUL
    bytes, allocated before the cap can apply) and copies others whole.
    """
    if isinstance(byte_str, bytes):
        return byte_str
    if type(byte_str) is bytearray:
        # A slice, not a memoryview: while a view is open, another thread
        # that appends to the caller's buffer gets a BufferError.
        return bytes(byte_str[: max_bytes + 1])
    if isinstance(byte_str, memoryview):
        view = byte_str.cast("B") if byte_str.c_contiguous else byte_str
        return view[: max_bytes + 1].tobytes()[: max_bytes + 1]
    if isinstance(byte_str, bytearray):
        return bytes(byte_str)
    msg = (
        "byte_str must be bytes, bytearray or memoryview, "
        f"not {type(byte_str).__name__}"
    )
    raise TypeError(msg)


def __getattr__(name: str) -> object:
    """Resolve the deprecated ``chardet.equivalences`` submodule on demand.

    Before the 7.5 split, ``chardet/__init__.py`` imported that module for
    its own use, which as a side effect made ``chardet.equivalences`` work
    without an explicit ``import chardet.equivalences``.  This package now
    imports :mod:`chardet.output_names` instead, so the attribute is bound
    lazily here: importing the shim eagerly would fire its deprecation
    warning on every ``import chardet``.
    """
    if name == "equivalences":
        # ``from chardet import equivalences`` would re-enter this function:
        # the import machinery probes the parent package with ``hasattr``
        # first.  Kept local so the shim stays off the eager import path.
        import importlib  # noqa: PLC0415

        return importlib.import_module("chardet.equivalences")
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)


def detect(  # noqa: PLR0913
    byte_str: bytes | bytearray | memoryview,
    should_rename_legacy: bool = False,
    encoding_era: EncodingEra = EncodingEra.ALL,
    chunk_size: int = _DEFAULT_CHUNK_SIZE,
    max_bytes: int = DEFAULT_MAX_BYTES,
    *,
    prefer_superset: bool = False,
    compat_names: bool = True,
    include_encodings: Iterable[str] | None = None,
    exclude_encodings: Iterable[str] | None = None,
    no_match_encoding: str | None = "cp1252",
    empty_input_encoding: str | None = "utf-8",
) -> DetectionDict:
    """Detect the encoding of the given byte string.

    :param byte_str: The byte sequence to detect encoding for.
    :param should_rename_legacy: Deprecated alias for *prefer_superset*.
    :param encoding_era: Restrict candidate encodings to the given era.
    :param chunk_size: Deprecated -- accepted for backward compatibility but
        has no effect.
    :param max_bytes: Maximum number of bytes to examine from *byte_str*.
        The reported name always decodes the examined bytes, and the
        default (200,000) is enough to identify a real document.
    :param prefer_superset: If ``True``, report a subset encoding under
        the Windows/CP superset that browsers decode it as: ISO-8859-1
        and ASCII as Windows-1252, ISO-8859-9 as Windows-1254, TIS-620 as
        CP874, EUC-KR as CP949.  Only true supersets are renamed.  The
        superset reads the subset's text the same way and also covers the
        characters the subset lacks, such as curly quotes.  ISO-8859-2,
        -5, -6, -7, -8 and -13 keep their own names, because their
        Windows look-alikes put some characters on different bytes.  The
        remap is skipped when the superset
        cannot decode the examined window itself (the Windows code pages
        leave a few C1 positions undefined that the ISO subsets map), so
        the reported name always decodes what was examined.  It is also
        skipped when *encoding_era*, *include_encodings*, or
        *exclude_encodings* rule the superset out, so the result never
        names an encoding those filters exclude.  If ``False``
        (default), the detected
        encoding is reported under its own name --- note this only skips
        the renaming step; it is not a promise of the *smallest* matching
        encoding, since detection may natively choose a superset that fits
        the data better.  The default will change to ``True`` in chardet
        8.0; pass ``False`` explicitly if you depend on subset names.
    :param compat_names: If ``True`` (default), return encoding names
        compatible with chardet 5.x/6.x.  If ``False``, return raw Python
        codec names.
    :param include_encodings: If given, restrict detection to only these
        encodings (names or aliases).
    :param exclude_encodings: If given, remove these encodings from the
        candidate set.
    :param no_match_encoding: Encoding to return when no candidate survives
        the pipeline.  Defaults to ``"cp1252"``.  It is returned as given,
        at confidence 0.10, and is the one answer that is not checked
        against the data: it is the caller's sentinel for "nothing fit".
        Pass ``None`` to get ``encoding=None`` at confidence 0.0 instead.
    :param empty_input_encoding: Encoding to return for empty input.  Defaults
        to ``"utf-8"``.  Pass ``None`` to get ``encoding=None`` at
        confidence 0.0 instead.
    :returns: A dictionary with keys ``"encoding"``, ``"confidence"``,
        ``"language"``, and ``"mime_type"``.
    """
    request = DetectionRequest.resolve(
        should_rename_legacy=should_rename_legacy,
        encoding_era=encoding_era,
        chunk_size=chunk_size,
        max_bytes=max_bytes,
        prefer_superset=prefer_superset,
        compat_names=compat_names,
        include_encodings=include_encodings,
        exclude_encodings=exclude_encodings,
        no_match_encoding=no_match_encoding,
        empty_input_encoding=empty_input_encoding,
        stacklevel=3,
    )
    data = _as_bytes(byte_str, max_bytes)
    return request.render(request.run(data), data[:max_bytes])[0]


def detect_all(  # noqa: PLR0913
    byte_str: bytes | bytearray | memoryview,
    ignore_threshold: bool = False,
    should_rename_legacy: bool = False,
    encoding_era: EncodingEra = EncodingEra.ALL,
    chunk_size: int = _DEFAULT_CHUNK_SIZE,
    max_bytes: int = DEFAULT_MAX_BYTES,
    *,
    prefer_superset: bool = False,
    compat_names: bool = True,
    include_encodings: Iterable[str] | None = None,
    exclude_encodings: Iterable[str] | None = None,
    no_match_encoding: str | None = "cp1252",
    empty_input_encoding: str | None = "utf-8",
) -> list[DetectionDict]:
    """Detect all possible encodings of the given byte string.

    When *ignore_threshold* is False (the default), results with confidence
    <= MINIMUM_THRESHOLD (0.20) are filtered out.  If all results are below
    the threshold, the full unfiltered list is returned as a fallback so the
    caller always receives at least one result.

    :param byte_str: The byte sequence to detect encoding for.
    :param ignore_threshold: If ``True``, return all candidate encodings
        regardless of confidence score.
    :param should_rename_legacy: Deprecated alias for *prefer_superset*.
    :param encoding_era: Restrict candidate encodings to the given era.
    :param chunk_size: Deprecated -- accepted for backward compatibility but
        has no effect.
    :param max_bytes: Maximum number of bytes to examine from *byte_str*.
    :param prefer_superset: If ``True``, report subset encodings in the
        results under their Windows/CP supersets.
        If ``False`` (default), skip the renaming --- not a promise of the
        smallest matching encoding.  The default will change to ``True``
        in chardet 8.0.  See :func:`detect` for details.
    :param compat_names: If ``True`` (default), return encoding names
        compatible with chardet 5.x/6.x.  If ``False``, return raw Python
        codec names.
    :param include_encodings: If given, restrict detection to only these
        encodings (names or aliases).
    :param exclude_encodings: If given, remove these encodings from the
        candidate set.
    :param no_match_encoding: Encoding to return when no candidate survives
        the pipeline.  Defaults to ``"cp1252"``.  Pass ``None`` to get
        ``encoding=None`` at confidence 0.0 instead.
    :param empty_input_encoding: Encoding to return for empty input.  Defaults
        to ``"utf-8"``.  Pass ``None`` to get ``encoding=None`` at
        confidence 0.0 instead.
    :returns: A list of dictionaries, sorted by descending confidence, one
        per encoding name.
    """
    request = DetectionRequest.resolve(
        should_rename_legacy=should_rename_legacy,
        encoding_era=encoding_era,
        chunk_size=chunk_size,
        max_bytes=max_bytes,
        prefer_superset=prefer_superset,
        compat_names=compat_names,
        include_encodings=include_encodings,
        exclude_encodings=exclude_encodings,
        no_match_encoding=no_match_encoding,
        empty_input_encoding=empty_input_encoding,
        stacklevel=3,
    )
    data = _as_bytes(byte_str, max_bytes)
    return request.render(
        request.run(data, full_ranking=True),
        data[:max_bytes],
        all_results=True,
        ignore_threshold=ignore_threshold,
    )
