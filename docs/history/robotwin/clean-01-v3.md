> 历史实验，仅对应当时版本。[当前 50 题结果](../../robotwin-clean-50.md)

# RoboTwin 2.0 · Clean 第 1–10 题复测

[双臂开发记录](dual-arm.md) · [V2 报告](clean-01-v2.md) · [运行代码](https://github.com/AlvinAi96/Roz/commit/5ffd8c39b779b6f6058ad13e1034bb1b82270d30) · [逐题数据和哈希](dual-arm/clean-01-v3/runs.json)

**V3 原生通过 8/10，失败 2 题，未判定 0 题。** 2026-12-19，同一批开发题、同一初始种子，逐题各跑一个独立回合。检查点测试不计入成绩。单次对照不能估计稳定性或对新任务的泛化能力。

| 版本 | 原生通过 | 平均秒数 | 平均 Token | 路径拒绝次数 | 跟踪中止次数 |
|---|---:|---:|---:|---:|---:|
| V2 | 4/10 | 143.73 | 660,279 | 4 | 1 |
| V3 | 8/10 | 123.06 | 704,370 | 3 | 1 |

本批新增通过普通双瓶、异型双瓶、积木交接和麦克风交接。V2 通过的四题全部保持。平均单题用时下降 14.4%，平均 Token 增加 6.7%。第 07 题用量 2,425,894 Token，约占本批总量的 34.4%。模型用量为会话累计回执，包含缓存输入，不是账单核验。

## 未通过的两题

- 第 07 题只有一只鞋入盒，另一只仍在桌上。V2 末帧两只鞋均在盒内，虽然两轮都判 FAIL，本轮可见结果退步。共 32 次调用，1 次工作空间拒绝、1 次跟踪中止。
- 第 10 题右手第 30 次调用打开夹爪，随后撤离。挂架位于画面边缘，最后一帧无法核实杯柄是否套住挂钩。32 次调用用完，原生 FAIL。

## 逐题对照

| 任务 | V2 | V3 | V3 秒数 | 动作步 | 调用 | 观测 |
|---|---|---|---:|---:|---:|---|
| 01 双手抓滚筒 | PASS | PASS | 77.67 | 24 | 14 | [首帧](dual-arm/clean-01-v3/01-start.png) · [末帧](dual-arm/clean-01-v3/01-end.png) |
| 02 双手抬锅 | PASS | PASS | 80.55 | 22 | 13 | [首帧](dual-arm/clean-01-v3/02-start.png) · [末帧](dual-arm/clean-01-v3/02-end.png) |
| 03 双瓶抓取 | FAIL | PASS | 79.21 | 32 | 13 | [首帧](dual-arm/clean-01-v3/03-start.png) · [末帧](dual-arm/clean-01-v3/03-end.png) |
| 04 异型双瓶抓取 | FAIL | PASS | 84.36 | 32 | 14 | [首帧](dual-arm/clean-01-v3/04-start.png) · [末帧](dual-arm/clean-01-v3/04-end.png) |
| 05 汉堡薯条入托盘 | PASS | PASS | 121.58 | 51 | 18 | [首帧](dual-arm/clean-01-v3/05-start.png) · [末帧](dual-arm/clean-01-v3/05-end.png) |
| 06 双罐入盒 | PASS | PASS | 149.11 | 62 | 22 | [首帧](dual-arm/clean-01-v3/06-start.png) · [末帧](dual-arm/clean-01-v3/06-end.png) |
| 07 双鞋入盒且鞋尖朝左 | FAIL | FAIL | 202.48 | 114 | 32 | [首帧](dual-arm/clean-01-v3/07-start.png) · [末帧](dual-arm/clean-01-v3/07-end.png) |
| 08 交接积木并放上蓝垫 | FAIL | PASS | 132.51 | 83 | 22 | [首帧](dual-arm/clean-01-v3/08-start.png) · [末帧](dual-arm/clean-01-v3/08-end.png) |
| 09 交接麦克风 | FAIL | PASS | 121.93 | 53 | 22 | [首帧](dual-arm/clean-01-v3/09-start.png) · [末帧](dual-arm/clean-01-v3/09-end.png) |
| 10 挂杯子 | FAIL | FAIL | 181.16 | 101 | 32 | [首帧](dual-arm/clean-01-v3/10-start.png) · [末帧](dual-arm/clean-01-v3/10-end.png) |

## 交接与放置复核

![接收手闭合](dual-arm/clean-01-v3/08-018.png) ![交出手打开](dual-arm/clean-01-v3/08-019.png)

![独立持物](dual-arm/clean-01-v3/08-021.png) ![放置](dual-arm/clean-01-v3/08-end.png)

第 08 题从头启动。第 18 次调用接收手闭合，第 19 次调用交出手松开。第 21 次调用保持姿态移动，第 22 次调用执行平面放置。悬停时重测支撑面，松爪前测得约 10.9 mm 可见间隙并修正下降路径。原生通过。独立运行没有导入检查点的轨迹。

## 检查点

以下是开发对照，使用 V2 记录的关节指令和相同种子重建。新会话只接收原句和当前公开观测，旧调用及动作步仍占用预算。对在线时限保守扣除了 V2 整题在线耗时。复原画面像素差为零，关节读数与记录最大差小于 0.00001 弧度，无法由此证明内部状态完全相同。

| 任务 | 版本 | 恢复时已用调用 | 累计调用 | 原生 | 画面 |
|---|---|---:|---:|---|---|
| 交接积木并放上蓝垫 | 854cc33 | 28 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/gate8-before.png) · [末帧](dual-arm/clean-01-v3/gate8-after.png) |
| 异型双瓶抓取 | 854cc33 | 6 | 26 | FAIL | [恢复](dual-arm/clean-01-v3/gate4-before.png) · [末帧](dual-arm/clean-01-v3/gate4-after.png) |
| 双鞋入盒且鞋尖朝左 | 854cc33 | 11 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/gate7-before.png) · [末帧](dual-arm/clean-01-v3/gate7-after.png) |
| 挂杯子 | 854cc33 | 7 | 31 | PASS | [恢复](dual-arm/clean-01-v3/gate10-before.png) · [末帧](dual-arm/clean-01-v3/gate10-after.png) |
| 交接积木并放上蓝垫 | e33886e | 28 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/revised8-before.png) · [末帧](dual-arm/clean-01-v3/revised8-after.png) |
| 交接积木并放上蓝垫 | 444bb90 | 28 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/servo8-before.png) · [末帧](dual-arm/clean-01-v3/servo8-after.png) |
| 交接积木并放上蓝垫 | 5cfea4a | 28 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/settle8-before.png) · [末帧](dual-arm/clean-01-v3/settle8-after.png) |
| 交接积木并放上蓝垫 | 58fd5dc | 28 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/anchor8-before.png) · [末帧](dual-arm/clean-01-v3/anchor8-after.png) |
| 交接积木并放上蓝垫 | 378bd59 | 28 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/color8-before.png) · [末帧](dual-arm/clean-01-v3/color8-after.png) |
| 交接积木并放上蓝垫 | 9a9bceb | 28 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/gap8-before.png) · [末帧](dual-arm/clean-01-v3/gap8-after.png) |
| 交接积木并放上蓝垫 | b5a1c01 | 25 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/continued8-before.png) · [末帧](dual-arm/clean-01-v3/continued8-after.png) |
| 异型双瓶抓取 | b5a1c01 | 6 | 22 | FAIL | [恢复](dual-arm/clean-01-v3/final4-before.png) · [末帧](dual-arm/clean-01-v3/final4-after.png) |
| 双鞋入盒且鞋尖朝左 | b5a1c01 | 11 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/final7-before.png) · [末帧](dual-arm/clean-01-v3/final7-after.png) |
| 挂杯子 | b5a1c01 | 7 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/final10-before.png) · [末帧](dual-arm/clean-01-v3/final10-after.png) |
| 交接积木并放上蓝垫 | b219d54 | 25 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/level8-before.png) · [末帧](dual-arm/clean-01-v3/level8-after.png) |
| 交接积木并放上蓝垫 | d938760 | 25 | 32 | FAIL | [恢复](dual-arm/clean-01-v3/map8-before.png) · [末帧](dual-arm/clean-01-v3/map8-after.png) |
| 交接积木并放上蓝垫 | 5ffd8c3 | 25 | 29 | PASS | [恢复](dual-arm/clean-01-v3/track8-before.png) · [末帧](dual-arm/clean-01-v3/track8-after.png) |

