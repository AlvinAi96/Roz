"""单环境评测桥。运行目录由宿主设置，不透传给策略。"""
import os
from pathlib import Path

import numpy as np

CAMERAS = ("cam_head", "cam_left_wrist", "cam_right_wrist")
FIELDS = {f"{arm}_ee_{key}": size for arm in ("left", "right")
          for key, size in (("pose", 7), ("joint_state", 1))}


def vector(value, size):
    """拒绝形状错误或非有限值，分离宿主内存。"""
    arr = np.asarray(value)
    if arr.shape != (size,) or arr.dtype.kind not in "iuf" or not np.isfinite(arr).all():
        raise ValueError("末端数据异常")
    return arr.copy()


def public_observation(raw):
    """仅交付三路 RGB 和左右臂的末端位姿、夹爪开合量。"""
    frames = {}
    for camera in CAMERAS:
        rgb = np.asarray(raw["vision"][camera]["color"])
        if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[-1] != 3 or not rgb.size:
            raise ValueError("RGB 数据异常")
        frames[camera] = {"color": rgb.copy()}
    state = {k: vector(raw["state"][k], n) for k, n in FIELDS.items()}
    return {"vision": frames, "state": state}


def claim_episode(directory):
    """每题使用固定目录，进程重启、异常或中断均不释放标记。"""
    with (Path(directory) / "episode.started").open("x") as stream:
        stream.write("started\n")


def verify_capture(settings):
    """检查实际渲染路径，不能只检查宿主启动参数。"""
    required = {
        "/UJITSO/enabled": False,
        "/rtx-transient/hydra/geometrystreaming/active": False,
        "/rtx/hydra/materialSyncLoads": True,
        "/rtx/materialDb/syncLoads": True,
        "/omni.kit.plugin/syncUsdLoads": True,
        "/app/renderer/waitIdle": True,
        "/app/hydraEngine/waitIdle": True,
    }
    for key, expected in required.items():
        if settings.get(key) is not expected:
            raise RuntimeError(f"渲染配置异常 {key}，期望 {expected}")
