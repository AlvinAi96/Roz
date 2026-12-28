"""固定清单中单题的冻结、运行与核验。默认只生成计划，实际评测需 --run。"""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import roz
from roz.eval.batch import run
from roz.eval.evidence import verify_results
from roz.eval.plan import freeze, verify_plan

from roz import settings as config


def specification(case_id, out, development, gpu):
    """只选择已登记的初态。把开发记录目录交给现有防重叠检查。"""
    settings = config.run_config("libero")
    # 固定清单中的宿主只认识 programs。每个外层请求至多启动一次程序。
    settings["limits"]["programs"] = settings["limits"].pop("calls")
    settings["cases"] = config.read(config.suite_dir("libero") / "tasks.json")["cases"]
    model = config.model_config()
    settings["policy"] = dict(
        kind="external_coding_agent",
        model_usage="reported",
        model_versions={"codex-cli": model["model"]},
        codex_model_config=model,
    )
    selection = [item for item in settings["cases"] if item["id"] == case_id]
    if len(selection) != 1:
        raise ValueError(f"未登记或重复的用例 {case_id}")
    device = settings.pop("device")
    if gpu is not None:
        if gpu < 0:
            raise ValueError("GPU 编号不能为负")
        device["render"]["gpu"] = gpu
    sockets = [str(out / name) for name in ("sam.sock", "ik.sock")]
    if any(len(os.fsencode(path)) >= 108 for path in sockets):
        raise ValueError("请使用较短的输出路径以便创建 Unix 套接字")
    device.update(sam3_socket=sockets[0], pyroki_socket=sockets[1])
    settings["policy"]["file"] = str(
        Path(roz.__file__).resolve().parent / "benchmarks/libero/policy.py"
    )
    root = development.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("开发记录目录无效")
    return dict(
        settings,
        name="Roz LIBERO-PRO",
        cases=selection,
        devices=[device],
        development_roots=[str(root)],
    )


@contextmanager
def services(device, out):
    """只管理本次创建的分割和逆解进程，退出时保留两份日志。"""
    weights = Path(os.environ["SAM_WEIGHTS"]).resolve(strict=True)
    model = device["sam3_model"]
    with weights.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(2**20), b""):
            digest.update(block)
    if digest.hexdigest() != model["sha256"]:
        raise ValueError("SAM 3 权重摘要不符")
    ik, sam = device["pyroki_socket"], device["sam3_socket"]
    jobs = []

    def start(label, args, **env):
        with (out / f"{label}.log").open("x") as log:
            jobs.append(
                subprocess.Popen(
                    args, env={**os.environ, **env}, stdout=log, stderr=subprocess.STDOUT
                )
            )

    try:
        start(
            "ik",
            [
                os.environ["IK_PYTHON"],
                "-P",
                "-u",
                "-m",
                "roz.tools.planning.single.pyroki_service",
                "--socket",
                ik,
            ],
            CUDA_VISIBLE_DEVICES="",
            JAX_PLATFORMS="cpu",
        )
        start(
            "sam",
            [
                os.environ["SAM_PYTHON"],
                "-P",
                "-u",
                "-m",
                "roz.tools.perception.common.sam3_service",
                "--socket",
                sam,
                "--weights",
                weights,
                "--gpu",
                str(device["render"]["gpu"]),
                "--threshold",
                str(model["threshold"]),
            ],
            CUDA_DEVICE_ORDER="PCI_BUS_ID",
        )
        for _ in range(300):
            if any(job.poll() is not None for job in jobs):
                raise RuntimeError(f"服务启动失败，查看 {out} 下的日志")
            if all(Path(path).is_socket() for path in (ik, sam)):
                yield
                return
            time.sleep(1)
        raise TimeoutError("等待感知和逆解服务超时")
    finally:
        for job in jobs:
            if job.poll() is None:
                job.terminate()
        for job in jobs:
            try:
                job.wait(timeout=25)
            except subprocess.TimeoutExpired:
                job.kill()
                job.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--development-root", required=True, type=Path)
    parser.add_argument("--gpu", type=int)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    out = args.output.resolve()
    spec = specification(args.case, out, args.development_root, args.gpu)
    out.mkdir(parents=True, exist_ok=False)
    source = out / "spec.json"
    source.write_text(json.dumps(spec, indent=2) + "\n")
    freeze(source, out / "batch")
    plan = out / "batch/plan.json"
    frozen = verify_plan(plan)
    print(frozen["plan_id"], args.case, flush=True)
    if args.run:
        with services(spec["devices"][0], out):
            report = run(plan, max_cases=1)
        print(report["protocol_status"], report["executed_cases"], flush=True)
        _, rows = verify_results(plan)
        if len(rows) != 1 or rows[0]["case"]["id"] != args.case:
            raise RuntimeError("缺少与冻结计划匹配的结果")
        print(args.case, rows[0]["task_status"], rows[0]["wall_s"])


if __name__ == "__main__":
    main()
