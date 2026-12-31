"""One detection request: resolved options, the pipeline run, and rendering.

:func:`chardet.detect`, :func:`chardet.detect_all`,
:class:`chardet.UniversalDetector` and the ``chardetect`` CLI all ask the
same question with the same options.  :class:`DetectionRequest` owns that
sequence once: validate and resolve the public keyword arguments
(:meth:`DetectionRequest.resolve`), run the pipeline with them
(:meth:`DetectionRequest.run`), and turn the ranked results into the dicts
callers see (:meth:`DetectionRequest.render`).  The public functions are
thin adapters over it.
"""

from __future__ import annotations

import dataclasses
import warnings
from collections.abc import Iterable

from chardet._utils import (
    DEFAULT_MAX_BYTES,
    MINIMUM_THRESHOLD,
    decodes_without_error,
)
from chardet.enums import EncodingEra
from chardet.output_names import (
    apply_compat_names,
    apply_preferred_superset,
    avoid_yen_sign_codec,
)
from chardet.pipeline import FALLBACK_CONFIDENCE, DetectionDict, DetectionResult
from chardet.pipeline.orchestrator import run_pipeline
from chardet.registry import _validate_encoding, normalize_encodings

#: Default chunk_size value (deprecated, kept for backward-compat signatures).
_DEFAULT_CHUNK_SIZE: int = 65_536


def _warn_deprecated_chunk_size(chunk_size: int, stacklevel: int = 3) -> None:
    """Emit a deprecation warning if *chunk_size* differs from the default."""
    if chunk_size != _DEFAULT_CHUNK_SIZE:
        warnings.warn(
            "chunk_size is not used in this version of chardet and will be ignored",
            DeprecationWarning,
            stacklevel=stacklevel,
        )


def _validate_encoding_era(encoding_era: EncodingEra) -> EncodingEra:
    """Return *encoding_era* as an :class:`EncodingEra`, or raise ValueError.

    A plain ``int`` naming known eras is accepted (``EncodingEra`` is an
    ``IntFlag``, so callers may hold the mask as a number) and normalized.
    Anything else -- a bool, a non-integer, zero, or bits outside
    :attr:`EncodingEra.ALL` -- selects no candidate era at all.  Left
    unchecked, zero silently returned ``encoding=None`` at confidence 0.0,
    bypassing even the ``no_match_encoding`` sentinel, unknown bits were
    quietly ignored, and a string surfaced as a ``TypeError`` about ``&``
    deep inside candidate filtering, naming neither the value nor the
    option.
    """
    if (
        isinstance(encoding_era, bool)
        or not isinstance(encoding_era, int)
        or encoding_era == 0
        or int(encoding_era) & ~int(EncodingEra.ALL)
    ):
        msg = (
            "encoding_era must be a non-empty combination of EncodingEra "
            f"members, not {encoding_era!r}"
        )
        raise ValueError(msg)
    return EncodingEra(encoding_era)


def _validate_max_bytes(max_bytes: int) -> None:
    """Raise ValueError if *max_bytes* is not a positive integer."""
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        msg = "max_bytes must be a positive integer"
        raise ValueError(msg)


def _resolve_prefer_superset(
    *, should_rename_legacy: bool, prefer_superset: bool, stacklevel: int = 3
) -> bool:
    """Resolve the deprecated *should_rename_legacy* into *prefer_superset*."""
    if should_rename_legacy:
        warnings.warn(
            "should_rename_legacy is deprecated, use prefer_superset instead",
            DeprecationWarning,
            stacklevel=stacklevel,
        )
        return True
    return prefer_superset


def _validate_fallback(name: str | None, param_name: str) -> str | None:
    """Canonicalize a fallback encoding; ``None`` asks for no answer at all."""
    if name is None:
        return None
    return _validate_encoding(name, param_name)


