"""Command-line interface for chardet."""

from __future__ import annotations

import argparse
import errno
import os
import sys
from collections.abc import Callable
from pathlib import Path

import chardet
from chardet._utils import DEFAULT_MAX_BYTES
from chardet.enums import EncodingEra
from chardet.pipeline import DetectionDict


def _safe_label(label: str) -> str:
    parts: list[str] = []
    for char in label:
        code = ord(char)
        if char == "\\":
            # Escape literal backslashes too, so a name containing the
            # text \x0a cannot be confused with a name containing a
            # newline, which is shown as \x0a below.
            parts.append("\\\\")
        elif code < 0x20 or 0x7F <= code <= 0x9F:
            parts.append(f"\\x{code:02x}")
        elif 0xDC80 <= code <= 0xDC9F:
            # Surrogateescape form of a raw C1 byte, for example byte
            # 0x9B (CSI) in a POSIX filename. Printed as-is, a stdout
            # stream using surrogateescape would write the raw byte
            # back out. Keep the surrogate form in the escape so it
            # stays distinct from the Unicode character U+009B.
            parts.append(f"\\udc{code - 0xDC00:02x}")
        else:
            parts.append(char)
    return "".join(parts)


_ERA_NAMES = [e.name.lower() for e in EncodingEra if e.bit_count() == 1] + ["all"]

#: Mapping from ISO 639-1 language codes to English names.
#: Includes ``"und"`` (ISO 639-3 "Undetermined") for use when language is unknown.
ISO_TO_LANGUAGE: dict[str, str] = {
    "ar": "arabic",
    "be": "belarusian",
    "bg": "bulgarian",
    "br": "breton",
    "cs": "czech",
    "cy": "welsh",
    "da": "danish",
    "de": "german",
    "el": "greek",
    "en": "english",
    "eo": "esperanto",
    "es": "spanish",
    "et": "estonian",
    "fa": "farsi",
    "fi": "finnish",
    "fr": "french",
    "ga": "irish",
    "gd": "gaelic",
    "he": "hebrew",
    "hr": "croatian",
    "hu": "hungarian",
    "id": "indonesian",
    "is": "icelandic",
    "it": "italian",
    "ja": "japanese",
    "kk": "kazakh",
    "ko": "korean",
    "lt": "lithuanian",
    "lv": "latvian",
    "mk": "macedonian",
    "ms": "malay",
    "mt": "maltese",
    "nl": "dutch",
    "no": "norwegian",
    "pl": "polish",
    "pt": "portuguese",
    "ro": "romanian",
    "ru": "russian",
    "sk": "slovak",
    "sl": "slovene",
    "sr": "serbian",
    "sv": "swedish",
    "tg": "tajik",
    "th": "thai",
    "tr": "turkish",
    "uk": "ukrainian",
    "und": "undetermined",
    "ur": "urdu",
    "vi": "vietnamese",
    "zh": "chinese",
}


def _parse_encoding_list(raw: str | None) -> list[str] | None:
    """Parse a comma-separated CLI encoding filter.

    Returns ``None`` only when the flag was omitted.  An empty or
    whitespace-only argument returns ``[]`` so :func:`chardet.detect`
    rejects it instead of silently disabling the filter.
    """
    if raw is None:
        return None
    if not raw.strip():
        return []
    return [s.strip() for s in raw.split(",")]


def _read_stdin(size: int) -> bytes:
    """Read up to *size* bytes from stdin, or raise ``OSError`` if it is closed.

    Python sets ``sys.stdin`` to ``None`` when the process starts with file
    descriptor 0 closed, as in ``chardetect - <&-``.  The error is the one
    the operating system gives for reading a closed descriptor.
    """
    if sys.stdin is None:
        raise OSError(errno.EBADF, os.strerror(errno.EBADF))
    return sys.stdin.buffer.read(size)


def _print_result(
    result: DetectionDict, label: str, *, minimal: bool, language: bool, mime_type: bool
) -> None:
    """Print a detection result to stdout."""
    desc = str(result["encoding"])
    if minimal:
        if language:
            desc += f" {result['language'] or 'und'}"
        if mime_type:
            desc += f" {result['mime_type'] or 'application/octet-stream'}"
        print(desc)
    else:
        if language:
            iso = result["language"] or "und"
            name = ISO_TO_LANGUAGE.get(iso, iso).title()
            desc += f" {iso} ({name})"
        if mime_type:
            desc += f" {result['mime_type'] or 'application/octet-stream'}"
        line = f"{_safe_label(label)}: {desc} with confidence {result['confidence']}"
        try:
            print(line)
        except UnicodeEncodeError:
            # A strict output stream may not represent every filename.
            encoding = sys.stdout.encoding
            print(line.encode(encoding, errors="backslashreplace").decode(encoding))


