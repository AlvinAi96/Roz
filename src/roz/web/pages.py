"""只读页面资源。固定文件表也供运行中的本地会话使用。"""

from pathlib import Path

TEMPLATES = Path(__file__).parent / "templates"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/debug": ("index.html", "text/html; charset=utf-8"),
    "/assets/roz/roz-banner.png": ("roz-banner.png", "image/png"),
}
for _name in ("geist.woff2", "noto-sans-sc.woff2", "fira-code.woff2"):
    FILES["/assets/roz/fonts/" + _name] = ("fonts/" + _name, "font/woff2")
for _name in (
    "overview.js",
    "common.js",
    "playback.js",
    "timeline.js",
    "timeline-view.js",
    "tool-table.js",
    "requests.js",
    "usage.js",
    "journal.js",
    "viewer.js",
    "viewer.css",
    "overview.css",
    "detail.css",
):
    _type = "text/css" if _name.endswith(".css") else "text/javascript"
    FILES["/assets/roz/" + _name] = (_name, _type + "; charset=utf-8")


def docs():
    from roz.settings import ROOT

    return ROOT.parent / "docs"


def page(path):
    """只允许固定资源，不读取用户提供的路径。"""
    name, content_type = FILES[path]
    folder = docs() / "assets" if name == "roz-banner.png" else TEMPLATES
    return (folder / name).read_bytes(), content_type
