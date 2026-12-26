"""独立 CPU 服务。只运行 PyRoki 求解，环境动作与碰撞复核始终留在宿主。"""

import argparse
import hashlib
import json
import os
import socketserver
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=4)
def compiled(spec):
    """相同标定共用编译结果。缓存不含观测、关节状态或任务目标。"""
    from roz.tools.planning.single.pyroki_solver import build_solver

    return build_solver(json.loads(spec))


def solve(chain, start, target):
    import numpy as np

    spec = json.dumps(chain, sort_keys=True, allow_nan=False)
    initial = np.asarray(start, dtype=np.float32)
    pose = np.asarray(target, dtype=np.float32)
    if (
        initial.shape != (len(chain["axes"]),)
        or pose.shape != (7,)
        or not np.isfinite(initial).all()
        or not np.isfinite(pose).all()
    ):
        raise ValueError("起点或目标位姿无效")
    q, current, actual = compiled(spec)(initial, pose)
    return dict(
        solver="PyRoki",
        chain_sha256=hashlib.sha256(spec.encode()).hexdigest(),
        joints=q.tolist(),
        start_fk=current.tolist(),
        end_fk=actual.tolist(),
    )


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(10)
        call_id = None
        try:
            request = json.loads(self.rfile.readline(16384))
            call_id = request["call_id"]
            if request["tool"] != "inverse_kinematics":
                raise ValueError("不支持的请求")
            response = json.dumps(
                dict(call_id=call_id, ok=True, result=solve(**request["args"])), allow_nan=False
            )
        except Exception as error:
            response = json.dumps(
                dict(
                    call_id=call_id,
                    ok=False,
                    error=dict(code="IK_ERROR", message=type(error).__name__),
                )
            )
        self.wfile.write((response + "\n").encode())


def main():
    parser = argparse.ArgumentParser(description="在 CPU 上启动 PyRoki 逆运动学服务")
    parser.add_argument("--socket", type=Path, required=True)
    args = parser.parse_args()
    os.environ["JAX_PLATFORMS"] = "cpu"
    os.umask(0o077)
    args.socket.parent.mkdir(parents=True, exist_ok=True)
    with socketserver.UnixStreamServer(str(args.socket), Handler) as server:
        try:
            print("PyRoki 服务开始监听", args.socket, flush=True)
            server.serve_forever()
        finally:
            args.socket.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
