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


class Adapter(BehaviorAdapter):
    def _create_native_environment(self, config):
        return SingleEnv(super()._create_native_environment(config))
