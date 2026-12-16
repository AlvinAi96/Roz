"""单例进程拥有仿真与会话，外层监督器计入初始化与收尾耗时。"""

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.eval.plan import verify_plan
from roz.records.store import atomic_json
from roz.runtime.access import AccessPolicy
from roz.runtime.processes import adopt_descendants, wait_owned
from roz.runtime.session import Runtime
from roz.runtime.transport import make_server, start_thread
from roz.tools.sensor_profile import DepthNoise


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--plan", required=True)
    args.add_argument("--case", required=True)
    options = args.parse_args()
    plan_path = Path(options.plan).resolve()
    plan = verify_plan(plan_path)
    case = next(case for case in plan["cases"] if case["id"] == options.case)
    directory = plan_path.parent / "cases" / case["id"]
    root = directory / "run"
    started = time.monotonic()
    runtime = server = backend = None
    status = "startup_error"
    error = None
    try:
        adopt_descendants()
        from roz.eval.schedule import slot_for
        from roz.eval.skill_snapshot import version_hashes
        from roz.tools.sam3 import Sam3

        index, slot = slot_for(plan, case)
        skills = plan.get("frozen_skills")
        backend = create_backend(case["backend"], case["seed"], plan["limits"]["actions"])
        runtime = Runtime(
            root,
            backend,
            Limits(**plan["limits"]),
            phase="evaluation",
            segmenter=Sam3(slot["sam3_socket"], expected=slot["sam3_model"])
            if "sam3_socket" in slot
            else None,
            pyroki_socket=slot.get("pyroki_socket"),
            vla_socket=slot.get("vla_socket"),
            vla_seed=slot.get("vla_seed", 0),
            started=started,
            failure_checkpoints=plan.get("failure_checkpoints", False),
            experience_path=plan_path.parent / plan["experience"]["path"],
            skill_library=plan_path.parent / skills["path"] if skills else None,
            frozen_skills=version_hashes(skills) if skills else None,
            learned_paths=[
                plan_path.parent / entry["path"] for entry in plan.get("learned_policies", [])
            ],
            sensor_noise=DepthNoise(**plan.get("depth_noise", {})),
            access=AccessPolicy(
                **plan.get("information_access", {"privileged": True, "task_prior": True})
            ),
        )
        from roz.records.provenance import provenance

        runtime.records.artifact(
            "private/provenance.json",
            {
                "seed": case["seed"],
                "backend": case["backend"],
                "source_group": case["source_group"],
            },
        )
        runtime.meta.update(
            {
                **(
                    {"seed": case["seed"], "source_group": case["source_group"]}
                    if runtime.access.privileged
                    else {}
                ),
                "evaluation_plan_id": plan["plan_id"],
                "render_slot": index,
                "render_environment": slot["render_env"],
                "source_manifest": provenance(),
                "agent": plan["policy"]["kind"],
                "model_usage_coverage": plan["policy"]["model_usage"],
                "model_versions": plan["policy"]["model_versions"],
                "measurement_access": "privileged"
                if runtime.access.privileged
                else "declared sensors and proprioception only",
            }
        )
        runtime.records.artifact("run.json", runtime.meta)
        atomic_json(directory / "case.json", case)
        server = make_server(runtime)
        start_thread(server)
        policy_env = dict(os.environ)
        policy_env["ROZ_SESSION"] = runtime.session_path
        policy_env.pop("ROZ_CODEX_MODEL_CONFIG", None)
        if plan["policy"].get("codex_launcher"):
            policy_env["ROZ_CODEX_EXECUTABLE"] = plan["policy"]["codex_launcher"]
        if plan["policy"].get("codex_model_config"):
            policy_env["ROZ_CODEX_MODEL_CONFIG"] = json.dumps(plan["policy"]["codex_model_config"])
        entry = str(plan_path.parent / plan["policy"]["entry"])
        # 固定受限程序走与人工相同的会话接口，不直接交给 Python 解释器。
        args = (
            [sys.executable, "-m", "roz", "exec", entry]
            if plan["policy"]["kind"] == "restricted_program"
            else [
                sys.executable,
                entry,
                "--run",
                str(root),
                "--case-json",
                str(directory / "case.json"),
            ]
        )
        with (
            (directory / "policy-stdout.txt").open("w") as stdout,
            (directory / "policy-stderr.txt").open("w") as stderr,
        ):
            process = subprocess.Popen(
                args,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
                cwd=directory,
                env=policy_env,
            )
            runtime.event("policy_started", pid=process.pid, policy=plan["policy"])
            code, timed_out = wait_owned(
                process, runtime.budget()["seconds_remaining"], adopted_parent=os.getpid()
            )
            status = "timeout" if timed_out else "completed" if code == 0 else "policy_error"
            runtime.event("policy_finished", exit_code=code, timed_out=timed_out)
        runtime.request_stop()
        # A policy that exits while a program is active cannot leave actuation
        # behind. The outer process deadline also covers a hung native call here.
        with runtime.command_lock:
            if runtime.access.privileged:
                runtime.check({"kind": "task_success"}, level="task")
            else:
                runtime.seal_grade()
        try:
            runtime.learning.verify()
        except (OSError, ValueError) as failure:
            status = "protocol_error"
            error = str(failure)
        models = runtime.accounting.summary()
        if plan["policy"]["model_usage"] == "not_used" and models["reported_calls"]:
            status = "protocol_error"
            error = "policy declared no model calls but recorded some"
        declared = plan["policy"]["model_versions"]
        for value in runtime.accounting.calls.values():
            call = value["payload"]
            if declared and declared.get(call["provider"]) != call["model"]:
                status = "protocol_error"
                error = "reported model version disagrees with declared policy"
        runtime.finish(status)
    except BaseException as failure:
        if status not in ("timeout", "protocol_error"):
            status = "startup_error" if runtime is None else "policy_error"
        error = str(failure)
        traceback.print_exc()
        if runtime is not None:
            runtime.request_stop()
            runtime.finish(status)
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        if backend is not None:
            backend.close()
        atomic_json(
            directory / "worker-result.json",
            {"execution_status": status, "error": error, "wall_s": time.monotonic() - started},
        )
    return 0 if status == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
