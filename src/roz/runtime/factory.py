"""根据命令行或配置创建环境、会话和来源记录。"""

import sys
import time
from pathlib import Path

from roz.contracts import Limits
from roz.envs import create_backend
from roz.records.provenance import provenance
from roz.runtime.session import Runtime


def create(args):
    started = getattr(args, "_started", time.monotonic())
    limits = Limits(
        args.actions,
        args.programs,
        args.seconds,
        args.reserve,
        getattr(args, "cost_warning_usd", None),
    )
    root = Path(args.run)
    if (root / "run.json").exists():
        raise ValueError("run already exists; select a new --run directory")
    backend = create_backend(args.backend, args.seed, args.actions)
    try:
        from roz.runtime.access import AccessPolicy
        from roz.tools.perception.common.sam3 import Sam3
        from roz.tools.perception.common.sensor_profile import DepthNoise

        address = getattr(args, "sam3_socket", None)
        runtime = Runtime(
            root,
            backend,
            limits,
            args.phase,
            args.instruction,
            started=started,
            failure_checkpoints=getattr(args, "failure_checkpoints", False),
            pyroki_socket=getattr(args, "pyroki_socket", None),
            vla_socket=getattr(args, "vla_socket", None),
            vla_seed=getattr(args, "vla_seed", 0),
            segmenter=Sam3(address) if address else None,
            experience_path=args.experience_store,
            skill_library=getattr(args, "skill_library", None),
            learned_paths=getattr(args, "learned_policy", []),
            access=AccessPolicy(
                getattr(args, "privileged", False),
                getattr(args, "task_prior", False),
                getattr(args, "sensors", "rgbd"),
                getattr(args, "trusted_code", False),
            ),
            sensor_noise=DepthNoise(
                getattr(args, "depth_sigma", 0.0),
                getattr(args, "depth_quantization", 0.0),
                getattr(args, "depth_dropout", 0.0),
                getattr(args, "sensor_seed", None),
            ),
        )
    except BaseException:
        backend.close()
        raise
    runtime.meta.update(
        {
            **({"seed": args.seed} if runtime.access.privileged else {}),
            "source_manifest": provenance(),
            "python": sys.version,
            "agent": getattr(args, "agent", "manual"),
            "render": getattr(args, "render_env", {}),
            "vla": {"configured": bool(runtime.vla_socket), "seed": runtime.vla_seed},
            "model_calls": "not available unless explicitly recorded by agent",
            "measurement_access": "privileged"
            if runtime.access.privileged
            else "declared sensors and proprioception only",
        }
    )
    runtime.records.artifact("run.json", runtime.meta)
    runtime.records.artifact(
        "private/provenance.json", {"seed": args.seed, "backend": args.backend}
    )
    return runtime