## 软件验证

冻结版本在项目原有环境执行全套测试 353 项，330 项通过、23 项跳过。双臂仿真环境另行通过 12 项可见几何测试。开发中使用的脚本和原始模型回执保留在本地，仓库只收录公开观测、评分、用量和校验值。

## 实验条件

[双臂入口](../../../src/roz_dual/README.md) · [可见几何](../../../src/roz_manipulation/README.md)

RoboTwin 1170211，Aloha-AgileX，demo_clean，种子 2，四路并发。每题单独启动 GPT-6.3 Astra medium，限制 32 次工具调用、480 秒在线时间。时间按环境初始化到客户端关闭逐题平均。Token 包括缓存输入。仅使用任务原句、头部 RGB-D 和机器人本体反馈，未提供特权信息和任务专用解法。结束后按原生评分统计，异常未判定保留在分母。

SAM 3 阈值 0.35，使用本机独立服务，权重 SHA-256 为 `9999e2341ceef5e136daa386eecb55cb414446a00ac2b55eb2dfd2f7c3cf8c9e`。输入为当前 RGB，深度在双臂进程中处理。十题中共请求几何查询 85 次，试提 14 次，复合放置 1 次，独立关系比较 0 次。工具请求不等于实际执行成功。

## 开发过程

- 检查点 04 和 07 仍为 FAIL。异型瓶在抓取时倾倒，鞋盒场景中模型误用了交接专用松爪，保护逻辑拒绝执行。后续把普通原地松爪独立为 `open`。10 在恢复后原生 PASS，不能据此推断完整回合也能通过。
- 08 首次从 V2 第 28 次调用后恢复，试图补偿偏心持物。首次放置和追加垂直撤离都未通过。下降途中加做观察时物体轮廓被视野截断，匹配不可靠。
- 重放第 89、91、92、95 步的公开画面和深度，看到第 91 步放置前才获得完整轮廓。第 92 至 95 步的可见中心估计移动约 3 厘米，最后画面存在截断，位移只作诊断。最终改为打开前复核、开爪停稳并沿接近方向反向撤离。
- 08 增加开爪停稳和沿夹爪接近轴撤离后，持物出现在画面边缘，原生仍为 FAIL。悬停时复核目标的版本在独立测试中用完四次剩余调用，未发出放置指令。后续对显式颜色词提供同色连通区域，标为未验证的候选。
- 独立控制器对照使用之前一组工具请求检查放置，不属于模型在线结果。首次对照因加载了新增颜色候选，旧引用编号失效而遭拒。之后用冻结源码隔离验证。
- 冻结版本的控制器对照同样为 FAIL。悬停复核后，松爪前物体与支撑目标的估计水平中心相差数毫米。物体底部仍可能与支撑面存在间隙，因而增加了松爪前的竖向复核。
- 08 竖向复核测得 11.8 mm 的可见间隙并触发修正，但原生仍未通过。此前的恢复点中积木已从竖立变为横置。最终版增加通用的初始支撑姿态提示，从第 4 次调用后、首次抓取前开始复核。第 25 次调用后进程以 143 退出，原回合终局未知。首次重建脚本因引用了错误目录而在模型启动前中止。修正后重放 69 步，核对第 25 次调用的图像及关节，保留 7 次调用、145 秒在线预算。续测单独记为开发证据，不作为完整复测成绩。
- b5a1c01 复核时，异型双瓶虽然被模型报告为拿起，原生仍为 FAIL。鞋子有一只没有入盒。杯子在右臂操作时倾倒，原型的 PASS 未复现。积木第 25 次调用的续测在搬运时改变了物体姿态。随后加入保持支撑姿态的平移与放置，同一恢复点再次独立验证。
- b219d54 已能侧向搬运，但当前画面里支撑面只露出一角，基于可见区域的中心估计偏移。d938760 在重放同一回合第 1 次观测时保留了公开 RGB-D 首帧，遮挡时用于静态平面复核。没有导入旧模型解法、动作文本或物体真值。
- d938760 放置前高物体离开画面，工具拒绝了截断的估计。5ffd8c3 增加连续持物平移期间的偏移记录，将局部重观测与预测进行核对。
- 5ffd8c3 从第 25 次调用后恢复，模型在第 29 次调用选择复合放置，原生在第 89 个动作步通过。使用当帧 SAM 3 物体估计、同回合首帧的静态平面和保持姿态的路径。本次没有使用截断物体回退。悬停和松爪前的两次补充观测未能可靠匹配，保留原路径。原生在发出张开指令时停止，未观察到完整撤离，无法据此确认长期稳定性。
