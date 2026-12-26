"""双臂基准共用的无损图像编码。只接收适配器已授权的画面。"""

import base64
import io


def inline_png(image, archive=None):
    """编码一次，内联图和可选的宿主存档使用相同的 PNG 字节。"""
    with io.BytesIO() as stream:
        image.save(stream, format="PNG", compress_level=1)
        raw = stream.getvalue()
    if archive is not None:
        archive.write_bytes(raw)
    return dict(
        type="inputImage", imageUrl="data:image/png;base64," + base64.b64encode(raw).decode()
    )
