"""只使用虚构标记，核对运行记录中实际写出的内容。"""

import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from urllib.request import urlopen

from roz import settings
from roz.benchmarks import interface_for
from roz.benchmarks.libero.policy import run
from roz.envs.tabletop import Tabletop
from roz.records.redaction import redact
from roz.records.store import digest, read_events
from roz.runtime.access import AccessPolicy
from roz.runtime.policy import Policy
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread


MARK = "fixture-only-value"
MASK = "[REDACTED]"


class RedactionTests(unittest.TestCase):
    def test_nested_fields_preserve_counts_and_inputs(self):
        fields = (
            "apiKey",
            "X-API-Key",
            "OPENAI_API_KEY",
            "token",
            "accessToken",
            "refresh_token",
            "clientSecret",
            "password",
            "AUTHORIZATION",
            "Cookie",
            "Set-Cookie",
            "private_key",
            "AWS_SECRET_ACCESS_KEY",
            "ROZ_SEGMENT_TOKEN",
        )
        normal = {
            "input_tokens": 17,
            "outputTokens": 5,
            "cached_input_tokens": 2,
            "max_tokens": 100,
            "token_usage": {"totalTokens": 22},
            "cost_usd": 0.1,
            "key": "insert_key",
            "sha256": "a" * 64,
            "goal": "Basic robot operation",
        }
        source = {"normal": normal, "tools": [({key: MARK for key in fields},)]}
        original = copy.deepcopy(source)
        safe = redact(source)
        self.assertEqual(safe["tools"][0][0], dict.fromkeys(fields, MASK))
        self.assertEqual(safe["normal"], normal)
        self.assertEqual(source, original)
        self.assertEqual(redact(safe), safe)

    def test_headers_urls_messages_and_errors(self):
        samples = [
            f"Authorization: Basic {MARK}\nSet-Cookie: session={MARK}; other={MARK}\nstatus=403",
            f"OPENAI_API_KEY={MARK} 密钥 apiKey：{MARK}，请重试",
            f"password={MARK}#{MARK} token='{MARK} with spaces' client_secret={MARK}",
            f"https://user:{MARK}@example.org/path?access_token={MARK}&key={MARK}&page=2",
            f"https://example.org/?X-Amz-Signature={MARK}&page=2",
            f"HTTP 401 Bearer {MARK}",
            f"响应 sk-proj-{MARK}，请求未完成",
            f"-----BEGIN PRIVATE KEY-----\n{MARK}\n-----END PRIVATE KEY-----",
            json.dumps({"apiKey": MARK, "nested": json.dumps({"accessToken": MARK})}),
        ]
        for sample in samples:
            with self.subTest(sample=sample):
                safe = redact(sample)
                self.assertIn(MASK, safe)
                self.assertNotIn(MARK, safe)
                self.assertEqual(redact(safe), safe)
        self.assertIn("status=403", redact(samples[0]))
        self.assertIn("&page=2", redact(samples[3]))
        self.assertEqual(json.loads(json.loads(redact(samples[-1]))["nested"])["accessToken"], MASK)

    def test_unlabelled_echo_is_removed_only_within_the_same_record(self):
        raw = {
            "error": f"invalid key {MARK}.",
            "request": {"headers": {"Authorization": "Bearer " + MARK}},
            "response": [MARK, "normal output"],
        }
        safe = redact(raw)
        self.assertEqual(safe["error"], f"invalid key {MASK}.")
        self.assertEqual(safe["response"], [MASK, "normal output"])
        self.assertEqual(redact(safe), safe)
        self.assertEqual(redact(MARK), MARK)

    def test_tool_event_model_artifact_database_and_viewer_agree(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = Runtime(
                root,
                Tabletop(1, 30),
                instruction="token=" + MARK,
                access=AccessPolicy(privileged=True, task_prior=True, trusted_code=True),
            )
            call = {
                "call_id": "fixture-1",
                "model": "test",
                "provider": "fixture",
                "request": {"apiKey": MARK, "prompt": "Bearer " + MARK},
                "response": {"items": [{"token": MARK}], "text": "OPENAI_API_KEY=" + MARK},
                "error": "provider error: password=" + MARK,
                "usage": {"input_tokens": 7, "cached_input_tokens": 2, "output_tokens": 4},
                "cost_usd": 0.05,
            }
            original = copy.deepcopy(call)
            result = runtime.tool("record_model_call", call)
            self.assertEqual(runtime.accounting.record(**call), result)
            self.assertEqual(call, original)
            payload = json.loads((root / result["artifact"]).read_text())
            events, partial = read_events(root / "events.jsonl")
            self.assertFalse(partial)
            (event,) = (e for e in events if e["kind"] == "model_call")
            self.assertEqual(event["call"], payload)
            self.assertEqual(result["payload_hash"], digest(payload))
            self.assertEqual(payload["usage"], call["usage"])
            self.assertEqual(payload["cost_usd"], 0.05)
            self.assertEqual(payload["error"], "provider error: password=" + MASK)
            self.assertEqual(runtime.accounting.summary()["reported_failures"], 1)
            for path in (
                root / "events.jsonl",
                root / "run.sqlite",
                root / result["artifact"],
                root / "run.json",
                root / "state.json",
            ):
                self.assertNotIn(MARK.encode(), path.read_bytes(), path.name)
            self.assertIn(MARK, runtime.meta["instruction"])
            with make_server(runtime) as server:
                thread = start_thread(server)
                try:
                    for path in ("api/state", "api/events", "artifacts/" + result["artifact"]):
                        with urlopen(server.base_url + "/" + path, timeout=5) as response:
                            self.assertNotIn(MARK.encode(), response.read(), path)
                finally:
                    server.shutdown()
                    thread.join()

    def test_rejected_tool_does_not_leave_a_plaintext_traceback(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = Runtime(root, Tabletop(1, 30))
            args = {"token": MARK}
            with patch(
                "roz.benchmarks.libero.control.dispatch", side_effect=ValueError("apiKey=" + MARK)
            ) as dispatch:
                with self.assertRaisesRegex(RuntimeError, "tool observe failed"):
                    runtime.tool("observe", args)
                dispatch.assert_called_once_with(runtime, "observe", {"token": MARK})
            self.assertNotIn(MARK, (root / "events.jsonl").read_text())
            diagnostic = (root / "private/tool-error.json").read_text()
            self.assertIn("ValueError", diagnostic)
            self.assertNotIn(MARK, diagnostic)

    def test_all_policy_logs_and_final_receipts_keep_live_input_intact(self):
        for name in settings.SUITES:
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                root = Path(tmp)
                client = Mock()
                raw = {
                    "error": "apiKey=" + MARK,
                    "visible_messages": ["Bearer " + MARK],
                    "tool_transcript": [{"arguments": {"token": MARK}}],
                    "provider_usage": {"inputTokens": 15, "outputTokens": 3},
                }
                client.run.return_value = raw
                policy = Policy(interface_for(name), Mock(), root, "hybrid")
                prompt = "token=" + MARK
                receipt = policy.run(client, prompt, timeout=5)
                self.assertEqual(client.run.call_args.args[0], prompt)
                self.assertIn(MARK, raw["error"])
                self.assertNotIn(MARK, json.dumps(receipt))
                self.assertEqual(receipt["provider_usage"], raw["provider_usage"])
                policy.record(payload={"goal": prompt}, receipt=raw)
                self.assertNotIn(MARK, (root / "policy-events.jsonl").read_text())

    def test_libero_private_archive_and_accounting_include_no_raw_error(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = Runtime(root, Tabletop(1, 30))

            def host(root, data):
                if data["command"] == "context":
                    return {**runtime.context(), "instruction": "api_key=" + MARK}
                if data["command"] == "model-call":
                    return runtime.accounting.record(**data["call"])

            with (
                patch("roz.benchmarks.libero.policy.ProductClient") as factory,
                patch("roz.benchmarks.libero.policy.command", side_effect=host),
            ):
                factory.return_value.run.return_value = {
                    "thread_id": "test",
                    "model": "fixture",
                    "status": "failed",
                    "error": "Bearer " + MARK,
                    "visible_messages": ["token=" + MARK],
                    "tool_transcript": [],
                    "isolation": {},
                    "provider_usage": {},
                }
                run(root)
            archive = root / "private/codex-policy-result.json"
            self.assertNotIn(MARK, archive.read_text())
            self.assertIn(MASK, json.loads(archive.read_text())["audit_request"]["prompt"])
            self.assertNotIn(MARK, (root / "events.jsonl").read_text())
            self.assertEqual(runtime.accounting.summary()["reported_failures"], 1)
