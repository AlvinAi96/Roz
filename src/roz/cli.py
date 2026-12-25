"""Roz 命令行入口，负责读取配置和向对应会话提交请求。"""

import argparse
import json
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

from roz.envs import BACKENDS, catalog
from roz.envs.registry import libero_profile
from roz.records.store import dumps
from roz.runtime.client import SessionError, command
from roz.runtime.factory import create
from roz.runtime.transport import make_server, start_thread


def backend_argument(name):
    if name in BACKENDS or libero_profile(name) is not None:
        return name
    raise argparse.ArgumentTypeError("请使用 roz backends 中的环境或 LIBERO 套件任务编号")


def demo(args):
    """A deterministic reference policy exercises the API; it is not an LLM agent."""
    if args.backend not in ("tabletop", "robosuite-lift"):
        raise ValueError(
            "this demo supports tabletop/Panda OSC Lift; use a profile-aware policy for other backends"
        )
    if not all(getattr(args, key, False) for key in ("privileged", "task_prior", "trusted_code")):
        raise ValueError(
            "legacy scripted demo requires --privileged --task-prior --trusted-code; use roz.agent.codex with a sensor host for the default agent path"
        )
    runtime = create(args)
    runtime.meta["model_usage_coverage"] = "not_used"
    runtime.records.artifact("run.json", runtime.meta)
    execution_status = "policy_error"
    server = make_server(runtime)
    start_thread(server)
    root = runtime.records.root
    try:
        print(
            dumps(
                {
                    "viewer": server.base_url,
                    "run": str(root),
                    "policy": "scripted feedback reference",
                }
            ),
            flush=True,
        )
        stages = [
            {"id": name, "goal": goal}
            for name, goal in (
                ("approach", "open gripper and approach cube from above"),
                ("descend", "reach cube grasp pose"),
                ("grasp", "close gripper and verify grasp"),
                ("lift", "lift cube and verify native task condition"),
            )
        ]
        command(root, {"command": "plan", "stages": stages})
        observed = command(root, {"command": "observe"})["observation"]
        cube = observed["cube"]
        physics = args.backend == "robosuite-lift"
        servo = """
def servo(target, grip, tolerance=0.012):
    for _ in range(160):
        obs = observe()["observation"]
        error = [a-b for a,b in zip(target, obs["eef"])]
        if sum(e*e for e in error)**0.5 < tolerance:
            return
        if obs["action_dim"] == 7:
            action = [max(-1., min(1., e / 0.05)) for e in error] + [0.,0.,0.,grip]
        else:
            action = [max(-.03, min(.03, e)) for e in error] + [grip]
        step(action)
    raise RuntimeError("servo did not reach measured target")
"""
        above = [cube[0], cube[1], cube[2] + 0.14]
        grasp = [cube[0], cube[1], cube[2] + (0.005 if physics else 0)]
        lift = [cube[0], cube[1], cube[2] + 0.22]
        zero = [0.0] * (6 if physics else 3)
        segments = [
            (
                "approach",
                servo + f"step({zero + [-1.0]}, repeat=10)\nservo({above}, -1.)",
                [],
                [{"kind": "eef_at", "position": above}],
            ),
            (
                "descend",
                servo + f"servo({grasp}, -1., tolerance=0.008)",
                [{"kind": "eef_at", "position": above}],
                [{"kind": "eef_at", "position": grasp}],
            ),
            (
                "grasp",
                f"step({zero + [1.0]}, repeat=25)",
                [{"kind": "eef_at", "position": grasp}],
                [{"kind": "grasped"}],
            ),
            (
                "lift",
                servo + f"servo({lift}, 1.)",
                [{"kind": "grasped"}],
                [{"kind": "task_success"}],
            ),
        ]
        checkpoint = None
        for index, (sid, code, pre, post) in enumerate(segments):
            if index == 1:
                checkpoint = command(root, {"command": "checkpoint"})["checkpoint"]
            result = command(
                root,
                {
                    "command": "execute",
                    "segment": {
                        "id": sid,
                        "code": code,
                        "preconditions": pre,
                        "postconditions": post,
                        "estimated_actions": 180 if physics else 50,
                        "timeout_s": 120,
                    },
                },
            )
            print(dumps(result), flush=True)
            if result["program"]["status"] != "PASS" or result["subtask"]["status"] != "PASS":
                print(
                    dumps(
                        {
                            "checkpoint_for_recovery": checkpoint,
                            "result": "reference policy failed; inspect evidence",
                        }
                    )
                )
                return 1
        final = command(root, {"command": "check"})
        execution_status = "completed" if final["status"] == "PASS" else "policy_error"
        print(dumps({"task": final, "records": str(root)}), flush=True)
        return 0 if final["status"] == "PASS" else 1
    finally:
        runtime.request_stop()
        server.shutdown()
        server.server_close()
        runtime.backend.close()
        runtime.finish(execution_status)


