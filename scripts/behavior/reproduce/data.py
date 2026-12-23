"""保留官方许可交互，下载并先校验官方压缩包，再交给 OmniGibson 安装。"""

from pathlib import Path
import os
from unittest.mock import patch

from behavior.protocol import ASSETS, sha
from omnigibson.utils import asset_utils as assets

REVISION = "9f0d57d465726976ed98138d3f8b8ca3e2186775"
ROOT = Path(os.environ["P"]).resolve()
DATA = ROOT / "data"
download = assets.hf_hub_download


def install(name, installer):
    target = DATA / name
    marker = target / ".verified"
    digest = ASSETS[name]
    if Path(assets.get_dataset_path(name)).resolve() != target:
        raise ValueError("数据目录与预期不符")
    if target.exists():
        if not marker.is_file() or marker.read_text().strip() != digest:
            raise ValueError(f"已有未核验的目录，保留现场，请使用独立目录或先将其移走 {target}")
        if name == "behavior-1k-assets":
            installer()
        return
    verified = False

    def checked(*, repo_id, filename, repo_type, local_dir):
        nonlocal verified
        if repo_id != "behavior-1k/zipped-datasets" or Path(filename).name != filename:
            raise ValueError("上游下载路径变化")
        archive = ROOT / "downloads" / filename
        if not archive.exists():
            archive = Path(
                download(
                    repo_id=repo_id,
                    filename=filename,
                    repo_type=repo_type,
                    revision=REVISION,
                    local_dir=str(ROOT / "downloads"),
                )
            )
        if sha(archive) != digest:
            raise ValueError(f"压缩包摘要不符 {archive}")
        verified = True
        return str(archive)

    with patch.object(assets, "hf_hub_download", checked):
        installer()
    if not verified or not target.is_dir():
        raise RuntimeError(f"未完成校验及安装 {name}")
    marker.write_text(digest)
    print("已安装", name)


if __name__ == "__main__":
    if DATA.stat().st_dev == Path("/").stat().st_dev:
        raise ValueError("请使用数据盘")
    install("behavior-1k-assets", assets.download_behavior_1k_assets)
    install("omnigibson-robot-assets", assets.download_omnigibson_robot_assets)
    install("2026-challenge-task-instances", assets.download_2026_challenge_task_instances)
