import unittest

from roz.cli import parser
from roz.envs import BACKENDS, catalog, create_backend
from roz.envs.registry import PROFILES
from roz.eval.plan import scene_key, split_check


class ProfileTests(unittest.TestCase):
    def test_catalog_is_available_without_optional_simulator(self):
        rows = catalog()
        self.assertEqual({row["name"] for row in rows}, set(BACKENDS))
        for name in (
            "robosuite-lift",
            "robosuite-lift-joint",
            "robosuite-stack-joint",
            "robosuite-ur5e-lift-joint",
        ):
            self.assertEqual(
                parser().parse_args(["host", "--run", "unused", "--backend", name]).backend, name
            )
        self.assertFalse(rows[0]["physics"])
        self.assertEqual(PROFILES["robosuite-ur5e-lift-joint"].gripper, "PandaGripper")
        with self.assertRaises(ValueError):
            create_backend("unknown", 1, 100)

    def test_robot_and_controller_changes_cannot_hide_same_layout(self):
        a = {"backend": "robosuite-lift", "seed": 8}
        b = {"backend": "robosuite-ur5e-lift-joint", "seed": 8, "source_group": "eval"}
        self.assertEqual(scene_key(a), scene_key(b))
        with self.assertRaisesRegex(ValueError, "leakage"):
            split_check([b], [{"scene_key": scene_key(a), "source_group": "dev"}], [])
        self.assertNotEqual(
            scene_key(a), scene_key({"backend": "robosuite-stack-joint", "seed": 8})
        )

    def test_mislabelled_native_configuration_rejected_before_imports(self):
        from roz.envs.robosuite import RobosuiteManipulation

        for kwargs in (
            {"robot": "unknown"},
            {"task": "unknown"},
            {"controller": "unknown"},
            {"robot": "UR5e", "name": "robosuite-lift"},
        ):
            with self.assertRaises(ValueError):
                RobosuiteManipulation(1, 100, **kwargs)
