"""任务内记忆与长期经验库分离，恢复分支时丢弃失效的几何事实。"""

import copy


class TaskMemory:
    def __init__(self):
        self.plan = []
        self.entries = {"facts": {}, "history": [], "failures": [], "experience_uses": []}

    def set_plan(self, stages):
        """只保留未更改的连续前缀的状态，后续阶段需要重新验证。"""
        if not isinstance(stages, list) or not stages:
            raise ValueError("plan must be a nonempty list")
        ids = set()
        normalized = []
        prefix_unchanged = True
        for index, stage in enumerate(stages):
            if (
                not isinstance(stage, dict)
                or not isinstance(stage.get("id"), str)
                or not stage["id"]
            ):
                raise ValueError("each stage needs an id")
            if stage["id"] in ids or not isinstance(stage.get("goal"), str):
                raise ValueError("unique ids and text goals required")
            title = stage.get("title")
            if title is not None and (
                not isinstance(title, str) or not 1 <= len(title.strip()) <= 80
            ):
                raise ValueError("阶段标题须为 1 到 80 个字符")
            ids.add(stage["id"])
            previous = self.plan[index] if index < len(self.plan) else None
            prefix_unchanged = bool(
                prefix_unchanged
                and previous
                and previous["id"] == stage["id"]
                and previous["goal"] == stage["goal"]
            )
            normalized.append(
                {
                    "id": stage["id"],
                    "goal": stage["goal"],
                    **({"title": title.strip()} if title is not None else {}),
                    "status": previous["status"] if prefix_unchanged else "NOT_CHECKED",
                }
            )
        self.plan = normalized

    def remember(self, key, value, evidence_event, *, sequence, branch, revision):
        """为 Agent 的解释记录证据来源，不把解释升级为宿主判定。"""
        if (
            not isinstance(key, str)
            or not key
            or type(evidence_event) is not int
            or not 0 < evidence_event <= sequence
        ):
            raise ValueError("remember requires a key and existing evidence_event")
        fact = {
            "value": copy.deepcopy(value),
            "evidence_event": evidence_event,
            "branch": branch,
            "scene_revision": revision,
            "interpretation": "agent assertion",
        }
        self.entries["facts"][key] = fact
        return copy.deepcopy(fact)

    def fork(self, snapshot, reflection):
        """继续存档时的计划，跨分支保留失败反思与经验使用账目。"""
        previous = self.entries
        self.entries = copy.deepcopy(snapshot["memory"])
        self.entries["failures"] = [*previous["failures"], reflection]
        self.entries["experience_uses"] = previous["experience_uses"]
        self.entries["facts"] = {}
        self.plan = copy.deepcopy(snapshot["plan"])
