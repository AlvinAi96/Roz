"""以当前观测检查运动计划及轨迹跟踪，记录实际误差和动作数。"""

import math
import time
import uuid

from roz.contracts import Check, Verdict, finite_vector


class Motion:
    def __init__(self, runtime):
        self.runtime = runtime
        self.plans = {}
        self.last_execution = None

    def _model(self):
        if not self.runtime.access.privileged:
            factory = getattr(self.runtime.backend, "robot_description", None)
            if not callable(factory):
                return None
            from roz.envs.robot_kinematics import RobotKinematics

            return RobotKinematics(factory())
        factory = getattr(self.runtime.backend, "kinematic_model", None)
        return factory() if callable(factory) else None

    def grasps(self, capture_id=None, color="red", measurement_event=None):
        r = self.runtime
        prior = getattr(r.backend, "grasp_prior", None)
        if not isinstance(prior, dict) or prior.get("closing_axis") != "grip site local X":
            return {"status": "UNKNOWN", "reason": "no declared compatible top-pinch gripper prior"}
        if measurement_event is not None:
            if type(measurement_event) is not int or capture_id is not None:
                raise ValueError("use an integer measurement_event or capture_id, not both")
            measured = r.sensing.measurements.get(measurement_event)
            if measured is None:
                return {
                    "status": "UNKNOWN",
                    "reason": "measurement unavailable; acquire a current RGB-D region",
                }
            if (
                measured.get("scene_revision") != r.scene_revision
                or measured.get("branch") != r.branch
            ):
                return {"status": "UNKNOWN", "reason": "measurement stale after motion or restore"}
            capture_id = measured["capture_id"]
        else:
            if capture_id is None:
                raise ValueError("capture_id or measurement_event is required")
            measured = r.sensing.measure(capture_id, color)
        if measured["status"] != "PASS":
            return {
                "status": "UNKNOWN",
                "reason": "a current PASS surface measurement is required",
                "measurement": measured,
            }
        import numpy as np

        points = np.load(r.records.root / measured["artifacts"]["points_world"], allow_pickle=False)
        top = float(np.quantile(points[:, 2], 0.95))
        upper = points[points[:, 2] >= top - 0.004]
        if len(upper) < 16:
            return {"status": "UNKNOWN", "reason": "insufficient visible top surface"}
        xy = np.median(upper[:, :2], axis=0)
        values, vectors = np.linalg.eigh(np.cov(upper[:, :2].T))
        axis = vectors[:, int(np.argmax(values))]
        principal = float(math.atan2(axis[1], axis[0]))
        candidates = []
        for yaw in (principal, principal + math.pi / 2, 0.0, math.pi / 2):
            closing = np.array([math.cos(yaw), math.sin(yaw)])
            lower_width = float(np.ptp(upper[:, :2] @ closing))
            if lower_width > prior["maximum_opening_m"] - 0.005:
                continue
            candidates.append(
                {
                    "position": [
                        float(xy[0]),
                        float(xy[1]),
                        top - prior["assumed_top_insertion_m"],
                    ],
                    "approach_position": [
                        float(xy[0]),
                        float(xy[1]),
                        top + prior["approach_offset_m"],
                    ],
                    "quaternion_wxyz": [0.0, math.cos(yaw / 2), math.sin(yaw / 2), 0.0],
                    "visible_width_lower_bound_m": lower_width,
                    "grasp_status": "NOT_CHECKED",
                }
            )
        result = {
            "status": "PASS" if candidates else "UNKNOWN",
            "reason": "heuristic candidates generated; feasibility not verified",
            "candidates": candidates,
            "capture_id": capture_id,
            "scene_revision": r.scene_revision,
            "measurement_event": measured["evidence_event"],
            "priors": dict(prior),
        }
        result["evidence_event"] = r.event("grasp_candidates", result=result)["id"]
        return result

    def ik(self, position, quaternion_wxyz=None):
        model = self._model()
        if model is None:
            return {"status": "UNKNOWN", "reason": "backend has no kinematic model"}
        import numpy as np

        from roz.functions.kinematics.solver import solve_ik

        position = finite_vector(position, 3)
        if quaternion_wxyz is None:
            rotation = model.evaluate(model.current_q)[1]
        else:
            quat = np.array(finite_vector(quaternion_wxyz, 4))
            norm = float(np.linalg.norm(quat))
            if norm < 1e-8:
                raise ValueError("quaternion must have nonzero norm")
            w, x, y, z = quat / norm
            rotation = np.array(
                [
                    [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
                ]
            )
        result = solve_ik(model, position, rotation, guard=self.runtime.guard)
        result.update(
            target_position=position,
            target_rotation=rotation.tolist(),
            scene_revision=self.runtime.scene_revision,
            geometry_access="privileged simulator kinematics and collision geometry",
        )
        if not self.runtime.access.privileged:
            result.update(
                geometry_access=model.geometry_access,
                hardware_sha256=model.hardware_sha256,
                scene_collision_status="NOT_CHECKED",
                scope="robot-only IK, joint limits and self-contact; environment clearance is not established",
            )
            if result["status"] == "PASS":
                result["reason"] = "robot-only IK converged; scene collision not checked"
        result["evidence_event"] = self.runtime.event("ik_result", result=result)["id"]
        return result

    def collision(self, joints=None):
        model = self._model()
        if model is None:
            return {"status": "UNKNOWN", "reason": "backend has no collision model"}
        q = (
            model.current_q.tolist()
            if joints is None
            else finite_vector(joints, len(model.current_q))
        )
        if any(v < lo or v > hi for v, (lo, hi) in zip(q, model.limits)):
            return {"status": "FAIL", "reason": "joint limits violated"}
        contacts = model.collisions(q)
        result = {
            "status": "FAIL" if contacts else "PASS",
            "contacts": contacts,
            "reason": "forbidden contacts"
            if contacts
            else "no forbidden contacts under grasp/support policy",
            "scope": "native pairs; verified grasp finger pairs and bounded initial support departure allowed; other penetration tolerance 1e-5m",
            "support_release": getattr(model, "support_release", None),
            "scene_revision": self.runtime.scene_revision,
        }
        result["evidence_event"] = self.runtime.event("collision_check", result=result)["id"]
        return result

    def plan(self, joints):
        model = self._model()
        if model is None:
            return {"status": "UNKNOWN", "reason": "backend has no motion planning model"}
        from roz.tools.planning.common.joint_path import plan_joint_path

        result = plan_joint_path(
            model, finite_vector(joints, len(model.current_q)), guard=self.runtime.guard
        )
        result.update(
            scene_revision=self.runtime.scene_revision,
            branch=self.runtime.branch,
            backend=self.runtime.backend.name,
            payload_attached=bool(model.payload),
            support_release=getattr(model, "support_release", None),
        )
        if result["status"] == "PASS":
            pid = uuid.uuid4().hex[:12]
            result["plan_id"] = pid
            result["artifact"] = f"artifacts/planning/{pid}.json"
            (self.runtime.records.root / "artifacts/planning").mkdir(exist_ok=True)
            self.runtime.records.artifact(result["artifact"], result)
            self.plans[pid] = result
            if len(self.plans) > 64:
                del self.plans[next(iter(self.plans))]
        result["evidence_event"] = self.runtime.event("motion_plan", result=result)["id"]
        return result

    def execute(self, plan_id, gripper=-1.0, max_steps=300):
        return self._execute(plan_id, gripper, max_steps, _home=False)

    def _execute(self, plan_id, gripper=-1.0, max_steps=300, _home=False):
        r = self.runtime
        plan = self.plans.get(plan_id)
        if plan is None:
            return {"status": "UNKNOWN", "reason": "plan unavailable"}
        if plan["scene_revision"] != r.scene_revision or plan["branch"] != r.branch:
            return {"status": "UNKNOWN", "reason": "plan stale after motion or restore"}
        if getattr(r.backend, "controller_name", None) != "JOINT_POSITION":
            return {
                "status": "UNKNOWN",
                "reason": "joint tracking requires a JOINT_POSITION profile",
            }
        import numpy as np

        if (
            isinstance(max_steps, bool)
            or not isinstance(max_steps, int)
            or not 1 <= max_steps <= 1000
        ):
            raise ValueError("max_steps must be an integer in 1..1000")
        if (
            not isinstance(gripper, (int, float))
            or not math.isfinite(gripper)
            or not -1 <= gripper <= 1
        ):
            raise ValueError("gripper must be in [-1,1]")
        r.guard(max_steps, reserve=not _home)
        started, before = time.monotonic(), r.actions
        target = np.array(plan["waypoints"][-1])
        reason, status = "joint targets reached", "PASS"
        max_error = 0.0
        try:
            waypoints = plan["waypoints"][1:]
            for index, waypoint in enumerate(waypoints):
                while True:
                    r.guard(reserve=not _home)
                    model = self._model()
                    model.support_release = plan.get("support_release")
                    error = float(np.max(np.abs(model.current_q - waypoint)))
                    max_error = max(max_error, error)
                    # Stream through intermediate samples; only the final goal
                    # needs the stricter settling tolerance. Every shortcut from
                    # actual state is rechecked for contacts below.
                    tolerance = 0.012 if index == len(waypoints) - 1 else 0.025
                    if error <= tolerance:
                        break
                    if r.actions - before >= max_steps:
                        status, reason = "FAIL", "joint tracking step limit reached"
                        break
                    # Recheck the local commanded edge against the actual current
                    # scene, not just the original offline planned scene.
                    if any(
                        model.collisions(
                            model.current_q + (np.array(waypoint) - model.current_q) * w
                        )
                        for w in np.linspace(0, 1, 5)
                    ):
                        status, reason = "FAIL", "tracking edge has penetrating contacts"
                        break
                    action = r.backend.joint_action(waypoint, float(gripper))
                    r._step(action, use_reserve=_home)
                    current_model = self._model()
                    current_model.support_release = plan.get("support_release")
                    if current_model.collisions(current_model.current_q):
                        status, reason = "FAIL", "actual motion has penetrating contacts"
                        break
                    if plan["payload_attached"] and not current_model.payload:
                        status, reason = "FAIL", "native grasp lost while carrying payload"
                        break
                if status != "PASS":
                    break
            measured = r.backend.observe()
            final_error = float(np.max(np.abs(np.array(measured["joints"]) - target)))
            if final_error > 0.012 and status == "PASS":
                status, reason = "FAIL", "final joint error exceeds tolerance"
            result = {
                "status": status,
                "reason": reason,
                "plan_id": plan_id,
                "actual": measured,
                "actual_steps": r.actions - before,
                "max_waypoint_error_rad": max_error,
                "final_joint_error_rad": final_error,
                "duration_s": time.monotonic() - started,
                "budget": r.budget(),
                "scene_revision": r.scene_revision,
                "branch": r.branch,
            }
            self.last_execution = result
            result["evidence_event"] = r.event("trajectory_execution", result=result)["id"]
            return result
        except Exception as error:
            self.last_execution = {
                "status": "UNKNOWN",
                "reason": str(error),
                "scene_revision": r.scene_revision,
                "branch": r.branch,
            }
            r.event(
                "trajectory_aborted",
                plan_id=plan_id,
                error=str(error),
                actual_steps=r.actions - before,
            )
            raise

    def home(self, max_steps=None):
        r = self.runtime
        if getattr(r.backend, "controller_name", None) != "JOINT_POSITION":
            return {"status": "UNKNOWN", "reason": "home requires joint-control backend"}
        if r.backend.check({"kind": "grasped"}).status == Verdict.PASS:
            return {"status": "FAIL", "reason": "place and release payload before returning home"}
        if max_steps is None:
            max_steps = min(100, r.budget()["actions_remaining"])
        if max_steps <= 0:
            return {"status": "FAIL", "reason": "no action budget remains for home"}
        plan = self.plan(r.backend.home_joints.tolist())
        if plan["status"] != "PASS":
            return plan
        return self._execute(plan["plan_id"], gripper=-1.0, max_steps=max_steps, _home=True)

    def check(self):
        result = self.last_execution
        if result is None:
            return Check(Verdict.NOT_CHECKED, "no trajectory executed")
        if (
            result["scene_revision"] != self.runtime.scene_revision
            or result["branch"] != self.runtime.branch
        ):
            return Check(
                Verdict.UNKNOWN, "trajectory evidence invalidated by later motion or restore"
            )
        return Check(Verdict(result["status"]), result["reason"], result)
