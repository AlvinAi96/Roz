"""RoboDojo 34. Run with the protocol interpreter, in normal (non-optimized) mode."""

import argparse
import fcntl
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path

from catalog import manifest
from incident import diagnose

# 直接运行此脚本时也使用与其他基准相同的计价模块。
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from roz import settings
from roz.records.pricing import costs

CODE = Path(__file__).resolve().parent
ROOT = CODE.parents[1]
PROTOCOL = CODE / "protocol"
JOINT = ROOT / "src/roz/benchmarks/robodojo/joint"
MODEL = settings.model_config()
LIMITS = settings.run_config("robodojo")["limits"]
if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
    raise SystemExit("Assertions must be enabled")


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


rows = read(ROOT / "configs/robodojo/tasks.json")


def check(*, write_lock=False):
    """只检查当前协议的输入。旧成绩和录像不参与启动、评分或用量核验。"""
    assert len(rows) == len({item["task"] for item in rows}) == 34
    assert manifest(rows) == read(PROTOCOL / "tasks.json")
    lockfile = PROTOCOL / "sensor_policy.json"
    files = {
        "../../" + p.relative_to(ROOT).as_posix()
        for p in JOINT.rglob("*")
        if p.suffix in {".py", ".yml"}
    }
    files |= {
        "../../src/roz/functions/kinematics/hardware_fk.py",
        "../../src/roz/functions/kinematics/link_mesh.py",
        "../../src/roz/tools/planning/multi/preview.py",
        "../../configs/robodojo/tools.json",
        "../../configs/robodojo/run.json",
        "../../src/roz/robots/__init__.py",
        "../../src/roz/robots/x5.py",
        "host.sh",
        "isolate.sh",
        "run.py",
        "catalog.py",
        "protocol/bench.patch",
        "protocol/compat.patch",
        "../../src/roz/agent/provider.py",
        "../../src/roz/skills/__init__.py",
        "../../src/roz/skills/common/SKILL.md",
        "../../src/roz/benchmarks/__init__.py",
        "../../src/roz/benchmarks/robodojo/__init__.py",
        "../../src/roz/benchmarks/robodojo/adapter.py",
        "../../src/roz/benchmarks/robodojo/checkpoint.py",
        "../../src/roz/benchmarks/robodojo/spec.py",
        "../../src/roz/settings.py",
        "../../src/roz/skills/robodojo/SKILL.md",
        "guard.py",
        "replay.py",
        "server.py",
        "incident.py",
        "../../src/roz/records/pricing.py",
        "../../src/roz/records/redaction.py",
        "../../src/roz/runtime/restricted.py",
        *(
            "../../" + str(p.relative_to(ROOT))
            for folder in (
                "checks",
                "benchmarks/robodojo/checks",
                "runtime/policy",
                "runtime/checkpoint",
            )
            for p in (ROOT / "src/roz" / folder).rglob("*.py")
        ),
    }
    policy = {k: sha(CODE / k) for k in sorted(files)}
    if write_lock:
        lockfile.write_text(json.dumps(policy, indent=2) + "\n")
    pinned = read(lockfile)
    changed = sorted(k for k in files | set(pinned) if pinned.get(k) != policy.get(k))
    if changed:
        raise ValueError(f"评测源码变动，检查后更新版本清单 {changed}")
    print(f"Verified {len(rows)} instructions and {len(policy)} policy files", flush=True)


def assets():
    """按固定数据集版本核验所有 LFS 文件和普通 Git 对象。"""
    items = json.loads(gzip.decompress((PROTOCOL / "assets.json.gz").read_bytes()))
    for k, (size, digest) in items.items():
        path = Path(os.environ["ASSETS"]) / k
        assert path.stat().st_size == size, k
        h = hashlib.sha256() if len(digest) == 64 else hashlib.sha1(f"blob {size}\0".encode())
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1048576), b""):
                h.update(block)
        assert h.hexdigest() == digest, k
    print("Assets verified", len(items))


