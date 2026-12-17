# overlink

将文本中的每个词链接到[中文维基词典](https://zh.wiktionary.org/)。

## 功能

- 可以将文本分词并支持多种输出格式，见 [参数 `-f / --format`](#参数) 和 [输出格式](#输出格式)
- 可以检测维基词典是否已有对应页面，见 [参数 `-c / --check-page`](#参数) 和 [页面检测](#页面检测)

## 依赖

- 使用 [jieba](https://github.com/fxsjy/jieba) 分词
- 使用 [httpx](https://www.python-httpx.org/) 调用维基词典 API

## 安装

需要 `Python >= 3.13` 和 [uv](https://docs.astral.sh/uv/)。

在仓库根目录执行：

```sh
uv sync
```

## 使用

```sh
# 通过命令行参数指定文本
uv run overlink "你好，世界！"

# 通过管道读取标准输入
echo "你好，世界！" | uv run overlink -f tokens

# 无输入时使用默认文本
uv run overlink -f json
```

也可以直接作为模块运行：

```sh
uv run python -m overlink "你好，世界！"
```

### 参数

- `text` 要处理的文本（可选）。缺省时读取标准输入，标准输入也为空时使用默认文本 `你好，世界！`
- `-f / --format` 输出格式：`markdown`（默认）、`json`、`csv`、`tokens`。详见 [输出格式](#输出格式)
- `-c / --check-page` 启用页面检测（默认关闭）。详见 [页面检测](#页面检测)

### 页面检测

不启用页面检测时，每个词都链接到维基词典的搜索页。

开启页面检测时，会先通过维基词典 API 批量查询每个词是否已有对应页面：

- 已存在：直链该页面 `https://zh.wiktionary.org/wiki/<标题>`
- 不存在：使用搜索页
- 查询失败或超时：回退到搜索页

`tokens` 格式不含 URL，不受该选项影响。

### 输出格式

以下示例的输入文本均为 `你好，世界！`，且不开启页面检测。

`start`/`end` 为词在原文中的字符偏移（左闭右开）。

#### markdown

每个词渲染为指向中文维基词典的 Markdown 链接：

```markdown
[你好](https://zh.wiktionary.org/w/index.php?search=%E4%BD%A0%E5%A5%BD)[，](https://zh.wiktionary.org/w/index.php?search=%EF%BC%8C)[世界](https://zh.wiktionary.org/w/index.php?search=%E4%B8%96%E7%95%8C)[！](https://zh.wiktionary.org/w/index.php?search=%EF%BC%81)
```

#### json

由 `word`、`start`、`end`、`url` 组成的对象数组：

```json
[
  {
    "word": "你好",
    "start": 0,
    "end": 2,
    "url": "https://zh.wiktionary.org/w/index.php?search=%E4%BD%A0%E5%A5%BD"
  },
  {
    "word": "，",
    "start": 2,
    "end": 3,
    "url": "https://zh.wiktionary.org/w/index.php?search=%EF%BC%8C"
  },
  {
    "word": "世界",
    "start": 3,
    "end": 5,
    "url": "https://zh.wiktionary.org/w/index.php?search=%E4%B8%96%E7%95%8C"
  },
  {
    "word": "！",
    "start": 5,
    "end": 6,
    "url": "https://zh.wiktionary.org/w/index.php?search=%EF%BC%81"
  }
]
```

#### csv

每行一个词，表头为 `word,start,end,url`：

```csv
word,start,end,url
你好,0,2,https://zh.wiktionary.org/w/index.php?search=%E4%BD%A0%E5%A5%BD
，,2,3,https://zh.wiktionary.org/w/index.php?search=%EF%BC%8C
世界,3,5,https://zh.wiktionary.org/w/index.php?search=%E4%B8%96%E7%95%8C
！,5,6,https://zh.wiktionary.org/w/index.php?search=%EF%BC%81
```

#### tokens

每行一个词，格式为 `词<TAB>起始偏移<TAB>结束偏移`：

```tsv
你好	0	2
，	2	3
世界	3	5
！	5	6
```

## 开发

```sh
# 安装依赖
uv sync

# 运行测试
uv run pytest

# 静态检查与格式化
uv run ruff check
uv run ruff format --check
uv run ty check
```

## 项目结构

```
src/overlink/
  core.py        # 分词、URL 构造、页面检测与各格式渲染
  cli.py         # 命令行参数解析与入口
  __main__.py    # `python -m overlink` 入口
tests/
  test_core.py
  test_cli.py
```
