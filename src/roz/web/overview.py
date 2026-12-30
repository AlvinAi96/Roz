"""从基准报告读取总览。只渲染介绍和方法，正文和运行字段均按文本处理。"""

import json
import re
from html import escape, unescape
from urllib.parse import urlsplit

from roz.records.redaction import redact
from roz.web.pages import TEMPLATES, docs

SUITES = {
    "libero": "LIBERO-PRO",
    "robotwin": "RoboTwin",
    "robodojo": "RoboDojo",
    "behavior": "BEHAVIOR",
}
_INLINE = re.compile(r"\[([^]\n]+)\]\(([^)\s]+)\)|\*\*([^*]+)\*\*|`([^`]+)`")


def inline(text):
    """只解释报告使用的链接、粗体和行内代码。原始 HTML 不直接进入页面。"""
    parts = []
    start = 0
    for match in _INLINE.finditer(text):
        parts.append(escape(text[start : match.start()]))
        label, url, bold, code = match.groups()
        if label:
            if url.startswith("../../"):
                url = "https://github.com/AlvinAi96/Roz/blob/roz1.1/" + url[6:]
            target = urlsplit(url)
            content = inline(label)
            if target.scheme == "https" and target.hostname and not target.username:
                content = f'<a href="{escape(url)}" target="_blank" rel="noreferrer">{content}</a>'
            parts.append(content)
        elif bold:
            parts.append(f"<b>{escape(bold)}</b>")
        else:
            parts.append(f"<code>{escape(code)}</code>")
        start = match.end()
    return "".join(parts) + escape(text[start:])


def description(suite):
    """按文档原顺序保留段落、列表及项目说明，不复制逐题结果或录像链接。"""
    if suite not in SUITES:
        return ""
    source = (docs() / "benchmarks" / f"{suite}.md").read_text(encoding="utf-8")
    sections = []
    for name in ("基准介绍", "评测方法"):
        text = source.partition("## " + name + "\n")[2].split("\n## ", 1)[0]
        body = []
        for block in unescape(text).replace("\u2060", "").strip().split("\n\n"):
            lines = block.splitlines()
            if block.startswith("|"):
                table = []
                for line in lines[2:]:
                    key, _, value = line.strip("|").partition("|")
                    table.append(f"<dt>{inline(key.strip())}</dt><dd>{inline(value.strip())}</dd>")
                body.append("<dl>" + "".join(table) + "</dl>")
            elif block.startswith("- "):
                items = "".join(f"<li>{inline(line.removeprefix('- '))}</li>" for line in lines)
                body.append(f"<ul>{items}</ul>")
            elif block:
                body.append("<p>" + inline(block) + "</p>")
        if body:
            preview = ""
            if body[0].startswith("<p>"):
                preview = body.pop(0).removeprefix("<p>").removesuffix("</p>")
            sections.append(
                f"<details><summary><strong>{name}</strong><span>{preview}</span></summary>"
                f'<div class="copy">{"".join(body)}</div></details>'
            )
    return f'<section class="description" data-suite="{suite}" hidden>{"".join(sections)}</section>'


def overview(cards, name=None):
    groups = dict.fromkeys(card["suite"] for card in cards)
    reports = "".join(description(suite) for suite in groups)
    payload = json.dumps(redact(dict(name=name, cases=cards)), ensure_ascii=False, allow_nan=False)
    # JSON 在不可执行的 script 节点中读取，转义标签边界，避免任务指令闭合节点。
    html = (TEMPLATES / "overview.html").read_text(encoding="utf-8")
    return (
        html.replace("<!--reports-->", reports)
        .replace("<!--catalog-->", payload.replace("<", r"\u003c"))
        .encode()
    )
