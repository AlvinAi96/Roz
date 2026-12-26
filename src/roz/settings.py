"""四套评测共享的配置入口。源代码和安装包都从同一份 configs 构建。"""

import importlib
import json
from pathlib import Path
import re
import sys

SUITES = ("libero", "robotwin", "robodojo", "behavior")


def _root():
    here = Path(__file__).resolve()
    checkout = here.parents[2]
    if here.parents[1].name == "src" and (checkout / "pyproject.toml").is_file():
        return checkout / "configs"
    # pip --target 将数据放在目标目录，普通安装放在虚拟环境的 share 下。
    for base in (here.parents[1], Path(sys.prefix)):
        folder = base / "share/roz/configs"
        if (folder / "policy.json").is_file():
            return folder
    raise FileNotFoundError("未找到 Roz 配置，请重新安装项目")


ROOT = _root()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"配置字段重复 {key}")
        result[key] = value
    return result


def _invalid(value):
    raise ValueError(f"无效数值 {value}")


def read(path):
    try:
        return json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=_unique, parse_constant=_invalid
        )
    except ValueError as exc:
        raise ValueError(f"{path} 配置错误，{exc}") from exc


def suite_dir(name):
    if name not in SUITES:
        raise ValueError(f"未注册的基准 {name}")
    return ROOT / name


def policy():
    path = ROOT / "policy.json"
    p = read(path)
    if not isinstance(p, dict) or set(p) != {"mode", "model", "model_reasoning_effort"}:
        raise ValueError(f"{path} 需要 mode、model 和 model_reasoning_effort")
    if not isinstance(p["model"], str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]*", p["model"]
    ):
        raise ValueError(f"{path} 模型名无效")
    if p["mode"] not in ("hybrid", "tool_only", "code_only"):
        raise ValueError(f"{path} 策略模式无效")
    if p["model_reasoning_effort"] not in ("minimal", "low", "medium", "high", "xhigh"):
        raise ValueError(f"{path} 推理强度无效")
    return p


def model_config():
    return {k: v for k, v in policy().items() if k != "mode"}


def _keys(obj, names, path):
    if not isinstance(obj, dict) or set(obj) != set(names):
        raise ValueError(f"{path} 只接受以下字段 {', '.join(sorted(names))}")


def run_config(name):
    """执行前检查拼写、类型和预算。任务清单与工具授权单独校验。"""
    path = suite_dir(name) / "run.json"
    cfg = read(path)
    return validate_run(name, cfg)


def validate_run(name, cfg):
    path = suite_dir(name) / "run.json"
    spec = importlib.import_module(f"roz.benchmarks.{name}.spec")
    _keys(cfg, spec.FIELDS | {"limits"}, path)
    limits = cfg["limits"]
    _keys(limits, spec.LIMITS, path)
    for key, value in limits.items():
        if type(value) is not int or value < (0 if key == "reserve" else 1):
            raise ValueError(f"{path} limits.{key} 无效")
    if limits.get("host_seconds", float("inf")) <= limits["seconds"]:
        raise ValueError(f"{path} 宿主时限必须长于模型时限")
    spec.validate(cfg, path)
    return cfg