@dataclasses.dataclass(frozen=True, slots=True)
class DetectionRequest:
    """The resolved options of one detection, and the work they drive.

    Build one with :meth:`resolve`, which validates the public keyword
    arguments; the fields hold canonical values only.
    """

    encoding_era: EncodingEra = EncodingEra.ALL
    max_bytes: int = DEFAULT_MAX_BYTES
    prefer_superset: bool = False
    compat_names: bool = True
    include_encodings: frozenset[str] | None = None
    exclude_encodings: frozenset[str] | None = None
    no_match_encoding: str | None = "cp1252"
    empty_input_encoding: str | None = "utf-8"

    @classmethod
    def resolve(  # noqa: PLR0913
        cls,
        *,
        should_rename_legacy: bool = False,
        encoding_era: EncodingEra = EncodingEra.ALL,
        chunk_size: int = _DEFAULT_CHUNK_SIZE,
        max_bytes: int = DEFAULT_MAX_BYTES,
        prefer_superset: bool = False,
        compat_names: bool = True,
        include_encodings: Iterable[str] | None = None,
        exclude_encodings: Iterable[str] | None = None,
        no_match_encoding: str | None = "cp1252",
        empty_input_encoding: str | None = "utf-8",
        stacklevel: int = 2,
    ) -> DetectionRequest:
        """Validate the public options and resolve them into a request.

        Takes the keyword arguments exactly as :func:`chardet.detect`
        receives them, deprecated ones included, and owns their validation
        and deprecation warnings.

        :param stacklevel: Where the deprecation warnings point, counted as
            :func:`warnings.warn` counts it from the caller of this method:
            ``2`` is that caller, ``3`` the caller's caller (what a public
            function passes so the warning names the user's line).
        :raises ValueError: If *max_bytes* is not a positive integer, an
            encoding name is unknown, or *encoding_era* selects no known era.
        """
        # Each helper adds its own frame, hence the +1.
        _warn_deprecated_chunk_size(chunk_size, stacklevel=stacklevel + 1)
        _validate_max_bytes(max_bytes)
        prefer_superset = _resolve_prefer_superset(
            should_rename_legacy=should_rename_legacy,
            prefer_superset=prefer_superset,
            stacklevel=stacklevel + 1,
        )
        return cls(
            encoding_era=_validate_encoding_era(encoding_era),
            max_bytes=max_bytes,
            prefer_superset=prefer_superset,
            compat_names=compat_names,
            include_encodings=normalize_encodings(
                include_encodings, "include_encodings"
            ),
            exclude_encodings=normalize_encodings(
                exclude_encodings, "exclude_encodings"
            ),
            no_match_encoding=_validate_fallback(
                no_match_encoding, "no_match_encoding"
            ),
            empty_input_encoding=_validate_fallback(
                empty_input_encoding, "empty_input_encoding"
            ),
        )

    def run(
        self,
        data: bytes,
        *,
        full_ranking: bool = False,
        input_truncated: bool = False,
    ) -> list[DetectionResult]:
        """Run the detection pipeline on *data* with this request's options.

        :param data: The caller's bytes; the pipeline examines at most
            :attr:`max_bytes` of them.
        :param full_ranking: Rank every candidate, as ``detect_all`` needs.
        :param input_truncated: *data* is already a cut-off view of the
            caller's input (``UniversalDetector`` caps its buffer).
        :returns: The ranked results, best first.
        """
        return run_pipeline(
            data,
            self.encoding_era,
            max_bytes=self.max_bytes,
            include_encodings=self.include_encodings,
            exclude_encodings=self.exclude_encodings,
            no_match_encoding=self.no_match_encoding,
            empty_input_encoding=self.empty_input_encoding,
            full_ranking=full_ranking,
            input_truncated=input_truncated,
        )

    def render(
        self,
        results: list[DetectionResult],
        window: bytes,
        *,
        all_results: bool = False,
        ignore_threshold: bool = False,
    ) -> list[DetectionDict]:
        """Turn ranked results into the dicts callers see.

        Applies the ``prefer_superset`` remap and then the display names,
        each checked against *window* so the reported name decodes it.
        That costs one whole-window decode for a remapped superset and one
        for a display name in
        :data:`~chardet.output_names.NARROWER_DISPLAY_NAMES`, or two for
        ``big5hkscs``, whose text is compared under both names.  With
        display names off, ``shift_jis_2004`` data with a 0x5C or 0x7E byte
        costs one.  Other results cost none.

        :param results: Ranked results from :meth:`run`.
        :param window: The bytes the verdict is about (``data[:max_bytes]``).
        :param all_results: Render the whole ranking the way
            :func:`chardet.detect_all` reports it: drop results at or below
            :data:`~chardet.MINIMUM_THRESHOLD` unless that leaves nothing,
            sort by confidence, and list each name once.  When ``False``,
            render only the top result.
        :param ignore_threshold: With *all_results*, keep the results at or
            below the threshold too.
        :returns: The rendered dicts, best first.
        """
        sentinel = self._is_no_match_fallback(results, window)
        if not all_results:
            return [self._render_one(results[0].to_dict(), window, sentinel=sentinel)]
        dicts = [r.to_dict() for r in results]
        if not ignore_threshold:
            filtered = [d for d in dicts if d["confidence"] > MINIMUM_THRESHOLD]
            if filtered:
                dicts = filtered
        return self._rank_unique(
            [self._render_one(d, window, sentinel=sentinel) for d in dicts]
        )

    def _is_no_match_fallback(
        self, results: list[DetectionResult], window: bytes
    ) -> bool:
        """Return whether *results* is an undecodable ``no_match_encoding`` sentinel."""
        if (
            not window
            or len(results) != 1
            or results[0].encoding is None
            or results[0].encoding != self.no_match_encoding
            or results[0].confidence != FALLBACK_CONFIDENCE
        ):
            return False
        return not decodes_without_error(window, results[0].encoding)

    def _render_one(
        self, d: DetectionDict, window: bytes, *, sentinel: bool
    ) -> DetectionDict:
        """Apply the output remaps to one result dict, in place."""
        # A sentinel does not decode the window to begin with, so its other
        # names are not checked against it.
        checked = None if sentinel else window
        if self.prefer_superset:
            apply_preferred_superset(
                d,
                checked,
                include_encodings=self.include_encodings,
                exclude_encodings=self.exclude_encodings,
                encoding_era=self.encoding_era,
            )
        if self.compat_names:
            apply_compat_names(d, checked)
        else:
            avoid_yen_sign_codec(
                d,
                window,
                include_encodings=self.include_encodings,
                exclude_encodings=self.exclude_encodings,
                encoding_era=self.encoding_era,
            )
        return d

    @staticmethod
    def _rank_unique(dicts: list[DetectionDict]) -> list[DetectionDict]:
        """Sort by confidence and keep the first dict for each name."""
        dicts.sort(key=lambda d: d["confidence"], reverse=True)
        # The superset remap can land two candidates on one name (ISO-8859-9
        # and Windows-1254 both become Windows-1254).  Keep the first, which
        # carries the higher confidence; the sort is stable, so ties keep the
        # pipeline's order.
        seen: set[str | None] = set()
        unique: list[DetectionDict] = []
        for d in dicts:
            if d["encoding"] not in seen:
                seen.add(d["encoding"])
                unique.append(d)
        return unique
