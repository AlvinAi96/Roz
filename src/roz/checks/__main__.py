"""从各基准的默认配置生成检查说明，不启动仿真或模型。"""

import argparse
from pathlib import Path

from roz.benchmarks import interface_for
from roz.benchmarks.__main__ import describe
from roz.settings import SUITES
from .registry import COMMON

HERE = Path(__file__).parent

INTRO = """# 运行时检查

## 模块职责

模型提出动作后，Roz 先检查这次请求能不能执行。运动途中如果发现异常，Roz 还会决定是否停下。

例如夹爪移动需要 6 步，但只剩 5 步可用。系统会拒绝这次移动，告诉模型还剩 5 步。模型可以改用更短的动作。

想知道物体有没有抓稳、放对，请看[抓放检查工具](../tools/verification/README.md)。

## 从哪里读

| 文件或目录 | 负责做什么 |
|---|---|
| [common](common/README.md) | 检查工具权限、剩余步数、截止时间和模型连接。 |
| [registry.py](registry.py) | 核对各基准要求启用的检查，确认所需数据可用。 |
| [schema.py](schema.py) | 定义检查结果，区分模型能看到的提示和程序保留的记录。 |
| [__main__.py](__main__.py) | 读取默认配置，生成本页。 |

## 看到检查结果后怎么办

- **请求被拒绝**　这一次没有执行。根据提示调整后可以再试。
- **动作中途停止**　已经执行的部分仍然有效。先读最新位置和画面，再决定怎么动。
- **检查被跳过**　没有得到判断结果，需要时单独检查。
- **无法启动或任务暂停**　先查配置、时间或连接。断线前的动作可能已经执行，不要直接重发。

## 各基准还要检查什么

| 基准 | 遇到这种情况时看这里 |
|---|---|
| [LIBERO-PRO](../benchmarks/libero/checks/README.md) | 程序还在运动，抓取检查被跳过。 |
| [RoboTwin](../benchmarks/robotwin/checks/README.md) | 手臂偏离路径，或下降时可能挤压物体。 |
| [RoboDojo](../benchmarks/robodojo/checks/README.md) | 场景、种子或执行次数与计划不符。 |
| [BEHAVIOR](../benchmarks/behavior/checks/README.md) | 还没取得第一张图，移动请求被拒绝。 |

## 按事件码查询

点击一项，查看触发条件、适用基准和下一步。暂停原因只保存在运行记录中。"""

ACTIONS = {
    "BLOCK_START": "不启动任务",
    "REJECT_REQUEST": "拒绝这次请求",
    "STOP_SEGMENT": "停止当前动作段",
    "SKIP_DIAGNOSTIC": "跳过这项检查",
    "PAUSE_TASK": "暂停任务",
}


def render():
    rules = {rule.code: rule for rule in COMMON}
    scopes = {}
    for name in SUITES:
        active = describe(name)["checks"]
        checks = interface_for(name).profile.checks
        for rule in checks.rules:
            if rule.code not in active:
                continue
            if rules.setdefault(rule.code, rule) != rule:
                raise ValueError(f"同码异义 {rule.code}")
            scopes.setdefault(rule.code, []).append(name)

    blocks = [INTRO]
    for code, names in scopes.items():
        rule = rules[code]
        suites = "全部基准" if len(names) == len(SUITES) else "、".join(names)
        link = (
            "common/README.md" if rule in COMMON else f"../benchmarks/{names[0]}/checks/README.md"
        )
        message = rule.hint or "仅记录在运行端"
        if rule.fields:
            message += "。另返回 " + "、".join(f"`{field}`" for field in rule.fields)
        blocks.append(f"""<details>
<summary><code>{code}</code>　{rule.criterion}</summary>

- 适用范围　[{suites}]({link})，{rule.stage}
- 系统处理　{ACTIONS[rule.action]}（`{rule.action}`）
- 模型提示　{message}
- 检查依据　{rule.target}，读取 {", ".join(f"`{key}`" for key in rule.inputs)}

</details>""")

    blocks.append("""## 查看或修改默认规则

在仓库根目录执行。

```bash
# 让 Python 优先加载当前分支的源码。
export PYTHONPATH=src:.

# 列出 RoboTwin 默认启用的工具和运行时检查。
python -m roz.benchmarks robotwin

# 修改检查规则后，按四套基准的默认配置重新生成本页。
python -m roz.checks --write
```

[新增检查](../../../docs/development/check-standard.md) · [测试用例](../../../tests/benchmarks/test_checks.py) · [源码导航](../README.md)""")
    return "\n\n".join(blocks) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        (HERE / "README.md").write_text(render(), encoding="utf-8")
    else:
        print(render(), end="")
