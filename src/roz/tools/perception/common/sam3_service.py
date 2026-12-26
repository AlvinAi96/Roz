"""在独立环境中常驻一份 SAM 3 权重。串行执行请求，每次只处理一张图。"""

import argparse
import base64
import hashlib
import json
import math
import os
import socketserver
from pathlib import Path


def predict(processor, rgb, height, width, target, box=None):
    """解码来自宿主的 RGB，保留每一个达到置信度要求的独立实例。"""
    import numpy as np
    import torch
    from PIL import Image

    if not all(type(n) is int and 0 < n <= 512 for n in (height, width)):
        raise ValueError("图像尺寸无效")
    if not isinstance(target, str) or not 1 <= len(target.strip()) <= 200:
        raise ValueError("目标描述无效")
    if box is not None:
        if (
            not isinstance(box, list)
            or len(box) != 4
            or any(type(value) not in (float, int) or not math.isfinite(value) for value in box)
        ):
            raise ValueError("投影框需要四个有限的归一化坐标")
        x, y, box_width, box_height = box
        if (
            box_width <= 0
            or box_height <= 0
            or not box_width / 2 <= x <= 1 - box_width / 2
            or not box_height / 2 <= y <= 1 - box_height / 2
        ):
            raise ValueError("投影框需要完整位于图像中")
    image = Image.frombytes("RGB", (width, height), base64.b85decode(rgb))
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
        state = processor.set_image(image)
        output = (
            processor.set_text_prompt(prompt=target, state=state)
            if box is None
            else processor.add_geometric_prompt(box=box, label=True, state=state)
        )
        masks = output["masks"].detach().cpu().numpy()
        # 自动混合精度可能返回 bfloat16，先转单精度再交给 NumPy。
        scores = output["scores"].detach().float().cpu().numpy()
    return [
        {
            "bits": base64.b64encode(np.packbits(mask).tobytes()).decode("ascii"),
            "score": float(score),
        }
        for mask, score in zip(masks, scores, strict=True)
        if mask.any()
    ]


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(10)
        call_id = None
        try:
            request = json.loads(self.rfile.readline(1024**2 + 1))
            call_id = request["call_id"]
            if request["tool"] != "segment":
                raise ValueError
            result = predict(self.server.processor, **request["args"])
            response = {"ok": True, "result": {"masks": result, "source": self.server.source}}
        except Exception as error:
            response = {
                "ok": False,
                "error": {"code": "SEGMENTATION_ERROR", "message": type(error).__name__},
            }
        self.wfile.write(
            (json.dumps({"call_id": call_id, **response}, allow_nan=False) + "\n").encode()
        )


def main():
    parser = argparse.ArgumentParser(description="在指定 GPU 上启动 SAM 3 图像分割服务")
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--gpu", type=int, default=0)
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()
    if args.gpu < 0 or not 0 < args.threshold < 1:
        parser.error("显卡编号或置信度阈值不合法")
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    from sam3.model.sam3_image_processor import Sam3Processor
    from sam3.model_builder import build_sam3_image_model

    with args.weights.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    model = build_sam3_image_model(
        checkpoint_path=str(args.weights), load_from_HF=False, device="cuda"
    )
    processor = Sam3Processor(model, device="cuda", confidence_threshold=args.threshold)
    os.umask(0o077)
    args.socket.parent.mkdir(parents=True, exist_ok=True)
    with socketserver.UnixStreamServer(str(args.socket), Handler) as server:
        server.processor = processor
        server.source = {"model": "SAM 3", "sha256": sha, "threshold": args.threshold}
        try:
            print("SAM 3 已就绪", args.socket, sha, flush=True)
            server.serve_forever()
        finally:
            args.socket.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
