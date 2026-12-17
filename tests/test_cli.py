import io
import sys
from dataclasses import FrozenInstanceError
from typing import Any, cast

import pytest

from overlink import DEFAULT_TEXT, OutputFormat, render, render_tokens
from overlink.cli import Args, main, parse_args

TEXT = "你好，世界！"


def test_parse_args_defaults() -> None:
    assert parse_args([]) == Args(text=None, output_format=OutputFormat.MARKDOWN)


def test_parse_args_positional_text_and_format() -> None:
    assert parse_args(["你好", "-f", "tokens"]) == Args(
        text="你好", output_format=OutputFormat.TOKENS
    )
    assert parse_args(["--format", "json", "你好"]) == Args(
        text="你好", output_format=OutputFormat.JSON
    )


def test_parse_args_check_page_flag() -> None:
    assert parse_args(["-c", "你好"]) == Args(
        text="你好", output_format=OutputFormat.MARKDOWN, check_pages=True
    )
    assert parse_args(["--check-page", "你好", "-f", "json"]) == Args(
        text="你好", output_format=OutputFormat.JSON, check_pages=True
    )
    assert parse_args(["你好"]).check_pages is False


def test_parse_args_rejects_unknown_format() -> None:
    with pytest.raises(SystemExit):
        parse_args(["-f", "xml"])


def test_args_is_frozen() -> None:
    args = parse_args([])
    with pytest.raises(FrozenInstanceError):
        cast(Any, args).text = "x"


def test_main_uses_positional_text(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["overlink", TEXT, "-f", "markdown"])
    main()
    assert capsys.readouterr().out == render(TEXT, OutputFormat.MARKDOWN) + "\n"


def test_main_reads_stdin_when_not_tty(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["overlink", "-f", "tokens"])
    monkeypatch.setattr(sys, "stdin", io.StringIO("你好，世界！\r\n"))
    main()
    assert capsys.readouterr().out == render_tokens(TEXT) + "\n"


def test_main_falls_back_to_default_text_when_tty(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Tty(io.StringIO):
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr(sys, "argv", ["overlink", "-f", "tokens"])
    monkeypatch.setattr(sys, "stdin", Tty())
    main()
    assert capsys.readouterr().out == render_tokens(DEFAULT_TEXT) + "\n"
