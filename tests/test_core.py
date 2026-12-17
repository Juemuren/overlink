import json
from typing import Any

import httpx
import pytest

from overlink import (
    API_URL,
    OutputFormat,
    build_urls,
    collect_tokens,
    entry_url,
    find_existing_pages,
    page_url,
    render,
    render_csv,
    render_json,
    render_markdown,
    render_tokens,
    tokenize,
)

TEXT = "你好，世界！"

# 期望值基于 jieba 对默认文本的分词结果，避免在测试中再次调用 jieba。
EXPECTED_TOKENS = [
    ("你好", 0, 2),
    ("，", 2, 3),
    ("世界", 3, 5),
    ("！", 5, 6),
]


def test_tokenize_returns_word_offsets() -> None:
    assert tokenize(TEXT) == EXPECTED_TOKENS


def test_entry_url_percent_encodes_word() -> None:
    assert entry_url("你好") == (
        "https://zh.wiktionary.org/w/index.php?search=%E4%BD%A0%E5%A5%BD"
    )


def test_entry_url_encodes_reserved_characters() -> None:
    assert (
        entry_url("a/b?c&d")
        == "https://zh.wiktionary.org/w/index.php?search=a%2Fb%3Fc%26d"
    )


def test_page_url_encodes_title() -> None:
    assert page_url("你好") == ("https://zh.wiktionary.org/wiki/%E4%BD%A0%E5%A5%BD")
    assert page_url("a b") == "https://zh.wiktionary.org/wiki/a_b"
    assert page_url("a/b?c&d") == "https://zh.wiktionary.org/wiki/a/b%3Fc%26d"


def _mock_client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _api_response(request: httpx.Request) -> httpx.Response:
    assert str(request.url).startswith(API_URL)
    assert request.url.params["action"] == "query"
    assert request.url.params["formatversion"] == "2"
    return httpx.Response(
        200,
        json={
            "query": {
                "normalized": [{"from": "你好", "to": "你好"}],
                "redirects": [{"from": "世界", "to": "世界線"}],
                "pages": [
                    {"pageid": 1, "title": "你好"},
                    {"pageid": 2, "title": "世界線"},
                    {"title": "，", "missing": True},
                ],
            }
        },
    )


def test_find_existing_pages_maps_titles() -> None:
    with _mock_client(_api_response) as client:
        result = find_existing_pages(["你好", "，", "世界"], client=client)
    assert result == {"你好": "你好", "，": None, "世界": "世界線"}


def test_find_existing_pages_includes_redirects() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"query": {"pages": []}})

    with _mock_client(handler) as client:
        find_existing_pages(["甲", "乙", "丙"], client=client)
    assert len(captured) == 1
    assert captured[0].url.params["redirects"] == "1"
    assert captured[0].url.params["titles"] == "甲|乙|丙"


def test_find_existing_pages_chunks_over_limit() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        titles = request.url.params["titles"].split("|")
        return httpx.Response(
            200,
            json={
                "query": {
                    "pages": [
                        {"pageid": i, "title": title} for i, title in enumerate(titles)
                    ]
                }
            },
        )

    words = [f"w{i}" for i in range(51)]
    with _mock_client(handler) as client:
        result = find_existing_pages(words, client=client)
    assert len(requests) == 2
    assert len(result) == 51
    assert all(result[word] == word for word in words)


def test_find_existing_pages_empty_input() -> None:
    assert find_existing_pages([]) == {}


def test_build_urls_defaults_to_search_pages() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("默认不应发起网络请求")

    with _mock_client(handler) as client:
        urls = build_urls(["你好", "，"], client=client)
    assert urls == {"你好": entry_url("你好"), "，": entry_url("，")}


def test_build_urls_uses_direct_page_when_exists() -> None:
    with _mock_client(_api_response) as client:
        urls = build_urls(["你好", "，", "世界"], check_pages=True, client=client)
    assert urls == {
        "你好": page_url("你好"),
        "，": entry_url("，"),
        "世界": page_url("世界線"),
    }


def test_build_urls_falls_back_on_request_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    with _mock_client(handler) as client:
        urls = build_urls(["你好"], check_pages=True, client=client)
    assert urls == {"你好": entry_url("你好")}


def test_render_markdown_with_check_pages() -> None:
    with _mock_client(_api_response) as client:
        rendered = render_markdown(TEXT, check_pages=True, client=client)
    assert rendered.startswith(f"[你好]({page_url('你好')})")
    assert f"[，]({entry_url('，')})" in rendered
    assert f"[世界]({page_url('世界線')})" in rendered


def test_render_markdown_check_pages_does_not_touch_network_by_default() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("默认不应发起网络请求")

    with _mock_client(handler) as client:
        assert render_markdown(TEXT, client=client) == render_markdown(TEXT)


def test_collect_tokens_attaches_urls() -> None:
    tokens = collect_tokens(TEXT)
    assert [(t.word, t.start, t.end) for t in tokens] == EXPECTED_TOKENS
    assert all(t.url == entry_url(t.word) for t in tokens)


def test_render_markdown() -> None:
    expected = (
        "[你好](https://zh.wiktionary.org/w/index.php?search=%E4%BD%A0%E5%A5%BD)"
        "[，](https://zh.wiktionary.org/w/index.php?search=%EF%BC%8C)"
        "[世界](https://zh.wiktionary.org/w/index.php?search=%E4%B8%96%E7%95%8C)"
        "[！](https://zh.wiktionary.org/w/index.php?search=%EF%BC%81)"
    )
    assert render_markdown(TEXT) == expected


def test_render_json_is_utf8_and_indented() -> None:
    rendered = render_json(TEXT)
    assert "\n" in rendered
    data = json.loads(rendered)
    assert [row["word"] for row in data] == ["你好", "，", "世界", "！"]
    assert data[0] == {
        "word": "你好",
        "start": 0,
        "end": 2,
        "url": "https://zh.wiktionary.org/w/index.php?search=%E4%BD%A0%E5%A5%BD",
    }
    assert "你好" in rendered


def test_render_csv() -> None:
    expected = (
        "word,start,end,url\n"
        "你好,0,2,https://zh.wiktionary.org/w/index.php?search=%E4%BD%A0%E5%A5%BD\n"
        "，,2,3,https://zh.wiktionary.org/w/index.php?search=%EF%BC%8C\n"
        "世界,3,5,https://zh.wiktionary.org/w/index.php?search=%E4%B8%96%E7%95%8C\n"
        "！,5,6,https://zh.wiktionary.org/w/index.php?search=%EF%BC%81"
    )
    assert render_csv(TEXT) == expected


def test_render_tokens() -> None:
    assert render_tokens(TEXT) == ("你好\t0\t2\n，\t2\t3\n世界\t3\t5\n！\t5\t6")


@pytest.mark.parametrize(
    ("text", "fmt", "expected"),
    [
        (TEXT, OutputFormat.MARKDOWN, render_markdown(TEXT)),
        (TEXT, OutputFormat.JSON, render_json(TEXT)),
        (TEXT, OutputFormat.CSV, render_csv(TEXT)),
        (TEXT, OutputFormat.TOKENS, render_tokens(TEXT)),
    ],
)
def test_render_dispatches_by_format(
    text: str, fmt: OutputFormat, expected: str
) -> None:
    assert render(text, fmt) == expected


def test_empty_text() -> None:
    assert render_markdown("") == ""
    assert render_json("") == "[]"
    assert render_csv("") == "word,start,end,url"
    assert render_tokens("") == ""
