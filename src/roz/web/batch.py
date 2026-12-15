"""组织已封存批次的回放入口，复用各用例的只读调试页。"""

import json
import re
from html import escape
from pathlib import Path

from roz.eval.evidence import load_plan, verify_results
from roz.memory.library import file_hash
from roz.records.store import digest

TASK_LABELS = {
    "libero-swap-can-joint": "蓝罐入篮",
    "libero-middle-drawer": "打开中层抽屉",
    "libero-bowl-plate": "黑碗放到盘上",
}


class BatchView:
    def __init__(self, plan_path, demos=None):
        plan_path = Path(plan_path).resolve()
        declared = load_plan(plan_path)
        if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", case["id"]) for case in declared["cases"]):
            raise ValueError("评测清单包含非法的用例编号")
        self.plan, self.rows = verify_results(plan_path)
        self.runs = {}
        self.videos = {}
        self.replays = {}
        demo_directory = Path(demos).resolve() if demos is not None else None
        for row in self.rows:
            key = row["case"]["id"]
            root = plan_path.parent / "cases" / key / "run"
            if row["execution_status"] != "not_run" and (root / "run.json").is_file():
                self.runs[key] = (root.resolve(), json.loads((root / "run.json").read_text()))
            if demo_directory is not None and key in self.runs:
                video = demo_directory / f"{key}.mp4"
                if not video.is_symlink() and video.is_file():
                    self.videos[key] = video
            if key in self.runs:
                self.replays[key] = self.replay(row, self.videos.get(key))

    def replay(self, row, video):
        """只对与当前封存和视频字节都匹配的媒体启用逐步定位。"""
        case = row["case"]
        timing = None
        if video is not None:
            sidecar = video.with_suffix(".json")
            try:
                data = json.loads(sidecar.read_text()) if not sidecar.is_symlink() else {}
                if (
                    data["schema"] == 1
                    and data["case"] == case["id"]
                    and data["plan_id"] == self.plan["plan_id"]
                    and data["result_hash"] == digest(row)
                    and data["native"] == row["task_status"]
                    and data["steps"] == row["report"]["actions_confirmed"]
                    and type(data["fps"]) is int
                    and 0 < data["fps"] <= 120
                    and data["sha256"] == file_hash(video)
                ):
                    timing = {"fps": data["fps"], "steps": data["steps"]}
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return {
            "case": case["id"],
            "label": TASK_LABELS.get(case["backend"]),
            "seed": case.get("seed"),
            "source_group": case.get("source_group"),
            "wall_s": row["wall_s"],
            "video": f"/videos/{case['id']}.mp4" if video else None,
            "timing": timing,
        }

    def page(self):
        """按冻结顺序展示成绩、动作账和视频入口。"""
        cards = []
        for row in self.rows:
            key = row["case"]["id"]
            report = row.get("report") or {}
            actions = escape(str(report.get("actions_confirmed", "—")))
            programs = escape(str(report.get("programs", "—")))
            meta = self.runs.get(key, (None, {}))[1]
            label = TASK_LABELS.get(row["case"]["backend"], key)
            status = row["task_status"]
            video = (
                f'<video controls preload="metadata" playsinline src="/videos/{key}.mp4"></video>'
                if key in self.videos
                else ""
            )
            links = (
                f'<a class="primary-link" href="/cases/{key}/">打开回放与过程记录 <span aria-hidden="true">↗</span></a>'
                if key in self.runs
                else "尚无已封存的运行记录"
            )
            cards.append(
                f'<article class="panel batch-case"><header><h2>{escape(label)}</h2>'
                f'<span class="pill {escape(status)}">原生 {escape(status)}</span></header>'
                f"<p>{escape(meta.get('instruction', row['case']['backend']))}</p>"
                f'<p class="muted">{escape(key)} · {actions} 步动作 · {programs} 次程序 · '
                f"用时 {row['wall_s']:.1f} 秒</p>"
                f'{video}<nav aria-label="{key}">{links}</nav></article>'
            )
        caption = "左侧为主相机，右侧为腕部相机。视频按封存动作离线重放。" if self.videos else ""
        return (
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Roz · 验收回放</title><link rel="stylesheet" href="/assets/roz/viewer.css">'
            '<header class="topbar"><div class="brand">Roz<span>.</span></div></header><main>'
            f'<h1>验收回放</h1><p class="muted">{escape(self.plan["name"])} · {caption}</p>'
            f'<div class="batch-grid">{"".join(cards)}</div></main></html>'
        ).encode()
