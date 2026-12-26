"""一次任务的生命周期、工具串行化和唯一的动作入口。"""

import copy
import os
import signal
import threading
import time
from dataclasses import asdict

from roz.agent.context import build_context
from roz.contracts import Check, Limits, Verdict, finite_vector
from roz.envs.base import Backend
from roz.envs.registry import segment_interface
from roz.memory.task import TaskMemory
from roz.records.store import Records
from roz.runtime.budget import Budget, BudgetExceeded
from roz.runtime.checkpoint import Checkpoints
from roz.runtime.segments.robot_api import InvalidArguments, dispatch
from roz.tools.verification.common.checks import evaluate


class Runtime:
    def __init__(
        self,
        root,
        backend: Backend,
        limits=None,
        phase="development",
        instruction=None,
        started=None,
        experience_path=None,
        learned_paths=None,
        access=None,
        sensor_noise=None,
        segmenter=None,
        pyroki_socket=None,
        vla_socket=None,
        vla_seed=0,
        skill_library=None,
        frozen_skills=None,
        failure_checkpoints=False,
    ):
        from roz.checks.common.access import AccessConflict
        from roz.runtime.access import AccessPolicy

        self.access = access or AccessPolicy()
        if frozen_skills is not None and (
            not skill_library
            or phase != "evaluation"
            or self.access.privileged
            or self.access.trusted_code
        ):
            raise AccessConflict("冻结技能清单需用于非特权的评测会话")
        if skill_library and (
            not self.access.task_prior or (phase == "evaluation" and not frozen_skills)
        ):
            raise AccessConflict("读取技能库需启用任务先验，评测会话还须提供冻结清单")
        self.records = Records(root)
        if phase not in ("development", "evaluation"):
            raise ValueError("phase must be development or evaluation")
        self.backend = backend
        self.interface = segment_interface(backend)
        configure = getattr(backend, "set_observation_access", None)
        if callable(configure):
            if phase == "evaluation" and (self.access.privileged or self.access.task_prior):
                raise AccessConflict("正式评测禁止特权信息和任务先验")
            configure(self.access.privileged)
        self.limits = limits or Limits()
        self.usage = Budget(self.limits, time.monotonic() if started is None else started)
        self.checkpoints = Checkpoints(self)
        from roz.runtime.segments.failure_checkpoint import FailureCheckpoints

        self.failure_checkpoints = FailureCheckpoints(self, failure_checkpoints)
        self.shutdown_requested = threading.Event()
        self.active_process = None
        self.finished = False
        self.sealed = False
        self.branch = "main"
        self.scene_revision = 0
        self.sim_step = 0
        from roz.tools.perception.common.sensing import Sensing

        self.sensing = Sensing(self, sensor_noise)
        from roz.tools.perception.common.measurement import Measurements

        self.measurements = Measurements(self, segmenter)
        from roz.tools.planning.single.motion import Motion

        self.motion = Motion(self)
        from roz.tools.planning.single.control import SensorMotion

        self.sensor_motion = SensorMotion(self, pyroki_socket)
        self.vla_socket = vla_socket
        self.vla_seed = vla_seed
        self.task_memory = TaskMemory()
        self.active = None
        self.segment_no = None
        self.task = Check(Verdict.NOT_CHECKED, "task not yet checked")
        self.last_observation = None
        self.healthy = True
        self.cancelled = threading.Event()
        self.tool_lock = threading.RLock()
        self.command_lock = threading.Lock()
        self.segment_token = None
        self.visual_execution = False
        self.call = threading.local()
        self.session_path = None
        self.meta = {
            "schema": 2,
            "run_id": self.records.root.name,
            "backend": backend.name,
            "instruction": instruction or backend.observe()["task"],
            "phase": phase,
            "limits": asdict(self.limits),
            "created": time.time(),
            "failure_checkpoints": failure_checkpoints,
        }
        self.meta["information_access"] = self.access.json()
        declared = self.access.observation(backend.observe(), self.meta["instruction"])
        self.meta["robot_spec"] = {
            key: str(declared[key])
            for key in ("robot", "controller", "gripper_model", "action_dim")
            if declared.get(key) is not None
        }
        (self.records.root / "private").mkdir(exist_ok=True)
        self.meta["depth_noise"] = self.sensing.randomness.profile.public()
        self.records.artifact(
            "private/sensor-profile.json", self.sensing.randomness.private_profile()
        )
        scenario = copy.deepcopy(getattr(backend, "scenario_info", None))
        if self.access.privileged:
            self.meta["scenario"] = scenario
        elif scenario is not None:
            self.records.artifact("private/scenario.json", scenario)
        from roz.records.accounting import Accounting

        self.accounting = Accounting(self)
        from roz.memory.retrieval import ExperienceSession
        from roz.runtime.access import DisabledExperience

        self.experiences = (
            ExperienceSession(self, experience_path, skill_library, frozen_skills)
            if self.access.task_prior
            else DisabledExperience(self)
        )
        from roz.tools.action.single.learned import LearnedPolicies

        self.learning = LearnedPolicies(self, learned_paths or ())
        self.records.artifact("run.json", self.meta)
        self.event("run_started", config=self.meta)
        self.persist()

    def event(self, kind, **data):
        branch = data.pop("branch", self.branch)
        # 组合脚本有自己的调用线程，外层命令与子请求不能相互覆盖编号。
        if getattr(self.call, "call_id", None):
            data.setdefault("call_id", self.call.call_id)
        data.setdefault("env_step", self.sim_step)
        data.setdefault("segment_no", self.segment_no)
        return self.records.event(kind, branch, segment=self.active, **data)

    @property
    def actions(self):
        return self.usage.actions

    @property
    def programs(self):
        return self.usage.programs

    @property
    def actions_confirmed(self):
        return self.usage.actions_confirmed

    def budget(self):
        return self.usage.snapshot()

    def guard(self, steps=0, reserve=True):
        if self.sealed:
            raise BudgetExceeded("episode has been sealed for terminal grading")
        if self.shutdown_requested.is_set():
            raise BudgetExceeded("host is stopping")
        if self.cancelled.is_set():
            raise BudgetExceeded("execution cancelled")
        if not self.healthy:
            raise RuntimeError("backend state uncertain; restore a verified checkpoint")
        self.usage.require(steps, reserve)

    def persist(self):
        self.records.artifact(
            "state.json",
            {
                "branch": self.branch,
                "budget": self.budget(),
                "task": self.task.json(),
                "plan": self.plan,
                "memory": self.memory,
                "healthy": self.healthy,
                "active": self.active,
                "scene_revision": self.scene_revision,
            },
        )
        self.progress()

    def progress(self):
        self.records.artifact(
            "progress.json",
            {
                "budget": self.budget(),
                "branch": self.branch,
                "scene_revision": self.scene_revision,
                "task": self.task.json(),
                "healthy": self.healthy,
            },
        )

    def request_stop(self):
        self.shutdown_requested.set()
        self.request_cancel("host shutdown")

    def request_cancel(self, reason="operator requested action stop"):
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 1000:
            raise ValueError("stop reason must contain 1..1000 characters")
        if self.active is not None:
            self.cancelled.set()
        # 立即撤销排队请求。运行中的原生调用只能在下一步前协作停止。
        self.segment_token = None
        process = self.active_process
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        event = self.event(
            "action_stop_requested",
            reason=reason,
            process_active=process is not None,
            guarantee="queued requests revoked; cooperative between native steps; no native-call preemption",
        )
        return {
            "status": "PASS",
            "meaning": "stop request accepted, not physical standstill verified",
            "evidence_event": event["id"],
            "program_active": process is not None,
        }

    def finish(self, execution_status="completed"):
        with self.tool_lock:
            if self.finished:
                return
            self.finished = True
            self.shutdown_requested.set()
            self.failure_checkpoints.close()
            self.event(
                "run_finished",
                execution_status=execution_status,
                task=self.task.json(),
                budget=self.budget(),
                wall_s=time.monotonic() - self.usage.started,
                model=self.accounting.summary(),
            )
            self.persist()

    def observe(self, camera=None):
        """在同一把锁下读取本体状态和图像。无相机的轻量环境只提供状态与预览。"""
        with self.tool_lock:
            obs = self.access.observation(self.backend.observe(), self.meta["instruction"])
            self.sim_step = obs.get("steps", self.sim_step)
            metadata = {
                "branch": self.branch,
                "env_step": self.sim_step,
                "scene_revision": self.scene_revision,
            }
            if callable(getattr(self.backend, "capture_rgbd", None)):
                capture = self.sensing.capture("agentview" if camera is None else camera)
                if capture["status"] != "PASS":
                    raise RuntimeError("未取得当前相机画面")
                metadata.update(
                    {
                        key: capture[key]
                        for key in (
                            "obs_id",
                            "camera",
                            "artifacts",
                            "calibration",
                            "sensor_profile",
                        )
                    }
                )
                frame = capture["artifacts"]["rgb"]
                # 手眼相机和外部相机必须使用各自拍摄时的标定。
                obs["camera_calibration"] = capture["calibration"]
            else:
                if camera is not None:
                    raise ValueError("当前环境不提供该相机")
                frame = self.records.frame(self.backend)
            event = self.event("observation", observation=obs, frame=frame, **metadata)
            self.last_observation = {
                "event": event["id"],
                "frame": frame,
                "scene_revision": self.scene_revision,
                "branch": self.branch,
                "obs_id": metadata.get("obs_id"),
            }
            return {
                **metadata,
                "observation": obs,
                "frame": frame,
                "evidence_event": event["id"],
                "budget": self.budget(),
            }

    def context(self):
        return build_context(self)

    def check(self, predicate, level="subtask", *, submission_id=None, timing=None):
        if level not in ("subtask", "task"):
            raise ValueError("check level must be subtask or task")
        if level == "task" and predicate != {"kind": "task_success"}:
            raise ValueError("final task check must use the backend's task_success predicate")
        with self.tool_lock:
            if self.healthy:
                check = evaluate(self, predicate)
            else:
                check = Check(Verdict.UNKNOWN, "backend state uncertain")
            if level == "task":
                self.task = check
            reference = (
                {"submission_id": submission_id, "timing": timing}
                if submission_id is not None
                else {}
            )
            event = self.event(
                "check", level=level, predicate=predicate, check=check.json(), **reference
            )
            self.persist()
            return {**check.json(), "evidence_event": event["id"]}

    @property
    def memory(self):
        return self.task_memory.entries

    @property
    def plan(self):
        return self.task_memory.plan

    def set_plan(self, stages):
        self.task_memory.set_plan(stages)
        self.event("plan_updated", plan=self.plan)
        self.persist()
        return self.plan

    def remember(self, key, value, evidence_event=None):
        fact = self.task_memory.remember(
            key,
            value,
            evidence_event,
            sequence=self.records.sequence,
            branch=self.branch,
            revision=self.scene_revision,
        )
        self.persist()
        return fact

    def step(self, action, repeat=1, purpose="task"):
        if purpose not in ("task", "home"):
            raise ValueError("purpose must be task or home")
        # 只有宿主回位工具可使用保留步数。
        if purpose == "home":
            raise ValueError("use go_home; raw actions cannot spend protected reserve")
        return self._step(action, repeat)

    def _step(self, action, repeat=1, use_reserve=False):
        if isinstance(repeat, bool) or not isinstance(repeat, int) or not 1 <= repeat <= 1000:
            raise ValueError("repeat must be an integer in 1..1000")
        with self.tool_lock:
            self.guard(repeat, reserve=not use_reserve)
            action = finite_vector(action, self.backend.observe()["action_dim"])
            started = time.monotonic()
            self.task = Check(Verdict.NOT_CHECKED, "motion invalidated previous task check")
            self.memory["facts"] = {}  # 运动后需要重新测量
            actual = 0
            try:
                for _ in range(repeat):
                    self.guard()
                    self.usage.debit_action(use_reserve=use_reserve)
                    self.scene_revision += 1
                    actual += 1
                    self.progress()
                    observation = self.access.observation(
                        self.backend.step(action), self.meta["instruction"]
                    )
                    self.usage.confirm_action()
                    self.sim_step = observation.get("steps", self.sim_step + 1)
                    self.progress()
            except Exception as error:
                if not isinstance(error, BudgetExceeded):
                    self.healthy = False
                self.event(
                    "action_error",
                    action=action,
                    actual_steps=actual,
                    error=str(error) if self.access.privileged else type(error).__name__,
                )
                if self.access.privileged or isinstance(error, BudgetExceeded):
                    raise
                raise RuntimeError("backend action failed; state uncertain") from None
            finally:
                self.persist()
            event = self.event(
                "action",
                action=action,
                actual_steps=actual,
                duration_s=time.monotonic() - started,
                observation=observation,
                budget=self.budget(),
            )
            return {
                "observation": observation,
                "actual_steps": actual,
                "budget": self.budget(),
                "evidence_event": event["id"],
            }

    def seal_grade(self):
        """封存后禁止再次操作。原生终局评分仅写入私有文件。"""
        with self.tool_lock:
            if self.active is not None:
                raise ValueError("cannot grade an active program")
            if self.sealed:
                return {"sealed": True}
            self.sealed = True
            try:
                grade = (
                    self.backend.check({"kind": "task_success"})
                    if self.healthy
                    else Check(
                        Verdict.UNKNOWN, "backend state uncertain; native success is not accepted"
                    )
                ).json()
            except Exception:
                grade = Check(Verdict.UNKNOWN, "native terminal grader failed").json()
            self.records.artifact(
                "private/terminal-grade.json",
                {"check": grade, "budget": self.budget(), "sealed": True},
            )
            self.event("episode_sealed", budget=self.budget())
            self.persist()
            return {"sealed": True}

    def tool(self, name, arguments):
        started = time.monotonic()
        with self.tool_lock:
            self.guard()
            from roz.records.accounting import redact

            self.event(
                "tool_started",
                tool=name,
                arguments=redact(arguments) if name == "record_model_call" else arguments,
            )
            try:
                result = dispatch(self, name, arguments)
                self.event(
                    "tool_finished", tool=name, duration_s=time.monotonic() - started, result=result
                )
                return result
            except Exception as error:
                self.event(
                    "tool_failed",
                    tool=name,
                    duration_s=time.monotonic() - started,
                    error=type(error).__name__,
                    message=str(error)
                    if self.access.privileged
                    else "tool failed; private diagnostics retained",
                )
                # 仅带结构化判据的预算错误允许跨进程传递，其他工具错误继续脱敏。
                if self.access.privileged or (isinstance(error, BudgetExceeded) and error.event):
                    raise
                import traceback

                self.records.artifact(
                    "private/tool-error.json",
                    {"tool": name, "traceback": traceback.format_exc()[-16000:]},
                )
                failure = (
                    InvalidArguments
                    if isinstance(error, (ValueError, TypeError, KeyError))
                    else RuntimeError
                )
                raise failure(
                    "tool "
                    + name
                    + " failed ("
                    + type(error).__name__
                    + "); state/result not established"
                ) from None

    def checkpoint(self, label=None):
        return self.checkpoints.save(label)

    def restore(self, cid, reflection):
        return self.checkpoints.restore(cid, reflection)
