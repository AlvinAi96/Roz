"""在独立目录重建选定版本，运行对应的 LIBERO-PRO 用例。"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

HERE = Path(__file__).resolve().parent
BASE = "f6201b18b2dbaae0f554402da9121e9417b7dd68"


def load(path):
    return json.loads(path.read_text())


def checkout(src, version):
    """只在导出的固定基线上依次应用补丁。"""
    if version == "C2":
        # 只复制运行所需源码与通用说明，避免将成绩或本机状态带入新目录。
        repo = HERE.parents[2]
        src.mkdir()
        for folder in ("src/roz", ".agents/skills/robot-use"):
            shutil.copytree(repo / folder, src / folder, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("AGENTS.md", "LICENSE", "pyproject.toml"):
            shutil.copyfile(repo / name, src / name)
        return
    src.mkdir()
    archive = src.parent / "base.tar"
    subprocess.run(["git", "archive", BASE, "-o", archive], cwd=HERE.parents[2], check=True)
    with tarfile.open(archive) as tar:
        tar.extractall(src, filter="data")
    archive.unlink()
    for letter in "ABC":
        subprocess.run(
            ["git", "apply", "--unidiff-zero", HERE / f"{letter}.patch"], cwd=src, check=True
        )
        if version == letter:
            break


def services(devices, folder, version, jobs):
    """检查权重后启动独立感知与逆解进程，等全部套接字可用。"""
    weights = Path(os.environ["SAM_WEIGHTS"]).resolve(strict=True)
    with weights.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != devices[0]["sam3_model"]["sha256"]:
            raise ValueError("SAM 3 weight checksum mismatch")

    def start(name, command, **env):
        with (folder / f"{name}.log").open("a") as log:
            jobs.append(
                subprocess.Popen(
                    command, env={**os.environ, **env}, stdout=log, stderr=subprocess.STDOUT
                )
            )

    sockets = []
    for i, device in enumerate(devices):
        ik, sam = device["pyroki_socket"], device["sam3_socket"]
        sockets.extend([ik, sam])
        if Path(ik).exists() or Path(sam).exists():
            raise RuntimeError("Check existing service sockets before resuming")
        start(
            f"ik{i}",
            [os.environ["IK_PYTHON"], "-P", "-u", "-m", "roz.tools.pyroki_service", "--socket", ik],
            CUDA_VISIBLE_DEVICES="",
            JAX_PLATFORMS="cpu",
        )
        gpu = [0, 0, 2, 3][i] if version in ("C", "C2") and folder.name != "astra" else i
        start(
            f"sam{i}",
            [
                os.environ["SAM_PYTHON"],
                "-P",
                "-u",
                "-m",
                "roz.tools.sam3_service",
                "--socket",
                sam,
                "--weights",
                weights,
                "--gpu",
                str(gpu),
                "--threshold",
                str(device["sam3_model"]["threshold"]),
            ],
            CUDA_DEVICE_ORDER="PCI_BUS_ID",
        )
    for _ in range(300):
        if any(job.poll() is not None for job in jobs):
            raise RuntimeError(f"Service stopped. Check logs under {folder}")
        # 服务加载模型后才会绑定套接字，避免空连接触发错误请求。
        if all(Path(path).is_socket() for path in sockets):
            return
        time.sleep(1)
    raise TimeoutError("Service startup timed out")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=["astra", "current", "review", "1A", "1B", "1C", "2", "3", "4", "5"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--case", help="仅限 current 或 astra，指定 tasks.json 中的一个任务编号")
    parser.add_argument("--single", action="store_true", help="使用 GPU 0 串行执行所选任务")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.case is not None and args.group not in ("current", "astra"):
        parser.error("--case 只能用于 current 或 astra")
    astra = args.group == "astra"
    current = astra or args.group == "current"
    if current:
        cases = [
            row["case"] for row in load(HERE / "tasks.json")
            if args.case is None or row["case"]["id"] == args.case
        ]
        expected = 40 if args.case is None else 1
        if len(cases) != expected or len({case["id"] for case in cases}) != expected:
            parser.error("请检查 tasks.json 的任务清单和 --case 编号")
    version = "C2" if current or args.group == "review" else (args.group[1:] or "C")
    root = args.output.resolve() / args.group
    src = root / "source"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not src.exists():
        checkout(src, version)
        if astra:
            # 仅在独立副本记录逐请求回执，不改旧计划的运行指纹。
            subprocess.run(["git", "apply", HERE / "astra-usage.patch"], cwd=src, check=True)
    os.chdir(src)
    os.environ.update(
        PYTHONPATH=str(src / "src"),
        PYTHONNOUSERSITE="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    sys.path.insert(0, os.environ["PYTHONPATH"])
    from roz.eval.batch import run
    from roz.eval.evidence import verify_results
    from roz.eval.plan import freeze, verify_plan
    from roz.records.provenance import provenance

    spec = load(HERE / ("astra.json" if astra else "config.json"))
    runtime = spec.pop("versions")[version]
    digest = hashlib.sha256(json.dumps(provenance(), sort_keys=True).encode()).hexdigest()
    if digest != runtime["runtime_sha256"]:
        raise ValueError("Runtime checksum mismatch")
    if args.group == "review":
        cases = [
            row["case"] for row in load(HERE / "tasks.json")
            if (row["batch"] == 1 and row["case"]["id"] != "long-06-35")
            or row["case"]["id"] in {"object-03-19", "object-00-49"}
        ]
    elif not current:
        cases = [
            row["case"]
            for row in load(HERE / "tasks.json")
            if row["batch"] == int(args.group[0]) and (version == "C" or row["version"] == version)
        ]
    device = spec.pop("device")
    devices = []
    for i in range(1 if args.single else min(4, len(cases))):
        devices.append(
            dict(
                device,
                render=dict(device["render"], gpu=i),
                sam3_socket=str(root / f"sam{i}.sock"),
                pyroki_socket=str(root / f"ik{i}.sock"),
            )
        )
    if len(os.fsencode(devices[0]["sam3_socket"])) >= 108:
        raise ValueError("Use a shorter output directory for Unix sockets")
    spec["policy"]["file"] = str(src / "src/roz/agent/codex.py")
    spec.update(
        name=f"LIBERO-PRO {args.group}",
        cases=cases,
        limits=runtime["limits"],
        devices=devices,
        development_roots=[str(args.development.resolve(strict=True))],
    )
    plan = root / "batch/plan.json"
    config = root / "spec.json"
    if not plan.exists():
        config.write_text(json.dumps(spec, indent=2))
        freeze(config, plan.parent)
    frozen = verify_plan(plan)
    if (
        load(config) != spec
        or frozen["cases"] != cases
        or frozen["fingerprint"]["runtime"] != provenance()
    ):
        raise ValueError("Plan mismatch. Use a fresh output directory")
    print(plan, len(cases), digest, flush=True)
    if not args.run:
        return
    # 目录加锁，避免两个驱动同时启动服务。
    import fcntl

    lock = (root / "services.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    endpoints = [Path(d[k]) for d in devices for k in ("sam3_socket", "pyroki_socket")]
    if any(p.exists() for p in endpoints):
        raise RuntimeError("Check existing service sockets before resuming")
    jobs = []
    try:
        services(devices, root, version, jobs)
        report = run(plan, resume=(plan.parent / "cases").exists())
        _, rows = verify_results(plan)
        for row in rows:
            print(row["case"]["id"], row["task_status"], round(row["wall_s"], 2))
        print(load(plan.parent / "execution-state.json"))
        if report["protocol_status"] != "PASS" or report["executed_cases"] != len(cases):
            raise SystemExit(1)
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
        for endpoint in endpoints:
            if endpoint.is_socket():
                endpoint.unlink()
        lock.close()


if __name__ == "__main__":
    main()
