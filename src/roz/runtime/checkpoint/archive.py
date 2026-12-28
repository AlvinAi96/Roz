"""宿主私有存档。索引最后写入，相同的传感器数组只存一份。"""

import hashlib
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def write(path, data):
    """保证读取者看到完整文件。临时文件和发布后的文件都仅限当前用户。"""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(data)
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def checked(path, expected):
    if path.is_symlink():
        raise ValueError("存档不能是符号链接")
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError("快照内容与摘要不符")
    return data


class Archive:
    """只编码数据。没有 pickle、可执行类名或外部文件路径。"""

    def __init__(self, root):
        self.root = root / "private" / "checkpoints"
        self.blobs = self.root / "blobs"

    def _put(self, data):
        key = digest(data)
        path = self.blobs / key
        if not path.exists():
            write(path, data)
        return key

    def _get(self, key):
        if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key):
            raise ValueError("快照数据编号无效")
        return checked(self.blobs / key, key)

    def pack(self, value):
        if value is None or type(value) in (str, bool, int, float):
            return value
        if isinstance(value, bytes):
            return ["bytes", self._put(value)]
        if isinstance(value, (list, tuple)):
            return ["tuple" if isinstance(value, tuple) else "list", list(map(self.pack, value))]
        if isinstance(value, dict):
            return ["dict", [[self.pack(k), self.pack(v)] for k, v in value.items()]]
        # 不带相机的入门示例只用标准库保存标量和容器。
        import numpy as np

        if isinstance(value, np.generic):
            return self.pack(value.item())
        if isinstance(value, np.ndarray):
            if value.dtype.kind not in "biuf":
                raise ValueError("只可存储数值数组")
            return ["array", value.dtype.str, list(value.shape), self._put(value.tobytes())]
        raise TypeError("不支持此快照数据类型")

    def unpack(self, node):
        if node is None or type(node) in (str, bool, int, float):
            return node
        kind, *args = node
        if kind == "bytes":
            return self._get(*args)
        if kind == "array":
            import numpy as np

            dtype, shape, key = args
            if not re.fullmatch(r"[|<>][biuf](1|2|4|8)", dtype):
                raise ValueError("无效的数组类型")
            if not all(type(n) is int and n >= 0 for n in shape):
                raise ValueError("无效的数组维数")
            raw = self._get(key)
            if len(raw) != math.prod(shape) * np.dtype(dtype).itemsize:
                raise ValueError("数组长度与维数不符")
            return np.frombuffer(raw, dtype=dtype).reshape(shape).copy()
        (items,) = args
        if kind == "dict":
            return {self.unpack(k): self.unpack(v) for k, v in items}
        if kind in ("list", "tuple"):
            values = map(self.unpack, items)
            return tuple(values) if kind == "tuple" else list(values)
        raise ValueError("未知的快照格式")
