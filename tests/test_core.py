import json

import pytest

from overlink import (
    OutputFormat,
    collect_tokens,
    entry_url,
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
