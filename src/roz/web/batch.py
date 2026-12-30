"""组织已封存批次的回放入口，复用各用例的只读调试页。"""

import json
import re
from pathlib import Path

from roz.eval.evidence import load_plan, verify_results
from roz.memory.library import file_hash
from roz.records.store import digest
from roz.web.outcomes import number
from roz.web.overview import overview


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
        self.cards = []
        self.posters = {}
        self.native = set()
        self.activity = {}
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
            replay = self.replay(row, self.videos.get(key))
            if key in self.runs:
                self.replays[key] = replay
            self.cards.append(replay)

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
        report = row.get("report") or {}
        model = report.get("model") or {}
        counts = [number(model.get(k)) for k in ("input_tokens", "output_tokens")]
        meta = self.runs.get(case["id"], (None, {}))[1]
        started = number(row.get("started_at")) or number(meta.get("created"))
        elapsed = number(row.get("wall_s"))
        source = case.get("source_group") or ""
        libero = source.startswith("LIBERO") or case["backend"].startswith("libero")
        return {
            "key": case["id"],
            "suite": "libero" if libero else "local",
            "status": row["task_status"],
            "available": case["id"] in self.runs,
            "instruction": meta.get("instruction") or case.get("label") or case["backend"],
            "started": started,
            "ended": started + elapsed if started is not None and elapsed is not None else None,
            "model": (meta.get("model_versions") or {}).get("codex-cli"),
            "tokens": sum(counts) if None not in counts else None,
            "usd": number(model.get("total_model_cost_usd")),
            "case": case["id"],
            "label": case.get("label"),
            "seed": case.get("seed"),
            "source_group": case.get("source_group"),
            "wall_s": row["wall_s"],
            "video": f"/videos/{case['id']}.mp4" if video else None,
            "timing": timing,
        }

    def page(self):
        return overview(self.cards, self.plan["name"])
