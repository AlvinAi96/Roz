"""原版 LIBERO-PRO 适配器。使用发布的初态与原生评分，配置仅在进程内临时生效。"""

import copy
import importlib
import importlib.util
import io
import math
import os
import pickle
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

from roz.contracts import Check, Verdict
from roz.envs.robosuite import RobosuiteManipulation
from roz.memory.library import file_hash
from roz.records.store import atomic_json, digest

TASK = "libero_object/pick_up_the_tomato_sauce_and_place_it_in_the_basket"
_lease = None
_configuration_lock = threading.Lock()


def package_root():
    spec = importlib.util.find_spec("libero")
    if spec is None or spec.origin is None:
        raise ValueError(
            "LIBERO-PRO with canonical assets is required; see docs/guides/backends.md"
        )
    return Path(spec.origin).resolve().parent


def benchmark_revision(root):
    """源码安装时读取实际版本。没有 Git 元数据时保留未知，资产仍单独核对。"""
    try:
        # 只查基准仓库，避免误报外层项目的版本。
        repo = root.parents[1]
        if not (repo / ".git").exists():
            return None
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            text=True,
            timeout=3,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def environment_class():
    global _lease
    with _configuration_lock:
        root = package_root()
        if _lease is None:
            if "libero" in sys.modules:
                raise ValueError(
                    "LIBERO was already imported with another configuration; start a fresh Roz host process"
                )
            for name in ("assets", "bddl_files", "init_files"):
                if not (root / name).is_dir():
                    raise ValueError("installed LIBERO package lacks " + name)
            _lease = tempfile.TemporaryDirectory(prefix="roz-libero-config-")
            config = Path(_lease.name)
            (config / "datasets").mkdir()
            atomic_json(
                config / "config.yaml",
                {
                    "benchmark_root": str(root),
                    "assets": str(root / "assets"),
                    "bddl_files": str(root / "bddl_files"),
                    "init_states": str(root / "init_files"),
                    "datasets": str(config / "datasets"),
                },
            )
            previous = os.environ.get("LIBERO_CONFIG_PATH")
            os.environ["LIBERO_CONFIG_PATH"] = str(config)
            try:
                module = importlib.import_module("libero.envs")
            except BaseException:
                _lease.cleanup()
                _lease = None
                raise
            finally:
                if previous is None:
                    os.environ.pop("LIBERO_CONFIG_PATH", None)
                else:
                    os.environ["LIBERO_CONFIG_PATH"] = previous
            return module.OffScreenRenderEnv
        return importlib.import_module("libero.envs").OffScreenRenderEnv


def canonical_state(path, index, np):
    """只加载上游初态中的单个数值数组，拒绝任意类与外部张量。"""

    def latin1(value, encoding="latin1", errors="strict"):
        if encoding != "latin1" or errors != "strict" or not isinstance(value, str):
            raise ValueError("unsupported canonical byte encoding")
        return value.encode("latin1")

    allowed = {
        ("numpy.core.multiarray", "_reconstruct"): lambda: np.core.multiarray._reconstruct,
        ("numpy", "ndarray"): lambda: np.ndarray,
        ("numpy", "dtype"): lambda: np.dtype,
        ("_codecs", "encode"): lambda: latin1,
    }

    class NumericInitialState(pickle.Unpickler):
        def find_class(self, module, name):
            if (module, name) not in allowed:
                raise ValueError(
                    "unsupported canonical initial-state global: " + module + "." + name
                )
            return allowed[module, name]()

        def persistent_load(self, pid):
            raise ValueError("tensor storage is not supported by this numeric initial-state loader")

    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < 50:
        raise ValueError("canonical initial-state index must be in 0..49")
    with zipfile.ZipFile(path) as archive:
        entries = [item for item in archive.infolist() if item.filename.endswith("/data.pkl")]
        if len(entries) != 1 or entries[0].file_size > 4 * 1024 * 1024:
            raise ValueError("unsupported canonical numeric initial-state archive")
        states = NumericInitialState(io.BytesIO(archive.read(entries[0]))).load()
    if (
        not isinstance(states, np.ndarray)
        or states.dtype.kind not in "fiu"
        or states.ndim != 2
        or states.shape[0] != 50
        or not np.isfinite(states).all()
    ):
        raise ValueError("expected 50 finite canonical numeric initial states")
    return states[index].astype(float, copy=True)


