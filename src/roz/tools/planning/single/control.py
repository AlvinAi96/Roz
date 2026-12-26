"""用当前观测和独立机械臂模型规划关节路径，跟踪交给 tracking 模块。"""

import uuid

from roz.contracts import finite_vector
from roz.tools.planning.common.scene import SensorJointModel, current_captures, current_scene
from roz.tools.action.single.tracking import track


class SensorMotion:
    def __init__(self, runtime, pyroki_socket=None):
        self.pyroki_socket = pyroki_socket
        self.runtime = runtime
        self.planning_scene = None
        self.empty_motion_samples = {}

    def model(self, *, use_support=False):
        hardware = self.runtime.motion._model()
        return (
            SensorJointModel(
                hardware, current_scene(self.runtime, hardware=hardware), use_support=use_support
            )
            if hardware is not None
            else None
        )

    def capture_current(self, rim_view=None, *, finest=False):
        """为毫米级罐沿核对保留取证相机的原生分辨率。"""
        r = self.runtime
        if r.access.sensors != "rgbd" or getattr(r, "visual_execution", False):
            return
        cameras = r.access.observation(r.backend.observe(), r.meta["instruction"]).get(
            "cameras", []
        )
        supported = getattr(r.backend, "capture_resolutions", ())
        for camera in cameras:
            resolution = (rim_view or {}).get("resolution")
            if finest:
                resolution = max(supported, default=None)
            elif camera != (rim_view or {}).get("camera") or resolution not in supported:
                resolution = None
            if not any(
                c["metadata"]["camera"] == camera
                and c["metadata"]["scene_revision"] == r.scene_revision
                and c["metadata"]["branch"] == r.branch
                and (resolution is None or c["metadata"]["calibration"]["height"] == resolution)
                for c in r.sensing.captures.values()
            ):
                r.sensing.capture(camera, resolution=resolution)

    def planning_model(self, hardware, use_support):
        """同一分支、帧集与全部编码器状态一致时，候选共用障碍几何。"""
        r = self.runtime
        frames = tuple(c["metadata"]["capture_id"] for c in current_captures(r))
        encoders = getattr(getattr(hardware, "data", None), "qpos", hardware.current_q)
        key = (
            r.branch,
            r.scene_revision,
            frames,
            use_support,
            hardware.hardware_sha256,
            encoders.tobytes(),
        )
        reusable = self.planning_scene is not None and self.planning_scene[0] == key
        if not reusable:
            template = SensorJointModel(
                hardware, current_scene(r, hardware=hardware), use_support=use_support
            )
            self.planning_scene = key, template
            self.empty_motion_samples.clear()
        return self.planning_scene[1].planning_copy(hardware), reusable

    def collision(self, joints=None, plan_id=None):
        """查询单个位姿或登记的路径。诊断不改变已有轨迹。"""
        import numpy as np

        r = self.runtime
        if joints is not None and plan_id is not None:
            raise ValueError("joints 与 plan_id 只能选一项")
        plan = r.motion.plans.get(plan_id) if plan_id is not None else None
        if plan_id is not None and (
            not plan or plan["branch"] != r.branch or plan["scene_revision"] != r.scene_revision
        ):
            return dict(status="UNKNOWN", reason="轨迹不存在或已失效")
        if plan is not None:
            self.capture_current()
        hardware = self.runtime.motion._model()
        if hardware is None:
            return {"status": "UNKNOWN", "reason": "robot-only hardware model unavailable"}
        model, reused = self.planning_model(hardware, False)
        if plan is None:
            samples = [
                model.current_q if joints is None else finite_vector(joints, len(model.current_q))
            ]
        else:
            waypoints = np.asarray(plan["waypoints"])
            samples = [waypoints[0]]
            for start, goal in zip(waypoints, waypoints[1:]):
                count = max(1, int(np.ceil(np.max(np.abs(goal - start)) / 0.02)))
                samples.extend(np.linspace(start, goal, count + 1)[1:])
        for index, q in enumerate(samples):
            r.guard()
            if any(not lo <= x <= hi for x, (lo, hi) in zip(q, model.limits)):
                return {"status": "FAIL", "reason": "joint limits violated"}
            contacts = model.collisions(q)
            if contacts:
                break
        status = (
            "UNKNOWN"
            if any(c.get("status") == "UNKNOWN" for c in contacts)
            else "FAIL"
            if contacts
            else "PASS"
        )
        result = {
            "status": status,
            "contacts": contacts,
            "scope": model.scene.scope,
            "observed_model_scope": "whole moving robot"
            if model.world is not None
            else "TCP proxy only",
            "unobserved_geometry_status": "UNKNOWN",
            "geometry_access": "robot-only hardware and current calibrated RGB-D",
            "scene_revision": self.runtime.scene_revision,
            "reused_obstacle_geometry": reused,
        }
        if plan is None:
            return result
        result.update(sample_count=index + 1, plan_id=plan_id, payload_checked=False)
        return {**result, "evidence_event": r.event("collision_check", result=result)["id"]}

    def plan_view_adjustment(self, pose, held_candidate_id):
        """微调仅试一条受限的关节插值路径，失败时交由调用方决定。"""
        from roz.tools.action.single.gripper import width
        from roz.functions.geometry.payload import held_profile
        from roz.tools.perception.common.target_identity import (
            current_held_evidence,
            maximum_gripper_opening,
        )

        r = self.runtime
        if (
            r.access.privileged
            or r.access.sensors != "rgbd"
            or getattr(r.backend, "controller_name", None) != "JOINT_POSITION"
            or not self.pyroki_socket
        ):
            return dict(status="UNKNOWN", reason="微调需要非特权 RGB-D、关节控制和逆解服务")
        hardware = r.motion._model()
        if hardware is None:
            return dict(status="UNKNOWN", reason="缺少独立机械臂模型")
        obs = r.access.observation(r.backend.observe(), r.meta["instruction"])
        opening, maximum = width(obs), maximum_gripper_opening(r)
        held = None
        try:
            if held_candidate_id is not None and not getattr(r, "visual_execution", False):
                current_held_evidence(r, held_candidate_id)
                held = held_profile(r, hardware, held_candidate_id)
            elif held_candidate_id is None and (
                opening is None or maximum is None or opening < maximum - 0.005
            ):
                return dict(status="UNKNOWN", reason="夹爪未全开，需提供已核对的持物")
        except (ValueError, OSError) as exc:
            return dict(status="UNKNOWN", reason=str(exc), held_geometry_unavailable=True)
        self.capture_current(rim_view=(held or {}).get("rim_evidence"))
        return self._plan(None, target_pose=pose, held=held, view_adjustment=True)

    def plan_motion(
        self,
        target_pose,
        held_candidate_id=None,
        preview_grasp=None,
        *,
        elevated=False,
        straight=False,
        contact_measurement_event=None,
        check_collisions=None,
    ):
        """先以同一硬件模型核对逆解，再检查从当前关节位置出发的整段路径。"""
        from roz.functions.kinematics.pose_ik import inverse_kinematics, world_target

        r = self.runtime
        checked = self._check_collisions(check_collisions)
        if elevated and held_candidate_id is None:
            raise ValueError("抬高搬运路线需要持物证据")
        if not self.pyroki_socket:
            return dict(status="UNKNOWN", reason="请先配置 pyroki_socket")
        if getattr(r.backend, "controller_name", None) != "JOINT_POSITION":
            return dict(status="UNKNOWN", reason="关节轨迹需要 JOINT_POSITION 控制器")
        if r.access.privileged or r.access.sensors != "rgbd":
            return dict(status="UNKNOWN", reason="当前规划只支持非特权 RGB-D 模式")
        if not isinstance(target_pose, dict) or target_pose.get("frame") not in ("base", "world"):
            return dict(status="UNKNOWN", reason="请为目标位姿声明 frame=base 或 frame=world")
        if type(straight) is not bool or (
            straight and (elevated or preview_grasp is not None or "candidate_id" in target_pose)
        ):
            raise ValueError("直线平移只支持自由位姿和可选的已核对持物")
        if contact_measurement_event is not None and (
            not straight or held_candidate_id is not None
        ):
            raise ValueError("指间接触测量只用于已夹住部件的直线平移")
        hardware = r.motion._model()
        if hardware is None:
            return dict(status="UNKNOWN", reason="缺少独立机械臂模型")
        if preview_grasp is not None and (
            held_candidate_id is not None
            or not isinstance(preview_grasp, dict)
            or not isinstance(preview_grasp.get("candidate_id"), str)
            or "candidate_id" in target_pose
        ):
            raise ValueError("只有接近位姿可以预检对应的抓取候选")
        held = None
        if held_candidate_id is not None:
            from roz.functions.geometry.payload import held_profile

            if not isinstance(held_candidate_id, str) or "candidate_id" in target_pose:
                raise ValueError("持物移动和新抓取必须分别规划")
            try:
                if checked:
                    held = held_profile(r, hardware, held_candidate_id)
                else:
                    r.measurements.for_planning(held_candidate_id)
            except (ValueError, OSError) as exc:
                return dict(
                    status="UNKNOWN",
                    reason=str(exc) if isinstance(exc, ValueError) else "无法核对当前目标点云",
                    held_geometry_unavailable=True,
                )
        try:
            if straight:
                world_target(hardware, target_pose)
            else:
                ik = inverse_kinematics(self.pyroki_socket, hardware, target_pose)
        except ValueError:
            return dict(
                status="UNKNOWN",
                reason="位姿需要 position=[x,y,z]（米）和 quaternion_wxyz=[w,x,y,z]（单位四元数）。"
                "抓取候选须保留工具返回的 frame=base。",
            )
        if straight:
            region = None
            if contact_measurement_event is not None:
                from roz.tools.planning.single.approach import grip_patch

                try:
                    region = grip_patch(r, hardware, contact_measurement_event)
                except (ValueError, OSError) as exc:
                    return dict(status="UNKNOWN", reason=str(exc))
            if checked:
                self.capture_current()
            return self._plan(
                None,
                target_pose=target_pose,
                held=held,
                straight=True,
                checked_region=region,
                check_collisions=checked,
            )
        event = r.event("pose_ik", target_pose=target_pose, result=ik)
        if ik["status"] != "PASS":
            return {**ik, "evidence_event": event["id"]}
        if checked:
            self.capture_current()
        result = self._plan(
            ik["joints"],
            target_pose=target_pose,
            held=held,
            preview_grasp=preview_grasp,
            elevated=elevated,
            check_collisions=checked,
        )
        return {**result, "ik": ik, "ik_event": event["id"]}

    def _check_collisions(self, requested):
        if requested is not None and type(requested) is not bool:
            raise ValueError("check_collisions 须为布尔值")
        return (
            not getattr(self.runtime, "visual_execution", False) if requested is None else requested
        )

    def plan(self, joints, *, check_collisions=None):
        return self._plan(joints, check_collisions=check_collisions)

    def plan_payload_clearance(self, candidate_id):
        """用当前双视角为实测表面以外的起点净空点规划一次短移。"""
        import numpy as np

        from roz.functions.geometry.payload import attach_payload, held_profile
        from roz.tools.planning.single.payload_clearance import clearance_motion
        from roz.functions.kinematics.pose_ik import inverse_kinematics
        from roz.functions.geometry.surface_payload import HeldSurface

        r = self.runtime
        hardware = r.motion._model()
        if hardware is None or not self.pyroki_socket:
            return dict(status="UNKNOWN", reason="缺少持物净空规划所需的硬件模型或逆解")
        self.capture_current()
        try:
            profile = held_profile(r, hardware, candidate_id)
            model, _ = self.planning_model(hardware, True)
            attach_payload(model, profile, profile["opening_m"], r)
        except (ValueError, OSError) as exc:
            return dict(status="UNKNOWN", reason=str(exc))
        held = model.world.held
        captures = {view[4] for view in model.scene.views}
        if (
            not isinstance(held, HeldSurface)
            or not profile.get("supporting_view_event")
            or not set(profile["observed_capture_ids"]) <= captures
        ):
            return dict(status="UNKNOWN", reason="净空短移需要当前双视角的持物包络")
        clearance = clearance_motion(held)
        if clearance is None:
            return dict(status="UNKNOWN", reason="起点附近实测点不支持同向净空短移")
        goal = (
            np.asarray(clearance["position"])
            + np.asarray(clearance["direction"]) * clearance["distance_m"]
        )
        base = hardware.data.xmat[1].reshape(3, 3)
        quat = np.empty(4)
        hardware.mj.mju_mat2Quat(quat, (base.T @ clearance["rotation"]).ravel())
        pose = {
            "frame": "base",
            "position": (base.T @ (goal - hardware.data.xpos[1])).tolist(),
            "quaternion_wxyz": quat.tolist(),
        }
        ik = inverse_kinematics(self.pyroki_socket, hardware, pose)
        event = r.event("pose_ik", target_pose=pose, result=ik)
        if ik["status"] != "PASS":
            return {**ik, "evidence_event": event["id"]}
        return self._plan(ik["joints"], target_pose=pose, held=profile, clearance=clearance)

    def plan_candidates(self, candidates, *, check_collisions=None):
        """按首选顺序尝试，当找到一条当前可用的轨迹时停止。"""
        if (
            not isinstance(candidates, list)
            or not 1 <= len(candidates) <= 6
            or any(
                not isinstance(item, dict)
                or "target_pose" not in item
                or set(item) - {"target_pose", "held_candidate_id", "preview_grasp"}
                for item in candidates
            )
        ):
            raise ValueError("须提供 1 到 6 项位姿候选")
        attempts = []
        start_rejections = {}
        unsupported_payloads = {}
        unique = []
        visual = not self._check_collisions(check_collisions)
        options = {} if check_collisions is None else {"check_collisions": check_collisions}
        fallback = None
        for index, candidate in enumerate(candidates):
            self.runtime.guard()
            if visual and candidate in unique:
                attempts.append({"status": "NOT_CHECKED", "reason": "同批相同位姿已处理"})
                continue
            unique.append(candidate)
            held_id = candidate.get("held_candidate_id")
            if (
                isinstance(held_id, str)
                and (held_id in start_rejections or held_id in unsupported_payloads)
                and candidate.get("preview_grasp") is None
                and (
                    isinstance(candidate["target_pose"], dict)
                    and "candidate_id" not in candidate["target_pose"]
                )
            ):
                prior = start_rejections.get(held_id, unsupported_payloads.get(held_id))
                attempts.append({**prior, "status": "NOT_CHECKED"})
                continue
            plan = self.plan_motion(**candidate, **options)
            attempts.append(
                {
                    key: plan[key]
                    for key in (
                        "status",
                        "reason",
                        "evidence_event",
                        "ik_event",
                        "reused_obstacle_geometry",
                        "lift_preview",
                    )
                    if key in plan
                }
            )
            if plan["status"] == "PASS":
                if plan.get("lift_preview", {}).get("status") != "UNKNOWN":
                    fallback = index, plan
                    break
                if fallback is not None:
                    from roz.tools.planning.single.approach_recovery import planned_joint_travel

                    first = fallback[1]
                    if (
                        plan.get("preview_grasp")
                        and first.get("preview_grasp")
                        and plan["lift_preview"].get("reason")
                        == first["lift_preview"].get("reason")
                    ):
                        first_travel = planned_joint_travel(first)
                        next_travel = planned_joint_travel(plan)
                        if next_travel * 2 < first_travel and first_travel - next_travel >= 0.25:
                            fallback = index, plan
                    break
                fallback = index, plan
                continue
            if isinstance(held_id, str):
                if plan.get("collision_endpoint") == "start":
                    start_rejections[held_id] = {
                        "reason": "同一持物的当前起点已被碰撞检查拒绝",
                        "evidence_event": plan["evidence_event"],
                    }
                elif plan.get("held_geometry_unavailable"):
                    unsupported_payloads[held_id] = {"reason": plan["reason"]}
            if fallback is not None:
                break  # 已有可执行轨迹时，粗筛的额外成本限制为一个候选。
        selected, plan = fallback if fallback is not None else (None, None)
        selection = self.runtime.event(
            "candidate_planning",
            attempts=attempts,
            selected_index=selected,
            **({"plan_id": plan["plan_id"]} if plan is not None else {}),
        )
        if plan is not None:
            return dict(
                status="PASS",
                selected_index=selected,
                plan=plan,
                attempts=attempts,
                evidence_event=selection["id"],
            )
        return dict(
            status="UNKNOWN",
            reason="当前证据未支持任一候选轨迹",
            attempts=attempts,
            evidence_event=selection["id"],
            start_blocked=bool(start_rejections),
            held_geometry_unavailable=bool(unsupported_payloads),
        )

    def plan_trial_lift(self, target_pose, profile):
        """用闭爪可见表面的随动假设做短竖直试抬。该路径只由抓取闭环构造。"""
        self.capture_current()
        return self._plan(None, target_pose=target_pose, held=profile, trial_lift=True)

    def plan_visual_trial_lift(self, target_pose, profile):
        """只按当前双机位持物证据请求一次短距试抬。"""
        if not profile.get("trial_lift") or not profile.get("supporting_view_event"):
            return dict(status="UNKNOWN", reason="视觉试抬需要两个当前机位支持的目标轮廓")
        self.capture_current()
        return self._plan(None, target_pose=target_pose, held=profile, visual_trial=True)

    def current_obstacle_points(self, capture_id):
        """取出当前规划已用机械臂标定过滤过的源帧，供抬升后区分固定障碍。"""
        r = self.runtime
        if self.planning_scene is None:
            return None
        key, model = self.planning_scene
        if key[:2] != (r.branch, r.scene_revision) or model.world is None:
            return None
        for view, (_, indices) in zip(model.scene.views, model.scene.camera_slices, strict=True):
            if view[4] == capture_id:
                return model.scene.points[indices]
        return None

    def plan_confirmed_descent(self, approach_id, target_id, current_id):
        """在实际到达后复核先前预检的局部接触面，照常生成新轨迹。"""
        from roz.tools.planning.single.approach import recheck_contact
        from roz.tools.perception.common.target_identity import verified_samples

        r = self.runtime
        previous = r.motion.last_execution or {}
        approach = r.motion.plans.get(approach_id) or {}
        reference = approach.get("preview_contact")
        if (
            not reference
            or previous.get("plan_id") != approach_id
            or previous.get("status") != "PASS"
            or previous.get("scene_revision") != r.scene_revision
            or previous.get("branch") != r.branch
        ):
            return dict(status="UNKNOWN", reason="缺少实际到达预检接近位姿的本轮证据")
        grasp = approach["preview_grasp"]
        try:
            verified_samples(
                r,
                target_id,
                {reference["candidate_id"]: "before_grasp", current_id: "before_grasp"},
            )
            region = recheck_contact(r, reference, current_id, grasp)
        except (KeyError, ValueError, OSError) as exc:
            return dict(status="UNKNOWN", reason=str(exc))
        self.capture_current()
        target = {**grasp, "candidate_id": current_id}
        return self._plan(None, target_pose=target, checked_region=region)

    def plan_contact_retreat(self, descent_id, target_id, current_id):
        """全开空爪、同一接触面和原下降到位证据均成立时，先检查短距离上撤。"""
        import numpy as np

        from roz.tools.planning.single.approach import recheck_contact
        from roz.functions.evidence.evidence import sample
        from roz.functions.evidence.manipulation_evidence import pose_from_sample
        from roz.tools.perception.common.target_identity import (
            maximum_gripper_opening,
            verified_samples,
        )

        r = self.runtime
        descent = r.motion.plans.get(descent_id) or {}
        previous = r.motion.last_execution or {}
        reference = descent.get("contact_region") or {}
        hardware = r.motion._model()
        if (
            not hardware
            or not reference.get("candidate_id")
            or reference.get("grip_patch_local")
            or not descent.get("target_pose")
            or not descent.get("waypoints")
            or descent.get("held_profile")
            or descent.get("branch") != r.branch
            or previous.get("plan_id") != descent_id
            or previous.get("status") != "PASS"
            or previous.get("branch") != r.branch
            or not 0 <= r.scene_revision - previous.get("scene_revision", -100) <= 40
            or np.max(np.abs(hardware.current_q - descent["waypoints"][-1])) > 0.012
        ):
            return dict(status="UNKNOWN", reason="缺少本轮实际到达原抓取接触面的证据")
        try:
            maximum = maximum_gripper_opening(r)
            current = sample(r, current_id, require_unique=False)
            if maximum is None or current["opening"] < maximum - 0.005:
                return dict(status="UNKNOWN", reason="上撤前需要当前夹爪全开的证据")
            verified_samples(
                r,
                target_id,
                {
                    reference["candidate_id"]: "before_grasp",
                    current_id: "before_grasp",
                },
            )
            region = recheck_contact(r, reference, current_id, descent["target_pose"])
            pose = pose_from_sample(current)
        except (KeyError, ValueError, OSError) as exc:
            return dict(status="UNKNOWN", reason=str(exc))
        pose["position"][2] += 0.055
        self.capture_current()
        return self._plan(None, target_pose=pose, checked_region=region, straight=True)

    def plan_descent_settle(self, plan_id, target_id, current_id):
        """只从实际限额停止的位置，复核接触后接到原下降终点。"""
        return self._resume_descent(plan_id, target_id, current_id, rescan=False)

    def plan_descent_rescan(self, plan_id, target_id, current_id):
        """用更细的当前障碍图复核下降指部报警后的剩余路径。"""
        return self._resume_descent(plan_id, target_id, current_id, rescan=True)

    def _resume_descent(self, plan_id, target_id, current_id, *, rescan):
        import numpy as np

        from roz.tools.planning.single.approach import (
            descent_near_goal,
            descent_sensor_contact,
            recheck_contact,
        )
        from roz.tools.action.single.gripper import width
        from roz.tools.perception.common.target_identity import (
            maximum_gripper_opening,
            verified_samples,
        )

        r = self.runtime
        original = r.motion.plans.get(plan_id, {})
        last = r.motion.last_execution or {}
        eligible = descent_sensor_contact if rescan else descent_near_goal
        if not eligible(original, last) or (
            last.get("scene_revision") != r.scene_revision or last.get("branch") != r.branch
        ):
            return dict(status="UNKNOWN", reason="缺少当前分支接近下降终点的执行证据")
        hardware = r.motion._model()
        if hardware is None:
            return dict(status="UNKNOWN", reason="缺少独立机械臂模型")
        goal = original["waypoints"][-1]
        if (not rescan and np.max(np.abs(hardware.current_q - goal)) > 0.012) or np.max(
            np.abs(hardware.current_q - last["actual"]["joints"])
        ) > 0.0025:
            return dict(status="UNKNOWN", reason="当前关节读数已离开下降停止点")
        observed = r.access.observation(r.backend.observe(), r.meta["instruction"])
        opening, maximum = width(observed), maximum_gripper_opening(r)
        if opening is None or maximum is None or opening < maximum - 0.005:
            return dict(status="UNKNOWN", reason="下降续接前需要复核夹爪仍全开")
        reference = original["contact_region"]
        pose = original["target_pose"]
        try:
            verified_samples(
                r,
                target_id,
                {reference["candidate_id"]: "before_grasp", current_id: "before_grasp"},
            )
            region = recheck_contact(r, reference, current_id, pose)
        except (KeyError, ValueError, OSError) as exc:
            return dict(status="UNKNOWN", reason=str(exc))
        if rescan:
            self.capture_current(finest=True)
        else:
            self.capture_current()
        target = {**pose, "candidate_id": current_id}
        return self._plan(
            None if rescan else goal, target_pose=target, checked_region=region, settle=not rescan
        )

    def _plan(
        self,
        joints,
        *,
        target_pose=None,
        held=None,
        preview_grasp=None,
        trial_lift=False,
        checked_region=None,
        clearance=None,
        elevated=False,
        straight=False,
        settle=False,
        view_adjustment=False,
        visual_trial=False,
        check_collisions=None,
    ):
        from roz.tools.planning.common.joint_path import plan_joint_path

        r = self.runtime
        hardware = r.motion._model()
        if hardware is None:
            return {"status": "UNKNOWN", "reason": "robot-only hardware model unavailable"}
        checked = self._check_collisions(check_collisions)
        if not checked and (clearance is not None or visual_trial):
            return dict(status="UNKNOWN", reason="净空短移属于专门的碰撞诊断路径")
        model, reused = (
            self.planning_model(hardware, target_pose is not None)
            if checked
            else (SensorJointModel(hardware, None), False)
        )
        if checked and not model.scene.views:
            return {"status": "UNKNOWN", "reason": "capture current RGB-D before planning"}
        if held and checked:
            from roz.functions.geometry.payload import attach_payload

            try:
                attach_payload(model, held, held["opening_m"], r)
            except ValueError as exc:
                return dict(status="UNKNOWN", reason=str(exc))
        region = None
        if visual_trial:
            from roz.tools.planning.single.approach import vertical_path
            from roz.tools.planning.single.payload_clearance import visual_trial_clearance

            clearance = visual_trial_clearance(model.world.held)
            if clearance is None:
                return dict(status="UNKNOWN", reason="当前试抬点超出短距视觉探测的几何范围")
            model.world.held.clearance = clearance
            result = vertical_path(self.pyroki_socket, model, target_pose, r.guard, lift=True)
            if result["status"] == "PASS":
                result.update(method="视觉短试抬", clearance_waypoints=len(result["waypoints"]) - 1)
        elif clearance is not None:
            contacts = model.collisions(joints)
            if contacts:
                result = dict(status="FAIL", reason="净空短移终点仍受阻", contacts=contacts)
            else:
                model.world.held.clearance = clearance
                result = plan_joint_path(
                    model, joints, guard=r.guard, resolution=0.004, iterations=0
                )
        elif view_adjustment:
            from roz.tools.action.single.view_adjustment import direct_view_path

            result = direct_view_path(self.pyroki_socket, model, target_pose, r.guard)
        elif straight:
            from roz.tools.planning.single.approach import bind_contact, linear_path

            region = checked_region
            if region is not None and checked:
                if model.world is None:
                    return dict(status="UNKNOWN", reason="接触平移需要独立的夹爪几何模型")
                bind_contact(model.world, r, region)
            result = linear_path(self.pyroki_socket, model, target_pose, r.guard, contact=region)
        elif elevated:
            from roz.tools.planning.single.carry_route import elevated_path

            start_contacts = model.collisions(model.current_q)
            if start_contacts:
                result = dict(
                    status="FAIL",
                    reason="持物起点需要先核对净空",
                    collision_endpoint="start",
                    contacts=start_contacts,
                )
            else:
                result = elevated_path(self.pyroki_socket, model, joints, target_pose, r.guard)
        elif trial_lift:
            from roz.tools.planning.single.approach import vertical_path

            result = vertical_path(self.pyroki_socket, model, target_pose, r.guard, lift=True)
            contacts = result.get("contacts", ())
            if contacts and all(c.get("source") == "随动包络与实测障碍相交" for c in contacts):
                from roz.tools.action.single.trial_lift import retry_from_clearance

                detour = retry_from_clearance(self.pyroki_socket, model, target_pose, held, r)
                if detour is not None:
                    result, target_pose, held = detour
        elif target_pose is not None and "candidate_id" in target_pose:
            from roz.tools.planning.single.approach import bind_contact, contact_region, descend

            try:
                region = checked_region
                if checked and region is None:
                    region = contact_region(r, model.hardware, target_pose)
            except ValueError as exc:
                return dict(status="UNKNOWN", reason=str(exc))
            if checked:
                bind_contact(model.world, r, region)
            if settle:
                result = plan_joint_path(
                    model, joints, guard=r.guard, resolution=0.004, iterations=0
                )
            else:
                result = descend(self.pyroki_socket, model, target_pose, r.guard)
        else:
            result = plan_joint_path(
                model,
                finite_vector(joints, len(model.current_q)),
                guard=r.guard,
                sample_cache=self.empty_motion_samples if held is None else None,
            )
        if preview_grasp is not None and result["status"] == "PASS":
            from roz.tools.planning.single.approach import bind_contact, contact_region, descend

            preview_region = None
            if checked:
                try:
                    preview_region = contact_region(
                        r, model.hardware, preview_grasp, approach=target_pose
                    )
                except ValueError as exc:
                    return dict(status="UNKNOWN", reason=str(exc))
                bind_contact(model.world, r, preview_region)
            # 预检仅筛选方向。实际到位后必须用新观测重新规划，不下发第二段轨迹。
            preview = descend(
                self.pyroki_socket, model, preview_grasp, r.guard, start_joints=joints
            )
            if preview["status"] != "PASS":
                result = dict(preview)
                result["reason"] = "下降预检未通过：" + preview["reason"]
            else:
                result.update(preview_contact=preview_region, preview_grasp=preview_grasp)
                if checked:
                    from roz.tools.planning.single.lift_preview import preview as preview_lift

                    try:
                        result["lift_preview"] = preview_lift(
                            r, model, preview_region, preview_grasp
                        )
                    except (OSError, ValueError):
                        result["lift_preview"] = {"status": "UNKNOWN", "reason": "试抬证据不足"}
            result["descent_preview"] = {k: v for k, v in preview.items() if k != "waypoints"}
        if result["status"] == "FAIL" and any(
            c.get("status") == "UNKNOWN" for c in result.get("contacts", [])
        ):
            result.update(status="UNKNOWN", reason="start/goal proxy includes unobserved space")
        result.update(
            scene_revision=r.scene_revision,
            branch=r.branch,
            backend=r.backend.name,
            payload_attached=False if not held else "UNKNOWN",
            held_profile=held,
            scope=model.scene.scope if checked else "运动学轨迹，碰撞未检查",
            geometry_access="robot-only hardware + calibrated depth; no native scene/contact/grasp oracle",
            hardware_sha256=model.hardware.hardware_sha256,
            self_surface_points_removed=model.scene.self_surface_points_removed if checked else 0,
            observed_cells=len(model.world.centers) if model.world is not None else None,
            occupied_cell_size_m=model.world.voxel_size if model.world is not None else None,
            capture_ids=[v[4] for v in model.scene.views] if checked else [],
            reused_obstacle_geometry=reused,
            tcp_proxy_radius_m=model.scene.radius if checked and target_pose is None else None,
            contact_region=region,
            support=model.support,
            unobserved_geometry_status="UNKNOWN",
        )
        if not checked:
            result.update(collision_status="NOT_CHECKED", collision_checks=0)
        if result["status"] == "PASS":
            result.update(
                reason="sampled path passes observed-model/self-contact and TCP free-ray checks",
                tracking_scene="RGB-D 非特权模式下，仅全开爪且无持物或接触声明时每 5 步刷新，其他情况逐步刷新",
            )
            if target_pose is not None:
                result.update(
                    reason="采样轨迹通过关节、机械臂自碰撞、实测障碍与桌面检查，遮挡区未知",
                    target_pose=target_pose,
                    tracking_scene="每 25 步更新 RGB-D 观测，逐步核对编码器",
                )
            if not checked:
                result.update(
                    reason="运动学轨迹已生成，可按需单独查询碰撞",
                    tracking_scene="仅跟踪编码器和运动误差",
                )
            if clearance is not None and checked:
                result.update(
                    payload_clearance=clearance,
                    reason=(
                        "短距试抬采样通过，执行后需复核目标随动"
                        if clearance.get("visual_trial")
                        else "短移采样保持实测表面间距，终点恢复完整净空"
                    ),
                )
            pid = uuid.uuid4().hex[:12]
            result.update(plan_id=pid, artifact="artifacts/planning/" + pid + ".json")
            (r.records.root / "artifacts/planning").mkdir(exist_ok=True)
            r.records.artifact(result["artifact"], result)
            r.motion.plans[pid] = result
        result["evidence_event"] = r.event("motion_plan", result=result)["id"]
        return {**result, "backend": r.access.backend_label(result["backend"])}

    def execute(self, plan_id, gripper=-1.0, max_steps=300, *, pace_check=False):
        """普通轨迹只能消耗任务预算，回位授权仅由 home 发出。"""
        if type(pace_check) is not bool:
            raise ValueError("pace_check 须为布尔值")
        return track(self, plan_id, gripper, max_steps, home=False, pace_check=pace_check)

    def home(self, max_steps=None):
        r = self.runtime
        if getattr(r.backend, "controller_name", None) != "JOINT_POSITION":
            return {"status": "UNKNOWN", "reason": "home requires JOINT_POSITION"}
        observation = r.access.observation(r.backend.observe(), r.meta["instruction"])
        fingers = observation.get("gripper_qpos", [])
        if len(fingers) != 2 or abs(fingers[0] - fingers[1]) < 0.075:
            return {
                "status": "UNKNOWN",
                "reason": "fully open declared PandaGripper encoder evidence required before home",
            }
        self.capture_current()
        plan = self.plan(r.backend.home_joints.tolist())
        if plan["status"] != "PASS":
            return plan
        return track(
            self,
            plan["plan_id"],
            gripper=-1.0,
            max_steps=min(100, r.budget()["actions_remaining"]) if max_steps is None else max_steps,
            home=True,
        )
