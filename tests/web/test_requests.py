"""只读回放使用合成的请求、回执和图片，不启动仿真。"""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from roz.envs.tabletop import Tabletop
from roz.records.store import atomic_json
from roz.runtime.session import Runtime
from roz.web.outcomes import outcome
from roz.web.requests import RequestLog


@contextmanager
def viewer(root):
    with subprocess.Popen(
        [sys.executable, "-m", "roz", "view", "--run", str(root), "--port", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        try:
            ready = proc.stdout.readline()
            if not ready:
                raise RuntimeError(proc.stderr.read().decode())
            url = json.loads(ready)["viewer"]

            def get(path):
                with urlopen(url + path, timeout=4) as response:
                    return response.read()

            yield get
        finally:
            proc.terminate()
            proc.wait(timeout=5)


class RequestTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "run"
        self.root.mkdir()
        self.image = b"\x89PNG\r\n\x1a\nfixture"
        self.filename = hashlib.sha256(self.image).hexdigest() + ".png"
        self.frames = self.root / "policy-frames"
        self.frames.mkdir()
        self.frame = self.frames / self.filename
        self.frame.write_bytes(self.image)
        self.rows = [
            dict(request=1, operation=0, command="observe", payload={}),
            dict(request=1, operation=1, submitted={"op": "look"}),
            dict(
                request=1,
                operation=1,
                receipt={"step": 0},
                images=[self.filename],
                ok=True,
                seconds=0.2,
            ),
            dict(request=3, operation=1, command="plan", payload={"stages": []}),
            dict(
                request=4,
                operation=1,
                command="execute",
                payload={"goal": "measure", "code": "x = 1"},
            ),
            dict(request=4, operation=2, submitted={"op": "measure"}),
            dict(request=4, operation=2, receipt={"xyz": [1, 2, 3]}, ok=True),
            dict(request=4, operation=3, submitted={"op": "move"}),
        ]

    def write(self, suite="robotwin"):
        (self.root / "policy-events.jsonl").write_text(
            "".join(json.dumps({"benchmark": suite, **row}) + "\n" for row in self.rows)
        )

    def test_multiple_operations_and_missing_receipt_do_not_reuse_state(self):
        self.write()
        log = RequestLog(self.root)
        self.assertEqual([row["request"] for row in log.requests], [1, 3, 4])
        self.assertEqual(log.requests[1]["operations"], [])
        measure, move = log.requests[-1]["operations"]
        self.assertEqual(measure["receipt"]["xyz"], [1, 2, 3])
        self.assertEqual(measure["images"], [])
        self.assertNotIn("receipt", move)
        self.assertEqual(move["images"], [])

    def test_mismatched_receipts_and_unsafe_frame_names_rejected(self):
        original = self.rows[2]
        for change in (
            {"operation": 2},
            {"request": 3},
            {"benchmark": "behavior"},
            {"images": ["../private/secret.png"]},
            {"images": [None]},
            {"ok": "true"},
            {"seconds": float("nan")},
            {"submitted": {}},
        ):
            with self.subTest(change=change):
                self.rows[2] = {**original, **change}
                self.write()
                with self.assertRaisesRegex(ValueError, "第 3 行"):
                    RequestLog(self.root)

    def test_frames_must_be_named_in_receipt_and_match_digest(self):
        self.write()
        log = RequestLog(self.root)
        self.assertEqual(log.frame(self.filename), self.image)
        self.assertIsNone(log.frame("../private/x"))
        self.frame.write_bytes(b"other")
        self.assertIsNone(log.frame(self.filename))
        self.frame.unlink()
        self.assertIsNone(log.frame(self.filename))
        outside = self.root.parent / "image.png"
        outside.write_bytes(self.image)
        self.frame.symlink_to(outside)
        self.assertIsNone(log.frame(self.filename))
        self.frame.unlink()
        self.frames.rmdir()
        outside.rename(outside.with_name(self.filename))
        self.frames.symlink_to(outside.parent)
        self.assertIsNone(log.frame(self.filename))

    def test_native_results_are_allowlisted_and_require_completion(self):
        atomic_json(
            self.root / "result.json", {"status": "running", "native": "PASS", "success": True}
        )
        for suite in ("robotwin", "behavior", "robodojo"):
            with self.assertRaises(ValueError):
                outcome(self.root, suite)
        atomic_json(
            self.root / "verified.json",
            {
                "success": False,
                "score": 0.5,
                "layout_id": 0,
                "result": "/unrelated/path",
                "videos": ["/elsewhere"],
                "steps": 54,
                "seconds": 9.5,
            },
        )
        dojo = outcome(self.root, "robodojo")
        self.assertEqual((dojo["status"], dojo["score"], dojo["layout"]), ("FAIL", 0.5, 0))
        self.assertNotIn("result", dojo)
        self.assertNotIn("videos", dojo)
        reset = self.root / "reset.json"
        atomic_json(reset, {"language": "pick up the can", "support_prompt": "private target"})
        atomic_json(
            self.root / "result.json",
            {
                "status": "completed",
                "success": True,
                "case": {"task": "example", "seed": 3},
                "files": {"reset.json": hashlib.sha256(reset.read_bytes()).hexdigest()},
            },
        )
        result = outcome(self.root, "behavior")
        self.assertEqual(result["instruction"], "pick up the can")
        self.assertNotIn("private target", json.dumps(result))
        reset.write_text("{}")
        self.assertIsNone(outcome(self.root, "behavior")["instruction"])
        with self.assertRaises(ValueError):
            outcome(self.root, "robotwin")
        (self.root / "verified.json").unlink()
        (self.root / "verified.json").symlink_to(self.root / "result.json")
        with self.assertRaises(ValueError):
            outcome(self.root, "robodojo")

    def test_viewer_serves_only_redacted_records_and_verified_frames(self):
        self.rows[0]["payload"]["api_key"] = "dummy-fixture-value"
        self.rows[2]["receipt"]["password"] = "dummy-fixture-value"
        self.write()
        atomic_json(
            self.root / "result.json",
            {
                "status": "completed",
                "native": "FAIL",
                "task": "example",
                "steps": 17,
                "elapsed_s": 5.3,
                "private_note": "unpublished",
            },
        )
        (self.root / "host.json").write_text("unpublished")
        (self.root / "private").mkdir()
        (self.root / "private/interactions.json").write_text('{"initial":"unpublished"}')
        with viewer(self.root) as get:
            self.assertIn(b"requests.js", get("/"))
            state = get("/api/state")
            self.assertNotIn(b"unpublished", state)
            self.assertEqual(json.loads(state)["outcome"]["steps"], 17)
            self.assertEqual(json.loads(get("/api/terminal"))["status"], "FAIL")
            data = get("/api/requests")
            self.assertNotIn(b"dummy-fixture-value", data)
            self.assertIn(b"[REDACTED]", data)
            self.assertEqual(get("/policy-frames/" + self.filename), self.image)
            for resource in (
                "/artifacts/host.json",
                "/api/events",
                "/private/terminal-grade.json",
                "/private/interactions.json",
                "/artifacts/private/interactions.json",
                "/policy-frames/%2E%2E%2Fhost.json",
                "/policy-frames/" + ("a" * 64) + ".png",
            ):
                with self.assertRaises(HTTPError) as missing:
                    get(resource)
                self.assertEqual(missing.exception.code, 404)
            self.frame.write_bytes(b"changed")
            with self.assertRaises(HTTPError):
                get("/policy-frames/" + self.filename)

    def test_local_session_cannot_read_request_log_before_finish(self):
        run = Runtime(self.root / "local", Tabletop(1, 100))
        (run.records.root / "policy-events.jsonl").write_text(
            json.dumps({"benchmark": "libero", **self.rows[0]}) + "\n"
        )
        private = run.records.root / "private"
        private.mkdir(exist_ok=True)
        usage = dict(totalTokens=5, inputTokens=3, cachedInputTokens=0, outputTokens=2)
        atomic_json(
            private / "codex-policy-result.json",
            dict(
                status="completed",
                audit_request="unpublished",
                provider_usage=usage,
                usage_events=[dict(elapsed_s=1, total=usage, last=usage)],
            ),
        )
        with viewer(run.records.root) as get:
            self.assertNotIn("activity", json.loads(get("/api/state")))
            with self.assertRaises(HTTPError):
                get("/api/requests")
            run.finish("completed")
            self.assertEqual(json.loads(get("/api/requests"))[0]["command"], "observe")
            state = get("/api/state")
            self.assertNotIn(b"unpublished", state)
            self.assertEqual(json.loads(state)["activity"]["usage"][0]["tokens"], 5)
            with self.assertRaises(HTTPError):
                get("/private/codex-policy-result.json")
