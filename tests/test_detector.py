# tests/test_detector.py
from __future__ import annotations

import ctypes
import sys
from array import array

import pytest

import chardet
from chardet.detector import UniversalDetector
from chardet.enums import EncodingEra


def test_basic_lifecycle():
    detector = UniversalDetector()
    detector.feed(b"Hello world")
    detector.close()
    result = detector.result
    assert result["encoding"] is not None


def test_result_before_close():
    detector = UniversalDetector()
    detector.feed(b"Hello world")
    result = detector.result
    assert "encoding" in result
    assert "confidence" in result
    assert "language" in result


def test_reset():
    detector = UniversalDetector()
    detector.feed(b"Hello world")
    detector.close()
    detector.reset()
    result = detector.result
    assert result["encoding"] is None
    assert result["confidence"] == 0.0


def test_done_property():
    detector = UniversalDetector()
    assert detector.done is False


def test_feed_after_close_raises():
    detector = UniversalDetector()
    detector.feed(b"Hello")
    detector.close()
    with pytest.raises(ValueError):
        detector.feed(b"more data")


def test_feed_after_done_is_ignored():
    detector = UniversalDetector(max_bytes=10)
    detector.feed(b"x" * 20)
    assert detector.done is True
    detector.feed(b"more data")  # Should not raise
    # Buffer should not grow beyond max_bytes
    detector.close()


def test_feed_after_an_exact_fill_marks_the_buffer_truncated():
    """More data after a feed that fills the buffer exactly is a cut, not an end.

    The buffer holds max_bytes exactly, which the pipeline cannot tell from
    an input that was max_bytes long; only the flag says the tail was cut.
    Without it the decode-safety flip reads a clipped multi-byte sequence
    as the end of the caller's data and turns a right utf-8 answer into
    whichever single-byte codec decodes the fragment.
    """
    data = b"Hello \xc3\xa9 more text here"
    exact = UniversalDetector(max_bytes=7)
    exact.feed(data[:7])
    assert exact.done is True
    exact.feed(data[7:])
    one_shot = UniversalDetector(max_bytes=7)
    one_shot.feed(data)
    exact_result = exact.close()
    one_shot_result = one_shot.close()
    assert exact_result == one_shot_result
    assert exact_result["encoding"] == chardet.detect(data, max_bytes=7)["encoding"]


def test_empty_feed_after_done_is_not_a_truncation():
    """Feeding nothing after the buffer is full cuts nothing off it."""
    detector = UniversalDetector(max_bytes=5)
    detector.feed(b"hello")
    detector.feed(b"")
    assert detector._input_truncated is False


@pytest.mark.parametrize(
    "chunk",
    [
        pytest.param(memoryview(b"abcdefgh").cast("H"), id="wide-view"),
        pytest.param(memoryview(b"abcdefgh").cast("B", (2, 4)), id="matrix"),
        pytest.param(array("H", memoryview(b"abcdefgh").cast("H")), id="array"),
    ],
)
def test_buffer_inputs_respect_max_bytes(chunk: memoryview | array[int]):
    detector = UniversalDetector(max_bytes=5)
    detector.feed(b"x")
    detector.feed(chunk)  # ty: ignore[invalid-argument-type]
    assert detector.done
    assert detector._buffer == b"xabcd"
    assert detector._input_truncated


@pytest.mark.parametrize("shape", [(2, 0), (0, 2)])
def test_empty_multidimensional_buffer_preserves_state(shape: tuple[int, int]):
    detector = UniversalDetector(max_bytes=3)
    detector.feed(b"a")
    rows, columns = shape
    chunk = memoryview(((ctypes.c_ubyte * columns) * rows)())
    detector.feed(chunk)  # ty: ignore[invalid-argument-type]
    assert detector._buffer == b"a"
    assert not detector.done
    assert not detector._input_truncated

    detector.feed(b"bc")
    assert detector._buffer == b"abc"
    assert detector.done
    assert not detector._input_truncated


