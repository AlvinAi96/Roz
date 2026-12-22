# Roz · RoboTwin 2.0 Clean 影像库

[下载整套素材](https://github.com/AlvinAi96/Roz/archive/refs/heads/media/robotwin-clean-50.zip) · [逐题成绩](../../../../docs/robotwin-clean-50.md) · [复现指南](../../../../docs/dual-arm.md)

解压后用浏览器打开 `index.html`。可按编号、中文或英文任务名搜索，也可只看原生 PASS 或 FAIL。素材包含 40 个通过和 10 个失败回合，文件名以两位任务编号开头。

## 剪辑与前端接入

- MP4 为 H.264、1280 × 720、25 fps、yuv420p，支持渐进播放。无音轨、字幕或水印。按仿真时间播放，首尾共停留一秒。额外机位仅用于离线渲染。素材时长与模型在线耗时不同。
- [index.json](index.json) 的每项对应一个回合。`number`、`task`、`cn`、`instruction` 表示编号、英文标识、中文概述和任务原句。`video`、`poster` 均相对于该文件所在目录，部署时保留相对路径。
- `native` 来自原生判定，`seed` 是实际种子。`steps` 为双臂动作数，`frames` 为视频帧数，`seconds` 为素材时长，`elapsed_s` 为在线回合耗时。`usage` 保存原始模型用量。
- `sha256` 和 `program_sha256` 分别对应视频与动作程序。Linux 下运行 `sha256sum -c SHA256SUMS` 校验全套视频。`max_joint_error` 是按记录精度比较的最大关节偏差（弧度）。

```bash
git clone --depth 1 --single-branch --branch media/robotwin-clean-50 https://github.com/AlvinAi96/Roz.git roz-videos
cd roz-videos
sha256sum -c SHA256SUMS
```
