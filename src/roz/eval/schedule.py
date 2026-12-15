"""冻结渲染设备、并发名额和每个用例的模型服务。"""

from pathlib import Path

from roz.runtime.config import mapping, render_environment


def deployment(spec, cases):
    """默认沿用旧版单进程的渲染环境。显式配置才覆盖进程变量。"""
    devices = spec.get("devices")
    if devices is None:
        return {
            "slots": [{"render_env": {}, "device": None}],
            "assignments": {c["id"]: 0 for c in cases},
        }
    if not isinstance(devices, list) or not devices:
        raise ValueError("devices 需要非空设备列表")
    slots = []
    seen = set()
    for device in devices:
        mapping(
            device,
            {
                "render",
                "concurrency",
                "sam3_socket",
                "pyroki_socket",
                "sam3_model",
                "vla_socket",
                "vla_seed",
            },
            "devices",
        )
        render = device.get("render", {})
        env = render_environment(render)
        index = render.get("gpu", 0) if env["MUJOCO_GL"] == "egl" else None
        if index in seen:
            raise ValueError("同一渲染设备只声明一次，用 concurrency 设置并发")
        seen.add(index)
        count = device.get("concurrency", 1)
        if type(count) is not int or count < 1:
            raise ValueError("单设备并发必须为正整数")
        slot = dict(render_env=env, device=index)
        for key in ("sam3_socket", "pyroki_socket", "vla_socket"):
            if key not in device:
                continue
            address = device[key]
            if not isinstance(address, str) or not Path(address).is_absolute():
                raise ValueError(f"{key} 需要绝对路径")
            slot[key] = address
        if "sam3_socket" in slot or "sam3_model" in device:
            import re

            model = device.get("sam3_model", {})
            mapping(model, {"model", "sha256", "threshold"}, "sam3_model")
            if (
                "sam3_socket" not in slot
                or model.get("model") != "SAM 3"
                or not re.fullmatch("[0-9a-f]{64}", str(model.get("sha256")))
                or type(model.get("threshold")) not in (int, float)
                or not 0 < model["threshold"] < 1
            ):
                raise ValueError("需要同时声明 SAM 3 地址、模型名、权重摘要与阈值")
            slot["sam3_model"] = model
        seed = device.get("vla_seed", 0)
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError("vla_seed 需要 0 到 2³²−1 的整数")
        if "vla_socket" in slot:
            slot["vla_seed"] = seed
        slots.extend([slot] * min(len(cases), count))
    return dict(
        slots=slots, assignments={case["id"]: i % len(slots) for i, case in enumerate(cases)}
    )


def slot_for(plan, case):
    """按冻结映射恢复名额，跳过已封存项不改变其他用例的设备。"""
    deployment = plan.get("deployment")
    if not deployment:
        return 0, {"render_env": {}, "device": None}
    index = deployment["assignments"][case["id"]]
    return index, deployment["slots"][index]
