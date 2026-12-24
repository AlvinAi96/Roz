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
    """用本体控制底盘和手臂。障碍物、抓持物体和通行地图不进入规划。"""

    def _create_native_environment(self, config):
        only(config["robots"])["grasping_mode"] = "physical"
        env = SingleEnv(super()._create_native_environment(config))
        if only(env.robots).grasping_mode != "physical":
            raise RuntimeError("必须使用物理夹爪")
        return env

    def navigate_to_pose(self, x, y, yaw):
        # 只按里程计闭环跟踪，限制受阻时的持续控制时间。
        return super().navigate_to_pose(x, y, yaw, planner="servo", max_steps=360)

    def _base_fall_error(self):
        # 不使用仿真根节点的世界高度推断地面支撑。
        return None

    def planner(self):
        if self._planner is None:
            from cap_harness.behavior.planning import OmniGibsonCuroboPlanner

            class ArmPlanner(OmniGibsonCuroboPlanner):
                def _plan_exclusions(self, native_arms, goal_points):
                    return []

                def _held_objects(self):
                    return []

                def _attached_object(self, native_arm):
                    return None

                def plan_base(self, *args, **kwargs):
                    raise RuntimeError("禁用地图导航")

                def _generator_for(self):
                    generator, embodiment = super()._generator_for()
                    # 此固定版本的生成器以空世界构造。每次求解都禁止加载场景。
                    generator.update_obstacles = no_scene
                    return generator, embodiment

            def no_scene(ignore_objects=None):
                if ignore_objects:
                    raise RuntimeError("禁止读取场景物体")

            self._planner = ArmPlanner(self)
        return self._planner
