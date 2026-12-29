"""只读页面的固定资源，在线宿主和离线查看器共用。"""

from pathlib import Path

FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/debug": ("index.html", "text/html; charset=utf-8"),
    "/assets/roz/playback.js": ("playback.js", "text/javascript; charset=utf-8"),
    "/assets/roz/timeline.js": ("timeline.js", "text/javascript; charset=utf-8"),
    "/assets/roz/timeline-view.js": ("timeline-view.js", "text/javascript; charset=utf-8"),
    "/assets/roz/tool-table.js": ("tool-table.js", "text/javascript; charset=utf-8"),
    "/assets/roz/requests.js": ("requests.js", "text/javascript; charset=utf-8"),
    "/assets/roz/viewer.js": ("viewer.js", "text/javascript; charset=utf-8"),
    "/assets/roz/evidence.js": ("evidence.js", "text/javascript; charset=utf-8"),
    "/assets/roz/viewer.css": ("viewer.css", "text/css; charset=utf-8"),
}


def page(path):
    """只允许路由表中的随包页面，不读取用户提供的路径。"""
    name, content_type = FILES[path]
    return (Path(__file__).parent / "templates" / name).read_bytes(), content_type
