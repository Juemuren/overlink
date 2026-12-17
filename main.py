#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["jieba"]
# ///

import argparse
import csv
import io
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields
from enum import StrEnum
from typing import assert_never
from urllib.parse import quote

import jieba

# 屏蔽 jieba 初始化时的日志输出，保持 stdout/stderr 干净
jieba.setLogLevel(logging.ERROR)

SEARCH_URL = "https://zh.wiktionary.org/w/index.php?search="
DEFAULT_TEXT = "你好，世界！"


class OutputFormat(StrEnum):
    MARKDOWN = "markdown"
    JSON = "json"
    CSV = "csv"
    TOKENS = "tokens"


@dataclass(frozen=True, slots=True)
class Token:
    word: str
    start: int
    end: int
    url: str


def tokenize(text: str) -> list[tuple[str, int, int]]:
    return list(jieba.tokenize(text))


def entry_url(word: str) -> str:
    return f"{SEARCH_URL}{quote(word)}"


def token_rows(text: str) -> list[Token]:
    return [
        Token(word=word, start=start, end=end, url=entry_url(word))
        for word, start, end in tokenize(text)
    ]


def render_markdown(text: str) -> str:
    return "".join(f"[{row.word}]({row.url})" for row in token_rows(text))


def render_json(text: str) -> str:
    return json.dumps(
        [asdict(row) for row in token_rows(text)], ensure_ascii=False, indent=2
    )


def render_csv(text: str) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=tuple(field.name for field in fields(Token)),
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(asdict(row) for row in token_rows(text))
    return buf.getvalue().removesuffix("\n")


def render_tokens(text: str) -> str:
    return "\n".join(f"{row.word}\t{row.start}\t{row.end}" for row in token_rows(text))


def render(text: str, fmt: OutputFormat) -> str:
    match fmt:
        case OutputFormat.MARKDOWN:
            return render_markdown(text)
        case OutputFormat.JSON:
            return render_json(text)
        case OutputFormat.CSV:
            return render_csv(text)
        case OutputFormat.TOKENS:
            return render_tokens(text)
        case _:
            assert_never(fmt)


@dataclass(frozen=True, slots=True)
class Args:
    text: tuple[str, ...]
    output_format: OutputFormat


def parse_args(argv: Sequence[str] | None = None) -> Args:
    parser = argparse.ArgumentParser(
        description="将文本中的每个词链接到中文维基词典",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help=f"要处理的文本；缺省时读取标准输入，若标准输入为空则为【{DEFAULT_TEXT}】",
    )
    parser.add_argument(
        "-f",
        "--format",
        type=OutputFormat,
        choices=list(OutputFormat),
        default=OutputFormat.MARKDOWN,
        help="输出格式（默认 markdown）",
    )

    ns = parser.parse_args(argv)
    return Args(
        text=tuple(str(part) for part in ns.text),
        output_format=OutputFormat(ns.format),
    )


def main() -> None:
    args = parse_args()
    if args.text:
        text = " ".join(args.text)
    elif not sys.stdin.isatty():
        text = sys.stdin.read().strip()
    else:
        text = ""
    print(render(text or DEFAULT_TEXT, args.output_format))


if __name__ == "__main__":
    main()
