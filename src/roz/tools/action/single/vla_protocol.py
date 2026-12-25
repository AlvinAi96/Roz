"""π₀.₅ 的本地服务协议。请求仅包含 RGB、编码器状态与当前指令。"""

import base64
import binascii

from roz.contracts import finite_vector

MODEL = "RLinf-Pi05-LIBERO-130-fullshot-SFT"
REVISION = "6222623f635769bfc73c9472e29fab9b7fd8e027"
WEIGHTS = "4d9089c941793f170b625c2ed0ac7a3aa09b6f103e52dbbc82e67301529d6683"
NORMALIZATION = "7e9c1cd512cfe9925a0b97e61d7839fc873fb0b3"
CHUNK = 5

CAMERAS = ("agentview", "robot0_eye_in_hand")


def instruction_text(value):
    """按原文发送指令。空文本及超过协议长度的输入报错。"""
    if not isinstance(value, str) or not value.strip() or len(value.encode()) > 2048:
        raise ValueError("需要有效指令，UTF-8 长度不超过 2048 字节")
    return value


def proprioception(observation):
    """按 RLinf 约定，把世界坐标末端姿态和两指编码器拼成八维状态。"""
    import numpy as np

    position = finite_vector(observation["eef"], 3)
    w, x, y, z = finite_vector(observation["eef_quaternion_wxyz"], 4)
    if abs(np.linalg.norm([w, x, y, z]) - 1.0) > 0.0001:
        raise ValueError("末端四元数无效")
    w = np.clip(w, -1.0, 1.0)
    denom = np.sqrt(1.0 - w * w)
    # 模型训练使用带原符号的轴角编码，与最短弧旋转向量的范围不同。
    axis_angle = np.zeros(3) if denom <= 1e-8 else np.array([x, y, z]) * (2 * np.arccos(w) / denom)
    return [*position, *axis_angle.tolist(), *finite_vector(observation["gripper_qpos"], 2)]


def encode_image(rgb):
    """Roz 图像已经翻转纵向。再翻转横向，得到 RLinf 使用的 180° 旋转视图。"""
    if rgb.shape != (256, 256, 3) or rgb.dtype.name != "uint8":
        raise ValueError("推理需要 256 × 256 RGB 图像")
    return base64.b64encode(rgb[:, ::-1].tobytes()).decode("ascii")


def decode_image(value):
    import numpy as np

    try:
        data = base64.b64decode(value, validate=True)
    except (TypeError, ValueError, binascii.Error) as error:
        raise ValueError("RGB 数据编码无效") from error
    if len(data) != 256 * 256 * 3:
        raise ValueError("RGB 数据大小无效")
    return np.frombuffer(data, dtype=np.uint8).reshape(1, 256, 256, 3).copy()


def action_rows(value):
    """完整验证动作块后再交给控制层。"""
    if not isinstance(value, list) or not 1 <= len(value) <= CHUNK:
        raise ValueError("推理动作块长度无效")
    return [finite_vector(row, 7) for row in value]
