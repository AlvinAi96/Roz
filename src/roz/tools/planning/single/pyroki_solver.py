"""PyRoki 运动链与关节逆解。只处理数值，不解析外部描述文件或加载网格。"""

import jax
import jax.numpy as jnp
import jaxlie
import jaxls
import numpy as np
import pyroki as pk
import yourdfpy as urdf


def robot_model(chain):
    """以第一个固定坐标系为世界原点，按编码器顺序创建转轴和末端。"""
    n = len(chain["axes"])
    if not 1 <= n <= 12:
        raise ValueError("关节数不合法")
    links = [urdf.Link(f"link{i}") for i in range(n + 1)] + [urdf.Link("tcp")]
    joints = []
    for i, (delta, axis, bounds) in enumerate(
        zip(chain["offsets"], chain["axes"], chain["limits"], strict=True)
    ):
        origin = np.eye(4)
        origin[:3, 3] = delta
        lower, upper = bounds
        joints.append(
            urdf.Joint(
                f"joint{i}",
                "revolute",
                links[i].name,
                links[i + 1].name,
                origin=origin,
                axis=np.asarray(axis),
                limit=urdf.Limit(lower=lower, upper=upper, velocity=1.0, effort=1.0),
            )
        )
    joints.append(
        urdf.Joint("tool", "fixed", links[-2].name, "tcp", origin=np.array(chain["tool"]))
    )
    spec = urdf.URDF(urdf.Robot("arm", links=links, joints=joints), load_meshes=False)
    return pk.Robot.from_urdf(spec)


def build_solver(chain):
    """缓存编译后的问题，目标和起始关节作为动态输入，避免每个候选都重新编译。"""
    robot = robot_model(chain)
    index = jnp.int32(robot.links.names.index("tcp"))
    var = robot.joint_var_cls(0)

    @jax.jit
    def solve(start, target):
        costs = [
            pk.costs.pose_cost(robot, var, jaxlie.SE3(target), index, 200.0, 20.0),
            pk.costs.limit_cost(robot, var, 500.0),
            pk.costs.rest_cost(var, start, 0.1),
        ]
        problem = jaxls.LeastSquaresProblem(costs, [var]).analyze()
        q = problem.solve(
            initial_vals=jaxls.VarValues.make([var.with_value(start)]),
            linear_solver="dense_cholesky",
            verbose=False,
        )[var]
        return q, robot.forward_kinematics(start)[index], robot.forward_kinematics(q)[index]

    return solve