class LiberoManipulation(RobosuiteManipulation):
    name = "libero-tomato"
    controller_name = "OSC_POSE"

    def __init__(self, seed, horizon, *, name="libero-tomato"):
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 50:
            raise ValueError(
                "LIBERO seed is a canonical initial-state index in 0..49; no modulo aliases"
            )
        from roz.envs.registry import libero_profile

        profile = libero_profile(name)
        if profile is None:
            raise ValueError("unknown LIBERO task profile")
        self.name = name
        task = profile["task"]
        self.controller_name = profile["controller"]
        os.environ.setdefault("MUJOCO_GL", "egl")
        import mujoco
        import numpy as np

        self.np, self.mj = np, mujoco
        self.horizon = horizon
        self.task_name = "LIBERO-PRO/" + task
        root = package_root()
        bddl = root / "bddl_files" / (task + ".bddl")
        initial_states = root / "init_files" / (task + ".pruned_init")
        state = canonical_state(initial_states, seed, np)
        factory = environment_class()
        np.random.seed(seed)
        self.wrapper = factory(
            bddl_file_name=str(bddl),
            robots=["Panda"],
            controller=self.controller_name,
            gripper_types="PandaGripper",
            initialization_noise=None,
            use_camera_obs=False,
            camera_names=["agentview", "robot0_eye_in_hand"],
            camera_heights=256,
            camera_widths=256,
            camera_depths=True,
            horizon=horizon,
            control_freq=20,
        )
        self.env = self.wrapper.env
        try:
            # 绕开上游无限重试的 reset 封装，将初始化失败交给宿主记录。
            self.env.reset()
            if state.shape != self.wrapper.get_sim_state().shape:
                raise ValueError(
                    "canonical state dimension disagrees with this installed simulator/task"
                )
            self.raw = self.wrapper.set_init_state(state)
            controller = self.env.robots[0].controller
            controller.update(force=True)
            controller.reset_goal()
            self.robot_name = type(self.env.robots[0].robot_model).__name__
            self.home_joints = self.env.sim.data.qpos[
                self.env.robots[0]._ref_joint_pos_indexes
            ].copy()
            self.manipulation_objects = {
                name: (obj, self.env.obj_body_id[name])
                for name, obj in self.env.objects_dict.items()
            }
            self.initial_heights = {
                name: float(self.env.sim.data.body_xpos[body][2])
                for name, (_, body) in self.manipulation_objects.items()
            }
            self.grasp_prior = {
                "gripper": "PandaGripper",
                "robot": self.robot_name,
                "closing_axis": "grip site local X",
                "symmetric_fingers": True,
                "maximum_opening_m": 0.08,
                "assumed_top_insertion_m": 0.015,
                "approach_offset_m": 0.12,
                "scope": "box-like horizontal-top proposals only; not general LIBERO object recognition or geometry",
            }
            self.scenario_info = {
                "suite": "LIBERO-PRO",
                "controller": self.controller_name,
                "revision": benchmark_revision(root),
                "benchmark": task.split("/")[0],
                "task_id": profile.get("task_id"),
                "device": {
                    key: os.getenv(key)
                    for key in ("MUJOCO_GL", "MUJOCO_EGL_DEVICE_ID", "CUDA_VISIBLE_DEVICES")
                },
                "task": task,
                "initial_state_index": seed,
                "initialization": "canonical pruned initial state; subsequent control/settling actions are charged",
                "bddl_sha256": file_hash(bddl),
                "init_file_sha256": file_hash(initial_states),
                "selected_state_sha256": digest(state.tolist()),
                "goal_predicates": copy.deepcopy(self.env.parsed_problem["goal_state"]),
                "configuration": "owned temporary package paths; user configuration unchanged",
            }
            if self.env._check_success():
                raise ValueError(
                    "canonical initial state already satisfies task; refuse a trivial success case"
                )
        except BaseException:
            self.wrapper.close()
            raise

    def observe(self):
        result = super().observe()
        result["task"] = self.wrapper.language_instruction
        if not self._include_scene:
            return result
        result["benchmark"] = copy.deepcopy(self.scenario_info)
        for obj in result["objects"].values():
            obj.pop("color", None)
        regions = {}
        for name in self.env.object_sites_dict:
            site = self.env.sim.model.site_name2id(name)
            regions[name] = {
                "position": self.env.sim.data.site_xpos[site].tolist(),
                "rotation_world": self.env.sim.data.site_xmat[site].reshape(3, 3).tolist(),
                "half_extents": self.env.sim.model.site_size[site].tolist(),
                "source": "privileged native task site; not visual measurement",
            }
        result["regions"] = regions
        return result

    def check(self, predicate):
        if predicate.get("kind") == "object_in_region":
            name, region = predicate.get("object"), predicate.get("region")
            states = self.env.object_states_dict
            if name not in self.manipulation_objects or region not in self.env.object_sites_dict:
                return Check(Verdict.UNKNOWN, "known object and task region required")
            ok = bool(states[region].check_contain(states[name]))
            return Check(
                Verdict.PASS if ok else Verdict.FAIL,
                "native benchmark region predicate",
                {"object": name, "region": region, "observation": self.observe()},
            )
        if predicate.get("kind") == "object_lifted":
            name = predicate.get("object")
            if name not in self.manipulation_objects:
                return Check(Verdict.UNKNOWN, "known explicit object required")
            margin = float(predicate.get("margin", 0.08))
            if not math.isfinite(margin) or margin <= 0:
                raise ValueError("margin must be finite and positive")
            body = self.manipulation_objects[name][1]
            ok = float(self.env.sim.data.body_xpos[body][2]) > self.initial_heights[name] + margin
            return Check(
                Verdict.PASS if ok else Verdict.FAIL,
                "native root height relative to canonical initial root",
                {
                    "initial_root_z": self.initial_heights[name],
                    "margin": margin,
                    "observation": self.observe(),
                },
            )
        return super().check(predicate)

    def vla_osc_config(self):
        """对应同版本 LIBERO 原生末端控制器，供关节模式转换。"""
        from robosuite.controllers import load_controller_config

        config = load_controller_config(default_controller="OSC_POSE")
        if not config["control_delta"] or config["position_limits"] or config["orientation_limits"]:
            raise ValueError("当前 OSC 配置超出增量转换约定")
        return {key: config[key] for key in ("input_min", "input_max", "output_min", "output_max")}

    def snapshot(self):
        return {**super().snapshot(), "scenario_sha256": digest(self.scenario_info)}

    def restore(self, state):
        if state.get("scenario_sha256") != digest(self.scenario_info):
            raise ValueError("checkpoint belongs to another benchmark task/initial state")
        super().restore(state)
        self.env._post_process()

    def close(self):
        self.wrapper.close()


class LiberoTomato(LiberoManipulation):
    """Compatibility name for the previously released single-task adapter."""