@pytest.mark.parametrize("shape", [(2, 0), (0, 2)])
def test_empty_multidimensional_buffer_after_done_is_not_a_truncation(
    shape: tuple[int, int],
):
    data = b"\xff\xfe\x00\x00A\x00"
    detector = UniversalDetector(max_bytes=len(data))
    detector.feed(data)
    assert detector.done
    rows, columns = shape
    chunk = memoryview(((ctypes.c_ubyte * columns) * rows)())
    detector.feed(chunk)  # ty: ignore[invalid-argument-type]
    assert detector._input_truncated is False
    result = detector.close()
    assert result["encoding"] == "UTF-16"
    assert data.decode(result["encoding"]) == "\x00A"


def test_nonempty_multidimensional_buffer_after_done_marks_truncation():
    detector = UniversalDetector(max_bytes=4)
    detector.feed(b"abcd")
    assert detector.done
    detector.feed(memoryview(b"efgh").cast("B", (2, 2)))  # ty: ignore[invalid-argument-type]
    assert detector._input_truncated is True


class _NoTruthValue(array):
    """A buffer that refuses bool(), like a NumPy array."""

    def __bool__(self) -> bool:
        msg = "The truth value of an array is ambiguous"
        raise ValueError(msg)


@pytest.mark.parametrize(("size", "truncated"), [(0, False), (2, True)])
def test_buffer_without_a_truth_value_after_done(size: int, *, truncated: bool):
    detector = UniversalDetector(max_bytes=4)
    detector.feed(b"abcd")
    detector.feed(_NoTruthValue("B", bytes(size)))  # ty: ignore[invalid-argument-type]
    assert detector._input_truncated is truncated


def test_contiguous_buffer_exactly_fills_max_bytes():
    detector = UniversalDetector(max_bytes=4)
    detector.feed(memoryview(b"abcd").cast("H"))  # ty: ignore[invalid-argument-type]
    assert detector.done
    assert detector._buffer == b"abcd"
    assert not detector._input_truncated


@pytest.mark.skipif(
    sys.implementation.name == "pypy", reason="PyPy can read these views"
)
def test_noncontiguous_buffer_preserves_type_error():
    detector = UniversalDetector()
    with pytest.raises(TypeError):
        detector.feed(memoryview(b"abc")[::2])  # ty: ignore[invalid-argument-type]


def test_sequence_of_byte_values_respects_max_bytes():
    detector = UniversalDetector(max_bytes=2)
    detector.feed([65, 66, 67])  # ty: ignore[invalid-argument-type]
    assert detector.done
    assert detector._buffer == b"AB"
    assert detector._input_truncated


def test_multiple_feeds():
    detector = UniversalDetector()
    data = "Héllo wörld café".encode()
    chunk_size = 5
    for i in range(0, len(data), chunk_size):
        detector.feed(data[i : i + chunk_size])
    detector.close()
    assert detector.result["encoding"] is not None


def test_done_when_max_bytes_reached():
    """Done is set to True when the buffer reaches max_bytes."""
    detector = UniversalDetector(max_bytes=50)
    detector.feed(b"x" * 30)
    assert detector.done is False
    detector.feed(b"x" * 20)
    assert detector.done is True


def test_done_not_set_before_max_bytes():
    """Done stays False when buffer is under max_bytes."""
    detector = UniversalDetector(max_bytes=100)
    detector.feed(b"Hello world")
    assert detector.done is False


def test_encoding_era_parameter():
    detector = UniversalDetector(encoding_era=EncodingEra.MODERN_WEB)
    detector.feed(b"Hello world")
    detector.close()
    assert detector.result is not None


def test_max_bytes_parameter():
    detector = UniversalDetector(max_bytes=100)
    detector.feed(b"x" * 200)
    detector.close()
    assert detector.result is not None


