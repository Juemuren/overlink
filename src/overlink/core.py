import csv
import io
import json
import logging
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, fields
from enum import StrEnum
from importlib.metadata import PackageNotFoundError, version
from typing import assert_never
from urllib.parse import quote

import httpx
import jieba

# 屏蔽 jieba 初始化时的日志输出，保持 stdout/stderr 干净
jieba.setLogLevel(logging.ERROR)

logger = logging.getLogger(__name__)

SEARCH_URL = "https://zh.wiktionary.org/w/index.php?search="
PAGE_URL = "https://zh.wiktionary.org/wiki/"
API_URL = "https://zh.wiktionary.org/w/api.php"
DEFAULT_TEXT = "你好，世界！"
CSV_LINE_END = "\n"
REQUEST_TIMEOUT = 5.0
# MediaWiki 普通用户单次 action=query 最多查询 50 个标题
MAX_TITLES_PER_REQUEST = 50


def _default_user_agent() -> str:
    try:
        app_version = version("overlink")
    except PackageNotFoundError:
        app_version = "0.0.0"
    return f"overlink/{app_version}"


USER_AGENT = _default_user_agent()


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


def page_url(title: str) -> str:
    return f"{PAGE_URL}{quote(title.replace(' ', '_'), safe='/')}"


def _chunks(items: Sequence[str], size: int) -> Iterable[Sequence[str]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _resolve_title(
    title: str, normalized: dict[str, str], redirects: dict[str, str]
) -> str:
    seen: set[str] = set()
    while title not in seen:
        seen.add(title)
        target = normalized.get(title) or redirects.get(title)
        if target is None:
            break
        title = target
    return title


def _query_batch(client: httpx.Client, titles: Sequence[str]) -> dict[str, str | None]:
    response = client.get(
        API_URL,
        params={
            "action": "query",
            "titles": "|".join(titles),
            "redirects": 1,
            "format": "json",
            "formatversion": 2,
        },
    )
    response.raise_for_status()
    query = response.json().get("query", {})
    normalized = {item["from"]: item["to"] for item in query.get("normalized", [])}
    redirects = {item["from"]: item["to"] for item in query.get("redirects", [])}
    pages = {page["title"]: page for page in query.get("pages", [])}
    result: dict[str, str | None] = {}
    for title in titles:
        page = pages.get(_resolve_title(title, normalized, redirects))
        if page is None or page.get("missing"):
            result[title] = None
        else:
            result[title] = page["title"]
    return result


def find_existing_pages(
    words: Iterable[str],
    *,
    client: httpx.Client | None = None,
) -> dict[str, str | None]:
    """查询每个词在维基词典中是否已有页面；存在时返回规范化后的标题。"""
    unique = list(dict.fromkeys(words))
    if not unique:
        return {}

    def query_all(active: httpx.Client) -> dict[str, str | None]:
        result: dict[str, str | None] = {}
        for batch in _chunks(unique, MAX_TITLES_PER_REQUEST):
            result.update(_query_batch(active, batch))
        return result

    if client is not None:
        return query_all(client)
    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT
    ) as owned:
        return query_all(owned)


def build_urls(
    words: Iterable[str],
    *,
    check_pages: bool = False,
    client: httpx.Client | None = None,
) -> dict[str, str]:
    unique = list(dict.fromkeys(words))
    if not check_pages:
        return {word: entry_url(word) for word in unique}
    try:
        existing = find_existing_pages(unique, client=client)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        logger.warning("查询维基词典页面失败，回退到搜索页：%s", exc)
        return {word: entry_url(word) for word in unique}
    return {
        word: page_url(title) if title else entry_url(word)
        for word, title in existing.items()
    }


def collect_tokens(
    text: str,
    *,
    check_pages: bool = False,
    client: httpx.Client | None = None,
) -> list[Token]:
    entries = tokenize(text)
    urls = build_urls(
        (word for word, _, _ in entries), check_pages=check_pages, client=client
    )
    return [
        Token(word=word, start=start, end=end, url=urls[word])
        for word, start, end in entries
    ]


# 渲染器统一返回不含尾换行的文本，由 cli 的 print 补齐换行。
def render_markdown(
    text: str,
    *,
    check_pages: bool = False,
    client: httpx.Client | None = None,
) -> str:
    return "".join(
        f"[{row.word}]({row.url})"
        for row in collect_tokens(text, check_pages=check_pages, client=client)
    )


def render_json(
    text: str,
    *,
    check_pages: bool = False,
    client: httpx.Client | None = None,
) -> str:
    return json.dumps(
        [
            asdict(row)
            for row in collect_tokens(text, check_pages=check_pages, client=client)
        ],
        ensure_ascii=False,
        indent=2,
    )


def render_csv(
    text: str,
    *,
    check_pages: bool = False,
    client: httpx.Client | None = None,
) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=tuple(field.name for field in fields(Token)),
        lineterminator=CSV_LINE_END,
    )
    writer.writeheader()
    writer.writerows(
        asdict(row)
        for row in collect_tokens(text, check_pages=check_pages, client=client)
    )
    return buf.getvalue().removesuffix(CSV_LINE_END)


def render_tokens(text: str) -> str:
    # tokens 输出不含 url，无需检测页面是否存在
    return "\n".join(
        f"{row.word}\t{row.start}\t{row.end}" for row in collect_tokens(text)
    )


def render(
    text: str,
    fmt: OutputFormat,
    *,
    check_pages: bool = False,
    client: httpx.Client | None = None,
) -> str:
    match fmt:
        case OutputFormat.MARKDOWN:
            return render_markdown(text, check_pages=check_pages, client=client)
        case OutputFormat.JSON:
            return render_json(text, check_pages=check_pages, client=client)
        case OutputFormat.CSV:
            return render_csv(text, check_pages=check_pages, client=client)
        case OutputFormat.TOKENS:
            return render_tokens(text)
        case _:
            assert_never(fmt)
