"""SAM 3 的轻量客户端。深度与标定始终保留在任务进程。"""

import base64


class Sam3:
    def __init__(self, address, timeout=60, *, expected=None):
        self.expected = expected
        self.address = address
        self.timeout = timeout

    def segment(self, rgb, target):
        """同一服务可以供多轮任务使用，每个响应必须与输入图像尺寸一致。"""
        return self._segment(rgb, target)

    def segment_box(self, rgb, target, box):
        """同一目标的当前视图补证可发送物体投影框。"""
        return self._segment(rgb, target, box=box)

    def _segment(self, rgb, target, **prompt):
        import numpy as np

        from roz.runtime.client import Client

        h, w = rgb.shape[:2]
        if rgb.dtype != np.uint8 or rgb.shape != (h, w, 3) or max(h, w) > 512:
            raise ValueError("需要不超过 512 像素的 RGB 图像")
        response = Client(self.address, timeout=self.timeout).call(
            "segment",
            rgb=base64.b85encode(rgb.tobytes()).decode("ascii"),
            height=h,
            width=w,
            target=target,
            **prompt,
        )
        if not isinstance(response, dict) or not isinstance(response.get("masks"), list):
            raise ValueError("分割服务返回格式异常")
        if self.expected is not None and response.get("source") != self.expected:
            raise ValueError("分割服务的权重或阈值与冻结配置不同")
        result = []
        for item in response["masks"]:
            data = base64.b64decode(item["bits"], validate=True)
            if len(data) != (h * w + 7) // 8:
                raise ValueError("掩码长度与图像不一致")
            mask = (
                np.unpackbits(np.frombuffer(data, dtype=np.uint8), count=h * w)
                .reshape(h, w)
                .astype(bool)
            )
            if mask.any():
                result.append((mask, float(item["score"])))
        return result, response["source"]
