"""每个适配器只加载自己的配置。配置不能指定模块路径或执行任意函数。"""

import json
from dataclasses import dataclass
from pathlib import Path

from roz.agent.skill import robot_skill
from roz.checks.common.access import AccessConflict, Denied, denied
from roz.checks.registry import Checks, bind


def reject_constant(value):
    raise ValueError("不接受非有限数值")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复字段 {key}")
        result[key] = value
    return result


@dataclass(frozen=True)
class Profile:
    benchmark: str
    arms: tuple[str, ...]
    operations: frozenset[str]
    skill: str
    groups: tuple[tuple[str, tuple[str, ...]], ...]
    checks: Checks

    def instructions(self, enabled=None):
        return self.skill + "\n" + self.listing(enabled)

    def listing(self, enabled=None):
        """仅展示本会话可用的操作。"""
        enabled = self.operations if enabled is None else self.operations.intersection(enabled)
        rows = ["当前操作清单（分类名不作参数）"]
        for group, names in self.groups:
            available = [name for name in names if name in enabled]
            if available:
                rows.append(f"{group}: {', '.join(available)}")
        rows.extend(self.checks.hints(enabled))
        return "\n".join(rows)

    def require(self, name):
        if event := denied(name, self.operations):
            raise Denied(event)

    def program(self, name, args, *, initial):
        """外层签名相同，首次观察和内层字段仍由当前基准决定。"""
        if name != "robot" or not isinstance(args, dict) or set(args) != {"goal", "program"}:
            raise ValueError("程序接口不匹配")
        if not isinstance(args["program"], str) or not isinstance(args["goal"], str):
            raise ValueError("需要文本")
        op = json.loads(args["program"], object_pairs_hook=unique, parse_constant=reject_constant)
        if op == initial:
            self.require("observe")
        elif not isinstance(op, dict) or not op or "observe" in op:
            raise ValueError("无效操作")
        else:
            for key in op:
                self.require(key)
        return op


def load(package, *, arms, supported, capabilities=(), private=(), sources=(), diagnostics=()):
    """用适配器支持的硬件和操作校验配置。所有必需项均须满足。"""
    folder = Path(package).parent
    config = json.loads((folder / "profile.json").read_text(), object_pairs_hook=unique)
    checks = bind(config.get("checks"), private, sources, diagnostics, supported)
    keys = {"arms", "allow", "requires", "skill_requires", "checks"}
    if set(config) != keys or config["arms"] != list(arms):
        raise ValueError("配置或机械臂与适配器不匹配")
    if not isinstance(config["allow"], dict) or not config["allow"]:
        raise ValueError("缺少工具清单")
    for key in ("requires", "skill_requires"):
        items = config[key]
        if (
            not isinstance(items, list)
            or not all(isinstance(x, str) for x in items)
            or len(set(items)) != len(items)
        ):
            raise ValueError("能力和技能依赖须为不重复的名称列表")
    if not set(config["requires"]) <= set(capabilities):
        raise AccessConflict("缺少传感器或控制能力")
    operations = set()
    declared = set()
    groups = []
    for key, names in config["allow"].items():
        category, scope = key.split("/")
        if category not in {"perception", "planning", "action", "verification", "session"}:
            raise ValueError("未知分类")
        if scope not in {"common", "single" if len(arms) == 1 else "multi"}:
            raise ValueError("工具臂型不匹配")
        if not isinstance(names, list) or not names:
            raise ValueError("无效操作清单")
        available = []
        for name in names:
            if not isinstance(name, str) or name in declared:
                raise ValueError(f"重复或无效的操作 {name}")
            declared.add(name)
            if name in checks.unavailable:
                continue
            if name not in supported:
                raise ValueError(f"无实现的操作 {name}")
            available.append(name)
            operations.add(name)
        groups.append((key, tuple(available)))
    if not set(config["skill_requires"]) <= operations:
        raise ValueError("补充技能引用了未开放的操作")
    supplement = (folder / "SKILL.md").read_text(encoding="utf-8").strip()
    if not supplement:
        raise ValueError("补充技能为空")
    skill = f"{robot_skill().strip()}\n\n{supplement}"
    return Profile(folder.name, arms, frozenset(operations), skill, tuple(groups), checks)


def program_tool(description):
    return dict(
        name="robot",
        type="function",
        description=description,
        inputSchema=dict(
            type="object",
            properties={"goal": {"type": "string"}, "program": {"type": "string"}},
            required=["goal", "program"],
            additionalProperties=False,
        ),
    )
