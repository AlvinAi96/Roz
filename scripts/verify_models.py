"""只读核对已经下载的推理文件。未下载、下载中或摘要不符均返回非零退出码。"""

import argparse
import hashlib
from pathlib import Path

# 大文件使用仓库 LFS 对象摘要，普通文件按 Git blob 计算对象编号。
FILES = {
    "sam3/sam3.pt": (
        3450062241,
        "9999e2341ceef5e136daa386eecb55cb414446a00ac2b55eb2dfd2f7c3cf8c9e",
    ),
    "RLinf-Pi05-LIBERO-130-fullshot-SFT/model.safetensors": (
        7473091464,
        "4d9089c941793f170b625c2ed0ac7a3aa09b6f103e52dbbc82e67301529d6683",
    ),
    "RLinf-Pi05-LIBERO-130-fullshot-SFT/physical-intelligence/libero/norm_stats.json": (
        4507,
        "7e9c1cd512cfe9925a0b97e61d7839fc873fb0b3",
    ),
}


def verify(path, size, expected):
    """流式读取，避免将多 GB 权重整体加载到内存。"""
    if not path.is_file():
        return "文件未就绪"
    if path.stat().st_size != size:
        return "大小不符"
    digest = hashlib.sha256() if len(expected) == 64 else hashlib.sha1(f"blob {size}\0".encode())
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return "通过" if digest.hexdigest() == expected else "摘要不符"


def main():
    parser = argparse.ArgumentParser(description="核对 SAM 3、RLinf π₀.₅ 权重及归一化参数")
    parser.add_argument("directory", type=Path, help="含两个模型子目录的路径")
    root = parser.parse_args().directory
    failed = False
    for name, (size, expected) in FILES.items():
        state = verify(root / name, size, expected)
        print(state, name)
        failed = failed or state != "通过"
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