def setup(create):
    """仅在新目录复制、打补丁，随后逐文件核验。"""
    for interpreter, name in [(sys.executable, "protocol"), (sim, "sim")]:
        subprocess.run([interpreter, "-I", CODE / "environment.py", name], check=True)
    for k, rev in read(PROTOCOL / "revisions.json").items():

        def git(*args):
            return subprocess.check_output(["git", "-C", R / k, *args], text=True).strip()

        assert git("rev-parse", "HEAD") == rev and not git("status", "--porcelain", "-uno"), k
    for k, h in read(PROTOCOL / "layouts.json").items():
        assert sha(A / "Eval_Layout/RoboDojo/arx_x5/0" / k) == h, k
    for name, src in [("bench", R), ("compat", R / "third_party/IsaacLab")]:
        dst = D / name
        files = read(PROTOCOL / (name + ".json"))
        if create:
            dst.mkdir()
            for k in files:
                (dst / k).parent.mkdir(exist_ok=True, parents=True)
                (dst / k).write_bytes((src / k).read_bytes())
            subprocess.run(
                ["patch", "--batch", "-p1", "-s", "-i", PROTOCOL / (name + ".patch")],
                cwd=dst,
                check=True,
            )
        for k, h in files.items():
            assert sha(dst / k) == h, k
    b = D / "bench"
    x = b / "XPolicyLab"
    config = (PROTOCOL / "curobo.yml.in").read_text().replace("__ASSETS__", str(A))
    ff = Path(
        subprocess.check_output(
            [sim, "-c", "import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())"], text=True
        ).strip()
    )
    if create:
        for k in ["runs", "bin", "eval_result", "bench/XPolicyLab/policy"]:
            (D / k).mkdir(parents=True)
        for p in [x, x / "policy"]:
            (p / "__init__.py").touch()
        (D / "curobo.yml").write_text(config)
    assert (D / "curobo.yml").read_text() == config
    for dest, src in [
        (b / "Assets", A),
        (b / "third_party", R / "third_party"),
        (b / "eval_result", D / "eval_result"),
        (x / "client_server", R / "XPolicyLab/client_server"),
        (x / "utils", R / "XPolicyLab/utils"),
        (x / "policy/RozJoint", JOINT),
        (D / "bin/ffmpeg", ff),
    ]:
        if create:
            dest.symlink_to(src)
        assert dest.samefile(src), dest
    print("Prepared tree verified", flush=True)


def dump(p, data):
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    t.replace(p)


def verify_videos(folder):
    videos = list(folder.rglob("*.mp4"))
    assert len(videos) == 3
    for camera in ("head", "left_wrist", "right_wrist"):
        assert sum(f"_cam_{camera}_" in video.name for video in videos) == 1
    for v in videos:
        subprocess.run(
            [D / "bin/ffmpeg", "-v", "error", "-xerror", "-i", v, "-f", "null", "-"], check=True
        )
    return videos


def audit(d):
    """同时核对模型回执、原生判分、录像和逐段实际执行。"""
    task = d.name
    a = json.loads((d / "receipt.json").read_text())
    assert (
        a["model"] == MODEL["model"]
        and a["reasoning_effort"] == MODEL["model_reasoning_effort"]
        and not a["protocol_violation"]
    )
    assert (d / "episode.started").exists() and json.loads((d / "layout.json").read_text()) == dict(
        task=task, seed=0, layout=[0]
    )
    folder = D / "eval_result/RoboDojo" / task / "RozJoint/arx_x5/0_roz6" / ("roz34_" + task)
    result = json.loads((folder / "_result.json").read_text())
    assert result["eval_time"] == 1 and result["details"]["0"]["layout_id"] == 0
    if result["details"]["0"].get("error"):
        raise RuntimeError("原生裁判报告执行异常，详见 _result.json")
    videos = verify_videos(folder)
    assert a["status"] == "completed" and not a.get("error") and not a.get("provider_error")
    seg = list(map(json.loads, (d / "segments.jsonl").read_text().splitlines()))
    trace = list(map(json.loads, (d / "execution.jsonl").read_text().splitlines()))
    assert len(seg) == len(trace) > 0
    steps = 0
    for i, (x, y) in enumerate(zip(seg, trace), 1):
        assert x["frame"] == y["frame"] == i and x["actions"] == y["command"]
        assert len(y["steps"]) == y["report"]["executed"] <= 20
        steps += len(y["steps"])
    assert steps > 0 and steps == (d / "host.log").read_bytes().count(b"env0 step: ")
    if task == "fold_clothes":
        raw = (d / "host.log").read_bytes()
        assert (
            b"CLOTH_BUFFER" in raw
            and b"SURFACE_APPLY_AT_RESET" in raw
            and b"surface contact buffer overflow" not in raw
        )
    assert (d / "policy.finished").exists() or trace[-1]["report"]["status"] == "closed"
    c = costs(a) if a["model"] == "gpt-6.3-astra" else []
    dump(d / "cost.json", c)
    return dict(
        task=task,
        steps=steps,
        segments=len(trace),
        result=str(folder),
        videos=[str(v) for v in videos],
        requests=len(c) if c else None,
        usd=str(sum(Decimal(i["estimated_usd"]) for i in c)) if c else None,
        usage=a["provider_usage"],
        **result["details"]["0"],
    )


