# 模型与权限测试

## 模块职责

检查模型收到的内容、可用操作、程序限制和中断处理。

先[安装测试依赖](../README.md#安装测试依赖)，再从仓库根目录选择整组测试或单项检查。

```bash
# 运行模型会话、工具权限和受限程序的整组测试。
python -m unittest discover -s tests/agent -v

# 单独验证不同权限下的观测和回执是否会泄漏隐藏信息。
python -m unittest discover -s tests/agent -p 'test_access.py' -v
```

| 文件 | 核对内容 |
|---|---|
| [test_interactions.py](test_interactions.py) | 对比四套基准开启采集前后的请求和操作，验证图片顺序、脱敏、断线与写入失败 |
| [test_access.py](test_access.py) | 固定公开输入，逐项切换权限并检查隐藏标记不会泄漏 |
| [test_codex_policy.py](test_codex_policy.py) | 检查首帧权限、相机顺序、图文一起发送、回合确认、用量和断线处理 |
| [test_experience.py](test_experience.py) | 核对经验来源、真实终局和可检索范围 |
| [test_hybrid.py](test_hybrid.py) | 核对三种调用模式、按预检选路、程序停止和重复图片的处理 |
| [test_restricted.py](test_restricted.py) | 运行允许的闭环代码，拦截越权访问和资源超限 |
| [test_sensor_boundary.py](test_sensor_boundary.py) | 用缺深度、过期图像和隐藏字段检查观测边界 |
| [test_skill_admission.py](test_skill_admission.py) | 对比成对证据，检查经验准入与撤销 |
| [test_unprivileged_memory.py](test_unprivileged_memory.py) | 过滤特权经验，检查普通会话如何绑定当前证据 |
