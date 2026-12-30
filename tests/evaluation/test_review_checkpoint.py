"""从真实策略接口取得公开回执，用合成记录检查离线导出和异常计数。"""

import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from roz.agent.provider import delivery
from roz.benchmarks.libero.adapter import INTERFACE
from roz.eval.evidence import artifact_index, verify_results
from roz.records.store import digest
from roz.runtime.policy import Policy, reply
from scripts.review.export_evaluation_checkpoint import export
from scripts.review.policy_evidence import evidence
from scripts.review.program_stats import program_stats, summarize
from scripts.review.verify_public_checkpoint import verify


def save(path, data):
    path.write_text(json.dumps(data))


def robot(command, payload, record):
    return dict(tool="robot", arguments=dict(command=command, payload=payload), reply=record)


def session(run):
    def handler(name, item):
        if name in ("measure", "check"):
            return reply({"status": "PASS"})
        camera = item["arguments"].get("camera", "agentview")
        candidate = name == "inspect_candidate"
        filename = "candidate.png" if candidate else "rgb.png"
        # 用不同字节区分仅在程序内部看到的局部图和真正发给客户端的局部图。
        tag = "intermediate" if candidate and item["program"] else name
        frame = f"artifacts/sensing/{tag}/{filename}"
        path = run / frame
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = tag.encode()
        path.write_bytes(raw)
        url = "data:image/png;base64," + base64.b64encode(raw).decode()
        packet = dict(camera=camera, frame=frame)
        if name == "gripper":
            packet = dict(status="PASS", after=packet)
        elif name in ("capture", "inspect_candidate"):
            packet = dict(camera=camera, artifacts=dict(rgb=frame))
        return reply(packet, [dict(type="inputImage", imageUrl=url)])

    policy = Policy(INTERFACE, handler, run, selected="hybrid")
    transcript = []

    def send(command, **payload):
        args = dict(command=command, payload=payload)
        response, record = policy.handle("robot", args)
        transcript.append({**robot(command, payload, record), "delivery": delivery(response)})

    # 无须 plan。重复首帧不再发送。程序仅回传最近一组图，后面的纯数值查询不清空它。
    send("observe")
    send("observe")
    send("tool", op="capture", camera="robot0_eye_in_hand")
    send("batch", calls=[{"op": "measure"}])
    send(
        "execute",
        code='call({"op":"inspect_candidate"})\ncall({"op":"gripper"})\nresult=call({"op":"check"})',
    )
    send("tool", op="inspect_candidate")
    send("execute", code='call({"op":"check"})\nresult=1/0')
    send("execute", code="result=1/0")
    send("finish")
    return transcript, policy.used