def run(n, task, d):
    """独立策略服务就绪后才启动宿主。零号仅用于无模型自检。"""
    env = dict(os.environ, ROZ_DOJO_EPISODE_DIR=str(d), ROBODOJO_RUN_ID="roz34_" + task)
    start = time.time()
    with (d / "policy.log").open("w") as log, (d / "host.log").open("w") as sim:
        srv = subprocess.Popen(
            [sys.executable, "-u", CODE / "server.py", str(n)],
            env=env,
            cwd=D,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            while not (d / "ready").exists():
                if srv.poll() is not None or time.time() - start > 60:
                    raise RuntimeError("policy startup")
                time.sleep(0.25)
            port = (d / "ready").read_text()
            rc = subprocess.call(
                ["bash", CODE / "host.sh", task, "RozJoint", port],
                env=env,
                cwd=D,
                stdout=sim,
                stderr=subprocess.STDOUT,
            )
            dump(d / "host.json", dict(rc=rc, start=start, end=time.time()))
        finally:
            (d / "host.exited").touch()
            try:
                srv.wait(120)
            except subprocess.TimeoutExpired:
                srv.terminate()
                srv.wait(15)
        if rc != 0 or srv.returncode != 0:
            raise RuntimeError(f"宿主退出码 {rc}，策略服务退出码 {srv.returncode}")
    if n == 0:
        native = (
            D
            / "eval_result/RoboDojo"
            / task
            / "RozJoint/arx_x5/0_roz6"
            / ("roz34_" + task)
            / "_result.json"
        )
        result = read(native)
        verify_videos(native.parent)
        assert (
            sum(
                len(json.loads(line)["steps"])
                for line in (d / "execution.jsonl").read_text().splitlines()
            )
            == 4
        )
        assert (
            not result["details"]["0"].get("error")
            and (d / "policy.finished").exists()
            and read(d / "layout.json")["layout"] == [0]
        )
        print("Offline smoke passed (unscored)")
        return
    report = audit(d)
    report["seconds"] = time.time() - start
    dump(d / "verified.json", report)
    print("verified", task, report["score"], report["seconds"], report["usd"], flush=True)


def check_settings(work, *, prepare):
    # 可调参数单独封存。修改参数后应选择新的工作目录。
    from roz.runtime.policy import mode

    config = dict(
        policy=settings.policy(),
        mode=mode(),
        limits=LIMITS,
        tools=settings.read(settings.suite_dir("robodojo") / "tools.json"),
        tasks=sha(ROOT / "configs/robodojo/tasks.json"),
        code=sha(PROTOCOL / "sensor_policy.json"),
    )
    frozen = work / "config.json"
    if prepare:
        dump(frozen, config)
    if read(frozen) != config:
        raise ValueError("当前配置与准备阶段不同，请使用新的 WORK")


def main():
    global D
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["check", "assets", "prepare", "smoke", "run", "summary"])
    group = p.add_mutually_exclusive_group()
    group.add_argument("--task", type=int, choices=range(1, 35))
    group.add_argument("--all", action="store_true")
    p.add_argument("--write-lock", action="store_true", help="仅 check 模式可更新源码摘要")
    a = p.parse_args()
    if a.action == "run" and not (a.task or a.all):
        p.error("choose --task N or --all")
    if a.write_lock and a.action != "check":
        p.error("--write-lock 只能与 check 一起使用")
    check(write_lock=a.write_lock)
    if a.action == "check":
        return
    if a.action == "assets":
        return assets()
    D = Path(os.environ["WORK"]).resolve()
    if a.action == "prepare":
        D.mkdir(parents=True)
    with (D / "batch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_locked(a)


def run_locked(a):
    global R, A, sim
    check_settings(D, prepare=a.action == "prepare")
    if a.action == "summary":
        done = []
        for row in rows:
            d = D / "runs" / row["task"]
            if (d / "verified.json").exists():
                report = audit(d)
                done.append(report)
                print(d.name, report["success"], report["score"] * 100)
        print("Verified", len(done), "/34")
        if len(done) != 34:
            raise SystemExit("Incomplete")
        print(
            "Success %.2f%%, mean %.2f"
            % (sum(t["success"] for t in done) * 100 / 34, sum(t["score"] for t in done) * 100 / 34)
        )
        return
    R = Path(os.environ["DOJO"]).resolve()
    A = Path(os.environ["ASSETS"]).resolve()
    sim = Path(os.environ["SIM_PY"]).absolute()
    os.environ.update(
        WORK=str(D),
        CODE=str(CODE),
        ROZ_HOST_SECONDS=str(LIMITS["host_seconds"]),
        R=str(R),
        SIM_PY=str(sim),
        PYTHONPATH=os.pathsep.join(map(str, [ROOT, ROOT / "src", R, R / "XPolicyLab"])),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONNOUSERSITE="1",
    )
    setup(a.action == "prepare")
    if a.action == "prepare":
        return
    if os.environ.get("OMNI_KIT_ACCEPT_EULA") != "YES":
        raise SystemExit("Check Isaac Sim license first")
    numbers = [0] if a.action == "smoke" else range(1, 35) if a.all else [a.task]
    for n in numbers:
        task = rows[n - 1]["task"] if n else "align_blocks"
        d = D / "runs" / task
        if (d / "verified.json").exists():
            audit(d)
            continue
        if d.exists():
            raise RuntimeError("Prior attempt, no overwrite: " + task)
        d.mkdir()
        print(time.ctime(), n, task, flush=True)
        try:
            run(n, task, d)
        except Exception as exc:
            dump(
                d / "interrupted.json",
                dict(
                    task=task,
                    status="interrupted",
                    reason=type(exc).__name__ + ": " + str(exc)[:160],
                    **diagnose(d),
                ),
            )
            raise


if __name__ == "__main__":
    main()
