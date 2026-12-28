"""只使用合成 RGB-D 与合成机械臂。"""

from importlib.util import find_spec
import unittest


@unittest.skipUnless(all(find_spec(m) for m in ("numpy", "scipy", "cv2")), "视觉依赖")
class GeometryTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        rgb = np.zeros((60, 80, 3), np.uint8)
        rgb[15:35, 10:60] = 200
        self.camera = dict(
            rgb=rgb,
            depth=np.full((60, 80), 1000),
            intrinsic_cv=np.diag([100, 100, 1]),
            extrinsic_cv=np.eye(4),
        )

    def test_view_margin_tracks_projection_not_pixel_values(self):
        from roz.functions.geometry.view_projection import view_margin

        self.assertAlmostEqual(view_margin(self.camera, [0.1, 0.2, 1]), 0.1)
        self.assertAlmostEqual(view_margin(self.camera, [0.2, 0.4, 2]), 0.2)
        self.camera["rgb"][:] = 0
        self.assertAlmostEqual(view_margin(self.camera, [0.79, 0.2, 1]), 0.0)
        self.assertLess(view_margin(self.camera, [0.2, 0.61, 1]), 0)
        self.assertLess(view_margin(self.camera, [0, 0, -1]), 0)
        self.camera["extrinsic_cv"][0, 3] = -0.3
        self.assertAlmostEqual(view_margin(self.camera, [0.1, 0.2, 1]), -0.2)
        self.camera["intrinsic_cv"][:] = 0
        with self.assertRaisesRegex(ValueError, "标定"):
            view_margin(self.camera, [0.1, 0.2, 1])

    def test_visible_rim_changes_with_sensor_only(self):
        import numpy as np
        from roz.tools.perception.common.basket import measure_rim

        y, x = np.indices((151, 151)) - 75
        camera = dict(
            intrinsic_cv=np.array([[1000, 0, 75], [0, 1000, 75], [0, 0, 1]]),
            extrinsic_cv=np.array([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, 1]]),
        )
        box = [[0, 0], [150, 150]]
        for yaw, offset, short in [(0, 0, 32), (30, -6, 32), (90, 8, 32), (0, 0, 55)]:
            c, s = np.cos(np.deg2rad(yaw)), np.sin(np.deg2rad(yaw))
            radius = np.hypot(((x - offset) * c - y * s) / 55, ((x - offset) * s + y * c) / short)
            camera["depth"] = np.where((radius >= 0.90) & (radius <= 1), 900, 1000)
            a = measure_rim(camera, box)
            np.testing.assert_allclose(a["center"], [offset * 0.0009, 0, 0.1], atol=0.001)
            np.testing.assert_allclose(a["outer_span"], [0.099, short * 0.0018], atol=0.002)
            self.assertEqual(a["visible_sectors"], 16)
            if short == 55:
                self.assertIsNone(a["axis_deg"])
            else:
                self.assertLess(abs((a["axis_deg"] - yaw + 90) % 180 - 90), 2)
            camera.update(contact=False, object_pose=object(), reward=5)
            self.assertEqual(measure_rim(camera, box), a)

    def test_rim_rejects_solid_partial_or_invalid_observations(self):
        import numpy as np
        from roz.tools.perception.common.basket import measure_rim

        camera = self.camera
        camera["extrinsic_cv"] = np.diag([1, -1, -1, 1])
        for corners in (
            [],
            [[2, 3], [2, 31]],
            [[-1, 0], [15, 20]],
            [[3, True], [17, 18]],
            [[0, 0], [80, 60]],
        ):
            with self.assertRaises(ValueError):
                measure_rim(camera, corners)
        v, u = np.indices((60, 80))
        d = np.hypot(u - 40, v - 30)
        for mask in (d < 22, (d > 20) & (d < 24) & (u < 40), d < 0):
            camera["depth"] = np.where(mask, 900, 1000)
            with self.assertRaises(ValueError):
                measure_rim(camera, [[0, 0], [79, 59]])
        camera["depth"][:] = 0
        with self.assertRaises(ValueError):
            measure_rim(camera, [[0, 0], [79, 59]])

    def test_patch_and_axis(self):
        from roz.functions.geometry.visible_instances import instances
        from roz.functions.geometry.object_pose import grasps

        (item,) = instances(self.camera, None, "", [20, 20])
        self.assertAlmostEqual(item["center"][0], 0.345, places=2)
        self.assertEqual(len(grasps(item)), 3)
        self.assertEqual(item["axis"], 0)
        self.assertEqual(item["source"], "patch")

    def test_reject_background_and_missing_depth(self):
        from roz.functions.geometry.visible_instances import instances

        for pixel in ([0, 0], [-1, 1], [81, 1]):
            with self.assertRaises(ValueError):
                instances(self.camera, None, "", pixel)
        self.camera["depth"][:] = 0
        self.assertFalse(instances(self.camera, None, "absent"))
        with self.assertRaises(ValueError):
            instances(self.camera, None, "", [20, 20])

    def test_attachment_rotation(self):
        import numpy as np
        from roz.functions.geometry.object_pose import attachment

        r = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        local = attachment([0.1, 0.1, 0.5], np.array([0, 0.1, 0.5]), r)
        np.testing.assert_allclose(local, [0, -0.1, 0])

    def test_relations(self):
        from roz.functions.geometry.object_pose import relations

        a = dict(center=[0, 0, 0.55], span=[0.1, 0.05, 0.1], axis=0)
        b = dict(center=[0, 0, 0.49], span=[0.2, 0.2, 0.02], axis=90)
        self.assertEqual(relations(a, b)["coverage"], 1)
        self.assertEqual(relations(a, b)["gap_z"], 0)
        b["center"][0] = 1
        self.assertEqual(relations(a, b)["coverage"], 0)

    def test_compensated_plan_and_trial(self):
        import numpy as np
        from roz.benchmarks.robotwin.control import Control
        from roz.functions.geometry.object_pose import placement

        class Arm:
            def fk(self, q):
                return q, np.eye(3)

            def frame(self, target, tilt):
                return np.eye(3)

            def solve(self, target, q, tilt):
                return np.asarray(target[:3])

            def inverse(self, point, r, q):
                return point

            def in_workspace(self, point):
                return True

        q = dict(left=np.array([0.0, 0.0, 1.0, 0.0]), right=np.array([0.0, 0.0, 1.0, 1.0]))
        c = Control({s: Arm() for s in q}, q.__getitem__)
        a = dict(center=[0.05, 0, 1], span=[0.15, 0.05, 0.04], clipped=False)
        b = dict(center=[0.2, 0, 0.8], span=[0.1, 0.1, 0], clipped=False)
        path, meta = placement(c, "left", a, b)
        self.assertAlmostEqual(path[-1][0], 0.15)
        opening = next(i for i, x in enumerate(path) if x[3] == 1)
        self.assertGreater(opening, 0)
        self.assertTrue(all(x[3] == 1 for x in path[opening:]))
        self.assertGreater(path[-1][2], path[opening][2])
        self.assertEqual(path[-1][3], 1)
        self.assertEqual(q["left"][0], 0)
        self.assertAlmostEqual(c.trial("both")[-1][2], 1.032)
        with self.assertRaises(ValueError):
            placement(c, "right", a, b)

    def test_open_and_handover_are_distinct(self):
        from roz.benchmarks.robotwin.control import Control
        import numpy as np

        q = {"left": np.array([0.0, 0.0]), "right": np.array([0.0, 1.0])}
        c = Control({}, q.__getitem__)
        with self.assertRaises(ValueError):
            c.release("left")
        self.assertEqual(c.open_hand("left")[0].tolist(), [0.0, 1.0, 0.0, 1.0])
        self.assertEqual(q["left"][-1], 0.0)

    def test_alignment_uses_unique_visible_match(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        import numpy as np
        from roz.benchmarks.robotwin.objects import Objects

        arm = SimpleNamespace(fk=lambda q: (np.zeros(3), np.eye(3)))
        control = SimpleNamespace(arms={"right": arm}, read=lambda s: np.zeros(7))
        a = dict(axis=None, center=[0.02, 0.0, 0.0], span=[0.1, 0.03, 0.03], clipped=False)
        o = Objects()
        o.segmenter = object()
        o.items = {
            1: a,
            2: dict(center=[0.0, 0.0, 0.0], axis=None, span=[0.05, 0.05, 0.01]),
        }
        o.labels = {1: "item"}
        args = dict(side="right", item=1, goal=2)
        plan = dict(offset_tool=[0, 0, 0])
        with patch("roz.benchmarks.robotwin.objects.instances", return_value=[a, a]):
            self.assertEqual(o.refine(control, {}, args, plan)[1]["status"], "uncertain")
        with (
            patch("roz.benchmarks.robotwin.objects.instances", return_value=[a]),
            patch("roz.benchmarks.robotwin.objects.placement", return_value=([1], {})),
        ):
            self.assertEqual(o.refine(control, {}, args, plan)[1]["status"], "corrected")

    def test_reanchor_rejects_distant_support(self):
        from unittest.mock import patch
        from roz.benchmarks.robotwin.objects import Objects

        o = Objects()
        o.items = {
            1: {},
            2: dict(center=[0.0, 0.0, 0.0], box=[0, 0, 5, 5], span=[0.1, 0.1, 0.0]),
        }
        o.labels = {2: "surface"}
        other = dict(o.items[2], center=[1.0, 0.0, 0.0], clipped=False)
        with patch("roz.benchmarks.robotwin.objects.instances", return_value=[other]):
            self.assertEqual(
                o.reanchor(None, {}, {"item": 1, "goal": 2}, {})[1]["status"],
                "ambiguous",
            )

    def test_color_proposal_requires_explicit_color(self):
        from roz.functions.geometry.visible_instances import color_candidates

        self.camera["rgb"][15:35, 10:60] = [240, 10, 10]
        self.assertEqual(color_candidates(self.camera, "cup"), [])
        self.assertEqual(color_candidates(self.camera, "green cup"), [])
        (item,) = color_candidates(self.camera, "red cup")
        self.assertEqual(item["source"], "color_only")

    def test_side_grasp_follows_base_yaw(self):
        from scipy.spatial.transform import Rotation
        from types import SimpleNamespace
        from roz.functions.geometry.object_pose import level_target

        r = Rotation.from_euler("y", 30, degrees=True).as_matrix()
        turned = Rotation.from_euler("z", 25, degrees=True).as_matrix() @ r
        yaw, tilt = level_target(
            SimpleNamespace(frame=lambda target, tilt: turned), r, [0.2, 0.3, 1.0]
        )
        self.assertAlmostEqual(yaw, 115.0)
        self.assertAlmostEqual(tilt, 60.0)

    def test_occlusion_requires_consistent_depth_and_position(self):
        from roz.benchmarks.robotwin.objects import Objects

        o = Objects()
        o.observe(self.camera)
        o.segmenter = object()
        plane = dict(center=[0.0, 0.0, 0.0], span=[0.12, 0.11, 0.001], box=[20, 20, 40, 40])
        o.planes["flat"] = plane
        self.assertFalse(o.support(self.camera, "flat", []))
        self.camera["depth"][:] = 700
        self.assertEqual(o.support(self.camera, "flat", [])[0]["source"], "earlier_plane_occluded")
        moved = dict(plane, center=[0.3, 0.0, 0.0])
        self.assertEqual(o.support(self.camera, "flat", [moved]), [moved])
        self.assertFalse(o.support(self.camera, "flat", []))

    def test_partial_track_only_when_closed_and_close(self):
        import numpy as np
        from types import SimpleNamespace
        from roz.benchmarks.robotwin.objects import Objects

        grip = {"right": 0.0}
        arm = SimpleNamespace(fk=lambda q: (np.zeros(3), np.eye(3)))
        control = SimpleNamespace(
            arms={"right": arm}, read=lambda s: np.zeros(7), grips=lambda: grip
        )
        obj = dict(
            center=[0.0, 0.0, 0.03],
            span=[0.05, 0.04, 0.13],
            clipped=False,
            source="sam3",
        )
        o = Objects()
        o.items = {1: obj}
        o.labels = {1: "item"}
        o.remember(control, "right")
        part = dict(obj, clipped=True, center=[0.0, 0.0, 0.0])
        self.assertEqual(o.estimated(control, "right", part, "item")["source"], "tracked_partial")
        self.assertTrue(
            o.estimated(control, "right", dict(part, center=[1.0, 0.0, 0.0]), "item")["clipped"]
        )
        grip["right"] = 1.0
        self.assertTrue(o.estimated(control, "right", part, "item")["clipped"])
