# 仿真任务与本体

默认P=false、T=false、trusted_code=false。原生内部数据和下述显式oracle检查
不会进入默认CLI/Agent观测；默认使用相机、本体编码器/FK、独立机器人CAD和
观测占据。执行中的native grasp/task/reward/done保持不可用，终局封存后独立评分。
旧reference/probe脚本属于声明的特权/方法先验对照，不能当作新默认成绩。


`roz backends` 只读取轻量目录，不加载 MuJoCo。`host --backend NAME` 选择组合：

| backend | 任务 | 机械臂 | 控制 |
| --- | --- | --- | --- |
| robosuite-lift | Lift | Panda（7 关节） | OSC_POSE |
| robosuite-lift-joint | Lift | Panda | JOINT_POSITION |
| robosuite-stack | Stack | Panda | OSC_POSE |
| robosuite-stack-joint | Stack | Panda | JOINT_POSITION |
| robosuite-ur5e-lift | Lift | UR5e（6 关节） | OSC_POSE |
| robosuite-ur5e-lift-joint | Lift | UR5e | JOINT_POSITION |
| robosuite-ur5e-stack | Stack | UR5e | OSC_POSE |
| robosuite-ur5e-stack-joint | Stack | UR5e | JOINT_POSITION |

所有组合明确安装 **PandaGripper**，包括 UR5e。这是 Robosuite 支持的机械臂+
夹爪组合，不是默认 UR5e+Robotiq85。当前旧资源的 Robotiq85 初态存在内部连杆
穿透，使保守碰撞规划器拒绝；本实现选择明确配置的替代夹爪，没有忽略这些碰撞。
另测试过的 Sawyer 旧头部网格在当前 MuJoCo 3.3 不能加载，未列入支持目录。
这些选择没有修改外部环境、ASPIRE 或驱动；本体/夹爪在观察与目录中明确返回。

