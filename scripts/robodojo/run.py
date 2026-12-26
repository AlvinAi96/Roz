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
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from astra_cost import costs

CODE = Path(__file__).resolve().parent
ROOT = CODE.parents[1]
REF = ROOT / "artifacts/acceptance/robodojo-34"
if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
    raise SystemExit("Assertions must be enabled")


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


rows = read(CODE / "instructions.json")


def check():
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=REF, check=True)
    assert manifest(rows) == read(CODE / "tasks.json")
    ref = read(REF / "results.json")
    # 旧成绩仍由归档摘要校验，当前策略单独校验。
    policy = read(CODE / "sensor_policy.json")
    assert set(policy) == {"joint/" + k for k in ref["policy_sha256"]} | {
        "../../src/roz/hardware_fk.py", "host.sh", "../../src/roz/agent/provider.py",
        "../../src/roz/agent/skill.py", "../../.agents/skills/robot-use/SKILL.md",
        "../../src/roz/benchmarks/__init__.py", "../../src/roz/benchmarks/robodojo/__init__.py",
        "../../src/roz/benchmarks/robodojo/adapter.py", "../../src/roz/benchmarks/robodojo/profile.json",
        "../../src/roz/benchmarks/robodojo/SKILL.md",
        "guard.py", "server.py", "incident.py", "../astra_cost.py",
        "../../src/roz/runtime/restricted.py", "../../src/roz/runtime/worker.py",
        *("../../" + str(p.relative_to(ROOT)) for folder in ("checks", "benchmarks/robodojo/checks", "runtime/policy")
          for p in (ROOT / "src/roz" / folder).rglob("*.py")),
    }
    for k, h in policy.items():
        assert sha(CODE / k) == h, k
    tasks = ref["tasks"]
    assert len(tasks) == len(rows) == 34
    videos = set()
    for n, (row, t) in enumerate(zip(rows, tasks), 1):
        assert t["id"] == n and t["key"] == row["task"]
        assert hashlib.sha256(row["description"].encode()).hexdigest() == t["instruction_sha256"]
        if (ROOT / "evidence").exists():
            base = ROOT / "evidence" / t["key"]
            native = base / "_result.json"
            trace = base / "execution.jsonl"
            assert sha(native) == t["native_sha256"] and sha(trace) == t["execution_sha256"]
            r = read(native)
            assert r["eval_time"] == 1 and r["score"] == t["score"]
            assert (
                r["details"]["0"]["success"] == t["success"] and r["details"]["0"]["layout_id"] == 0
            )
            assert (
                sum(len(json.loads(line)["steps"]) for line in trace.read_text().splitlines())
                == t["steps"]
            )
        assert len(t["videos"]) == 1
        for v in t["videos"]:
            assert (REF / v).is_file()
            videos.add(v)
    assert videos == {p.relative_to(REF).as_posix() for p in (REF / "media").glob("*.mp4")}
    wins = sum(t["success"] for t in tasks)
    avg = sum(t["score"] for t in tasks) / 34
    assert wins == 30 and abs(avg - 90) < 1e-6 and len(videos) == 34
    print(f"Reference OK: {wins}/34 ({wins / 34:.2%}), mean {avg:.2f}, 34 videos", flush=True)


def assets():
    """按固定数据集版本核验所有 LFS 文件和普通 Git 对象。"""
    items = json.loads(gzip.decompress((CODE / "assets.json.gz").read_bytes()))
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
    for k, rev in read(CODE / "revisions.json").items():

        def git(*args):
            return subprocess.check_output(["git", "-C", R / k, *args], text=True).strip()

        assert git("rev-parse", "HEAD") == rev and not git("status", "--porcelain", "-uno"), k
    for k, h in read(CODE / "layouts.json").items():
        assert sha(A / "Eval_Layout/RoboDojo/arx_x5/0" / k) == h, k
    for name, src in [("bench", R), ("compat", R / "third_party/IsaacLab")]:
        dst = D / name
        files = read(CODE / (name + ".json"))
        if create:
            dst.mkdir()
            for k in files:
                (dst / k).parent.mkdir(exist_ok=True, parents=True)
                (dst / k).write_bytes((src / k).read_bytes())
            subprocess.run(
                ["patch", "--batch", "-p1", "-s", "-i", CODE / (name + ".patch")],
                cwd=dst,
                check=True,
            )
        for k, h in files.items():
            assert sha(dst / k) == h, k
    b = D / "bench"
    x = b / "XPolicyLab"
    config = (CODE / "curobo.yml.in").read_text().replace("__ASSETS__", str(A))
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
        (x / "policy/RozJoint", CODE / "joint"),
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
        a["model"] == "gpt-6.3-astra"
        and a["reasoning_effort"] == "medium"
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
    c = costs(a)
    dump(d / "cost.json", c)
    return dict(
        task=task,
        steps=steps,
        segments=len(trace),
        result=str(folder),
        videos=[str(v) for v in videos],
        requests=len(c),
        usd=str(sum(Decimal(i["estimated_usd"]) for i in c)),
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


def main():
    global D, R, A, sim
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["check", "assets", "prepare", "smoke", "run", "summary"])
    group = p.add_mutually_exclusive_group()
    group.add_argument("--task", type=int, choices=range(1, 35))
    group.add_argument("--all", action="store_true")
    a = p.parse_args()
    check()
    if a.action == "check":
        return
    if a.action == "assets":
        return assets()
    D = Path(os.environ["WORK"]).resolve()
    if a.action == "prepare":
        D.mkdir(parents=True)
    lock = (D / "batch.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
    if a.action == "run" and not (a.task or a.all):
        p.error("choose --task N or --all")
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
                dict(task=task, status="interrupted", reason=type(exc).__name__ + ": " + str(exc)[:160],
                     **diagnose(d)),
            )
            raise


if __name__ == "__main__":
    main()