def test_max_bytes_zero_raises():
    with pytest.raises(ValueError, match="max_bytes"):
        UniversalDetector(max_bytes=0)


def test_max_bytes_negative_raises():
    with pytest.raises(ValueError, match="max_bytes"):
        UniversalDetector(max_bytes=-1)


def test_close_releases_the_input_buffer():
    detector = UniversalDetector()
    detector.feed(b"Hello world")
    detector.close()
    assert not detector._buffer


def test_close_idempotent():
    detector = UniversalDetector()
    detector.feed(b"Hello world, this is enough text. " * 3)
    result1 = detector.close()
    result2 = detector.close()
    assert result1 == result2


def test_reset_allows_new_detection():
    detector = UniversalDetector()
    detector.feed(b"\xef\xbb\xbfHello")
    detector.close()
    assert detector.result["encoding"] == "UTF-8-SIG"

    detector.reset()
    detector.feed("Héllo wörld café".encode())
    detector.close()
    assert detector.result["encoding"] == "utf-8"


# -- Equivalence tests: UniversalDetector must match detect() --

# Test data covering various pipeline stages
_EQUIVALENCE_SAMPLES = {
    "bom_utf8": b"\xef\xbb\xbfHello world",
    "bom_utf16le": b"\xff\xfeH\x00e\x00l\x00l\x00o\x00",
    "bom_utf16be": b"\xfe\xff\x00H\x00e\x00l\x00l\x00o",
    "ascii": b"Hello world, this is plain ASCII text. " * 5,
    "utf8": "Héllo wörld café résumé naïve über Ελληνικά".encode(),
    "escape_iso2022jp": b"Hello \x1b$B$3$s$K$A$O\x1b(B World",
    "markup_charset": b'<html><head><meta charset="windows-1252"></head><body>text</body></html>',
    "markup_xml": b'<?xml version="1.0" encoding="iso-8859-1"?><root>text</root>',
    "windows1252": bytes(range(0x20, 0x7F)) + b"\xe9\xe8\xea\xeb\xf6\xfc\xe4" * 20,
    "cjk_shiftjis": b"\x82\xb1\x82\xf1\x82\xc9\x82\xbf\x82\xcd" * 10,
}


@pytest.mark.parametrize(("label", "data"), list(_EQUIVALENCE_SAMPLES.items()))
@pytest.mark.parametrize("chunk_size", [1, 64, None])
def test_equivalence_with_detect(label: str, data: bytes, chunk_size: int | None):
    """UniversalDetector must produce the same result as chardet.detect()."""
    expected = chardet.detect(data)

    detector = UniversalDetector()
    if chunk_size is None:
        detector.feed(data)
    else:
        for i in range(0, len(data), chunk_size):
            detector.feed(data[i : i + chunk_size])
    result = detector.close()

    assert result["encoding"] == expected["encoding"], (
        f"[{label}, chunk={chunk_size}] "
        f"detector={result['encoding']}, detect={expected['encoding']}"
    )
    assert result["confidence"] == expected["confidence"], (
        f"[{label}, chunk={chunk_size}] "
        f"detector={result['confidence']}, detect={expected['confidence']}"
    )
    assert result["language"] == expected["language"], (
        f"[{label}, chunk={chunk_size}] "
        f"detector={result['language']}, detect={expected['language']}"
    )


@pytest.mark.parametrize("bad", [123, 0, True, "hello", None])
def test_feed_rejects_non_bytes(bad: object) -> None:
    """feed() rejects what detect() rejects, with the same message."""
    detector = UniversalDetector()
    with pytest.raises(TypeError, match="bytes-like object"):
        detector.feed(bad)


def test_feed_ignores_everything_once_done() -> None:
    """Data past *max_bytes* is ignored, so a late ``None`` is no error."""
    detector = UniversalDetector(max_bytes=4)
    detector.feed(b"abcdef")
    assert detector.done
    detector.feed(None)
    assert detector.close()["encoding"] == "ascii"