def parser():
    root = argparse.ArgumentParser(
        prog="roz", description="在仿真里执行分段操作，检查证据与剩余预算。"
    )
    sub = root.add_subparsers(dest="operation", required=True)
    run = sub.add_parser("run", help="按 YAML 启动独立会话，agent 为 codex 时会调用在线模型")
    run.add_argument("--config", required=True, help="任务配置文件")
    run.add_argument("--run", help="新运行目录，默认在 runs 下生成")
    program = sub.add_parser("exec", help="把受限 Python 文件提交给当前会话")
    program.add_argument("program", help="程序路径")
    program.add_argument("--run", help="运行目录，省略时使用 ROZ_SESSION")
    measure = sub.add_parser("measure", help="通过 SAM 3 测量已有观测中的目标")
    measure.add_argument("--run", help="运行目录，省略时使用 ROZ_SESSION")
    measure.add_argument("--obs-id", required=True, help="当前分支的观测编号")
    measure.add_argument("--target", required=True, help="目标描述")
    inspect = sub.add_parser("inspect-candidate", help="查看当前候选在原图中的局部像素")
    inspect.add_argument("--run", help="运行目录，省略时使用 ROZ_SESSION")
    inspect.add_argument("--candidate-id", required=True, help="measure 返回的候选编号")
    for name in ("host", "demo"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--run", required=True)
        cmd.add_argument("--backend", type=backend_argument, default="tabletop")
        cmd.add_argument("--seed", type=int, default=1)
        cmd.add_argument("--actions", type=int, default=1000)
        cmd.add_argument("--reserve", type=int, default=50)
        cmd.add_argument("--programs", type=int, default=16)
        cmd.add_argument("--seconds", type=float, default=5400)
        cmd.add_argument("--phase", choices=["development", "evaluation"], default="development")
        cmd.add_argument("--instruction")
        cmd.add_argument("--failure-checkpoints", action="store_true", help="后台保留失败段前的私有快照")
        cmd.add_argument(
            "--privileged",
            action="store_true",
            help="特权对照，允许读取仿真真值",
        )
        cmd.add_argument(
            "--task-prior",
            action="store_true",
            help="显式启用跨任务或跨会话经验",
        )
        cmd.add_argument("--sensors", choices=["rgb", "rgbd"], default="rgbd")
        cmd.add_argument(
            "--trusted-code",
            action="store_true",
            help="旧版可信 Python，须同时声明特权与任务先验",
        )
        cmd.add_argument(
            "--depth-sigma",
            type=float,
            default=0.0,
            help="模拟深度误差的标准差，单位为米",
        )
        cmd.add_argument(
            "--depth-quantization",
            type=float,
            default=0.0,
            help="深度的量化间隔，单位为米，0 表示关闭",
        )
        cmd.add_argument("--depth-dropout", type=float, default=0.0, help="逐像素深度缺失概率")
        cmd.add_argument(
            "--sensor-seed",
            type=int,
            help="深度噪声随机种子，与场景初态分开",
        )
        cmd.add_argument(
            "--experience-store",
            help="共享经验库，默认与运行目录同级",
        )
        cmd.add_argument(
            "--learned-policy",
            action="append",
            default=[],
            help="登记固定版本的控制器 JSON，可重复指定",
        )
        if name == "host":
            cmd.add_argument("--port", type=int, default=8765)
    for name in (
        "observe",
        "context",
        "check",
        "checkpoint",
        "plan",
        "execute",
        "restore",
        "model-call",
        "stop",
        "finish",
    ):
        cmd = sub.add_parser(name)
        cmd.add_argument("--run", help="运行目录，省略时使用 ROZ_SESSION")
        if name == "observe":
            cmd.add_argument("--camera", help="相机名，省略时使用默认相机")
        if name in ("plan", "execute", "model-call"):
            cmd.add_argument("--file", required=True, help="JSON 文件，传入 - 读取标准输入")
        if name == "restore":
            cmd.add_argument("--checkpoint", required=True)
            cmd.add_argument("--reflection", required=True)
        if name == "stop":
            cmd.add_argument("--reason", default="operator requested action stop")
    cmd = sub.add_parser("replay-segment", help="在新调试目录恢复现场并重跑一段")
    cmd.add_argument("--source", required=True, help="原运行目录")
    cmd.add_argument("--segment", type=int, required=True, help="原程序序号")
    cmd.add_argument("--run", required=True, help="新调试目录")
    cmd.add_argument("--request", help="用修订版请求 JSON，省略时使用原程序")
    cmd.add_argument("--from-actions", action="store_true", help="旧记录无快照时重放已确认的前置动作")
    cmd.add_argument("--sam3-socket")
    cmd.add_argument("--pyroki-socket")
    cmd = sub.add_parser("view")
    source = cmd.add_mutually_exclusive_group(required=True)
    source.add_argument("--run", help="查看单次运行")
    source.add_argument("--plan", help="查看已封存批次")
    cmd.add_argument("--demos", help="批次的 MP4 目录，文件名使用用例编号")
    cmd.add_argument("--port", type=int, default=8766)
    exp = sub.add_parser("experience")
    operations = exp.add_subparsers(dest="experience_operation", required=True)
    add = operations.add_parser("add")
    add.add_argument("--run", required=True)
    add.add_argument("--file", required=True)
    add.add_argument("--store")
    search = operations.add_parser("search")
    search.add_argument("--store", required=True)
    search.add_argument("--backend", required=True)
    search.add_argument("--query", required=True)
    search.add_argument("--context", help="JSON string-valued context file")
    search.add_argument("--limit", type=int, default=5)
    inspect = operations.add_parser("inspect")
    inspect.add_argument("--store", required=True)
    inspect.add_argument("--id", required=True)
    skill = sub.add_parser("skill", help="验证并登记技能版本")
    skill_commands = skill.add_subparsers(dest="skill_operation", required=True)
    admission = skill_commands.add_parser("admit", help="核对两份封存批次")
    admission.add_argument("--config", required=True)
    lookup = skill_commands.add_parser("search", help="只查已入库的技能")
    lookup.add_argument("--library", required=True)
    lookup.add_argument("--query", required=True)
    lookup.add_argument("--context", required=True, help="适用条件的 JSON 文件")
    report = sub.add_parser("report")
    report.add_argument("--run", required=True)
    sub.add_parser(
        "backends",
        help="列出已登记的任务、机械臂和控制器",
    )
    learned = sub.add_parser("policy")
    learning = learned.add_subparsers(dest="policy_operation", required=True)
    training = learning.add_parser("fit")
    training.add_argument("--dataset", required=True)
    training.add_argument("--out", required=True)
    training.add_argument("--id", required=True)
    training.add_argument("--backend", required=True, action="append", choices=BACKENDS)
    inspecting = learning.add_parser("inspect")
    inspecting.add_argument("--file", required=True)
    batch = sub.add_parser("eval", help="冻结并运行 YAML 定义的评测批次")
    batch.add_argument("--config", required=True, help="批次 YAML 文件")
    batch.add_argument("--out", help="新批次根目录，续跑时请指定原目录")
    batch.add_argument("--resume", action="store_true", help="复核原清单后只启动未执行项")
    batch.add_argument("--max-cases", type=int, help="本次最多启动的用例数")
    evaluation = sub.add_parser("evaluate")
    stages = evaluation.add_subparsers(dest="evaluation_operation", required=True)
    sealing = stages.add_parser("freeze")
    sealing.add_argument("--spec", required=True)
    sealing.add_argument("--out", required=True)
    for name in ("run", "report", "verify"):
        cmd = stages.add_parser(name)
        cmd.add_argument("--plan", required=True)
        if name == "run":
            cmd.add_argument(
                "--resume",
                action="store_true",
                help="核对封存后只启动从未运行的用例",
            )
            cmd.add_argument("--max-cases", type=int, help="本次允许新启动的用例数")
        elif name == "report":
            cmd.add_argument("--summary", action="store_true", help="显示中文简报和逐例判定")
    return root


def main():
    args = parser().parse_args()
    try:
        if args.operation == "run":
            from roz.runtime.config import task_options
            from roz.runtime.host import supervise

            raise SystemExit(supervise(task_options(args.config, args.run)))
        elif args.operation == "exec":
            from roz.runtime.program import read_program

            result = command(args.run, {"command": "submit", "segment": read_program(args.program)})
            print(dumps(result))
            if result["program"]["status"] != "PASS":
                raise SystemExit(1)
        elif args.operation == "backends":
            print(dumps({"backends": catalog()}))
        elif args.operation == "policy":
            from roz.tools.action.single.learned import fit, load

            result = (
                fit(args.dataset, args.out, args.id, args.backend)
                if args.policy_operation == "fit"
                else load(args.file)
            )
            print(dumps(result))
        elif args.operation == "demo":
            raise SystemExit(demo(args))
        elif args.operation == "host":
            from roz.runtime.host import supervise

            raise SystemExit(supervise(args))
        elif args.operation == "replay-segment":
            from roz.runtime.segment_replay import replay

            print(dumps(replay(args)))
        elif args.operation == "view":
            from roz.web.server import serve

            serve(args.run, args.port, plan=args.plan, demos=args.demos)
        elif args.operation == "experience":
            from roz.memory.library import ExperienceStore, rank_cases, strings_map

            if args.experience_operation == "add":
                data = json.loads(
                    sys.stdin.read() if args.file == "-" else Path(args.file).read_text()
                )
                store = ExperienceStore(
                    args.store or Path(args.run).resolve().parent / "experiences.sqlite3"
                )
                result = store.add(args.run, data)
            else:
                store = ExperienceStore(args.store, readonly=True)
                if args.experience_operation == "inspect":
                    result = store.get(args.id)
                else:
                    context = strings_map(
                        json.loads(Path(args.context).read_text()) if args.context else {},
                        "context",
                    )
                    if "backend" in context and context["backend"] != args.backend:
                        raise ValueError("context backend disagrees with --backend")
                    docs, rejected = store.documents(args.backend)
                    ranked = rank_cases(
                        docs, args.query, {**context, "backend": args.backend}, args.limit
                    )
                    result = {
                        "matches": [
                            {
                                **{
                                    k: entry["document"][k]
                                    for k in (
                                        "id",
                                        "summary",
                                        "conditions",
                                        "outcomes",
                                        "selected_task_status",
                                    )
                                },
                                "matched_terms": entry["matched_terms"],
                            }
                            for entry in ranked
                        ],
                        "rejected": rejected,
                    }
            print(dumps(result))
        elif args.operation == "skill":
            from roz.memory.admission import admit
            from roz.memory.skills import SkillLibrary

            if args.skill_operation == "admit":
                result = admit(args.config)
                print(dumps(result))
                if not result["registered"]:
                    raise SystemExit(1)
            else:
                result = SkillLibrary(args.library).search(
                    args.query, json.loads(Path(args.context).read_text())
                )
                print(dumps(result))
        elif args.operation == "report":
            from roz.records.accounting import load_run_report

            print(dumps(load_run_report(args.run)))
        elif args.operation == "eval":
            from roz.eval.batch import from_config

            print(
                dumps(
                    from_config(args.config, args.out, resume=args.resume, max_cases=args.max_cases)
                )
            )
        elif args.operation == "evaluate":
            from roz.eval.batch import run
            from roz.eval.evidence import verify_results
            from roz.eval.plan import freeze, verify_plan
            from roz.eval.report import aggregate, format_summary

            if args.evaluation_operation == "freeze":
                result = freeze(args.spec, args.out)
                result = {
                    "plan_id": result["plan_id"],
                    "cases": len(result["cases"]),
                    "plan": str(Path(args.out).resolve() / "plan.json"),
                }
            elif args.evaluation_operation == "run":
                result = run(args.plan, resume=args.resume, max_cases=args.max_cases)
            elif args.evaluation_operation == "verify":
                plan = verify_plan(args.plan)
                result = {
                    "plan_id": plan["plan_id"],
                    "status": "PASS",
                    "scope": "declared local fingerprints and split checks",
                }
            else:
                plan, results = verify_results(args.plan)
                result = aggregate(plan, results)
            if args.evaluation_operation == "report" and args.summary:
                print(format_summary(result))
            else:
                print(dumps(result))
        else:
            payload = {"command": args.operation}
            # 人工结束会话时同时关闭独立宿主。模型先封存，随后还要提交用量回执。
            if args.operation == "measure":
                payload.update(obs_id=args.obs_id, target=args.target)
            elif args.operation == "inspect-candidate":
                payload.update(command="inspect_candidate", candidate_id=args.candidate_id)
            if args.operation == "observe" and args.camera:
                payload["camera"] = args.camera
            if args.operation == "finish":
                payload["close_host"] = True
            if args.operation in ("execute", "plan", "model-call"):
                data = json.loads(
                    sys.stdin.read() if args.file == "-" else Path(args.file).read_text()
                )
                payload[
                    {"execute": "segment", "plan": "stages", "model-call": "call"}[args.operation]
                ] = data
            elif args.operation == "restore":
                payload.update(checkpoint=args.checkpoint, reflection=args.reflection)
            elif args.operation == "stop":
                payload["reason"] = args.reason
            print(dumps(command(args.run, payload)))
    except SessionError as error:
        print(dumps(error.json()), file=sys.stderr)
        raise SystemExit(2)
    except (ValueError, RuntimeError, OSError, urllib.error.URLError, sqlite3.Error) as error:
        print(dumps({"error": str(error)}), file=sys.stderr)
        raise SystemExit(2)
