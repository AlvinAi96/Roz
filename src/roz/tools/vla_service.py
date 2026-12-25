"""加载指定的 RLinf π₀.₅ 权重，串行处理本机 Unix 套接字的预测请求。"""

import argparse
import hashlib
import json
import os
import socketserver
from pathlib import Path

from roz.tools.action.single.vla_protocol import (
    CHUNK,
    MODEL,
    NORMALIZATION,
    REVISION,
    WEIGHTS,
    action_rows,
    decode_image,
    instruction_text,
)


def verify(directory):
    """校验公开发行的原始权重和归一化统计。"""
    weights = directory / "model.safetensors"
    with weights.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != WEIGHTS:
            raise ValueError("RLinf π₀.₅ 权重摘要不符")
    stats = directory / "physical-intelligence/libero/norm_stats.json"
    data = stats.read_bytes()
    if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != NORMALIZATION:
        raise ValueError("LIBERO 归一化统计与发行版本不同")


class Policy:
    def __init__(self, directory):
        import torch
        from omegaconf import OmegaConf
        from rlinf.models.embodiment.openpi import get_model

        # 对齐 RPent 的 LIBERO 推理配置。优化器和训练状态不加载。
        config = OmegaConf.create(
            {
                "model_type": "openpi",
                "model_path": str(directory),
                "openpi_data": {
                    "norm_stats_path": str(
                        directory / "physical-intelligence/libero/norm_stats.json"
                    ),
                },
                "precision": None,
                "pi05": True,
                "is_lora": False,
                "lora_rank": 32,
                "num_action_chunks": CHUNK,
                "action_dim": 7,
                "use_proprio": True,
                "num_steps": 5,
                "add_value_head": False,
                "openpi": {
                    "task": "eval",
                    "config_name": "pi05_libero",
                    "model_action_dim": 32,
                    "max_token_len": 200,
                    "paligemma_variant": "gemma_2b",
                    "action_expert_variant": "gemma_300m",
                    "num_images_in_input": 2,
                    "action_env_dim": 7,
                    "action_chunk": CHUNK,
                    "num_steps": 5,
                    "torch_compile": False,
                    "noise_level": 0.5,
                    "noise_method": "flow_sde",
                    "train_expert_only": True,
                    "value_after_vlm": False,
                    "value_vlm_mode": "mean_token",
                    "detach_critic_input": None,
                    "add_value_head": False,
                },
            }
        )
        self.model = get_model(config).cuda().eval()
        self.torch = torch

    def infer(self, *, main_rgb, wrist_rgb, state, instruction, seed):
        """严格验证输入、运行一次动作块推理，返回规范化动作。"""
        import numpy as np

        from roz.contracts import finite_vector

        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError("推理随机种子无效")
        obs = dict(
            main_images=decode_image(main_rgb),
            wrist_images=decode_image(wrist_rgb),
            extra_view_images=None,
            states=np.array([finite_vector(state, 8)], dtype=np.float32),
            task_descriptions=[instruction_text(instruction)],
        )
        self.torch.cuda.reset_peak_memory_stats()
        with self.torch.random.fork_rng(devices=[0]), self.torch.inference_mode():
            self.torch.manual_seed(seed)
            array, _ = self.model.predict_action_batch(obs, mode="eval")
        if hasattr(array, "detach"):
            array = array.detach().float().cpu().numpy()
        actions = action_rows(np.asarray(array)[0].tolist())
        return dict(
            actions=actions, device_peak_allocated_bytes=self.torch.cuda.max_memory_allocated()
        )


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(10)
        call_id = None
        try:
            request = json.loads(self.rfile.readline(768 * 1024))
            call_id = request["call_id"]
            if request["tool"] == "identity" and request["args"] == {}:
                result = self.server.identity
            elif request["tool"] == "predict":
                result = self.server.policy.infer(**request["args"])
                result["source"] = self.server.identity
            else:
                raise ValueError("未知推理请求")
            response = dict(ok=True, result=result)
        except Exception as error:
            print(f"推理请求失败 {type(error).__name__}", flush=True)
            response = dict(ok=False, error=dict(code="VLA_ERROR", message=type(error).__name__))
        try:
            self.wfile.write(
                (json.dumps(dict(call_id=call_id, **response), allow_nan=False) + "\n").encode()
            )
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    parser = argparse.ArgumentParser(description="启动 LIBERO π₀.₅ 本地推理服务")
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--gpu", default=0, type=int)
    args = parser.parse_args()
    if args.gpu < 0 or not args.socket.is_absolute() or args.socket.exists():
        parser.error("需要非负显卡编号和新的绝对套接字路径")
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    os.environ["ROBOT_PLATFORM"] = "LIBERO"
    os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
    os.umask(0o077)
    verify(args.checkpoint)
    policy = Policy(args.checkpoint)
    args.socket.parent.mkdir(parents=True, exist_ok=True)
    with socketserver.UnixStreamServer(str(args.socket), Handler) as server:
        server.policy = policy
        server.identity = dict(
            model=MODEL,
            revision=REVISION,
            sha256=WEIGHTS,
            norm_stats_blob=NORMALIZATION,
            chunk=CHUNK,
            gpu=args.gpu,
        )
        try:
            print(json.dumps(server.identity), flush=True)
            server.serve_forever()
        finally:
            args.socket.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
