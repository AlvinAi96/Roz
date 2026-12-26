# 模型操作指引

[加载器](__init__.py)只读取主 Skill 和当前基准的补充。[适配器](../benchmarks/__init__.py)把两份正文和本次授权的操作交给模型。其他基准、示例和开发说明不会随目录自动加载。

| 范围 | 维护内容 |
|---|---|
| [通用](common/SKILL.md) | 依据本轮证据规划、复查和停止 |
| [LIBERO-PRO](libero/SKILL.md) | 单臂相机、受限程序和抓放反馈 |
| [RoboTwin](robotwin/SKILL.md) | 双臂目标、预检和协同操作 |
| [RoboDojo](robodojo/SKILL.md) | 多视角测量、手臂与夹爪指令 |
| [BEHAVIOR](behavior/SKILL.md) | 底盘、躯干与双臂控制 |

按[六项模板](../../../docs/development/skill-standard.md)编写。指引依赖某个操作时，在[基准配置](../../../configs/README.md)的 `skill_requires` 登记。增加基准还需更新 [SUITES](../settings.py)、本表和[打包清单](../../../pyproject.toml)。

```bash
roz config robotwin
python -m unittest discover -s tests/benchmarks -p 'test_tool_permissions.py' -v
```
