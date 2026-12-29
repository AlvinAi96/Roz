# 基准、注册与判据测试

## 模块职责

检查任务清单、适配器、工具权限和各套基准的判分边界。

先[安装测试依赖](../README.md#安装测试依赖)，再从仓库根目录选择整组测试或单项检查。

```bash
# 运行四套基准的任务清单、适配器和判分测试。
python -m unittest discover -s tests/benchmarks -v

# 单独核对配置校验、参数传递和本地文件隔离。
python -m unittest discover -s tests/benchmarks -p 'test_settings.py' -v
```

`test_behavior_fk.py` 需要独立环境。见[原生测试](../native/README.md)。

| 文件 | 核对内容 |
|---|---|
| [test_architecture.py](test_architecture.py) | 核对统一注册、三种调用模式、首帧、批量权限、结束与回放 |
| [test_behavior_fk.py](test_behavior_fk.py) | 核对末端和相机位姿，检查三路选点只随深度与本体读数变化 |
| [test_benchmark_inventory.py](test_benchmark_inventory.py) | 核对四套任务数量、种子、单题冻结和服务隔离 |
| [test_checks.py](test_checks.py) | 核对检查清单的生成、作用域、预算和触发位置 |
| [test_evaluation_boundary.py](test_evaluation_boundary.py) | 固定传感器输入，检查评分与隐藏状态无法影响决策 |
| [test_robodojo_interruptions.py](test_robodojo_interruptions.py) | 覆盖查询权限、超时取消及主机异常 |
| [test_robodojo_motion.py](test_robodojo_motion.py) | 核对预检估步、双臂同步、夹爪时序、归位、腕部干涉和跟踪偏差 |
| [test_robodojo_render_wait.py](test_robodojo_render_wait.py) | 核对预检不取图、不执行，验证画面同步和超时 |
| [test_robotwin_control.py](test_robotwin_control.py) | 核对选点、闭爪倾角与滚转、路径预检和跟踪异常停止 |
| [test_robotwin_descent.py](test_robotwin_descent.py) | 识别假支撑，验证首步拒绝、末步缩短、缺测处理和闭爪暂停 |
| [test_robotwin_release.py](test_robotwin_release.py) | 校验归档摘要，重放关节动作并核对实际种子和判定 |
| [test_robotwin_review.py](test_robotwin_review.py) | 检查口沿测量、收回时的视野、松爪后的步数和停止条件 |
| [test_robotwin_wrist.py](test_robotwin_wrist.py) | 用合成深度图检查腕部阻挡、指尖横扫、双臂斜向接近和整段预算 |
| [test_project_layout.py](test_project_layout.py) | 核对工具表、源码入口、文档链接和凭据忽略规则。按编号校验 LIBERO-PRO 和 BEHAVIOR 的录像链接，拦截其他飞书内部链接 |
| [test_settings.py](test_settings.py) | 修改临时配置，核对预算、模式、任务和权限，检查复现记录排除个人配置 |
| [test_tool_permissions.py](test_tool_permissions.py) | 核对四套工具权限、参数声明和 LIBERO-PRO 补拍建议，拒绝未授权操作 |

[返回测试导航](../README.md)
