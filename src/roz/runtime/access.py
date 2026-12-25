"""会话的信息访问边界。宿主保管原生评分、检查点和未授权的环境信息。"""

import copy
import math
from dataclasses import asdict, dataclass

from roz.checks.common.access import AccessConflict
from roz.contracts import Check, Verdict, finite_vector


@dataclass(frozen=True)
class AccessPolicy:
    privileged: bool = False
    task_prior: bool = False
    sensors: str = "rgbd"
    trusted_code: bool = False

    def __post_init__(self):
        if type(self.privileged) is not bool or type(self.task_prior) is not bool:
            raise ValueError("information switches must be boolean")
        if self.sensors not in ("rgb", "rgbd"):
            raise ValueError("sensors must be rgb or rgbd")
        if (
            type(self.trusted_code) is not bool
            or self.trusted_code
            and not (self.privileged and self.task_prior)
        ):
            raise AccessConflict(
                "trusted legacy Python requires both privileged=true and task_prior=true"
            )

    def json(self):
        return {
            **asdict(self),
            "scope": (
                "task-specific experience explicitly enabled"
                if self.task_prior
                else "no injected task-specific solutions; foundation-model knowledge remains"
            ),
        }

    def backend_label(self, name):
        """任务编号和环境别名由宿主记账。受限策略只需要知道环境类型。"""
        if self.privileged or self.task_prior:
            return name
        if name.startswith("libero-"):
            return "libero"
        if name.startswith("robosuite-"):
            return "robosuite"
        return name

    def observation(self, native, instruction):
        if self.privileged:
            return copy.deepcopy(native)
        # Do not forward arbitrary nested metadata, even if a future adapter adds it.
        allowed = (
            "eef",
            "eef_quaternion_wxyz",
            "joints",
            "gripper_qpos",
            "robot",
            "gripper_model",
            "frame",
            "units",
            "steps",
            "action_dim",
            "action_bounds",
            "horizon",
            "camera",
            "cameras",
            "camera_calibration",
            "controller",
            "action_semantics",
            "control_spec",
        )
        result = {key: copy.deepcopy(native[key]) for key in allowed if key in native}
        if "camera_calibration" in result:
            calibration = result["camera_calibration"]
            result["camera_calibration"] = {
                key: copy.deepcopy(calibration[key])
                for key in (
                    "width",
                    "height",
                    "intrinsics",
                    "T_base_from_camera",
                    "world_position",
                    "world_rotation",
                    "camera_convention",
                    "image_origin",
                    "convention",
                )
                if key in calibration
            }
        if "control_spec" in result:
            control = result["control_spec"]
            result["control_spec"] = {
                key: copy.deepcopy(control[key])
                for key in (
                    "input_min",
                    "input_max",
                    "output_min",
                    "output_max",
                    "control_frequency_hz",
                    "output_units",
                    "gripper_action",
                )
                if key in control
            }
        result.update(
            task=instruction,
            measurement="declared robot proprioception / FK; no object ground truth",
            information_access=self.json(),
        )
        return result

    def check(self, native, predicate, instruction):
        if self.privileged:
            return native.check(predicate)
        kind = predicate.get("kind")
        observation = self.observation(native.observe(), instruction)
        if kind == "eef_at":
            target = finite_vector(predicate["position"], 3)
            tolerance = predicate.get("tolerance", 0.02)
            if (
                isinstance(tolerance, bool)
                or not isinstance(tolerance, (int, float))
                or not math.isfinite(tolerance)
                or tolerance <= 0
            ):
                raise ValueError("tolerance must be finite and positive")
            if "eef" not in observation:
                return Check(Verdict.UNKNOWN, "end-effector proprioception unavailable")
            error = math.dist(observation["eef"], target)
            return Check(
                Verdict.PASS if error <= tolerance else Verdict.FAIL,
                "FK end-effector tolerance",
                {"position": observation["eef"], "error_m": error, "tolerance_m": tolerance},
            )
        return Check(
            Verdict.UNKNOWN, "predicate requires a sensor estimator or sealed terminal grading"
        )


class DisabledExperience:
    """Does not even open the cross-episode database in the default condition."""

    def __init__(self, runtime):
        runtime.meta["experience"] = {"mode": "disabled", "reason": "task_prior=false"}

    def search(self, **_kwargs):
        return {"matches": [], "rejected": [], "mode": "disabled", "reason": "task_prior=false"}

    def save(self, **_kwargs):
        raise ValueError("cross-episode experience requires task_prior=true")


def public_artifact(relative, access):
    """The artifact surface is a separate information boundary from observations."""
    if any(part in ("", ".", "..") for part in relative.split("/")):
        return False
    # 仅允许下列子目录。禁止仅按 artifacts 前缀放行。
    if relative.startswith("artifacts/"):
        relative = relative.removeprefix("artifacts/")
        if "/" not in relative:
            return False
    if not access.get("privileged", False):
        return relative.split("/")[0] in (
            "frames",
            "segments",
            "sensing",
            "planning",
            "model_calls",
        ) or relative in ("run.json", "state.json", "events.jsonl", "progress.json")
    return relative.split("/")[0] in (
        "frames",
        "segments",
        "checkpoints",
        "sensing",
        "planning",
        "experience_reuse",
        "experience_snapshot",
        "model_calls",
        "learned_policies",
    ) or relative in (
        "run.json",
        "state.json",
        "events.jsonl",
        "experience_snapshot.json",
        "progress.json",
        "supervisor.json",
    )
