"""Markdown pipeline: render -> bleach-sanitise -> TOC -> Pygments highlight.

The rendered HTML is produced once at write time and stored in
``posts.content_html`` (第 3.2 决策 2).  Everything that reaches a browser has
already passed the bleach allow-list below, which is the single XSS surface.
"""

from __future__ import annotations

import json
import re
from html import escape

import bleach
from markdown_it import MarkdownIt
from markdown_it.token import Token
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name, guess_lexer
from pygments.util import ClassNotFound

# --- MarkdownIt -------------------------------------------------------------

_md = MarkdownIt("commonmark", {"html": False, "linkify": True, "typographer": False})
# ``commonmark`` preset 不含 linkify/table/strikethrough 规则，光设选项不会生效，
# 必须显式启用（linkify 依赖 linkify-it-py）。
_md.enable(["table", "strikethrough", "linkify"])

# 任务列表：GFM 的 ``- [x]`` / ``- [ ]``。markdown-it-py 没有内置 tasklist，
# 因此在渲染后做一次保守的替换（只命中列表项开头的复选框）。
_TASK_ITEM = re.compile(r"<li>(?:<p>)?\[( |x|X)\]\s*")


def _render_task_lists(html: str) -> str:
    def _box(match: re.Match[str]) -> str:
        checked = match.group(1).lower() == "x"
        # 复选框是只读装饰：disabled + aria-label，既满足 a11y 的 label 审计，
        # 也不会把任务列表变成可交互控件（否则键盘焦点会被吸走）。
        state = "已完成" if checked else "未完成"
        return (
            '<li class="task-item">'
            f'<input type="checkbox" aria-label="{state}"'
            + (" checked" if checked else "")
            + " disabled> "
        )

    return _TASK_ITEM.sub(_box, html)


def _highlight_code(code: str, lang: str, _attrs: str) -> str:
    """``highlight`` callback for markdown-it-py fences.

    返回的片段必须以 ``<pre`` 开头，markdown-it 才会原样采用；否则它会再包一层
    ``<pre><code class="language-x">``，导致 ``pre > code > div > pre`` 的非法嵌套
    （Pygments 的 ``HtmlFormatter(nowrap=False)`` 会自带一层 ``<div class="code-block">``）。
    因此这里用 ``nowrap=True`` 只取着色后的行内片段，外层 ``pre/code`` 自己写。
    """
    language = (lang or "").strip().split()[0] if lang else ""
    try:
        lexer = get_lexer_by_name(language, stripall=False) if language else guess_lexer(code)
    except ClassNotFound:
        lexer = None
    if lexer is None:
        return f'<pre class="code-block"><code>{escape(code)}</code></pre>'
    body = highlight(code, lexer, HtmlFormatter(cssclass="code-block", nowrap=True))
    return f'<pre class="code-block"><code>{body}</code></pre>'


_md.options["highlight"] = _highlight_code

# --- bleach allow-list ------------------------------------------------------

ALLOWED_TAGS = {
    "a", "abbr", "b", "blockquote", "br", "caption", "code", "col", "colgroup",
    "dd", "del", "details", "div", "dl", "dt", "em", "figcaption", "figure",
    "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "img", "ins", "kbd", "li",
    "mark", "ol", "p", "pre", "q", "s", "section", "small", "span", "strong",
    "sub", "sup", "summary", "table", "tbody", "td", "tfoot", "th", "thead",
    "tr", "u", "ul", "input",
}

ALLOWED_ATTRS = {
    "*": ["class", "id", "title", "align", "lang", "dir"],
    "a": ["href", "title", "rel", "target"],
    "img": ["src", "alt", "title", "width", "height", "loading", "decoding"],
    "code": ["class"],
    "span": ["class"],
    "pre": ["class"],
    "input": ["type", "checked", "disabled", "aria-label"],
    "th": ["scope", "colspan", "rowspan"],
    "td": ["colspan", "rowspan"],
    "div": ["class"],
    "ol": ["start"],
}

ALLOWED_PROTOCOLS = {"http", "https", "mailto", "tel"}


