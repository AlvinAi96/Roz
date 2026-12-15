"""使用独立的 MjData 查询运动学，避免改动运行中的环境。"""


def support_departure_allowed(policy, pair, position, penetration):
    import numpy as np

    if not policy:
        return False
    origin = np.array(policy["origin_world"])
    bound = next(
        (s["penetration_m"] for s in policy["contacts"] if set(s["pair"]) == set(pair)), None
    )
    return bool(
        bound is not None
        and position[2] >= origin[2] - 1e-7
        and np.linalg.norm(np.array(position[:2]) - origin[:2]) <= 0.001
        and penetration <= bound + 1e-7
    )


class MuJoCoKinematics:
    def __init__(self, backend):
        self.backend, self.np, self.mj = backend, backend.np, backend.mj
        env, np, mj = backend.env, self.np, self.mj
        self.model = env.sim.model._model
        self.data = mj.MjData(self.model)
        spec = mj.mjtState.mjSTATE_INTEGRATION
        state = np.empty(mj.mj_stateSize(self.model, spec))
        mj.mj_getState(self.model, env.sim.data._data, state, spec)
        mj.mj_setState(self.model, self.data, state, spec)
        robot = env.robots[0]
        self.q_indices = np.array(robot._ref_joint_pos_indexes)
        self.v_indices = np.array(robot._ref_joint_vel_indexes)
        jids = [env.sim.model.joint_name2id(name) for name in robot.robot_joints]
        self.limits = self.model.jnt_range[jids].copy()
        self.current_q = self.data.qpos[self.q_indices].copy()
        self.site = robot.eef_site_id
        names = list(robot.robot_model.contact_geoms) + list(robot.gripper.contact_geoms)
        self.robot_geoms = {env.sim.model.geom_name2id(name) for name in names}
        self.allowed_pairs = set()
        self.payload = None
        self.support_release = None
        # Only native two-finger grasp evidence can create an attached payload.
        held = [
            (obj, body)
            for obj, body in backend.manipulation_objects.values()
            if env._check_grasp(robot.gripper, obj)
        ]
        if len(held) > 1:
            raise ValueError("planning with multiple simultaneously grasped objects is unsupported")
        self.payload_geoms = set()
        self.payload_body = None
        if held:
            obj, body = held[0]
            self.payload_body = body
            self.payload_geoms = {env.sim.model.geom_name2id(name) for name in obj.contact_geoms}
            mj.mj_forward(self.model, self.data)
            rotation = self.data.site_xmat[self.site].reshape(3, 3)
            cube_rotation = self.data.xmat[body].reshape(3, 3)
            local_pos = rotation.T @ (self.data.xpos[body] - self.data.site_xpos[self.site])
            local_rot = rotation.T @ cube_rotation
            cube_joint = env.sim.model.joint_name2id(obj.joints[0])
            self.payload = (int(self.model.jnt_qposadr[cube_joint]), local_pos, local_rot)
            for finger in robot.gripper.contact_geoms:
                for cube in obj.contact_geoms:
                    self.allowed_pairs.add(
                        frozenset(
                            (env.sim.model.geom_name2id(finger), env.sim.model.geom_name2id(cube))
                        )
                    )
            cube_ids = {env.sim.model.geom_name2id(name) for name in obj.contact_geoms}
            supports = {}
            for contact in self.data.contact[: self.data.ncon]:
                a, b = int(contact.geom1), int(contact.geom2)
                if not ({a, b} & cube_ids) or ({a, b} & self.robot_geoms):
                    continue
                other = b if a in cube_ids else a
                name = mj.mj_id2name(self.model, mj.mjtObj.mjOBJ_GEOM, other)
                # Task-independent table support departure: retain the original soft
                # table contact only while lifting away without deepening it.
                if (
                    name == "table_collision"
                    and abs(float(contact.frame[2])) > 0.9
                    and contact.pos[2] < self.data.xpos[body][2] - 0.005
                ):
                    pair = tuple(sorted((a, b)))
                    supports[pair] = max(supports.get(pair, 0.0), -float(contact.dist))
            if supports:
                self.support_release = {
                    "origin_world": self.data.xpos[body].tolist(),
                    "contacts": [
                        {"pair": list(pair), "penetration_m": depth}
                        for pair, depth in supports.items()
                    ],
                }

    def _set(self, joints):
        np, mj = self.np, self.mj
        self.data.qpos[self.q_indices] = joints
        mj.mj_forward(self.model, self.data)
        if self.payload:
            address, local_pos, local_rot = self.payload
            rotation = self.data.site_xmat[self.site].reshape(3, 3)
            self.data.qpos[address : address + 3] = (
                self.data.site_xpos[self.site] + rotation @ local_pos
            )
            quat = np.empty(4)
            mj.mju_mat2Quat(quat, (rotation @ local_rot).ravel())
            self.data.qpos[address + 3 : address + 7] = quat
            mj.mj_forward(self.model, self.data)

    def evaluate(self, joints):
        np, mj = self.np, self.mj
        self._set(joints)
        jp, jr = np.zeros((3, self.model.nv)), np.zeros((3, self.model.nv))
        mj.mj_jacSite(self.model, self.data, jp, jr, self.site)
        return (
            self.data.site_xpos[self.site].copy(),
            self.data.site_xmat[self.site].reshape(3, 3).copy(),
            np.vstack((jp[:, self.v_indices], jr[:, self.v_indices])),
        )

    def collisions(self, joints):
        self._set(joints)
        result = []
        for contact in self.data.contact[: self.data.ncon]:
            a, b = int(contact.geom1), int(contact.geom2)
            # Include the payload in environmental collision checks, not only the arm.
            payload_ids = self.payload_geoms
            if (
                not ({a, b} & (self.robot_geoms | payload_ids))
                or frozenset((a, b)) in self.allowed_pairs
            ):
                continue
            if self.payload and self.support_release:
                position = self.data.xpos[self.payload_body]
                if support_departure_allowed(
                    self.support_release, (a, b), position, -float(contact.dist)
                ):
                    continue
            if contact.dist < -1e-5:
                result.append(
                    {
                        "geoms": [
                            self.mj.mj_id2name(self.model, self.mj.mjtObj.mjOBJ_GEOM, i) or str(i)
                            for i in (a, b)
                        ],
                        "penetration_m": -float(contact.dist),
                    }
                )
        return result[:20]
