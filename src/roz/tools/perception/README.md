# 感知

## 模块职责

用当前相机、深度和标定回答“看到了什么，在哪里”。

- [`common`](common/README.md) 处理取图、分割、选点和三维测量，与臂数无关。
- `single` 放依赖唯一机械臂的感知逻辑。当前单臂取图和目标选择都在 `common`。
- `multi` 放需要区分多条手臂的感知逻辑。当前多相机测量由[各基准适配器](../../benchmarks/README.md)处理。

像素以原图左上角为原点。标明相机、坐标系和单位，缺失深度时保留未知。

[工具总览](../README.md) · [可用信息](../../../../docs/development/information-access.md)