def sanitize(html: str) -> str:
    return bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )


def linkify_urls(html: str) -> str:
    """Deprecated: ``bleach.linkify`` re-escapes existing entities (``&gt;``
    becomes ``&amp;gt;``), so it is no longer part of the render pipeline.
    markdown-it already autolinks bare URLs (``linkify=True``). Kept for
    backwards compatibility with external callers."""
    return html


# --- TOC --------------------------------------------------------------------

_SLUG_STRIP = re.compile(r"[^\w\u4e00-\u9fff\- ]+", re.UNICODE)


def slugify_anchor(text: str) -> str:
    cleaned = _SLUG_STRIP.sub("", text).strip().lower()
    cleaned = re.sub(r"\s+", "-", cleaned)
    return cleaned or "section"


def build_toc(html: str) -> tuple[str, list[dict]]:
    """Inject ids into ``h2``/``h3`` and return ``(html, toc)``.

    Only two levels are indexed (h2/h3) - the sidebar would get unusable
    otherwise, and 第 6.5 节 only styles those two in the body anyway.
    """
    toc: list[dict] = []
    used: dict[str, int] = {}
    counter = 0

    def _add_id(match: re.Match[str]) -> str:
        nonlocal counter
        level = int(match.group(1))
        attrs = match.group(2) or ""
        inner = match.group(3)
        text = re.sub(r"<[^>]+>", "", inner).strip()
        if not text:
            return match.group(0)
        base = slugify_anchor(text)
        counter += 1
        seen = used.get(base, 0)
        used[base] = seen + 1
        anchor = base if seen == 0 else f"{base}-{seen}"
        toc.append({"level": level, "text": text, "anchor": anchor, "index": counter})
        existing_id = re.search(r'id="([^"]+)"', attrs)
        if existing_id:
            return match.group(0)
        return f"<h{level}{attrs} id=\"{anchor}\">{inner}</h{level}>"

    html = re.sub(r"<h([23])((?: [^>]*)?)>(.*?)</h\1>", _add_id, html, flags=re.S)
    return html, toc


# --- public API -------------------------------------------------------------


def render_markdown(source: str) -> tuple[str, list[dict]]:
    """Return ``(sanitised_html, toc)`` for a Markdown source string."""
    raw = _render_task_lists(_md.render(source or ""))
    clean = linkify_urls(sanitize(raw))
    return build_toc(clean)

def plain_text(source: str) -> str:
    """Strip Markdown syntax - used for summaries and word counts."""
    text = re.sub(r"```.*?```", " ", source or "", flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"!\[[^\]]*]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)]\([^)]*\)", r"\1", text)
    text = re.sub(r"[#>*_~\-]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def count_words(source: str) -> int:
    """CJK characters count 1, latin words count 1 (苹果/公众号通用口径)."""
    text = plain_text(source)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z0-9]+", text))
    return cjk + latin


def reading_minutes(word_count: int) -> int:
    # 中文阅读速度约 400 字/分钟，取整后最少 1 分钟。
    return max(1, round(word_count / 400))


def auto_summary(source: str, limit: int = 160) -> str:
    text = plain_text(source)
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def toc_to_json(toc: list[dict]) -> str:
    return json.dumps(toc, ensure_ascii=False)


def parse_toc(raw: str | None) -> list[dict]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []
    return data if isinstance(data, list) else []


def extract_headings(tokens: list[Token]) -> list[dict]:  # pragma: no cover
    return [t for t in tokens if t.type == "heading_open"]


def pygments_css() -> str:
    """Highlighter theme, forced to the two-tier weight scale (400 / 600).

    Pygments' default theme emphasises many token classes with ``bold``, which
    introduces a third weight and pushes the article page past the "at most two
    font weights per page" rule (spec 6.3). Emphasis inside code is already
    carried by colour, so the weight declarations are dropped entirely.
    """
    css = HtmlFormatter(style="default").get_style_defs(".code-block")
    return css.replace("; font-weight: bold", "").replace("font-weight: bold; ", "").replace("font-weight: bold", "")