def main(argv: list[str] | None = None) -> None:
    """Run the ``chardetect`` command-line tool.

    :param argv: Command-line arguments.  Defaults to ``sys.argv[1:]``.
    """
    parser = argparse.ArgumentParser(description="Detect character encoding of files.")
    parser.add_argument(
        "files", nargs="*", help="Files to detect encoding of (use - for stdin)"
    )
    parser.add_argument(
        "--minimal", action="store_true", help="Output only the encoding name"
    )
    parser.add_argument(
        "-l",
        "--language",
        action="store_true",
        help="Include detected language in output",
    )
    parser.add_argument(
        "-m",
        "--mime-type",
        action="store_true",
        help="Include detected MIME type in output",
    )
    parser.add_argument(
        "-e",
        "--encoding-era",
        default=None,
        choices=_ERA_NAMES,
        help="Encoding era filter",
    )
    parser.add_argument(
        "-i",
        "--include-encodings",
        default=None,
        help="Comma-separated list of encodings to consider",
    )
    parser.add_argument(
        "-x",
        "--exclude-encodings",
        default=None,
        help="Comma-separated list of encodings to exclude",
    )
    parser.add_argument(
        "--no-match-encoding",
        default="cp1252",
        help="Encoding to return when detection is inconclusive (default: cp1252)",
    )
    parser.add_argument(
        "--empty-input-encoding",
        default="utf-8",
        help="Encoding to return for empty input (default: utf-8)",
    )
    parser.add_argument(
        "--prefer-superset",
        action="store_true",
        help=(
            "Report detected subset encodings under their Windows/CP superset "
            "(ISO-8859-1 as Windows-1252, EUC-KR as CP949), the name browsers "
            "decode them as.  The Python API makes "
            "this the default in chardet 8.0"
        ),
    )
    parser.add_argument(
        "--no-compat-names",
        action="store_true",
        help=(
            "Report raw Python codec names (euc_jis_2004, cp1252) instead of "
            "the display names chardet reports by default (EUC-JP, Windows-1252)"
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"chardet {chardet.__version__}"
    )

    args = parser.parse_args(argv)

    era = (
        EncodingEra[args.encoding_era.upper()] if args.encoding_era else EncodingEra.ALL
    )

    include = _parse_encoding_list(args.include_encodings)
    exclude = _parse_encoding_list(args.exclude_encodings)

    def detect_bytes(data: bytes) -> DetectionDict:
        return chardet.detect(
            data,
            encoding_era=era,
            max_bytes=DEFAULT_MAX_BYTES,
            prefer_superset=args.prefer_superset,
            compat_names=not args.no_compat_names,
            include_encodings=include,
            exclude_encodings=exclude,
            no_match_encoding=args.no_match_encoding,
            empty_input_encoding=args.empty_input_encoding,
        )

    filepaths = args.files or ["-"]
    try:
        _run(filepaths, detect_bytes, args)
        # Output shorter than the buffer (128 KB on Python 3.14) is only
        # written at exit, too late to catch a closed pipe, so flush it
        # here.  Unlike sys.stdout.flush(), print() accepts a closed stdout.
        print(end="", flush=True)
    except OSError as e:
        # The reader closed the pipe (``chardetect *.txt | head``): that
        # is normal use of a filter, not an error worth a traceback.
        # Windows reports it as EINVAL.  Any other failed write, such as
        # to a full disk, is a real error.
        if e.errno not in (errno.EPIPE, errno.EINVAL):
            raise
        # Point stdout at /dev/null so the interpreter's shutdown flush
        # does not report the broken pipe a second time.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        os.close(devnull)
        sys.exit(1)


def _run(
    filepaths: list[str],
    detect_bytes: Callable[[bytes], DetectionDict],
    args: argparse.Namespace,
) -> None:
    errors = 0
    for filepath in filepaths:
        label = "stdin" if filepath == "-" else filepath
        try:
            # One byte past the cap lets detect() distinguish truncated
            # input from input that ends exactly at the cap.
            if filepath == "-":
                data = _read_stdin(DEFAULT_MAX_BYTES + 1)
            else:
                with Path(filepath).open("rb") as f:
                    data = f.read(DEFAULT_MAX_BYTES + 1)
        except OSError as e:
            detail = _safe_label(e.strerror or str(e))
            print(f"chardetect: {_safe_label(label)}: {detail}", file=sys.stderr)
            errors += 1
            continue
        try:
            result = detect_bytes(data)
        except Exception as e:  # noqa: BLE001
            detail = _safe_label(str(e))
            print(
                f"chardetect: {_safe_label(label)}: "
                f"detection failed: {detail}",
                file=sys.stderr,
            )
            errors += 1
            continue
        _print_result(
            result,
            label,
            minimal=args.minimal,
            language=args.language,
            mime_type=args.mime_type,
        )
    if errors == len(filepaths):
        sys.exit(1)


if __name__ == "__main__":  # pragma: no cover
    main()
