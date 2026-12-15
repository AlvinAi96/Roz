"""离线核对 RGB-D 在线评测的导出文件。需要可信的清单，只用 Python 标准库。"""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check_case(directory, manifest, threads):
    name = directory.name
    seal = read(directory / "seal.json")
    require(
        sha((directory / "seal.json").read_bytes()) == manifest["canonical_seals"][name],
        name + " seal",
    )
    result = read(directory / "result.json")
    require(
        sha(json.dumps(result, sort_keys=True, allow_nan=False).encode()) == seal["result_hash"],
        name + " result",
    )
    run = read(directory / "run.json")
    require(run["evaluation_plan_id"] == manifest["plan_id"] == result["plan_id"], name + " study")
    require(
        read(directory / "case.json") == result["case"] and result["case"]["id"] == name,
        name + " case",
    )
    access = run["information_access"]
    require(
        all(access[k] is False for k in ("privileged", "task_prior", "trusted_code"))
        and access["sensors"] == "rgbd"
        and run["experience"]["mode"] == "disabled"
        and not run["learned_policies"],
        name + " default profile",
    )
    aliases = {
        "run.json": "run/run.json",
        "evaluator-terminal-grade.json": "run/private/terminal-grade.json",
        "events.jsonl.gz": "run/events.jsonl",
        "policy-visible-io.json.gz": "run/private/codex-policy-result.json",
    }
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(directory).as_posix()
        if rel in ("result.json", "seal.json") or rel.endswith(".png"):
            continue
        canonical = aliases.get(rel, rel)
        if rel.startswith("segments/"):
            canonical = "run/artifacts/" + rel
            if canonical not in seal["artifacts"]:
                canonical = "run/" + rel
        data = path.read_bytes()
        if rel.endswith(".gz"):
            data = gzip.decompress(data)
        require(sha(data) == seal["artifacts"][canonical], name + " " + rel)
    grade = read(directory / "evaluator-terminal-grade.json")
    report = result["report"]
    require(
        grade["sealed"] is True
        and grade["check"]["status"] == result["task_status"] == report["task"]["status"],
        name + " terminal verdict",
    )
    with gzip.open(directory / "events.jsonl.gz") as events:
        kinds = Counter()
        steps = 0
        for line in events:
            event = json.loads(line)
            kind = event["kind"]
            if kind == "action":
                require(not kinds["episode_sealed"], name + " action after seal")
                steps += event["actual_steps"]
            kinds[kind] += 1
    require(
        kinds["episode_sealed"] == 1
        and steps == report["actions_confirmed"]
        and not report["restore_attempts"]
        and kinds["segment_started"] == report["programs"],
        name + " accounting",
    )
    io = json.loads(gzip.decompress((directory / "policy-visible-io.json.gz").read_bytes()))
    iso = io["isolation"]
    require(
        io["thread_id"]
        and io["thread_id"] not in threads
        and iso["fresh_profile"]
        and iso["fresh_ephemeral_thread"]
        and iso["environments"] == [],
        name + " isolation",
    )
    threads.add(io["thread_id"])
    require(
        not io["protocol_violation"]
        and set(io["observed_item_types"])
        <= {
            "dynamicToolCall",
            "agentMessage",
            "userMessage",
            "reasoning",
            "contextCompaction",
            "mcpToolCall",
        },
        name + " unexpected model item",
    )
    commands = []
    captures = {}
    candidate_images = set()
    last_observation = None
    tools = Counter()
    for entry in io["tool_transcript"]:
        if entry["tool"] in {"list_mcp_resources", "list_mcp_resource_templates"}:
            require(
                entry["reply"]
                == {"scope": "inert builtin discovery; configured servers/resources empty"},
                name + " unexpected resource contents",
            )
            continue
        require(entry["tool"] == "robot", name + " extra tool")
        args = entry["arguments"]
        commands.append(args["command"])
        reply = entry["reply"].get("result") or {}
        inline = entry["reply"].get("inline_image")
        if inline:
            require(
                seal["artifacts"].get("run/" + inline["artifact"]) == inline["sha256"],
                name + " inline image",
            )
        if args["command"] == "observe" and reply.get("frame"):
            camera = reply["observation"].get("camera")
            last_observation = (camera, seal["artifacts"]["run/" + reply["frame"]])
        if args["command"] == "tool":
            tool = args["payload"]["name"]
            tools[tool] += 1
            if tool == "capture" and reply.get("artifacts", {}).get("rgb"):
                captures[reply["camera"]] = seal["artifacts"]["run/" + reply["artifacts"]["rgb"]]
            elif tool == "inspect_candidate" and inline:
                candidate_images.add(inline["sha256"])
    if manifest.get("includes_candidate_images") is True:
        folder = directory / "candidate-images"
        actual = {path.name: sha(path.read_bytes()) for path in folder.glob("*.png")}
        expected = {digest + ".png": digest for digest in candidate_images}
        require(actual == expected, name + " candidate image inventory or digest")
    if last_observation and (directory / f"final-{last_observation[0]}.png").is_file():
        captures.setdefault(*last_observation)
    require("agentview" in captures, name + " missing agentview")
    for camera, digest in captures.items():
        require(
            sha((directory / ("final-" + camera + ".png")).read_bytes()) == digest,
            name + " last " + camera,
        )
    require(sha((directory / "final.png").read_bytes()) in captures.values(), name + " final image")
    require(
        commands.count("execute") >= report["programs"] and "plan" in commands,
        name + " segmented policy",
    )
    return dict(
        case=result["case"],
        native=result["task_status"],
        execution=result["execution_status"],
        eligible=result["eligible"],
        programs=report["programs"],
        actions=steps,
        failed_programs=report["failed_programs"],
        failed_or_unchecked_subtasks=report["failed_or_unchecked_subtasks"],
        wall_s=result["wall_s"],
        model=io["model"],
        calls=len(commands),
        tools=dict(tools),
        provider_usage=io.get("provider_usage"),
        cost_usd=report["model"]["reported_cost_usd"],
    )


def verify(root):
    manifest = read(root / "manifest.json")
    require(not any(p.is_symlink() for p in root.rglob("*")), "symlink in export")
    files = {
        p.relative_to(root).as_posix(): sha(p.read_bytes())
        for p in root.rglob("*")
        if p.is_file() and p != root / "manifest.json"
    }
    require(files == manifest["files"], "export file inventory or hash mismatch")
    names = set(manifest["canonical_seals"])
    require(
        names == {p.name for p in root.iterdir() if p.is_dir()}
        and len(names) == manifest["sealed_attempts"],
        "case inventory",
    )
    threads = set()
    rows = [check_case(root / name, manifest, threads) for name in sorted(names)]
    successes = sum(r["eligible"] and r["native"] == "PASS" for r in rows)
    planned = manifest["planned_attempts"]
    require(0 < len(rows) <= planned, "invalid denominator")
    full = (
        successes / planned
        if len(rows) == planned and all(r["execution"] != "protocol_error" for r in rows)
        else None
    )
    require(full == manifest["success_rate"], "full study result")
    return dict(
        plan_id=manifest["plan_id"],
        exported_files=len(files),
        sealed=len(rows),
        planned=planned,
        successes=successes,
        executed_subset_rate=successes / len(rows),
        full_study_rate=full,
        usage_scope="reported snapshots only, interruption can truncate usage, unknown prices remain null",
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    print(json.dumps(verify(parser.parse_args().export), indent=2, allow_nan=False))
