"""UniversalDetector — streaming encoding detection."""

from __future__ import annotations

import warnings
from collections.abc import Iterable
from types import MappingProxyType
from typing import ClassVar

from chardet import _utils
from chardet._request import DetectionRequest
from chardet._utils import DEFAULT_MAX_BYTES, validate_bytes_like
from chardet.enums import EncodingEra, LanguageFilter
from chardet.output_names import PREFERRED_SUPERSET
from chardet.pipeline import _NONE_RESULT, DetectionDict


def _byte_chunk(byte_str: bytes | bytearray) -> bytes | bytearray | memoryview:
    """View a C-contiguous buffer exporter as 1-D bytes, preserving sequences."""
    if isinstance(byte_str, (bytes, bytearray)):
        return byte_str
    try:
        view = memoryview(byte_str)
    except TypeError:
        return byte_str  # Preserve support for sequences of byte values.
    if view.c_contiguous:
        return view.cast("B") if view.nbytes else b""
    return byte_str


class UniversalDetector:
    """Streaming character encoding detector.

    Implements a feed/close pattern for incremental detection of character
    encoding from byte streams.  Compatible with the chardet 6.x API.

    All detection is performed by the same pipeline used by
    :func:`chardet.detect` and :func:`chardet.detect_all`, ensuring
    consistent results regardless of which API is used.

    .. note::

        This class is **not** thread-safe.  Each thread should create its own
        :class:`UniversalDetector` instance.
    """

    MINIMUM_THRESHOLD = _utils.MINIMUM_THRESHOLD
    # Exposed for backward compatibility with chardet 6.x callers that
    # reference UniversalDetector.LEGACY_MAP directly.
    LEGACY_MAP: ClassVar[MappingProxyType[str, str]] = MappingProxyType(
        PREFERRED_SUPERSET
    )

    def __init__(  # noqa: PLR0913
        self,
        lang_filter: LanguageFilter = LanguageFilter.ALL,
        should_rename_legacy: bool = False,
        encoding_era: EncodingEra = EncodingEra.ALL,
        max_bytes: int = DEFAULT_MAX_BYTES,
        *,
        prefer_superset: bool = False,
        compat_names: bool = True,
        include_encodings: Iterable[str] | None = None,
        exclude_encodings: Iterable[str] | None = None,
        no_match_encoding: str | None = "cp1252",
        empty_input_encoding: str | None = "utf-8",
    ) -> None:
        """Initialize the detector.

        :param lang_filter: Deprecated -- accepted for backward compatibility
            but has no effect.  A warning is emitted when set to anything
            other than :attr:`LanguageFilter.ALL`.
        :param should_rename_legacy: Deprecated alias for *prefer_superset*.
        :param encoding_era: Restrict candidate encodings to the given era.
        :param max_bytes: Maximum number of bytes to buffer from
            :meth:`feed` calls before stopping accumulation.
        :param prefer_superset: If ``True``, report a subset encoding
            in the result under its Windows/CP superset
            (e.g., ISO-8859-1 -> Windows-1252).  If ``False`` (default),
            skip the renaming --- not a promise of the smallest matching
            encoding.  The default will change to ``True`` in chardet 8.0.
            See :func:`chardet.detect` for details.
        :param compat_names: If ``True`` (default), return encoding names
            compatible with chardet 5.x/6.x.  If ``False``, return raw Python
            codec names.
        :param include_encodings: If given, restrict detection to only these
            encodings (names or aliases).
        :param exclude_encodings: If given, remove these encodings from the
            candidate set.
        :param no_match_encoding: Encoding to return when no candidate
            survives the pipeline.  Defaults to ``"cp1252"``.  Pass
            ``None`` to get ``encoding=None`` at confidence 0.0 instead.
        :param empty_input_encoding: Encoding to return for empty input.
            Defaults to ``"utf-8"``.  Pass ``None`` to get
            ``encoding=None`` at confidence 0.0 instead.
        """
        if lang_filter != LanguageFilter.ALL:
            warnings.warn(
                "lang_filter is not implemented in this version of chardet "
                "and will be ignored",
                DeprecationWarning,
                stacklevel=2,
            )
        self._request = DetectionRequest.resolve(
            should_rename_legacy=should_rename_legacy,
            encoding_era=encoding_era,
            max_bytes=max_bytes,
            prefer_superset=prefer_superset,
            compat_names=compat_names,
            include_encodings=include_encodings,
            exclude_encodings=exclude_encodings,
            no_match_encoding=no_match_encoding,
            empty_input_encoding=empty_input_encoding,
            stacklevel=3,
        )
        self._buffer = bytearray()
        self._input_truncated = False
        self._done = False
        self._closed = False
        self._result: DetectionDict | None = None

    def feed(self, byte_str: bytes | bytearray) -> None:
        """Feed a chunk of bytes to the detector.

        Data is accumulated in an internal buffer.  Once *max_bytes* have
        been buffered, :attr:`done` is set to ``True`` and further data is
        ignored until :meth:`reset` is called.

        :param byte_str: The next chunk of bytes to examine.
        :raises TypeError: If *byte_str* is an ``int``, a ``str``, or ``None``.
        :raises ValueError: If called after :meth:`close` without a
            :meth:`reset`.
        """
        if self._closed:
            msg = "feed() called after close() without reset()"
            raise ValueError(msg)
        if self._done:
            # The buffer already holds max_bytes exactly, which the pipeline
            # cannot tell apart from an input that was max_bytes long; only
            # this flag says these bytes were cut off it.
            if not self._input_truncated and byte_str and _byte_chunk(byte_str):
                self._input_truncated = True
            return
        validate_bytes_like(byte_str)
        # Slice buffer exporters in bytes, regardless of their element size.
        chunk = _byte_chunk(byte_str)
        remaining = self._request.max_bytes - len(self._buffer)
        if remaining > 0:
            self._buffer.extend(chunk[:remaining])
        if len(chunk) > max(remaining, 0):
            # Bytes beyond the cap were dropped: the buffer is a truncated
            # view of the caller's stream, which the pipeline cannot infer
            # from the buffer length alone (it equals max_bytes exactly).
            self._input_truncated = True
        if len(self._buffer) >= self._request.max_bytes:
            self._done = True

    def close(self) -> DetectionDict:
        """Finalize detection and return the best result.

        Runs the full detection pipeline on the buffered data.

        :returns: A dictionary with keys ``"encoding"``, ``"confidence"``,
            ``"language"``, and ``"mime_type"``.
        """
        if not self._closed:
            self._closed = True
            data = bytes(self._buffer)
            self._buffer = bytearray()
            results = self._request.run(data, input_truncated=self._input_truncated)
            # The snapshot never exceeds max_bytes, so it is the whole window.
            self._result = self._request.render(results, data)[0]
            self._done = True
        return self.result

    def reset(self) -> None:
        """Reset the detector to its initial state for reuse."""
        self._buffer = bytearray()
        self._input_truncated = False
        self._done = False
        self._closed = False
        self._result = None

    @property
    def done(self) -> bool:
        """Whether detection is complete and no more data is needed."""
        return self._done

    @property
    def result(self) -> DetectionDict:
        """The current best detection result."""
        if self._result is not None:
            # A fresh copy per read: callers may mutate what they get.
            return self._result.copy()
        return _NONE_RESULT.to_dict()
