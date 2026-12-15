# Explicit legacy oracle regression; default boundary tests are in test_access.py.
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from roz.envs.tabletop import Tabletop
from roz.eval.evidence import artifact_index
from roz.memory.library import file_hash
from roz.records.store import atomic_json, digest
from roz.runtime.access import AccessPolicy
from roz.runtime.session import Runtime


class ViewerTests(unittest.TestCase):
    def test_batch_routes_to_sealed_cases_and_serves_video_ranges(self):
        with tempfile.TemporaryDirectory() as tmp:
            batch = Path(tmp)
            cases = [
                {"id": "first", "backend": "tabletop", "seed": 1},
                {"id": "second", "backend": "tabletop", "seed": 2},
                {"id": "pending", "backend": "tabletop", "seed": 3},
            ]
            manifest = {"name": "验收用例", "cases": cases}
            plan_id = digest(manifest)
            plan = batch / "plan.json"
            atomic_json(plan, {"plan_id": plan_id, **manifest})
            for case in cases[:2]:
                directory = batch / "cases" / case["id"]
                run = directory / "run"
                runtime = Runtime(run, Tabletop(case["seed"], 100))
                runtime.event("batch_marker", case_id=case["id"])
                atomic_json(run / "host.json", {"private": "boundary"})
                result = {
                    "case": case,
                    "plan_id": plan_id,
                    "execution_status": "completed",
                    "task_status": "FAIL",
                    "report": {"actions_confirmed": 0, "programs": 0},
                    "wall_s": 0.0,
                }
                atomic_json(directory / "result.json", result)
                atomic_json(
                    directory / "seal.json",
                    {
                        "result_hash": digest(result),
                        "artifacts": artifact_index(directory),
                    },
                )
            video = batch / "first.mp4"
            video.write_bytes(b"0123456789")
            result = json.loads((batch / "cases/first/result.json").read_text())
            atomic_json(
                video.with_suffix(".json"),
                {
                    "schema": 1,
                    "case": "first",
                    "plan_id": plan_id,
                    "result_hash": digest(result),
                    "native": "FAIL",
                    "sha256": file_hash(video),
                    "fps": 20,
                    "steps": 0,
                },
            )
            (batch / "second.mp4").write_bytes(b"wrong-bytes")
            video.with_name("second.json").write_bytes(video.with_suffix(".json").read_bytes())
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "roz",
                    "view",
                    "--plan",
                    str(plan),
                    "--demos",
                    str(batch),
                    "--port",
                    "0",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                url = json.loads(server.stdout.readline())["viewer"]

                def fetch(path):
                    with urlopen(url + path, timeout=3) as response:
                        return response.read()

                self.assertIn(b"/videos/first.mp4", fetch("/"))
                self.assertEqual(
                    json.loads(fetch("/cases/first/api/replay"))["timing"],
                    {"fps": 20, "steps": 0},
                )
                self.assertIsNone(json.loads(fetch("/cases/second/api/replay"))["timing"])
                for case in cases[:2]:
                    key = case["id"]
                    self.assertIn(b"/assets/roz/", fetch(f"/cases/{key}/debug"))
                    events = json.loads(fetch(f"/cases/{key}/api/events"))
                    self.assertEqual(
                        [event["case_id"] for event in events if event["kind"] == "batch_marker"],
                        [key],
                    )
                for path in (
                    "/cases/pending/",
                    "/cases/first/artifacts/host.json",
                    "/cases/first/artifacts/%2e%2e/result.json",
                    "/videos/pending.mp4",
                ):
                    with self.assertRaises(HTTPError) as failure:
                        fetch(path)
                    self.assertEqual(failure.exception.code, 404)
                request = Request(url + "/videos/first.mp4", headers={"Range": "bytes=-4"})
                with urlopen(request, timeout=3) as response:
                    self.assertEqual(response.status, 206)
                    self.assertEqual(response.headers["Content-Range"], "bytes 6-9/10")
                    self.assertEqual(response.read(), b"6789")
            finally:
                server.terminate()
                server.communicate(timeout=5)

    def test_hard_terminated_run_shows_progress_and_intact_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            r = Runtime(
                root,
                Tabletop(1, 100),
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            # A failed dispatched call writes progress before a full state refresh.
            r.backend.step = lambda action: (_ for _ in ()).throw(
                ValueError("fixture native failure")
            )
            with self.assertRaises(ValueError):
                r.step([0, 0, 0, -1])
            atomic_json(root / "supervisor.json", {"status": "timeout", "wall_s": 2})
            (root / "host.json").write_text('{"token":"NEVER-EXPOSE"}')
            with (root / "events.jsonl").open("ab") as stream:
                stream.write(b'{"kind":')
            p = subprocess.Popen(
                [sys.executable, "-m", "roz", "view", "--run", str(root), "--port", "0"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                url = json.loads(p.stdout.readline())["viewer"]

                def get(path):
                    with urlopen(url + path, timeout=3) as response:
                        return json.load(response)

                state = get("/api/state")
                self.assertEqual(state["budget"]["actions_used"], 1)
                self.assertEqual(state["budget"]["seconds_remaining"], 0)
                self.assertEqual(state["host_supervision"]["status"], "timeout")
                costs = get("/api/costs")
                self.assertEqual(costs["budget"]["actions_confirmed"], 0)
                self.assertTrue(get("/api/events"))
                with self.assertRaises(HTTPError):
                    get("/artifacts/host.json")
            finally:
                p.terminate()
                p.communicate(timeout=5)
