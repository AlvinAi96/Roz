"""离线核对 RGB-D 在线评测的导出文件。需要可信的清单，只用 Python 标准库。"""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path


if __name__ == "__main__" and not __package__:
    from policy_evidence import evidence, require
    from program_stats import program_stats
else:
    from scripts.review.policy_evidence import evidence, require
    from scripts.review.program_stats import program_stats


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
        "policy-events.jsonl.gz": "run/policy-events.jsonl",
        "policy-visible-io.json.gz": "run/private/codex-policy-result.json",
    }
    actual = set()
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(directory).as_posix()
        if rel in ("result.json", "seal.json"):
            continue
        if rel.endswith(".png") and not rel.startswith("segments/"):
            actual.add(rel)
            continue
        canonical = aliases.get(rel, rel)
        if rel.startswith("segments/"):
            canonical = "run/artifacts/" + rel
            if canonical not in seal["artifacts"]:
                canonical = "run/" + rel
        data = path.read_bytes()
        if rel in aliases and rel.endswith(".gz"):
            data = gzip.decompress(data)
        require(sha(data) == seal["artifacts"].get(canonical), name + " " + rel)
    grade = read(directory / "evaluator-terminal-grade.json")
    report = result["report"]
    require(
        grade["sealed"] is True
        and grade["check"]["status"] == result["task_status"] == report["task"]["status"],
        name + " terminal verdict",
    )
    with gzip.open(directory / "events.jsonl.gz") as events:
        kinds = Counter()
        steps = operations = 0
        budget_programs = None
        for line in events:
            event = json.loads(line)
            kind = event["kind"]
            if kind == "run_finished":
                budget_programs = event.get("budget", {}).get("programs_used")
            if kind == "call_started" and event.get("tool") == "operation":
                operations += 1
            if kind == "action":
                require(not kinds["episode_sealed"], name + " action after seal")
                steps += event["actual_steps"]
            kinds[kind] += 1
    require(
        kinds["episode_sealed"] == 1
        and steps == report["actions_confirmed"]
        and not report["restore_attempts"]
        and (budget_programs is None or budget_programs == report["programs"]),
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
    for entry in io["tool_transcript"]:
        if entry["tool"] in {"list_mcp_resources", "list_mcp_resource_templates"}:
            require(
                entry["reply"]
                == {"scope": "inert builtin discovery; configured servers/resources empty"},
                name + " unexpected resource contents",
            )
            continue
        require(entry["tool"] == "robot", name + " extra tool")
        commands.append(entry["arguments"]["command"])
    original = manifest.get("schema", 1) == 1
    log = directory / "policy-events.jsonl.gz"
    rows = []
    if not original and "run/policy-events.jsonl" in seal["artifacts"]:
        require(log.is_file(), name + " missing policy log")
        with gzip.open(log) as stream:
            rows = [json.loads(line) for line in stream]
    images, started, count, tools = evidence(
        io["tool_transcript"], seal["artifacts"], rows, original=original
    )
    if started is None:
        require(
            kinds["segment_started"] == report["programs"]
            and commands.count("execute") >= report["programs"]
            and "plan" in commands,
            name + " segmented policy",
        )
    else:
        require(
            not kinds["segment_started"]
            and started == report["programs"]
            and count == operations
            and (
                result["execution_status"] != "completed"
                or (kinds["run_finished"] == 1 and budget_programs == started)
            ),
            name + " operation accounting",
        )
    require("final-agentview.png" in images, name + " missing agentview")
    if original and not manifest.get("includes_candidate_images"):
        images = {p: key for p, key in images.items() if not p.startswith("candidate-images/")}
    require(actual == set(images), name + " image inventory")
    for filename, key in images.items():
        require(
            sha((directory / filename).read_bytes()) == seal["artifacts"][key],
            name + " " + filename,
        )
    stats = program_stats(io["tool_transcript"])
    return dict(
        case=result["case"],
        native=result["task_status"],
        execution=result["execution_status"],
        eligible=result["eligible"],
        programs=report["programs"],
        actions=steps,
        failed_programs=stats["failed_programs"]
        if started is not None
        else report["failed_programs"],
        recorded_failed_programs=report["failed_programs"],
        program_stats=stats,
        failed_or_unchecked_subtasks=report["failed_or_unchecked_subtasks"],
        wall_s=result["wall_s"],
        model=io["model"],
        calls=len(commands),
        tools=dict(tools),
        provider_usage=io.get("provider_usage"),
        cost_usd=report["model"]["reported_cost_usd"],
    )


def verify(root):
    require(not any(p.is_symlink() for p in root.rglob("*")), "symlink in export")
    manifest = read(root / "manifest.json")
    require(manifest.get("schema", 1) in (1, 2), "unknown export schema")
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
    rows = []
    for name in sorted(names):
        try:
            rows.append(check_case(root / name, manifest, threads))
        except (KeyError, TypeError, AttributeError, FileNotFoundError) as exc:
            raise ValueError(name + " incomplete case evidence") from exc
    successes = sum(r["eligible"] and r["native"] == "PASS" for r in rows)
    planned = manifest["planned_attempts"]
    require(0 < len(rows) <= planned, "invalid denominator")
    full = (
        successes / planned
        if len(rows) == planned and all(r["execution"] != "protocol_error" for r in rows)
        else None
    )
    require(full == manifest["success_rate"], "full study result")
    if manifest.get("schema") == 2:
        report = read(root / "partial-report.json")
        require(
            report["plan_id"] == manifest["plan_id"]
            and report["planned_cases"] == len(report["cases"]) == planned
            and report["executed_cases"] == len(rows)
            and report["qualifying_successes"] == successes
            and report["success_rate"] == full,
            "exported report totals",
        )
        attempts = [r for r in report["cases"] if r["execution_status"] != "not_run"]
        require(
            len(attempts) == len(rows)
            and {r["case"]["id"] for r in attempts} == names
            and all(r == read(root / r["case"]["id"] / "result.json") for r in attempts),
            "exported report cases",
        )
    return dict(
        plan_id=manifest["plan_id"],
        exported_files=len(files),
        sealed=len(rows),
        planned=planned,
        successes=successes,
        executed_subset_rate=successes / len(rows),
        full_study_rate=full,
        program_stats={
            key: sum(row["program_stats"][key] for row in rows) for key in rows[0]["program_stats"]
        },
        usage_scope="reported snapshots only, interruption can truncate usage, unknown prices remain null",
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    print(json.dumps(verify(parser.parse_args().export), indent=2, allow_nan=False))