def study(directory, *, partial=False):
    case = dict(id="sample", backend="tabletop", seed=1)
    plan = dict(
        name="test",
        cases=[case],
        policy={"kind": "external_coding_agent"},
        development_ledger=[],
        claims={},
        split={},
    )
    if partial:
        plan["cases"].append(dict(id="pending", backend="tabletop", seed=2))
    plan["plan_id"] = digest(plan)
    source = directory / "cases/sample"
    run = source / "run"
    (run / "private").mkdir(parents=True)
    save(directory / "plan.json", plan)
    save(source / "case.json", case)
    transcript, operations = session(run)
    save(
        run / "private/codex-policy-result.json",
        dict(
            thread_id="test",
            model="fixture",
            tool_transcript=transcript,
            isolation=dict(fresh_profile=True, fresh_ephemeral_thread=True, environments=[]),
            protocol_violation=None,
            observed_item_types=[],
        ),
    )
    save(
        run / "run.json",
        dict(
            evaluation_plan_id=plan["plan_id"],
            information_access=dict(
                privileged=False, task_prior=False, trusted_code=False, sensors="rgbd"
            ),
            learned_policies=[],
            experience={"mode": "disabled"},
        ),
    )
    save(run / "private/terminal-grade.json", dict(sealed=True, check={"status": "PASS"}))
    events = [dict(kind="call_started", tool="operation")] * operations + [
        dict(kind="action", actual_steps=1),
        dict(kind="episode_sealed"),
        dict(kind="run_finished", budget={"programs_used": 2}),
    ]
    (run / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    report = dict(
        programs=2,
        failed_programs=0,
        failed_or_unchecked_subtasks=0,
        actions_confirmed=1,
        actions_exact=1,
        actions_debited=1,
        restore_attempts=0,
        task=dict(status="PASS"),
        model=dict(known_cost_usd_sum=0, reported_cost_usd=None),
    )
    result = dict(
        case=case,
        plan_id=plan["plan_id"],
        execution_status="completed",
        task_status="PASS",
        eligible=True,
        wall_s=1,
        report=report,
    )
    save(source / "result.json", result)
    save(source / "seal.json", dict(result_hash=digest(result), artifacts=artifact_index(source)))
    return directory / "plan.json", run, transcript


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_offline_roundtrip_preserves_seal_and_distinguishes_zero_call_error(self):
        plan, run, transcript = study(self.root / "study")
        self.assertTrue(transcript[1]["reply"]["images_unchanged"])
        self.assertEqual(transcript[-2]["reply"]["error"], "ZeroDivisionError")
        before = verify_results(plan)
        output = self.root / "export"
        export(plan, output)
        result = verify(output)
        self.assertEqual(before, verify_results(plan))
        self.assertEqual(result["full_study_rate"], 1)
        row = result["rows"][0]
        self.assertEqual((row["programs"], row["program_stats"]["requests"]), (2, 3))
        self.assertEqual((row["recorded_failed_programs"], row["failed_programs"]), (0, 2))
        self.assertEqual(result["program_stats"], summarize(run))
        for name in ("seal.json", "result.json"):
            self.assertEqual(
                (output / "sample" / name).read_bytes(), (run.parent / name).read_bytes()
            )
        case = output / "sample"
        self.assertEqual((case / "final.png").read_bytes(), b"gripper")
        self.assertEqual((case / "final-robot0_eye_in_hand.png").read_bytes(), b"capture")
        self.assertEqual(
            [p.read_bytes() for p in (case / "candidate-images").glob("*")], [b"inspect_candidate"]
        )
        with self.assertRaisesRegex(ValueError, "overwrite"):
            export(plan, output)
        with self.assertRaisesRegex(ValueError, "outside"):
            export(plan, run / "export")

    def test_unstarted_case_keeps_full_rate_unknown_and_subset_rate_separate(self):
        plan, _, _ = study(self.root / "study", partial=True)
        out = self.root / "export"
        export(plan, out)
        result = verify(out)
        self.assertEqual((result["sealed"], result["planned"], result["successes"]), (1, 2, 1))
        self.assertEqual(result["executed_subset_rate"], 1)
        self.assertIsNone(result["full_study_rate"])
        report = json.loads((out / "partial-report.json").read_bytes())
        report["success_rate"] = 1
        save(out / "partial-report.json", report)
        manifest = json.loads((out / "manifest.json").read_bytes())
        manifest["files"]["partial-report.json"] = hashlib.sha256(
            (out / "partial-report.json").read_bytes()
        ).hexdigest()
        save(out / "manifest.json", manifest)
        with self.assertRaisesRegex(ValueError, "report totals"):
            verify(out)

    def test_rejects_inconsistent_host_operation_count_even_with_a_valid_seal(self):
        plan, run, _ = study(self.root / "study")
        events = run / "events.jsonl"
        events.write_bytes(events.read_bytes().split(b"\n", 1)[1])
        seal = run.parent / "seal.json"
        save(seal, {**json.loads(seal.read_bytes()), "artifacts": artifact_index(run.parent)})
        out = self.root / "export"
        export(plan, out)
        with self.assertRaisesRegex(ValueError, "operation accounting"):
            verify(out)

    def test_seal_detects_wrong_image_and_missing_log_even_if_inventory_updated(self):
        plan, _, _ = study(self.root / "study")
        for filename in ("final.png", "policy-events.jsonl.gz"):
            with self.subTest(filename=filename):
                out = self.root / filename
                export(plan, out)
                manifest = json.loads((out / "manifest.json").read_bytes())
                rel = "sample/" + filename
                if filename.endswith(".png"):
                    (out / rel).write_bytes(b"capture")
                    manifest["files"][rel] = hashlib.sha256(b"capture").hexdigest()
                else:
                    (out / rel).unlink()
                    del manifest["files"][rel]
                save(out / "manifest.json", manifest)
                with self.assertRaisesRegex(ValueError, "final.png|missing policy log"):
                    verify(out)

    def test_rejects_out_of_order_operations_and_incorrect_delivery(self):
        transcript, _ = session(self.root)
        events = [
            json.loads(line)
            for line in (self.root / "policy-events.jsonl").read_bytes().splitlines()
        ]
        artifacts = {"run/" + key: value for key, value in artifact_index(self.root).items()}
        with self.assertRaisesRegex(ValueError, "operation sequence"):
            evidence(transcript, artifacts, [events[0], events[2], events[1], *events[3:]])
        transcript[1]["delivery"]["images"] = 1
        with self.assertRaisesRegex(ValueError, "image delivery"):
            evidence(transcript, artifacts, events)

    def test_segmented_policy_keeps_original_image_rule_for_unversioned_packages(self):
        first = "artifacts/frames/first.png"
        last = "artifacts/frames/last.png"
        artifacts = {"run/" + first: "1" * 64, "run/" + last: "2" * 64}
        transcript = [
            robot(
                "observe", {}, dict(result=dict(frame=first, observation={"camera": "agentview"}))
            ),
            robot(
                "execute",
                {"segment": {}},
                dict(
                    result=dict(observation={"camera": "agentview"}, program={"status": "FAIL"}),
                    inline_image=dict(artifact=last, sha256="2" * 64),
                ),
            ),
        ]
        self.assertEqual(program_stats(transcript)["failed_programs"], 1)
        for original, expected in ((True, first), (False, last)):
            files, started, _, _ = evidence(transcript, artifacts, [], original=original)
            self.assertEqual(files["final.png"], "run/" + expected)
            self.assertIsNone(started)

    def test_only_program_exceptions_increment_failed_programs(self):
        entries = [
            dict(result={"error": "user data"}, calls=1),
            dict(error="ZeroDivisionError", calls=0),
            dict(error="RejectedProgram", calls=0),
            dict(incident={"code": "INVALID_ARGUMENT"}, calls=1),
            dict(stopped=True, last={"status": "FAIL"}),
            dict(stopped=True, last={"status": "UNKNOWN"}),
            dict(stopped=True, last={"feedback": {"status": "tracking_error"}}),
            dict(stopped=True, last={"status": "PARTIAL"}),
            dict(error="操作预算不足，停止本段", calls=6),
            {},
        ]
        transcript = [robot("execute", {}, r) for r in entries]
        transcript.append(robot("tool", {}, {"error": "ignored"}))
        save(self.root / "agent.json", {"tool_transcript": transcript})
        save(self.root / "policy-events.jsonl", {"request": 12, "command": "execute"})
        self.assertEqual(
            summarize(self.root),
            dict(
                requests=11,
                completed=1,
                failed_programs=1,
                rejected=2,
                action_failed=2,
                stopped=2,
                unknown=3,
            ),
        )
