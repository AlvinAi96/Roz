#!/usr/bin/env python3
"""导出已封存用例的代码、判定及末次图像。独立清单记录导出文件的摘要。"""

import argparse
import gzip
import hashlib
import json
import shutil
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(plan_path, output):
    from roz.eval.evidence import verify_results
    from roz.eval.report import aggregate

    plan_path = plan_path.resolve()
    output = output.resolve()
    study = plan_path.parent
    if output == study or study in output.parents:
        raise ValueError("export outside the canonical study")
    if output.exists():
        raise ValueError("refusing to overwrite an existing checkpoint")
    plan, results = verify_results(plan_path)
    sealed = [r for r in results if r["execution_status"] != "not_run"]
    output.mkdir(parents=True)
    report = aggregate(plan, results)
    (output / "partial-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    rows = []
    seals = {}
    for result in sealed:
        name = result["case"]["id"]
        source = study / "cases" / name
        target = output / name
        target.mkdir()
        seals[name] = sha(source / "seal.json")
        for filename in (
            "case.json",
            "result.json",
            "seal.json",
            "worker-result.json",
            "interruption-review.json",
        ):
            if (source / filename).is_file():
                shutil.copy2(source / filename, target / filename)
        run = source / "run"
        for src, dst in [
            ("run.json", "run.json"),
            ("private/terminal-grade.json", "evaluator-terminal-grade.json"),
        ]:
            if (run / src).is_file():
                shutil.copy2(run / src, target / dst)
        segments = run / "artifacts/segments"
        if not segments.is_dir():
            segments = run / "segments"
        if segments.is_dir():
            shutil.copytree(segments, target / "segments")
        for src, dst in [
            ("events.jsonl", "events.jsonl.gz"),
            ("private/codex-policy-result.json", "policy-visible-io.json.gz"),
        ]:
            if (run / src).is_file():
                (target / dst).write_bytes(gzip.compress((run / src).read_bytes(), mtime=0))
        policy = run / "private/codex-policy-result.json"
        latest = {}
        last_observation = None
        if policy.is_file():
            io = json.loads(policy.read_text())
            for call in io.get("tool_transcript", []):
                args = call.get("arguments") or {}
                payload = args.get("payload", {})
                reply = call.get("reply", {}).get("result") or {}
                if args.get("command") == "observe" and reply.get("frame"):
                    last_observation = (reply["observation"].get("camera"), reply["frame"])
                if args.get("command") == "tool" and payload.get("name") == "capture":
                    frame = reply.get("artifacts", {}).get("rgb")
                    if frame:
                        camera = reply["camera"]
                        if camera not in ("agentview", "robot0_eye_in_hand"):
                            continue
                        latest[camera] = frame
                if args.get("command") == "tool" and payload.get("name") == "inspect_candidate":
                    inline = call.get("reply", {}).get("inline_image")
                    if not inline:
                        continue
                    path = (run / inline["artifact"]).resolve()
                    sensing = run / "artifacts/sensing"
                    if sensing not in path.parents or path.name != "candidate.png":
                        raise ValueError("候选图不在已封存的传感器目录中")
                    digest = sha(path)
                    if digest != inline["sha256"]:
                        raise ValueError("候选图的摘要与模型回执不一致")
                    folder = target / "candidate-images"
                    folder.mkdir(exist_ok=True)
                    shutil.copy2(path, folder / (digest + ".png"))
        if last_observation and last_observation[0] in ("agentview", "robot0_eye_in_hand"):
            latest.setdefault(*last_observation)
        for camera, frame in latest.items():
            path = (run / frame).resolve()
            if run.resolve() not in path.parents:
                raise ValueError("图像不在已封存的运行目录中")
            shutil.copy2(path, target / ("final-" + camera + ".png"))
        if latest:
            final_camera = "agentview" if "agentview" in latest else next(iter(latest))
            shutil.copy2(target / f"final-{final_camera}.png", target / "final.png")
        r = result.get("report") or {}
        case = result["case"]
        rows.append(
            f"| {name} | {case['backend']} | {case['seed']} | {result['task_status']} | {result['execution_status']} | {r.get('programs', 'unknown')} | {r.get('actions_confirmed', 'unknown')} |"
        )
    readme = (
        """# 已封存用例摘要

原封存清单对应本机的完整记录。manifest.json 对应此目录实际导出的文件。
原始传感器数组和完整观测序列仍保存在本机。PNG 来自 Agent 的实际观测。
candidate-images 下的图片是 Agent 实际请求查看的候选局部图，文件名为图像摘要。
原生评分由宿主在封存后读取。失败和中断照常导出。

| 用例 | 环境 | 初态 | 原生判定 | 执行状态 | 程序数 | 已确认动作步数 |
| --- | --- | --- | --- | --- | --- | --- |
"""
        + "\n".join(rows)
        + f"\n\n已封存 {len(sealed)}/{len(plan['cases'])}。合格成功 {report['qualifying_successes']} 例。整批成功率 {report['success_rate']}。\n"
    )
    (output / "README.md").write_text(readme)
    manifest = {
        "plan_id": plan["plan_id"],
        "canonical_plan_sha256": sha(plan_path),
        "sealed_attempts": len(sealed),
        "planned_attempts": len(plan["cases"]),
        "success_rate": report["success_rate"],
        "scope": "selected sealed checkpoint; excludes active cases and most raw sensor data",
        "canonical_seals": seals,
        "includes_candidate_images": True,
        "export_script_sha256": sha(Path(__file__)),
        "files": {
            str(p.relative_to(output)): sha(p) for p in sorted(output.rglob("*")) if p.is_file()
        },
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return {
        key: manifest[key]
        for key in ("plan_id", "sealed_attempts", "planned_attempts", "success_rate")
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.plan, args.output)))
