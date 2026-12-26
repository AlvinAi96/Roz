"""从 Aloha 公开 URDF 验证合成目标的可达性和姿态，不启动仿真或模型。"""

from itertools import product
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.spatial.transform import Rotation
import yaml

from roz.benchmarks.robotwin.kinematics import AlohaArm


def arms(root):
    config = yaml.safe_load((root / "config.yml").read_text())
    x, y, z, w, i, j, k = config["robot_pose"][0]
    base = np.eye(4)
    base[:3, 3] = [x, y, z]
    base[:3, :3] = Rotation.from_quat([i, j, k, w]).as_matrix()
    for idx, side in enumerate(("left", "right")):
        values = dict(
            urdf_path=root / config["urdf_path"],
            entity_origion_pose=SimpleNamespace(to_transformation_matrix=base.copy),
            move_group=config["move_group"][idx],
            gripper_bias=config["gripper_bias"],
        )
        robot = SimpleNamespace(**{f"{side}_{key}": value for key, value in values.items()})
        yield side, AlohaArm(robot, side)


def main():
    for side, arm in arms(Path("assets/embodiments/aloha-agilex")):
        counts = {0: 0, None: 0}
        for x, y, z, yaw in product([0.12, 0.24], [-0.2, 0, 0.15], [0.88, 1.02], [0, 90]):
            target = [x if side == "right" else -x, y, z, yaw]
            for mode in counts:
                try:
                    q = arm.solve(target, np.zeros(6), mode)
                except ValueError:
                    continue
                xyz, r = arm.fk(q)
                np.testing.assert_allclose(xyz, target[:3], atol=0.001)
                if mode == 0:
                    np.testing.assert_allclose(r[:, 0], [0, 0, -1], atol=0.01)
                projected = r[:2, 1] / np.linalg.norm(r[:2, 1])
                np.testing.assert_allclose(
                    abs(projected), [1, 0] if yaw == 0 else [0, 1], atol=0.02
                )
                counts[mode] += 1
        print(side, "vertical", counts[0], "automatic", counts[None], "of 24")
        if not 0 < counts[0] <= counts[None] == 24:
            raise ValueError(f"{side} 合成点逆解覆盖率下降")


if __name__ == "__main__":
    main()
