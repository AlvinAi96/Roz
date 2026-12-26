import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from roz.contracts import Limits
from roz.envs.tabletop import Tabletop
from roz.runtime.session import Runtime

NUMERIC = all(importlib.util.find_spec(x) is not None for x in ("numpy", "PIL"))


@unittest.skipUnless(NUMERIC, "requires NumPy/Pillow")
class SensorSceneTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("mujoco"), "requires MuJoCo quaternion math")
    def test_world_pose_agrees_with_base_pose_with_rotated_robot_root(self):
        import mujoco
        import numpy as np

        from roz.functions.kinematics.pose_ik import world_target

        turn = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], dtype=float)
        hardware = SimpleNamespace(
            mj=mujoco,
            data=SimpleNamespace(
                xmat=np.vstack((np.eye(3).ravel(), turn.ravel())),
                xpos=np.array([[0, 0, 0], [0.2, 0.3, 0.4]]),
            ),
        )
        a = {"frame": "base", "position": [0.1, 0.2, 0.3], "quaternion_wxyz": [1, 0, 0, 0]}
        q = 2**-0.5
        b = {"frame": "world", "position": [0, 0.4, 0.7], "quaternion_wxyz": [q, 0, 0, q]}
        a_position, a_rotation, _ = world_target(hardware, a)
        b_position, b_rotation, _ = world_target(hardware, b)
        np.testing.assert_allclose(a_position, b_position, atol=1e-12)
        np.testing.assert_allclose(a_rotation, b_rotation, atol=1e-12)
        with self.assertRaises(ValueError):
            world_target(hardware, {**b, "candidate_id": "not-a-base-candidate"})

    @unittest.skipUnless(
        all(importlib.util.find_spec(name) for name in ("mujoco", "scipy")),
        "requires native robot mesh distance",
    )
    def test_mesh_support_filter_preserves_native_contact_candidates(self):
        import numpy as np

        from roz.envs.robot_kinematics import RobotKinematics
        from roz.tools.planning.common.obstacles import ObservedCollisionWorld

        hardware = RobotKinematics(
            {
                "xml": """
                <mujoco>
                  <compiler angle="radian"/>
                  <asset>
                    <mesh name="hull" vertex=".06 0 0 -.06 0 0 0 .05 0 0 -.05 0 0 0 .04 0 0 -.04"/>
                  </asset>
                  <worldbody>
                    <body name="robot_test" pos=".12 -.09 .25">
                      <joint name="turn" type="hinge" axis="0 0 1" range="-1 1"/>
                      <geom name="body_mesh" type="mesh" mesh="hull" euler=".2 .3 0"/>
                      <site name="tip"/>
                    </body>
                  </worldbody>
                </mujoco>
            """,
                "arm_joints": ["turn"],
                "joint_positions": {"turn": 0.42},
                "eef_site": "tip",
            }
        )
        rng = np.random.default_rng(7)
        offset = rng.uniform([-0.055, -0.062, -0.069], [0.055, 0.062, 0.069], (1400, 3))
        points = hardware.data.site_xpos[hardware.site] + offset
        margin = rng.uniform(0.001, 0.012, len(points))
        world = ObservedCollisionWorld(hardware, SimpleNamespace(points=points, uncertainty=margin))
        world.data.qpos[:] = hardware.data.qpos
        world.mj.mj_forward(world.model, world.data)
        gid = world.model.geom("body_mesh").id
        rotation = world.data.geom_xmat[gid].reshape(3, 3)
        box = world.model.geom_aabb[gid]
        center = world.data.geom_xpos[gid] + rotation @ box[:3]
        ids = np.arange(len(points))
        after = {i for i, _ in world.in_box(ids, points, center, rotation, box[3:], gid)}
        world.mesh_support.clear()
        before = {i for i, _ in world.in_box(ids, points, center, rotation, box[3:], gid)}
        accepted = set()
        for i in before:
            world.data.geom_xpos[world.probe] = points[i]
            distance = world.mj.mj_geomDistance(
                world.model, world.data, world.probe, gid, margin[i] + 0.00002, None
            )
            if distance <= margin[i]:
                accepted.add(i)
        self.assertTrue(accepted)
        self.assertLess(len(after), len(before))
        self.assertLessEqual(accepted, after)

    def test_stationary_views_allow_partial_overlap_but_reject_seen_empty_space(self):
        import numpy as np

        from roz.tools.verification.common.destination_identity import compare_stationary_views

        def calibration(x):
            transform = np.eye(4)
            transform[0, 3] = x
            return {
                "T_base_from_camera": transform,
                "intrinsics": [[160, 0, 64], [0, 160, 64], [0, 0, 1]],
            }

        observations = {
            key: {
                "capture_id": key,
                "branch": "main",
                "scene_revision": i,
                "calibration_sha256": key,
                "calibration": calibration(i * 0.04),
            }
            for i, key in enumerate(("initial", "current"))
        }
        depth = np.full((128, 128), 0.5)
        captures = {key: {"depth": depth.copy()} for key in observations}
        runtime = SimpleNamespace(
            branch="main",
            scene_revision=1,
            measurements=SimpleNamespace(observations=observations),
            sensing=SimpleNamespace(captures=captures),
        )
        x, y = np.meshgrid(np.arange(-0.075, 0.076, 0.003), np.arange(-0.06, 0.061, 0.003))
        grid = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, 0.5)))
        first = grid[grid[:, 0] < 0.025]
        second = grid[grid[:, 0] > -0.025]
        left, right = {"obs_id": "initial"}, {"obs_id": "current"}
        evidence = compare_stationary_views(runtime, left, right, first, second)
        self.assertIsNotNone(evidence)
        self.assertGreater(min(evidence["shared_cells"]), 40)

        # 一小块表面可继续重叠，但新面在历史的可见净空中，不应关联。
        moved = second.copy()
        moved[moved[:, 0] >= 0.025, 2] = 0.468
        self.assertIsNone(compare_stationary_views(runtime, left, right, first, moved))
        runtime.branch = "restored"
        self.assertIsNone(compare_stationary_views(runtime, left, right, first, second))

    def test_held_observation_rechecks_shorter_labels_with_same_identity_gate(self):
        from roz.functions.evidence.manipulation_evidence import Manipulation

        prompts = []

        def measure_with_prompt(obs_id, target, prompt):
            self.assertEqual((obs_id, target), ("fresh", "blue soup can"))
            prompts.append(prompt)
            return {"status": "PASS", "candidates": [prompt]}

        def compare(target_id, reference_id, phase, evidence):
            self.assertEqual((target_id, reference_id, phase), (8, "grasped", "while_held"))
            if evidence["candidates"] == ["can"]:
                return {"status": "PASS", "candidate_id": "current"}
            return {"status": "UNKNOWN"}

        probe = object.__new__(Manipulation)
        probe.runtime = SimpleNamespace(
            measurements=SimpleNamespace(measure_with_prompt=measure_with_prompt)
        )
        probe.evidence = []
        probe.measure = lambda *_args, **_kwargs: {
            "status": "PASS",
            "obs_id": "fresh",
            "candidates": [],
        }
        probe.match_candidates = compare
        outcome = probe.match(
            8, "grasped", "while_held", "robot0_eye_in_hand", "blue soup can", prompt_fallback=True
        )
        self.assertEqual(outcome["candidate_id"], "current")
        self.assertEqual(prompts, ["blue can", "can"])

    def test_tracking_keeps_junctions_and_contact_waypoints(self):
        from roz.tools.action.single.tracking import tracking_waypoints

        path = [[0, 0], [0.03, 0], [0.06, 0], [0.06, 0.03], [0.06, 0.06]]
        plan = dict(target_pose={}, waypoints=path)
        self.assertEqual(tracking_waypoints(plan, -1), path[::2])
        self.assertEqual(tracking_waypoints({**plan, "contact_region": {"id": "box"}}, -1), path)
        self.assertEqual(tracking_waypoints(plan, 1), path)
        self.assertEqual(tracking_waypoints({**plan, "method": "PyRoki 定向直线平移"}, -1), path)

    def test_continuous_approach_keeps_reversals_and_checks_bounded_command(self):
        import numpy as np

        from roz.tools.action.single.tracking import (
            bounded_command,
            collinear_sections,
            free_pose_step_bounds,
        )

        points = [[0, 0], [0.05, 0], [0.10, 0], [0.05, 0], [0.05, 0.05], [0.05, 0.10]]
        self.assertEqual(collinear_sections(points), [points[0], points[2], points[3], points[5]])
        observation = dict(
            joints=[0.0, 0.0], control_spec=dict(output_min=[-0.05, -0.02], output_max=[0.05, 0.02])
        )
        plan = dict(target_pose={}, preview_grasp=True)
        bounds = free_pose_step_bounds(plan, -1, observation)
        np.testing.assert_allclose(
            bounded_command(np.array([0.0, 0.0]), [0.12, 0.12], bounds), [0.02, 0.02]
        )
        self.assertIsNone(
            free_pose_step_bounds({**plan, "contact_region": {"id": "box"}}, -1, observation)
        )
        self.assertIsNone(
            free_pose_step_bounds(
                {**plan, "held_profile": {"candidate_id": "held"}}, -1, observation
            )
        )

    def test_descent_rescan_requires_current_finger_depth_contact(self):
        from roz.tools.planning.single.approach import descent_sensor_contact

        plan = {
            "status": "PASS",
            "plan_id": "descent",
            "target_pose": {"frame": "base"},
            "waypoints": [[0], [0.2]],
            "contact_region": {"candidate_id": "target"},
        }
        contact = {"source": "RGB-D 占用体素内实测点", "robot_geom": "gripper0_finger1_collision"}
        stopped = {
            "status": "FAIL",
            "plan_id": "descent",
            "actual_steps": 42,
            "contacts": [contact],
        }
        self.assertTrue(descent_sensor_contact(plan, stopped))
        self.assertFalse(descent_sensor_contact(plan, {**stopped, "plan_id": "another"}))
        self.assertFalse(descent_sensor_contact(plan, {**stopped, "actual_steps": 0}))
        self.assertFalse(
            descent_sensor_contact(plan, {**stopped, "contacts": [contact, {"source": "self"}]})
        )
        self.assertFalse(
            descent_sensor_contact({**plan, "held_profile": {"candidate_id": "held"}}, stopped)
        )

    def test_equal_lift_uncertainty_prefers_materially_shorter_checked_approach(self):
        from roz.tools.planning.single.control import SensorMotion

        runtime = SimpleNamespace(guard=lambda: None, event=lambda *_a, **_kw: {"id": 3})
        motion = SensorMotion(runtime)
        data = [
            {
                "status": "PASS",
                "plan_id": str(i),
                "preview_grasp": {"frame": "base"},
                "waypoints": [[0, 0], [distance, 0]],
                "lift_preview": {"status": "UNKNOWN", "reason": "同一遮挡"},
            }
            for i, distance in enumerate((3.3, 0.65, 0.3))
        ]
        choices = [{"target_pose": {"frame": "base"}} for _ in data]
        with patch.object(motion, "plan_motion", side_effect=data) as call:
            outcome = motion.plan_candidates(choices)
        self.assertEqual(outcome["selected_index"], 1)
        self.assertEqual(call.call_count, 2)

        different_evidence = {
            **data[1],
            "lift_preview": {"status": "UNKNOWN", "reason": "不同原因"},
        }
        with patch.object(motion, "plan_motion", side_effect=[data[0], different_evidence]):
            self.assertEqual(motion.plan_candidates(choices)["selected_index"], 0)

        supported_longer = {
            **data[1],
            "waypoints": [[0, 0], [4, 0]],
            "lift_preview": {"status": "PASS"},
        }
        with patch.object(motion, "plan_motion", side_effect=[data[0], supported_longer]):
            self.assertEqual(motion.plan_candidates(choices)["selected_index"], 1)

    def test_linear_motion_validates_intermediate_states_without_detour(self):
        import numpy as np

        from roz.tools.planning.single.approach import linear_path

        orientation = np.eye(3)
        hardware = SimpleNamespace(evaluate=lambda q: (np.asarray(q), orientation, None))
        planned_goal = np.array([0.025, 0.0, 0.0])
        model = SimpleNamespace(
            hardware=hardware, world=None, current_q=np.zeros(3), collisions=lambda q: []
        )

        def solve(_, __, target, *, start):
            self.assertEqual(target["quaternion_wxyz"], [1, 0, 0, 0])
            return {"status": "PASS", "joints": target["position"]}

        with (
            patch(
                "roz.functions.kinematics.pose_ik.world_target",
                return_value=(planned_goal, orientation, [1, 0, 0, 0, *planned_goal]),
            ),
            patch("roz.functions.kinematics.pose_ik.inverse_kinematics", side_effect=solve),
        ):
            plan = linear_path("unused", model, {}, lambda: None)
            self.assertEqual(plan["status"], "PASS")
            self.assertEqual(plan["collision_checks"], 13)
            np.testing.assert_allclose(
                np.asarray(plan["waypoints"])[:, 0], np.linspace(0, 0.025, 4)
            )
            model.collisions = lambda q: [{"source": "measured"}] if q[0] > 0.016 else []
            blocked = linear_path("unused", model, {}, lambda: None)
            self.assertEqual(blocked["status"], "FAIL")
            self.assertNotIn("waypoints", blocked)

    def capture(self):
        import numpy as np

        return {
            "metadata": {
                "capture_id": "plane",
                "calibration": {
                    "width": 64,
                    "height": 64,
                    "intrinsics": [[40, 0, 32], [0, 40, 32], [0, 0, 1]],
                    "world_position": [0, 0, 1],
                    "world_rotation": np.eye(3).tolist(),
                    "camera_convention": "mujoco_opengl",
                    "image_origin": "top_left",
                },
            },
            "depth": np.ones((64, 64)),
        }

    def test_free_surface_and_hidden_volume_are_distinct(self):
        from roz.tools.planning.common.scene import SensorScene

        scene = SensorScene([self.capture()], 0.025)
        self.assertEqual(scene.sphere([0, 0, 0.3])["status"], "PASS")
        self.assertEqual(scene.sphere([0, 0, 0.01])["status"], "FAIL")
        self.assertEqual(scene.sphere([0, 0, -0.2])["status"], "UNKNOWN")

    def test_identical_depth_reuses_filtering_but_preserves_source_frames(self):
        import numpy as np

        from roz.tools.planning.common.scene import SensorScene

        first = self.capture()
        first["metadata"].update(calibration_sha256="same-camera", sha256={"depth_m.npy": "same"})
        same = {**first, "metadata": {**first["metadata"], "capture_id": "duplicate"}}
        different = {
            **same,
            "metadata": {**first["metadata"], "capture_id": "different"},
            "depth": np.full((64, 64), 0.9),
        }
        hardware = SimpleNamespace()

        def keep_all(points, position, **kwargs):
            return np.zeros(len(points), dtype=bool)

        with patch.object(hardware, "visible_self_mask", create=True, side_effect=keep_all) as mask:
            scene = SensorScene([first, same, different], hardware=hardware)
        self.assertEqual(mask.call_count, 2)
        self.assertEqual([view[4] for view in scene.views], ["plane", "duplicate", "different"])
        np.testing.assert_array_equal(scene.points[:4096], scene.points[4096:8192])
        self.assertFalse(np.array_equal(scene.points[:4096], scene.points[8192:]))
        self.assertEqual(scene.sphere([2, 0, 0.3])["status"], "UNKNOWN")
        self.assertEqual(SensorScene([]).sphere([0, 0, 0.3])["status"], "UNKNOWN")

    def test_proxy_samples_are_on_sphere_or_center(self):
        import numpy as np

        from roz.tools.planning.common.scene import SensorScene

        scene = SensorScene([self.capture()])
        radii = np.linalg.norm(scene.offsets, axis=1)
        self.assertEqual(len(radii), 27)
        self.assertEqual(sum(radii == 0), 1)
        np.testing.assert_allclose(radii[radii > 0], scene.radius, atol=1e-12)

    def test_joint_drift_rejects_plan_before_any_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.tool("capture", {})
            plan = r.tool("plan_joint_path", dict(joints=[0.05, 0, 0.3]))
            r.backend.q[0] += 0.02
            result = r.tool("execute_joint_path", dict(plan_id=plan["plan_id"], max_steps=20))
            self.assertEqual(result["status"], "UNKNOWN")
            self.assertAlmostEqual(result["start_difference_rad"][0], 0.02)
            self.assertEqual(r.actions, 0)

    def runtime(self, root):
        import numpy as np

        capture = self.capture()

        class Hardware:
            limits = np.array([[-1, 1]] * 3)
            hardware_sha256 = "fixture-hardware"

            def __init__(self, q):
                self.current_q = np.array(q)
                self.data = SimpleNamespace(qpos=self.current_q.copy())

            def evaluate(self, q):
                return np.array(q), np.eye(3), np.vstack((np.eye(3), np.zeros((3, 3))))

            def collisions(self, q):
                return []

        class Robot(Tabletop):
            controller_name = "JOINT_POSITION"

            def __init__(self):
                super().__init__(1, 100)
                self.q = np.array([0.0, 0.0, 0.3])
                self.home_joints = self.q.copy()

            def observe(self):
                return {
                    **super().observe(),
                    "joints": self.q.tolist(),
                    "eef": self.q.tolist(),
                    "gripper_qpos": [0.04, -0.04],
                    "gripper_model": "PandaGripper",
                    "cameras": ["agentview"],
                    "controller": "JOINT_POSITION",
                }

            def step(self, action):
                self.q += np.array(action[:3]) * 0.02
                return self.observe()

            def capture_rgbd(self, camera):
                return (
                    np.zeros((64, 64, 3), dtype=np.uint8),
                    capture["depth"],
                    capture["metadata"]["calibration"],
                    0.0,
                )

            def joint_action(self, target, gripper):
                return np.clip((np.array(target) - self.q) / 0.02, -1, 1).tolist() + [gripper]

        robot = Robot()
        r = Runtime(root, robot, Limits(100, 3, 60, 10))
        r.motion._model = lambda: Hardware(robot.q)
        # Any accidental fallback into the old privileged model/check is fatal.
        robot.kinematic_model = lambda: (_ for _ in ()).throw(
            AssertionError("native geometry forbidden")
        )
        robot.check = lambda p: (_ for _ in ()).throw(AssertionError("native predicate forbidden"))
        return r

    def test_gripper_preset_uses_encoder_feedback_and_accounts_for_hold_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.backend.grasp_prior = {"maximum_opening_m": 0.08}
            controls = []
            original_observe, original_step = r.backend.observe, r.backend.step
            opening = 0.080

            def observe():
                return {**original_observe(), "gripper_qpos": [opening / 2, -opening / 2]}

            def step(action):
                nonlocal opening
                controls.append(action[-1])
                opening -= action[-1] * 0.010
                return original_step(action)

            r.backend.observe = observe
            r.backend.step = step
            result = r.tool("gripper", {"command": "preset", "opening_m": 0.040, "max_steps": 35})
            self.assertEqual(result["status"], "PASS")
            self.assertAlmostEqual(result["opening_m"], 0.040)
            self.assertEqual(controls, [1, 0, 0, 0, 0, 0, 0] * 4)
            self.assertEqual(result["actual_steps"], r.actions_confirmed)

    def test_plan_track_and_home_use_sensor_evidence_and_charge_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.backend.name = "libero-task:libero_10:0:joint"
            self.assertEqual(
                r.tool("plan_joint_path", {"joints": [0.05, 0, 0.3]})["status"], "UNKNOWN"
            )
            r.tool("capture", {})
            plan = r.tool("plan_joint_path", {"joints": [0.05, 0, 0.3]})
            self.assertEqual(plan["status"], "PASS", plan)
            self.assertEqual(plan["backend"], "libero")
            self.assertEqual(r.motion.plans[plan["plan_id"]]["backend"], r.backend.name)
            result = r.tool("execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 20})
            self.assertEqual(result["status"], "PASS", result)
            self.assertGreater(result["actual_steps"], 0)
            self.assertEqual(r.actions, r.actions_confirmed)
            self.assertNotIn("cube", result["actual"])
            self.assertEqual(
                r.tool("execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 20})[
                    "status"
                ],
                "UNKNOWN",
            )
            used = r.actions
            home = r.tool("go_home", {"max_steps": 20})
            self.assertEqual(home["status"], "PASS", home)
            self.assertGreater(r.actions, used)

    def test_open_tracking_reuses_depth_and_refetches_before_advancing_from_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.tool("capture", {})
            plan = r.tool("plan_joint_path", {"joints": [0.28, 0, 0.3]})
            self.assertEqual(plan["status"], "PASS", plan)
            motion = r.sensor_motion
            make_model = motion.model
            refreshed_at = []

            def visible_model(*args, **kwargs):
                model = make_model(*args, **kwargs)
                view_step = r.actions
                refreshed_at.append(view_step)
                collisions = model.collisions

                def check(joints):
                    if r.actions >= 2 and view_step == 0:
                        return [{"status": "UNKNOWN"}]
                    return collisions(joints)

                model.collisions = check
                return model

            with patch.object(motion, "model", side_effect=visible_model):
                result = r.tool("execute_joint_path", {"plan_id": plan["plan_id"], "max_steps": 25})
            self.assertEqual(result["status"], "PASS", result)
            self.assertEqual(refreshed_at[:2], [0, 2])
            self.assertEqual(refreshed_at[2:], list(range(7, r.actions + 1, 5)))
            self.assertEqual(r.actions, result["actual_steps"])
            self.assertEqual(result["tracking_checks"]["on_demand_refreshes"], 1)

    def test_sample_checks_only_reuse_identical_encoders_and_scene(self):
        import numpy as np
        from roz.tools.action.single.tracking import CollisionChecks

        hardware = SimpleNamespace(
            q_indices=np.array([0]), data=SimpleNamespace(qpos=np.array([0.0, 0.04]))
        )
        seen = []
        model = SimpleNamespace(
            hardware=hardware,
            current_q=np.array([0.0]),
            collisions=lambda q: seen.append(q.copy()) or [],
        )
        checks = CollisionChecks()
        checks.sample(model, [0.1])
        checks.sample(model, [0.1])
        self.assertEqual(len(seen), 5)
        hardware.data.qpos[1] = 0.035
        checks.sample(model, [0.1])
        checks.refreshed()
        checks.sample(model, [0.1])
        self.assertEqual(len(seen), 15)
        self.assertEqual(checks.stats["samples_reused"], 5)

    def test_background_destination_uses_fresh_depth_and_never_waits(self):
        from threading import Event
        import numpy as np
        from roz.functions.geometry.destination_preparation import DestinationPreparation

        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            captured = r.tool("capture", {})
            initial = r.measurements.current(captured["obs_id"])
            initial["metadata"]["calibration"]["T_base_from_camera"] = np.eye(4).tolist()
            mask = np.ones(initial["depth"].shape, dtype=bool)
            item = r.measurements.save(initial, mask, 1.0, "fixture", "surface", 1)
            entered, finish = Event(), Event()

            def fit(points, relation):
                import time

                begin = time.monotonic()
                entered.set()
                if not finish.wait(3):
                    raise TimeoutError("test did not advance foreground")
                return {"relation": relation}, begin, time.monotonic()

            with patch(
                "roz.functions.geometry.destination_preparation.prepare_region", side_effect=fit
            ):
                job = DestinationPreparation(r, item["candidate_id"], "on")
                try:
                    self.assertTrue(entered.wait(2))
                    self.assertEqual(job.confirm(item["obs_id"])["status"], "UNKNOWN")
                    finish.set()
                    job.future.result(timeout=3)
                    new = r.tool("capture", {})["obs_id"]
                    r.measurements.current(new)["metadata"]["calibration"]["T_base_from_camera"] = (
                        np.eye(4).tolist()
                    )
                    adopted = job.confirm(new)
                    self.assertEqual(adopted["status"], "PASS")
                    self.assertEqual(
                        r.measurements.for_planning(adopted["candidate_id"])["obs_id"], new
                    )
                    sharper = r.tool("capture", {})["obs_id"]
                    r.sensing.captures[sharper]["metadata"]["calibration_sha256"] = (
                        "other-resolution"
                    )
                    adopted = job.confirm(sharper)
                    self.assertEqual(adopted["status"], "PASS")
                    self.assertEqual(
                        r.measurements.for_planning(adopted["candidate_id"])["obs_id"], new
                    )
                    r.sensing.captures[new]["depth"] = np.full((64, 64), 0.85)
                    self.assertEqual(job.confirm(new)["status"], "UNKNOWN")
                    self.assertEqual(job.confirm(sharper)["status"], "UNKNOWN")
                    r.scene_revision += 1
                    self.assertEqual(job.confirm(new)["status"], "UNKNOWN")
                finally:
                    finish.set()
                    job.close()

    def test_bad_depth_or_occluded_goal_never_passes_planning(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.tool("capture", {})
            self.assertEqual(
                r.tool("check_collision", {"joints": [0, 0, -0.2]})["status"], "UNKNOWN"
            )
            self.assertEqual(
                r.tool("plan_joint_path", {"joints": [0, 0, -0.2]})["status"], "UNKNOWN"
            )
            self.assertEqual(r.tool("check_collision", {"joints": [0, 0, 0.005]})["status"], "FAIL")
            self.assertEqual(r.tool("plan_joint_path", {"joints": [3, 0, 0.3]})["status"], "FAIL")

    def test_destination_reference_reloads_after_a_stage_and_cache_eviction(self):
        import numpy as np

        from roz.functions.geometry.destination_preparation import DestinationPreparation

        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            first_id = r.tool("capture", {})["obs_id"]
            frame = r.measurements.current(first_id)
            # 沿用此传感器的 RGB 和原生深度，只补齐测试夹具内的坐标约定。
            frame["metadata"]["calibration"]["T_base_from_camera"] = np.eye(4).tolist()
            item = r.measurements.save(
                frame, np.ones(frame["depth"].shape, dtype=bool), 1.0, "fixture", "container", 1
            )
            r.sensing.captures.pop(first_id)
            r.scene_revision += 1
            self.assertIsNone(r.measurements.current(first_id))
            with patch(
                "roz.functions.geometry.destination_preparation.prepare_region",
                return_value=({"relation": "on"}, 0.0, 0.0),
            ) as fit:
                job = DestinationPreparation(r, item["candidate_id"], "on")
                try:
                    job.future.result(timeout=3)
                    new_id = r.tool("capture", {})["obs_id"]
                    new = r.measurements.current(new_id)
                    new["metadata"]["calibration"]["T_base_from_camera"] = np.eye(4).tolist()
                    reused = job.confirm(new_id)
                    self.assertEqual(reused["status"], "PASS")
                    self.assertEqual(
                        r.measurements.for_planning(reused["candidate_id"])["obs_id"], new_id
                    )
                    next_place = DestinationPreparation(r, item["candidate_id"], "on")
                    try:
                        self.assertEqual(next_place.confirm(new_id)["status"], "PASS")
                        self.assertEqual(fit.call_count, 1)
                    finally:
                        next_place.close()
                    new["depth"] = np.full(new["depth"].shape, 0.85)
                    self.assertEqual(job.confirm(new_id)["status"], "UNKNOWN")
                finally:
                    job.close()
                    self.assertNotIn(first_id, r.sensing.captures)

    def test_carry_candidates_share_rejected_start_only_for_same_payload(self):
        from roz.tools.planning.single.control import SensorMotion

        runtime = SimpleNamespace(guard=lambda: None, event=lambda *a, **kw: {"id": 4})
        motion = SensorMotion(runtime)
        candidates = [
            {"target_pose": {"position": [i, 0, 0]}, "held_candidate_id": payload}
            for i, payload in enumerate(("same", "same", "other"))
        ]
        blocked = {"status": "FAIL", "collision_endpoint": "start", "evidence_event": 1}
        success = {"status": "PASS", "plan_id": "available"}
        with patch.object(motion, "plan_motion", side_effect=[blocked, success]) as plan:
            result = motion.plan_candidates(candidates)
        self.assertEqual(plan.call_count, 2)
        self.assertEqual(result["selected_index"], 2)
        self.assertEqual(result["attempts"][1]["status"], "NOT_CHECKED")
        self.assertEqual(result["attempts"][1]["evidence_event"], 1)

    def test_alternative_plans_reuse_only_current_obstacle_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.tool("capture", {})
            a = r.tool("plan_joint_path", {"joints": [0.05, 0, 0.3]})
            b = r.tool("plan_joint_path", {"joints": [0.08, 0, 0.3]})
            self.assertEqual((a["status"], b["status"]), ("PASS", "PASS"))
            self.assertFalse(a["reused_obstacle_geometry"])
            self.assertTrue(b["reused_obstacle_geometry"])
            self.assertEqual(a["capture_ids"], b["capture_ids"])
            sentinel = b"test-only"
            r.sensor_motion.empty_motion_samples[sentinel] = True
            r.tool("capture", {})
            c = r.tool("plan_joint_path", {"joints": [0.08, 0, 0.3]})
            self.assertFalse(c["reused_obstacle_geometry"])
            self.assertEqual(len(c["capture_ids"]), 2)
            self.assertNotIn(sentinel, r.sensor_motion.empty_motion_samples)
            r.sensor_motion.empty_motion_samples[sentinel] = True
            r.backend.q[0] += 0.01
            d = r.tool("plan_joint_path", {"joints": [0.08, 0, 0.3]})
            self.assertFalse(d["reused_obstacle_geometry"])
            self.assertNotIn(sentinel, r.sensor_motion.empty_motion_samples)

    def test_collision_queries_reuse_same_scene_and_invalidate_after_observation(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            r.tool("capture", {})
            args = {"joints": [0, 0, 0.005]}
            first = r.tool("check_collision", args)
            second = r.tool("check_collision", args)
            self.assertFalse(first.pop("reused_obstacle_geometry"))
            self.assertTrue(second.pop("reused_obstacle_geometry"))
            self.assertEqual(first, second)
            r.tool("capture", {})
            self.assertFalse(r.tool("check_collision", args)["reused_obstacle_geometry"])

    def test_prechecked_contact_requires_shared_local_surface_from_current_frame(self):
        import numpy as np
        from roz.tools.planning.single.approach import recheck_contact

        with tempfile.TemporaryDirectory() as tmp:
            r = self.runtime(Path(tmp) / "run")
            x, y = np.meshgrid(np.linspace(-0.012, 0.012, 8), np.linspace(-0.009, 0.009, 8))
            patch_points = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, 0.3)))
            r.measurements.candidates["original"] = {"points": patch_points}
            current = {"points": patch_points + [0, 0, 0.001]}
            target = {"position": [0, 0, 0.3]}
            with (
                patch.object(r.measurements, "for_planning", return_value=current),
                patch(
                    "roz.tools.perception.common.measurement.read_points",
                    side_effect=lambda _, item: item["points"],
                ),
            ):
                region = recheck_contact(r, {"candidate_id": "original"}, "new", target)
                self.assertEqual(region["candidate_id"], "new")
                self.assertEqual(region["verified_contact_points"], len(patch_points))
                current["points"] = patch_points + [0, 0, 0.012]
                with self.assertRaises(ValueError):
                    recheck_contact(r, {"candidate_id": "original"}, "moved", target)


if __name__ == "__main__":
    unittest.main()
