import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass

from .core import DEFAULT_TEXT, OutputFormat, render


@dataclass(frozen=True, slots=True)
class Args:
    text: str | None
    output_format: OutputFormat
    check_pages: bool = False


def parse_args(argv: Sequence[str] | None = None) -> Args:
    parser = argparse.ArgumentParser(
        description="将文本中的每个词链接到中文维基词典",
    )
    parser.add_argument(
        "text",
        nargs="?",
        help=f"要处理的文本；缺省时读取标准输入，无输入时为【{DEFAULT_TEXT}】",
    )
    parser.add_argument(
        "-f",
        "--format",
        type=OutputFormat,
        choices=list(OutputFormat),
        default=OutputFormat.MARKDOWN,
        help="输出格式（默认 markdown）",
    )
    parser.add_argument(
        "-c",
        "--check-page",
        action="store_true",
        dest="check_pages",
        help="先检测维基词典是否已存在对应页面，存在时直链页面，否则使用搜索页（默认关闭）",
    )

    ns = parser.parse_args(argv)
    return Args(
        text=str(ns.text) if ns.text is not None else None,
        output_format=OutputFormat(ns.format),
        check_pages=bool(ns.check_pages),
    )


def main() -> None:
    args = parse_args()
    if args.text is not None:
        text = args.text
    elif not sys.stdin.isatty():
        text = sys.stdin.read().rstrip("\r\n")
    else:
        text = DEFAULT_TEXT
    print(render(text, args.output_format, check_pages=args.check_pages))
