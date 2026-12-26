from roz.envs.base import Backend
from roz.envs.registry import BACKENDS, PROFILES, catalog, task_profile

__all__ = ["BACKENDS", "catalog", "create_backend"]


def create_backend(name, seed, horizon) -> Backend:
    if name == "tabletop":
        from roz.envs.tabletop import Tabletop

        return Tabletop(seed, horizon)
    if task_profile(name) is not None:
        from roz.benchmarks.libero.backend import LiberoManipulation
        from roz.envs.threaded import ThreadedBackend

        return ThreadedBackend(lambda: LiberoManipulation(seed, horizon, name=name))
    if name in PROFILES:
        from roz.envs.robosuite import RobosuiteManipulation
        from roz.envs.threaded import ThreadedBackend

        profile = PROFILES[name]
        return ThreadedBackend(
            lambda: RobosuiteManipulation(
                seed,
                horizon,
                robot=profile.robot,
                task=profile.task,
                name=profile.name,
                controller=profile.controller,
            )
        )
    raise ValueError(f"unsupported backend: {name}")
