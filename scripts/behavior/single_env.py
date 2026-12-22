"""将 OmniGibson 3.9.3 的单场景批量接口转换为适配器需要的单实例接口。"""

from cap_harness.behavior.adapter import BehaviorAdapter


def only(batch):
    if len(batch) != 1:
        raise ValueError("只允许一个场景")
    return batch[0]


class SingleTask:
    def __init__(self, task):
        self.task = task

    @property
    def object_scope(self):
        return only(self.task.object_scopes)

    def __getattr__(self, key):
        return getattr(self.task, key)


class SingleEnv:
    def __init__(self, env):
        if env.num_envs != 1:
            raise ValueError("仿真器必须以单实例运行")
        self.env = env
        self.task = SingleTask(env.task)

    @property
    def scene(self):
        return self.env.scene

    @property
    def robots(self):
        return only(self.env.robots)

    def reset(self):
        obs, info = self.env.reset()
        return only(obs), info

    def step(self, action):
        obs, rewards, ends, cuts, infos = self.env.step(action)
        return only(obs), only(rewards), only(ends), only(cuts), only(infos)


def world_scale(mesh):
    """与 3.9.2 相同，用 USD 世界变换分解得到碰撞网格尺寸，保留父节点缩放。"""
    from pxr import Gf, Usd, UsdGeom
    import torch

    world = UsdGeom.Xformable(mesh.prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    transform = Gf.Transform()
    transform.SetMatrix(world)
    return torch.tensor(tuple(transform.GetScale()), device="cpu", dtype=torch.float32)


class Adapter(BehaviorAdapter):
    def _create_native_environment(self, config):
        env = super()._create_native_environment(config)
        # 3.9.3 的 cuRobo 仍调用 3.9.2 的网格尺度方法，仅在宿主进程补齐。
        from omnigibson.prims.geom_prim import GeomPrim

        if not hasattr(GeomPrim, "get_world_scale"):
            GeomPrim.get_world_scale = world_scale
        return SingleEnv(env)
