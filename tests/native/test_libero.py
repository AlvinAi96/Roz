import pickle
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from roz.benchmarks.libero.backend import LiberoManipulation, canonical_state
from roz.envs.registry import catalog
from roz.eval.plan import scene_key


class LiberoContractTests(unittest.TestCase):
    def test_canonical_indices_have_no_modulo_alias(self):
        for index in (-1, 50, True, 1.5):
            with self.assertRaises(ValueError):
                LiberoManipulation(index, 100)
            with self.assertRaises(ValueError):
                scene_key({"backend": "libero-tomato", "seed": index})
        self.assertNotEqual(
            scene_key({"backend": "libero-tomato", "seed": 7}),
            scene_key({"backend": "libero-tomato", "seed": 35}),
        )
        self.assertEqual(
            next(row for row in catalog() if row["name"] == "libero-tomato")[
                "canonical_initial_states"
            ],
            50,
        )

    def test_initial_state_loader_rejects_unrecognized_globals(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("archive/data.pkl", pickle.dumps(Path("/tmp/never-execute")))
            with self.assertRaisesRegex(ValueError, "unsupported canonical initial-state global"):
                canonical_state(path, 0, None)
