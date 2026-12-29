# tests/test_cli.py
from __future__ import annotations

import errno
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

import chardet
from chardet.cli import _print_result, _safe_label, main


def test_cli_detects_file(tmp_path: Path):
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    result = subprocess.run(
        [sys.executable, "-m", "chardet.cli", str(f)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "ascii" in result.stdout.lower()


def test_cli_detects_utf8_file(tmp_path: Path):
    f = tmp_path / "test.txt"
    f.write_bytes("Héllo wörld".encode())
    result = subprocess.run(
        [sys.executable, "-m", "chardet.cli", str(f)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "utf-8" in result.stdout.lower()


@pytest.mark.parametrize(
    ("encoding", "expected_label"),
    [
        ("cp1252", r"café-€-\u65e5\u672c\u8a9e.txt"),
        ("utf-8", "café-€-日本語.txt"),
    ],
)
def test_cli_filenames_with_limited_output_encoding(
    tmp_path: Path, encoding: str, expected_label: str
):
    first = "café-€-日本語.txt"
    second = "second.txt"
    (tmp_path / first).write_bytes(b"Hello world")
    (tmp_path / second).write_bytes(b"Next file")
    result = subprocess.run(
        [sys.executable, "-m", "chardet.cli", first, second],
        cwd=tmp_path,
        env={**os.environ, "PYTHONIOENCODING": f"{encoding}:strict"},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stderr == b""
    labels = [
        line.split(": ", 1)[0] for line in result.stdout.decode(encoding).splitlines()
    ]
    assert labels == [expected_label, second]


def test_cli_prints_surrogateescaped_filename(monkeypatch: pytest.MonkeyPatch):
    result = chardet.detect(b"Hello world")
    with (
        io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="strict") as output,
        monkeypatch.context() as patch,
    ):
        patch.setattr(sys, "stdout", output)
        _print_result(
            result, "file-\udcbf.txt", minimal=False, language=False, mime_type=False
        )
        output.flush()
        assert output.buffer.getvalue().startswith(rb"file-\udcbf.txt: ")


@pytest.mark.parametrize("arguments", [[], ["-"]])
def test_cli_stdin(arguments: list[str]):
    result = subprocess.run(
        [sys.executable, "-m", "chardet.cli", *arguments],
        input=b"Hello world",
        capture_output=True,
    )
    assert result.returncode == 0
    assert "ascii" in result.stdout.decode().lower()
    assert result.stdout.decode().startswith("stdin: ")


@pytest.mark.parametrize("source", ["file", "stdin", "explicit-stdin"])
@pytest.mark.parametrize(
    "data",
    [
        b"Hello \xc3\xa9 more text here",
        b"Hello \xc3",
        b"Hello!!",
        b"Hello!!\xff",
    ],
    ids=["clipped-utf8", "incomplete-input", "exact-cap", "past-cap"],
)
def test_cli_preserves_input_truncation(
    source: str,
    data: bytes,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    max_bytes = 7
    monkeypatch.setattr("chardet.cli.DEFAULT_MAX_BYTES", max_bytes)
    expected = chardet.detect(data, max_bytes=max_bytes)["encoding"]
    if data.startswith(b"Hello \xc3\xa9"):
        assert expected == "utf-8"

    argv = ["--minimal"]
    if source == "file":
        path = tmp_path / "capped.txt"
        path.write_bytes(data)
        argv.append(str(path))
    else:
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
        if source == "explicit-stdin":
            argv.append("-")

    main(argv)
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.strip() == expected


def test_cli_version():
    result = subprocess.run(
        [sys.executable, "-m", "chardet.cli", "--version"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    # Output is "chardet <version>"; version should start with a digit
    output = result.stdout.strip()
    assert output.startswith("chardet "), output
    version = output.split()[-1]
    assert version[0].isdigit(), version


def test_cli_minimal_flag(tmp_path: Path):
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    result = subprocess.run(
        [sys.executable, "-m", "chardet.cli", "--minimal", str(f)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "ascii"


def test_cli_multiple_files(tmp_path: Path):
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_bytes(b"Hello")
    f2.write_bytes("Héllo".encode())
    result = subprocess.run(
        [sys.executable, "-m", "chardet.cli", str(f1), str(f2)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    lines = result.stdout.strip().split("\n")
    assert len(lines) == 2


def test_cli_stdin_mixed_with_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    path = tmp_path / "test.txt"
    path.write_bytes(b"Hello world")
    stdin = io.TextIOWrapper(io.BytesIO("Hello é".encode()))
    monkeypatch.setattr(sys, "stdin", stdin)
    main(["--minimal", "--mime-type", str(path), "-", str(path)])
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        "ascii text/plain",
        "utf-8 text/plain",
        "ascii text/plain",
    ]
    assert not stdin.closed


def test_cli_closed_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """``chardetect <&-`` starts Python with ``sys.stdin`` set to ``None``."""
    monkeypatch.setattr(sys, "stdin", None)
    with pytest.raises(SystemExit, match="1"):
        main([])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "chardetect: stdin:" in captured.err


def test_cli_closed_stdin_continues_with_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    path = tmp_path / "good.txt"
    path.write_bytes(b"Hello")
    monkeypatch.setattr(sys, "stdin", None)
    main(["--minimal", "-", str(path)])
    captured = capsys.readouterr()
    assert captured.out.strip() == "ascii"
    assert "chardetect: stdin:" in captured.err


def test_cli_literal_dash_filename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    (tmp_path / "-").write_bytes(b"Hello world")
    monkeypatch.chdir(tmp_path)
    main(["--minimal", "./-"])
    assert capsys.readouterr().out.strip() == "ascii"


def test_cli_nonexistent_file(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit, match="1"):
        main(["nonexistent_file_xyz.txt"])
    captured = capsys.readouterr()
    assert "nonexistent_file_xyz.txt" in captured.err


def test_cli_encoding_era_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world, enough text for detection. " * 3)
    main(["-e", "modern_web", str(f)])
    captured = capsys.readouterr()
    assert "with confidence" in captured.out


def test_cli_partial_failure(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """When some files succeed and some fail, exit code should be 0."""
    good = tmp_path / "good.txt"
    good.write_bytes(b"Hello world")
    # Mix of valid and invalid files — should NOT exit with code 1
    main([str(good), "nonexistent_file_xyz.txt"])
    captured = capsys.readouterr()
    assert "nonexistent_file_xyz.txt" in captured.err
    assert "with confidence" in captured.out


def test_main_module_importable():
    """chardet.__main__ should be importable (covers module-level import)."""
    import chardet.__main__  # noqa: F401, PLC0415


def test_cli_python_m_chardet(tmp_path: Path):
    """Python -m chardet should work (exercises __main__.py)."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    result = subprocess.run(
        [sys.executable, "-m", "chardet", str(f)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "with confidence" in result.stdout


def test_cli_detection_failure_on_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """Detection exception on file should print error and count as failure."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    monkeypatch.setattr(
        chardet,
        "detect",
        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    with pytest.raises(SystemExit, match="1"):
        main([str(f)])
    captured = capsys.readouterr()
    assert "detection failed" in captured.err
    assert "boom" in captured.err


@pytest.mark.parametrize("arguments", [[], ["-"]])
def test_cli_detection_failure_on_stdin(
    arguments: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """Detection exception on stdin should print error and exit 1."""
    fake_stdin = io.TextIOWrapper(io.BytesIO(b"Hello"))
    monkeypatch.setattr(sys, "stdin", fake_stdin)
    monkeypatch.setattr(
        chardet,
        "detect",
        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    with pytest.raises(SystemExit, match="1"):
        main(arguments)
    captured = capsys.readouterr()
    assert "detection failed" in captured.err
    assert "stdin" in captured.err


def test_cli_minimal_flag_in_process(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    """--minimal should print only the encoding name (in-process)."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main(["--minimal", str(f)])
    captured = capsys.readouterr()
    # Just the encoding name, no "with confidence"
    assert "with confidence" not in captured.out
    assert captured.out.strip() != ""


def test_cli_stdin_success_in_process(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """Stdin detection success path should print result (in-process)."""
    fake_stdin = io.TextIOWrapper(io.BytesIO(b"Hello world"))
    monkeypatch.setattr(sys, "stdin", fake_stdin)
    main([])
    captured = capsys.readouterr()
    assert "with confidence" in captured.out


def test_cli_language_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--language should include language code and name in output."""
    f = tmp_path / "test.txt"
    f.write_bytes("Héllo wörld café résumé naïve".encode())
    main(["--language", str(f)])
    captured = capsys.readouterr()
    assert "with confidence" in captured.out
    # Should contain a language code and parenthesized name in the output
    assert "(" in captured.out
    assert ")" in captured.out


def test_cli_language_short_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """-l should work as short form of --language."""
    f = tmp_path / "test.txt"
    f.write_bytes("Héllo wörld café résumé naïve".encode())
    main(["-l", str(f)])
    captured = capsys.readouterr()
    assert "(" in captured.out
    assert "with confidence" in captured.out


def test_cli_language_minimal(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--language + --minimal should print encoding and language code."""
    f = tmp_path / "test.txt"
    f.write_bytes("Héllo wörld café résumé naïve".encode())
    main(["--minimal", "--language", str(f)])
    captured = capsys.readouterr()
    parts = captured.out.strip().split()
    # Should be exactly two tokens: encoding and language code
    assert len(parts) == 2
    assert "with confidence" not in captured.out
    assert "(" not in captured.out


def test_cli_language_minimal_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """--language + --minimal on stdin should print encoding and language code."""
    fake_stdin = io.TextIOWrapper(io.BytesIO("Héllo wörld café résumé naïve".encode()))
    monkeypatch.setattr(sys, "stdin", fake_stdin)
    main(["--minimal", "--language"])
    captured = capsys.readouterr()
    parts = captured.out.strip().split()
    assert len(parts) == 2
    assert "with confidence" not in captured.out


def test_cli_language_none_shows_und(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """When language is None, should display 'und (Undetermined)'."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    monkeypatch.setattr(
        chardet,
        "detect",
        lambda *_a, **_kw: {"encoding": "ascii", "confidence": 1.0, "language": None},
    )
    main(["--language", str(f)])
    captured = capsys.readouterr()
    assert "und (Undetermined)" in captured.out


def test_cli_language_none_minimal_shows_und(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """When language is None with --minimal, should display 'encoding und'."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    monkeypatch.setattr(
        chardet,
        "detect",
        lambda *_a, **_kw: {"encoding": "ascii", "confidence": 1.0, "language": None},
    )
    main(["--minimal", "--language", str(f)])
    captured = capsys.readouterr()
    assert captured.out.strip() == "ascii und"


def test_cli_language_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """--language on stdin should include language in output."""
    fake_stdin = io.TextIOWrapper(io.BytesIO("Héllo wörld café résumé naïve".encode()))
    monkeypatch.setattr(sys, "stdin", fake_stdin)
    main(["--language"])
    captured = capsys.readouterr()
    assert "with confidence" in captured.out
    assert "(" in captured.out


def test_cli_without_language_flag_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    """Without --language, output should not contain language info."""
    f = tmp_path / "test.txt"
    f.write_bytes("Héllo wörld café résumé naïve".encode())
    main([str(f)])
    captured = capsys.readouterr()
    assert "with confidence" in captured.out
    # No parenthesized language name
    assert "(" not in captured.out


def test_cli_mime_type_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--mime-type should include the MIME type in output."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main(["--mime-type", str(f)])
    captured = capsys.readouterr()
    assert "text/plain" in captured.out
    assert "with confidence" in captured.out


def test_cli_mime_type_short_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """-m should work as short form of --mime-type."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main(["-m", str(f)])
    captured = capsys.readouterr()
    assert "text/plain" in captured.out


def test_cli_mime_type_binary_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--mime-type on a PNG should report image/png from magic numbers."""
    f = tmp_path / "test.png"
    f.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    main(["--mime-type", str(f)])
    captured = capsys.readouterr()
    assert "image/png" in captured.out


def test_cli_mime_type_minimal(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--mime-type + --minimal should print encoding and MIME type."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main(["--minimal", "--mime-type", str(f)])
    captured = capsys.readouterr()
    assert captured.out.strip() == "ascii text/plain"


def test_cli_mime_type_minimal_language(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    """--minimal -l -m should print encoding, language code, and MIME type."""
    f = tmp_path / "test.txt"
    f.write_bytes("Héllo wörld café résumé naïve".encode())
    main(["--minimal", "-l", "-m", str(f)])
    captured = capsys.readouterr()
    parts = captured.out.strip().split()
    assert len(parts) == 3
    assert parts[2] == "text/plain"


def test_cli_mime_type_with_language(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    """-l -m should show language and MIME type before the confidence."""
    f = tmp_path / "test.txt"
    f.write_bytes("Héllo wörld café résumé naïve".encode())
    main(["-l", "-m", str(f)])
    captured = capsys.readouterr()
    assert "(" in captured.out
    assert "text/plain with confidence" in captured.out


def test_cli_mime_type_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """--mime-type on stdin should include MIME type in output."""
    fake_stdin = io.TextIOWrapper(io.BytesIO(b"Hello world"))
    monkeypatch.setattr(sys, "stdin", fake_stdin)
    main(["--mime-type"])
    captured = capsys.readouterr()
    assert "text/plain" in captured.out
    assert "with confidence" in captured.out


def test_cli_mime_type_none_shows_octet_stream(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """When mime_type is None, should display 'application/octet-stream'."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    monkeypatch.setattr(
        chardet,
        "detect",
        lambda *_a, **_kw: {
            "encoding": "ascii",
            "confidence": 1.0,
            "language": None,
            "mime_type": None,
        },
    )
    main(["--minimal", "--mime-type", str(f)])
    captured = capsys.readouterr()
    assert captured.out.strip() == "ascii application/octet-stream"


def test_cli_without_mime_type_flag_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    """Without --mime-type, output should not contain the MIME type."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main([str(f)])
    captured = capsys.readouterr()
    assert "with confidence" in captured.out
    assert "text/plain" not in captured.out


def test_cli_include_encodings(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main(["-i", "utf-8,ascii", "--minimal", str(f)])
    captured = capsys.readouterr()
    assert captured.out.strip().lower() == "ascii"


def test_cli_exclude_encodings(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main(["-x", "ascii", "--minimal", str(f)])
    captured = capsys.readouterr()
    assert captured.out.strip().lower() != "ascii"


def test_cli_no_match_encoding(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--no-match-encoding is returned when no candidates survive."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"\x80\x81\x82\x83\x84\x85")
    main(["--no-match-encoding", "ascii", "-i", "ascii", "--minimal", str(f)])
    captured = capsys.readouterr()
    assert captured.out.strip().lower() == "ascii"


def test_cli_empty_input_encoding(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    f = tmp_path / "test.txt"
    f.write_bytes(b"")
    main(["--empty-input-encoding", "ascii", str(f)])
    captured = capsys.readouterr()
    assert "ascii" in captured.out.lower()


def test_cli_include_with_spaces(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Comma-separated values with spaces should be stripped."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    main(["-i", "utf-8, ascii", "--minimal", str(f)])
    captured = capsys.readouterr()
    assert captured.out.strip().lower() == "ascii"


def test_cli_invalid_include_encoding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    """Invalid encoding name in -i should report detection failure."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello")
    with pytest.raises(SystemExit, match="1"):
        main(["-i", "not-a-real-encoding", str(f)])
    captured = capsys.readouterr()
    assert "detection failed" in captured.err


@pytest.mark.parametrize(
    "flag", ["-i", "--include-encodings", "-x", "--exclude-encodings"]
)
@pytest.mark.parametrize("value", ["", "   "])
def test_cli_empty_encoding_filter_fails(
    flag: str,
    value: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
):
    """An empty -i/-x value must fail rather than silently disabling the filter."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello")
    with pytest.raises(SystemExit, match="1"):
        main([flag, value, str(f)])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "must not be empty" in captured.err


_TURKISH = (
    "İstanbul, Türkiye'nin en kalabalık şehri ve ülkenin ekonomik, tarihî "
    "ve kültürel merkezidir. Şehir, Boğaziçi'nin iki yakasına yayılmıştır "
    "ve yüzyıllar boyunca birçok imparatorluğa başkentlik yapmıştır.\n"
).encode("iso8859-9")
_JAPANESE = "日本語のテキストです。文字コードを判定します。\n".encode("euc_jp")


def test_cli_prefer_superset(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--prefer-superset reports the Windows superset of a detected subset."""
    f = tmp_path / "turkish.txt"
    f.write_bytes(_TURKISH)
    main(["--minimal", str(f)])
    main(["--minimal", "--prefer-superset", str(f)])
    default, superset = capsys.readouterr().out.split()
    assert default == chardet.detect(_TURKISH)["encoding"] == "ISO-8859-9"
    assert superset == chardet.detect(_TURKISH, prefer_superset=True)["encoding"]
    assert superset == "Windows-1254"


def test_cli_no_compat_names(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """--no-compat-names reports the raw Python codec name."""
    f = tmp_path / "japanese.txt"
    f.write_bytes(_JAPANESE)
    main(["--minimal", str(f)])
    main(["--minimal", "--no-compat-names", str(f)])
    default, raw = capsys.readouterr().out.split()
    assert default == "EUC-JP"
    assert raw == chardet.detect(_JAPANESE, compat_names=False)["encoding"]
    assert raw == "euc_jis_2004"


def test_cli_superset_and_raw_names_on_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """Both flags combine, and apply to stdin as well as files."""
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(_TURKISH)))
    main(["--prefer-superset", "--no-compat-names"])
    out = capsys.readouterr().out
    assert out.startswith("stdin: cp1254 with confidence ")


@pytest.mark.parametrize("line_buffering", [False, True])
def test_cli_broken_pipe_exits_without_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, line_buffering: bool
):
    """A reader closing the pipe (``| head``) is not an error traceback.

    The pipe breaks on the first line when stdout is line buffered, and
    otherwise not until the final flush.
    """
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    # Closing stdout flushes it again, as the interpreter does at exit, so
    # this also fails if the broken pipe is still behind it.
    with os.fdopen(write_fd, "w") as stdout:
        stdout.reconfigure(line_buffering=line_buffering)
        monkeypatch.setattr(sys, "stdout", stdout)
        with pytest.raises(SystemExit) as excinfo:
            main([str(f)])
    assert excinfo.value.code == 1


def test_cli_failed_write_is_not_hidden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Only a closed pipe is quiet: a full disk still raises."""

    class FullDisk(io.StringIO):
        def write(self, _text: str) -> int:
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    monkeypatch.setattr(sys, "stdout", FullDisk())
    with pytest.raises(OSError, match=os.strerror(errno.ENOSPC)):
        main([str(f)])


def test_cli_closed_stdout_is_not_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """``chardetect file >&-`` leaves ``sys.stdout`` as ``None``."""
    f = tmp_path / "test.txt"
    f.write_bytes(b"Hello world")
    monkeypatch.setattr(sys, "stdout", None)
    main([str(f)])


def test_safe_label_escapes_control_characters():
    assert _safe_label("a\nb\r\t\x1b\x7f\x85c") == r"a\x0ab\x0d\x09\x1b\x7f\x85c"


def test_safe_label_escapes_literal_backslashes():
    # A literal backslash escape in a name must not display the same
    # as the control character it spells out.
    assert _safe_label(r"a\x0ab") == r"a\\x0ab"
    assert _safe_label(r"a\x0ab") != _safe_label("a\nb")
    assert _safe_label("a\\b") == r"a\\b"


def test_safe_label_escapes_surrogate_encoded_c1_bytes():
    # Byte 0x9B in a POSIX filename reaches the CLI as the
    # surrogateescape character U+DC9B. It must not be printed as-is,
    # or a surrogateescape stdout would emit the raw CSI byte.
    label = "bad\udc9b31m.txt"
    safe = _safe_label(label)
    assert safe == r"bad\udc9b31m.txt"
    assert b"\x9b" not in safe.encode("utf-8", "surrogateescape")
    # Distinct from the Unicode C1 character and from literal text.
    assert _safe_label("bad\u009b31m.txt") == r"bad\x9b31m.txt"
    assert _safe_label(r"bad\udc9b31m.txt") == r"bad\\udc9b31m.txt"


def test_result_label_cannot_forge_lines_or_inject_ansi(capsys):
    _print_result(
        {
            "encoding": "utf-8",
            "confidence": 0.99,
            "language": "en",
            "mime_type": "text/plain",
        },
        "bad\nforged\x1b[31m.txt",
        minimal=False,
        language=False,
        mime_type=False,
    )
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    assert "\x1b" not in out
    assert out.startswith(r"bad\x0aforged\x1b[31m.txt: utf-8")


def test_oserror_label_cannot_forge_lines_or_inject_ansi(tmp_path, capsys):
    missing = tmp_path / "missing\n\x1b[31m.txt"
    with pytest.raises(SystemExit):
        main([str(missing)])
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert "\x1b" not in err
    assert r"missing\x0a\x1b[31m.txt: " in err
