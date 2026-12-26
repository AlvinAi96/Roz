"""合成 RoboDojo 封存回合的头部与双腕录像，保留三份源文件。"""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def cameras(receipt):
    """核对三个视角均来自同一次原生判分，输出固定的头、左腕、右腕顺序。"""
    result = Path(receipt["result"]).resolve(strict=True)
    native = json.loads((result / "_result.json").read_text())["details"]["0"]
    if native["layout_id"] != 0 or native["success"] is not receipt["success"]:
        raise ValueError("原生结果与回执不符")
    videos = [Path(p).resolve(strict=True) for p in receipt["videos"]]
    if len(videos) != 3 or any(p.parent != result or p.suffix != ".mp4" for p in videos):
        raise ValueError("只接受回合目录内的三路 MP4")
    sources = []
    for camera in ("head", "left_wrist", "right_wrist"):
        matches = [p for p in videos if f"_cam_{camera}_" in p.name]
        if len(matches) != 1 or matches[0] in sources:
            raise ValueError(f"视角缺失或重复 {camera}")
        sources.append(matches[0])
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    files = cameras(json.loads((args.run / "verified.json").read_text()))
    if args.out.suffix != ".mp4" or args.out.exists():
        parser.error("输出须为新 MP4 路径")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = [args.ffmpeg, "-nostdin", "-v", "error", "-xerror", "-threads", "3"]
    # 原片按步采样。复核时统一慢放 6.25 倍，末帧保留 1 秒。
    graph = (
        "[0:v]scale=1280:960[h];[1:v][2:v]vstack[w];"
        "[h][w]hstack,setpts=6.25*PTS,fps=25,tpad=stop_mode=clone:stop_duration=1[out]"
    )
    with TemporaryDirectory(dir=args.out.parent) as temp:
        movie = Path(temp) / "review.mp4"
        subprocess.run(
            [
                *ffmpeg,
                *[item for path in files for item in ("-i", path)],
                "-filter_complex",
                graph,
                "-map",
                "[out]",
                "-c:v",
                "libx264",
                "-threads",
                "4",
                "-preset",
                "veryfast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                movie,
            ],
            check=True,
        )
        subprocess.run([*ffmpeg, "-i", movie, "-f", "null", "-"], check=True)
        movie.rename(args.out)


if __name__ == "__main__":
    main()
