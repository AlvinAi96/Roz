"""从已封存的原机目录生成可分享材料，按文件名白名单复制。"""

from pathlib import Path
import gzip
import shutil
import sys

from review import review
from verify import HERE, check


def publish(batch):
    review(batch)
    for name in ["plan.json", "comparison.json", "audit.csv"]:
        if (batch / name).read_text() != (HERE / name).read_text():
            raise ValueError(f"原始批次与封存不一致 {name}")
    out = HERE / "replay"
    out.mkdir(exist_ok=True)
    for folder in batch.glob("*-[0-9][0-9]"):
        dest = out / folder.name
        dest.mkdir(exist_ok=True)
        for name in ["result.json", "commands.jsonl", "reset.json", "witness.json", "rollout.mp4"]:
            shutil.copyfile(folder / name, dest / name)
        (dest / "steps.jsonl.gz").write_bytes(
            gzip.compress((folder / "steps.jsonl").read_bytes(), mtime=0)
        )
    (out / "index.html").write_text(
        (batch / "index.html").read_text().replace('href="audit.csv"', 'href="../audit.csv"')
    )
    check()


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
