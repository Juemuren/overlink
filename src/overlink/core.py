import csv
import io
import json
import logging
from dataclasses import asdict, dataclass, fields
from enum import StrEnum
from typing import assert_never
from urllib.parse import quote

import jieba

# 屏蔽 jieba 初始化时的日志输出，保持 stdout/stderr 干净
jieba.setLogLevel(logging.ERROR)

SEARCH_URL = "https://zh.wiktionary.org/w/index.php?search="
DEFAULT_TEXT = "你好，世界！"
CSV_LINE_END = "\n"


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
    return f"{SEARCH_URL}{quote(word, safe='')}"


def collect_tokens(text: str) -> list[Token]:
    return [
        Token(word=word, start=start, end=end, url=entry_url(word))
        for word, start, end in tokenize(text)
    ]


# 渲染器统一返回不含尾换行的文本，由 cli 的 print 补齐换行。
def render_markdown(text: str) -> str:
    return "".join(f"[{row.word}]({row.url})" for row in collect_tokens(text))


def render_json(text: str) -> str:
    return json.dumps(
        [asdict(row) for row in collect_tokens(text)], ensure_ascii=False, indent=2
    )


def render_csv(text: str) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=tuple(field.name for field in fields(Token)),
        lineterminator=CSV_LINE_END,
    )
    writer.writeheader()
    writer.writerows(asdict(row) for row in collect_tokens(text))
    return buf.getvalue().removesuffix(CSV_LINE_END)


def render_tokens(text: str) -> str:
    return "\n".join(
        f"{row.word}\t{row.start}\t{row.end}" for row in collect_tokens(text)
    )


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
