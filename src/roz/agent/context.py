"""只组织已获准公开的资料，绝不从环境补读任务真值。"""

import copy


def build_context(session):
    """最近四段反馈与当前证据并列，标出上次观测是否仍可用。"""
    observation = copy.deepcopy(session.last_observation)
    if observation is not None:
        observation["current"] = (
            observation["scene_revision"] == session.scene_revision
            and observation["branch"] == session.branch
        )
    return {
        "instruction": session.meta["instruction"],
        "backend": session.access.backend_label(session.backend.name),
        "branch": session.branch,
        "information_access": session.access.json(),
        "depth_noise": session.meta["depth_noise"],
        "robot_spec": copy.deepcopy(session.meta["robot_spec"]),
        "capture_resolutions": list(getattr(session.backend, "capture_resolutions", ())),
        "scene_revision": session.scene_revision,
        "plan": copy.deepcopy(session.plan),
        "active": session.active,
        "facts": copy.deepcopy(session.memory["facts"]),
        "fact_semantics": "agent interpretations, not host-verified facts",
        "recent_history": [
            {
                "stage": entry["stage"],
                "branch": entry["branch"],
                "program": {
                    "status": entry["program"]["status"],
                    "reason": entry["program"]["reason"],
                },
                "subtask": {
                    "status": entry["subtask"]["status"],
                    "reason": entry["subtask"]["reason"],
                },
                "artifacts": entry["artifacts"],
                "duration_s": entry["duration_s"],
                "actions_after": entry["budget"]["actions_used"],
                "evidence_event": entry.get("evidence_event"),
            }
            for entry in session.memory["history"][-4:]
        ],
        "recent_failures": copy.deepcopy(session.memory["failures"][-4:]),
        "experience_uses": copy.deepcopy(session.memory["experience_uses"]),
        "vla_configured": bool(session.vla_socket),
        "learned_policies": [
            {
                key: (
                    list(dict.fromkeys(map(session.access.backend_label, model[key])))
                    if key == "backends"
                    else copy.deepcopy(model[key])
                )
                for key in (
                    "id",
                    "kind",
                    "backends",
                    "controller",
                    "action_dim",
                    "error_bounds_m",
                    "domain_space",
                    "artifact",
                    "sha256",
                    "instruction_role",
                )
            }
            for model in session.meta["learned_policies"]
        ],
        "last_observation": observation,
        "budget": session.budget(),
        "model_cost": session.accounting.summary(),
        "task": session.task.json(),
        "healthy": session.healthy,
    }
