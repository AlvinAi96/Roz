"""把已经完成的批次与原生回合放进同一个本地查看器。只接受清单目录下的文件。"""

import json
import re
from pathlib import Path

from roz.memory.library import file_hash
from roz.records.redaction import redact
from roz.web.activity import recorded_activity, recorded_usage
from roz.web.batch import BatchView
from roz.web.outcomes import number, outcome, text
from roz.web.overview import overview
from roz.web.requests import RequestLog

VIDEO_SYNC = {"robotwin": "twin-replay", "robodojo": "dojo-merged", "behavior": "behavior-sampled"}


def local(root, value):
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ValueError("清单中的路径须相对于清单目录")
    path = root / value
    if ".." in path.parts or path.resolve(strict=True) != path or path == root:
        raise ValueError("不接受越界路径或符号链接")
    return path


def checked_media(root, entry, field):
    file = local(root, entry[field])
    with file.open("rb") as stream:
        header = stream.read(12)
    valid = (
        file.suffix == ".mp4" and header[4:8] == b"ftyp"
        if field == "video"
        else file.suffix == ".jpg" and header[:3] == b"\xff\xd8\xff"
    )
    if not valid or file_hash(file) != entry.get(field + "_sha256"):
        raise ValueError(f"{field} 的格式或内容摘要不符")
    return file


class Catalog:
    def __init__(self, path):
        source = Path(path).resolve(strict=True)
        content = json.loads(source.read_bytes())
        if (
            not isinstance(content, dict)
            or content.get("schema") != "roz.replay.v1"
            or not isinstance(content.get("cases"), list)
            or not content["cases"]
        ):
            raise ValueError("需要含 cases 的 roz.replay.v1 回放清单")
        self.runs = {}
        self.native = set()
        self.activity = {}
        self.replays = {}
        self.videos = {}
        self.posters = {}
        self.cards = []
        batches = {}
        for entry in content["cases"]:
            if not isinstance(entry, dict):
                raise ValueError("回放条目必须是对象")
            key = text(entry.get("id")) or ""
            if not re.fullmatch("[A-Za-z0-9_-]{1,64}", key) or key in self.runs:
                raise ValueError("用例编号无效或重复")
            if ("plan" in entry) == ("run" in entry):
                raise ValueError("清单的每一项须指定一个 plan 或 run")
            if "plan" in entry:
                plan = local(source.parent, entry["plan"])
                demos = local(source.parent, entry["demos"]) if "demos" in entry else None
                if (plan, demos) not in batches:
                    batches[plan, demos] = BatchView(plan, demos)
                batch = batches[plan, demos]
                case = text(entry.get("case")) or key
                if case not in batch.runs:
                    raise ValueError(f"{key} 找不到运行记录")
                if not batch.runs[case][0].is_relative_to(source.parent):
                    raise ValueError(f"{key} 运行目录不在清单目录内")
                replay = dict(batch.replays[case])
                self.runs[key] = batch.runs[case]
                if case in batch.videos:
                    if not replay["timing"]:
                        raise ValueError(f"{key} 视频与封存批次不一致")
                    self.videos[key] = batch.videos[case]
                if "usage" in entry:
                    usage = recorded_usage(entry["usage"])
                    if sum(e["tokens"] for e in usage) != replay["tokens"]:
                        raise ValueError(f"{key} 逐次用量与封存总数不符")
                    self.activity[key] = {"usage": usage}
            else:
                root = local(source.parent, entry["run"])
                log = RequestLog(root)
                meta = outcome(root, log.benchmark)
                self.native.add(key)
                self.runs[key] = (root, meta)
                stats = recorded_activity(root, log)
                self.activity[key] = stats
                replay = dict(
                    suite=log.benchmark,
                    case=meta.get("task"),
                    instruction=meta.get("instruction"),
                    status=meta["status"],
                    seed=meta.get("seed"),
                    layout=meta.get("layout"),
                    wall_s=meta.get("wall_s"),
                    model=stats.get("model"),
                    tokens=stats.get("tokens"),
                    usd=stats.get("usd"),
                    available=True,
                )
                if "video" in entry:
                    self.videos[key] = checked_media(source.parent, entry, "video")
                    timing = entry.get("sync")
                    if timing is not None:
                        if timing != VIDEO_SYNC[log.benchmark]:
                            raise ValueError(f"{key} 录像采样方式不匹配")
                        replay["sync"] = timing
            if "poster" in entry:
                self.posters[key] = checked_media(source.parent, entry, "poster")
                replay["poster"] = f"/posters/{key}.jpg"
            replay.update(key=key, video=f"/videos/{key}.mp4" if key in self.videos else None)
            for field in ("label", "group", "number", "instruction", "model"):
                value = text(entry.get(field))
                if value and not replay.get(field):
                    replay[field] = value
            for field in ("duration", "tokens", "usd", "max_steps", "max_calls"):
                if replay.get(field) is None and number(entry.get(field)) is not None:
                    replay[field] = entry[field]
            if "started" in entry or "ended" in entry:
                start = number(entry.get("started"))
                end = number(entry.get("ended"))
                if start is None or end is None or end < start or end > 253402214400:
                    raise ValueError(f"{key} 评测起止时间无效")
                replay.update(started=start, ended=end, wall_s=end - start)
            if replay["status"] == "FAIL" and type(entry.get("review")) is bool:
                replay["review"] = entry["review"]
            self.cards.append(redact(replay))
            self.replays[key] = self.cards[-1]

    def page(self):
        return overview(self.cards)
