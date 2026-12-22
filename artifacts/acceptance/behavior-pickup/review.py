"""离线复核并生成本地视频索引，仅处理正式回合。"""

import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts/behavior"))
from protocol import plan, read, sha, verify, compare


def review(batch):
    batch = batch.resolve(strict=True)
    if batch.name != "formal" or batch.stat().st_dev == Path("/").stat().st_dev:
        raise ValueError("只接受独立数据盘上的正式批次")
    frozen = batch / "plan.json"
    if read(frozen) != plan():
        raise ValueError("程序摘要已变更")
    fingerprint = sha(frozen)
    records = []
    rows = []
    for case in plan()["cases"]:
        task, seed = case["task"], case["seed"]
        folder = batch / f"{task}-{seed:02}"
        r = verify(folder, case, fingerprint)
        policy = read(folder / "policy.json")
        witness = read(folder / "witness.json")
        transcript = policy["tool_transcript"]
        if (
            not transcript
            or transcript[0]["tool"] != "robot"
            or any(x["tool"] != "robot" for x in transcript)
            or not any(x["reply"].get("executed", 0) > 0 for x in transcript)
        ):
            raise ValueError(folder)
        subprocess.run(
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-v",
                "error",
                "-xerror",
                "-i",
                str(folder / "rollout.mp4"),
                "-f",
                "null",
                "-",
            ],
            check=True,
            timeout=90,
        )
        records.append(r)
        rows.append(
            dict(
                task=task,
                seed=seed,
                success=r["success"],
                step=witness["success_step"],
                steps=r["steps"],
                calls=len(transcript),
                wall_s=round(r["wall_s"], 2),
                clearance_m=round(witness["max_clearance_m"], 6),
                video_sha256=r["files"]["rollout.mp4"],
                result_sha256=sha(folder / "result.json"),
            )
        )
    summary = compare(records)
    if read(batch / "comparison.json") != summary or len({r["video_sha256"] for r in rows}) != 50:
        raise ValueError("汇总或视频重复检查未通过")
    with (batch / "audit.csv").open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=rows[0].keys())
        out.writeheader()
        out.writerows(rows)
    page = Path(__file__).with_name("review.html").read_text()
    (batch / "index.html").write_text(page.replace("/*RECORDS*/[]", json.dumps(rows)))
    print(json.dumps(summary, ensure_ascii=False))
    print("total seconds", sum(x["wall_s"] for x in rows), "plan sha256", fingerprint)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    review(parser.parse_args().batch)
