"""将任务 YAML 解析成宿主启动参数，在仿真子进程启动前确定渲染设备。"""

import uuid
from argparse import Namespace
from dataclasses import asdict
from pathlib import Path

from roz.contracts import Limits
from roz.envs import BACKENDS
from roz.envs.registry import libero_profile


def mapping(value, keys, where):
    """拒绝未知配置项，避免拼写错误悄悄落入默认配置。"""
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ValueError(f"{where} 需要键值配置")
    unknown = set(value) - set(keys)
    if unknown:
        raise ValueError(f"{where} 含未知字段 {sorted(unknown)}")
    return value


def load_yaml(path):
    """安全解析单份配置，重名键和非字符串键都报错。"""
    import yaml

    class ConfigLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            result = super().construct_mapping(node, deep=deep)
            if len(result) != len(node.value) or any(type(k) is not str for k in result):
                raise ValueError("配置字段必须为唯一的字符串")
            return result

    try:
        return yaml.load(Path(path).read_text(encoding="utf-8"), Loader=ConfigLoader)
    except yaml.YAMLError as error:
        raise ValueError(f"配置文件格式错误 {path}") from error


def render_environment(options):
    """只向新进程传递设备选择，避免修改调用者的 CUDA 配置。"""
    config = mapping(options, {"backend", "gpu", "egl_vendor"}, "render")
    backend = config.get("backend", "osmesa")
    if backend not in ("osmesa", "egl"):
        raise ValueError("render.backend 只允许 egl 或 osmesa")
    if backend == "osmesa":
        if set(config) - {"backend"}:
            raise ValueError("osmesa 使用 CPU，不接受显卡或 EGL 参数")
        return {"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa", "CUDA_VISIBLE_DEVICES": ""}
    gpu = config.get("gpu", 0)
    if type(gpu) is not int or gpu < 0:
        raise ValueError("render.gpu 需要非负整数")
    env = {
        "MUJOCO_GL": "egl",
        "PYOPENGL_PLATFORM": "egl",
        "CUDA_VISIBLE_DEVICES": str(gpu),
        "MUJOCO_EGL_DEVICE_ID": str(gpu),
    }
    if "egl_vendor" in config:
        path = config["egl_vendor"]
        if not isinstance(path, str) or not Path(path).is_absolute():
            raise ValueError("egl_vendor 需要驱动描述文件的绝对路径")
        env["__EGL_VENDOR_LIBRARY_FILENAMES"] = str(Path(path).resolve())
    return env


def task_options(path, run=None):
    """生成可序列化的启动参数。默认手动操作，只有显式选择 codex 才调用模型。"""
    raw = mapping(
        load_yaml(path),
        {
            "backend",
            "seed",
            "agent",
            "limits",
            "render",
            "sensors",
            "instruction",
            "sam3_socket",
            "pyroki_socket",
            "vla_socket",
            "vla_seed",
            "task_prior",
            "skill_library",
        },
        "任务",
    )
    backend = raw.get("backend")
    if backend not in BACKENDS and libero_profile(backend) is None:
        raise ValueError("backend 必须是 roz backends 中登记的环境")
    seed = raw.get("seed", 0)
    if type(seed) is not int or seed < 0 or (backend.startswith("libero-") and seed >= 50):
        raise ValueError("初态编号无效，LIBERO 的范围为 0 到 49")
    agent = raw.get("agent", "manual")
    sensors = raw.get("sensors", "rgbd")
    if agent not in ("manual", "codex") or sensors not in ("rgb", "rgbd"):
        raise ValueError("agent 可选 manual 或 codex，sensors 可选 rgb 或 rgbd")
    if "instruction" in raw and (
        not isinstance(raw["instruction"], str) or not raw["instruction"].strip()
    ):
        raise ValueError("instruction 需要非空任务描述")
    limits = mapping(raw.get("limits", {}), asdict(Limits()), "limits")
    if type(limits.get("seconds", 1)) not in (int, float):
        raise ValueError("limits.seconds 必须是数值")
    for key in ("sam3_socket", "pyroki_socket", "vla_socket"):
        endpoint = raw.get(key)
        if endpoint is not None and (
            not isinstance(endpoint, str) or not Path(endpoint).is_absolute()
        ):
            raise ValueError(f"{key} 需要绝对路径")
    vla_seed = raw.get("vla_seed", 0)
    if type(vla_seed) is not int or not 0 <= vla_seed < 2**32:
        raise ValueError("vla_seed 需要 0 到 2³²−1 的整数")
    prior = raw.get("task_prior", False)
    if type(prior) is not bool:
        raise ValueError("task_prior 需要布尔值")
    library = raw.get("skill_library")
    if library is not None and (
        not prior or not isinstance(library, str) or not Path(library).is_absolute()
    ):
        raise ValueError("skill_library 需要绝对路径和明确的 task_prior 配置")
    return Namespace(
        task_prior=prior,
        skill_library=library,
        vla_socket=raw.get("vla_socket"),
        vla_seed=vla_seed,
        sam3_socket=raw.get("sam3_socket"),
        pyroki_socket=raw.get("pyroki_socket"),
        operation="run",
        run=str(run or Path("runs") / f"{backend}-{uuid.uuid4().hex[:12]}"),
        backend=backend,
        seed=seed,
        agent=agent,
        sensors=sensors,
        phase="development",
        instruction=raw.get("instruction"),
        render_env=render_environment(raw.get("render", {})),
        port=0,
        experience_store=None,
        **asdict(Limits(**limits)),
    )