任务共用宿主、RGB-D、数值 IK、路径规划与关节跟踪接口。OSC 组合可直接提交
笛卡尔增量；`execute_joint_path` 只接受关节控制组合。不要把“初始化并能控制”
当作“某个参考策略能成功完成全部任务”；LIBERO-PRO 各任务的结果见[逐题记录](../artifacts/acceptance/libero-pro-40.md#40-题明细)。

```sh
roz backends
roz host --backend robosuite-ur5e-lift-joint --run runs/ur5e-session
# 另一个终端用 CLI/Skill 编写和提交分段程序
roz observe --run runs/ur5e-session
```

本仓库的 `examples/manipulation_probe.py` 创建开发宿主并运行多组合参考策略：

```sh
PYTHONPATH=src MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa \
  python examples/manipulation_probe.py --backend robosuite-stack-joint \
  --seed 3 --run runs/stack-demo
```

该参考策略包含开夹爪、视觉接近、重观测下降、抓取、抬升；Stack 再执行测量绿色
支撑面、转移、下降、释放和撤离。目标来自 RGB-D 表面及显式箱形/夹爪先验。
腕部视角质量不通过时切换固定视角，不放宽质量阈值。堆叠目标使用可见顶面，
不是斜视相机下所有侧面点的中位数。物体隐藏尺寸与完整位姿没有被视觉算法证明。

显式特权对照或后端内部的 `objects` 按名称返回位置和四元数，**这是特权仿真状态**，不是检测结果。
Lift 名称为 cube，Stack 为 cubeA（红）和 cubeB（绿）；原 Lift 的 cube 字段保留。
最终任务判据调用原生环境：Stack 要求已释放的红块抬起并与绿块接触。
这不等同于任意堆叠稳定性、长期承载或真实机器人成功证明。

仅显式特权对照中的额外子任务检查：`grasped` 可指定 object，不指定则检查任一已知物体；
`object_at` 接受 object、position、tolerance；`object_lifted` 接受 object 和
相对桌面的 margin；`objects_in_contact` 接受 object、other。未知物体返回
UNKNOWN，不能充当成功。运动规划仅对原生确认夹持的物体建立负载，所有物体的
环境接触仍检查；同时夹持多个物体时拒绝当前单负载规划模型。

正式计划的场景键按任务和 seed 分组，**换控制器或机械臂不能避开相同布局的
开发/评测重叠检查**。这是一条保守的数据隔离规则，不证明不同 seed 的布局统计
独立，也不自动构成跨任务泛化实验。

## LIBERO-PRO 第二基准

`libero-tomato` 接入原生 `libero_object/pick_up_the_tomato_sauce_and_place_it_in_the_basket`：
OnTheGroundPanda + PandaGripper + OSC_POSE（7 维）。`seed` **只能是 0..49 的官方
pruned 初始状态索引**，超出拒绝，不取模。每例记录 BDDL、初始状态文件和选中
数值状态 SHA。原生 BDDL 目标是 tomato_sauce_1 在 basket_1_contain_region 内。
这一个任务不能代表 LIBERO 全任务表现。

需要另装带 assets/bddl_files/init_files 的 LIBERO-PRO 源码包，来源固定到
`47aaa8038930bcdc84ab9ea2867e2ffc8039ab4a`，安装步骤见 installation.md。
Roz 只读包内资源，使用进程自有临时配置，不覆盖用户 `~/.libero`。一个进程如果
已经自行导入了其他 LIBERO 配置，拒绝混用。官方初始状态是 torch-save ZIP
中的纯 NumPy 数组；专用 loader 仅允许 NumPy 数值重建和 latin1 字节，不需要
PyTorch，也不接受任意模型 pickle。只安装可信固定来源的任务资源。

```sh
PYTHONPATH=src MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa \
  python examples/libero_probe.py --seed 7 --run runs/libero-development
```

这是**特权状态参考策略**：目标来自命名物体及篮筐 region，而非视觉检测或 LLM。
圆柱抓取高度为显式先验，动作经过原生 OSC 闭环和实际 grasped/region/task 检查。
RGB-D 可采集，但红绿蓝分割器不是 LIBERO 物体识别器。`object_in_region` 调用
原生 region 包含判据；本适配的 object_lifted 相对官方初始物体根高度。
检查点验证相同任务/初态，并恢复原生控制器、仿真状态和任务缓存。


## 多任务 LIBERO 目录与默认路线

当前11个配置均有已核验的规范BDDL/init资产；这些路径是操作员配置和离线
溯源，不注入默认policy上下文。0..49是官方初态索引，默认模型看不到它。

| backend | 自然语言任务概要 |
| --- | --- |
| libero-tomato | 番茄酱入篮 |
| libero-salad-dressing | 沙拉酱入篮 |
| libero-alphabet-soup | 字母汤入篮 |
| libero-butter | 黄油入篮 |
| libero-bowl-plate | 将盘旁黑碗放到盘上 |
| libero-bowl-ramekin | 将ramekin上的黑碗放到盘上 |
| libero-wine-rack | 酒瓶放到架上 |
| libero-middle-drawer | 打开柜子中层抽屉 |
| libero-stove | 打开炉灶 |
| libero-two-groceries | 奶油奶酪盒与黄油一起入篮 |
| libero-mug-microwave | 杯子放入微波炉并关门 |

默认使用代理提供的自然语言指令、当前图像与声明硬件/标定，不能读取上述任务
的机器目标、原生物体清单/位姿、历史解法或初始化文件。原生 In 判定
只检查指定参考点，无法证明整个物体完全进入容器或长期稳定。在线评测的任务、初态及完整终局见[LIBERO-PRO 40 题记录](../artifacts/acceptance/libero-pro-40.md)。

Robosuite/LIBERO的默认相机为256×256；新开发快照可显式请求原生512采样。
RGB模式不保存/返回深度，支持当前两视角匹配特征的标定三角化；RGB-D支持
部分可见表面、质量/陈旧拒绝。场景规划只检查已观测占据与机器人本体CAD；
隐藏环境和隐藏负载形状UNKNOWN。关节跟踪与home只用于JOINT_POSITION，
home要求明确的张开编码器证据，不证明夹爪内绝对没有物体。
