"""用同一受限程序完成已选目标的抓放，期间并行准备目的地。"""

import time

from roz.tools.closed_grasp import grasp_visible
from roz.tools.closed_place import place
from roz.tools.destination_preparation import DestinationPreparation
from roz.tools.manipulation_evidence import Manipulation


def transfer_visible(runtime, target_id, candidate_id, destination_id, relation, *, max_steps=1000, withdraw_after_release=True):
    state = Manipulation(runtime, "transfer_visible", max_steps)
    if not state.enabled or relation not in ("on", "inside") or candidate_id == destination_id:
        return state.result("UNKNOWN", "admission", "需要独立可见目标、目的地和已支持的放置关系")
    try:
        runtime.measurements.for_planning(candidate_id)
        preparation = DestinationPreparation(runtime, destination_id, relation)
    except (ValueError, OSError, KeyError) as exc:
        return state.result("UNKNOWN", "destination", str(exc))
    try:
        available = state.remaining()
        if not available:
            return state.result("UNKNOWN", "grasp", "本轮抓放动作预算不足")
        began = time.monotonic()
        grasp = state.note(
            "grasp", grasp_visible(runtime, target_id, candidate_id, max_steps=min(available, 600))
        )
        preparation.foreground_finished(began)
        if grasp["status"] != "PASS":
            return state.stop("grasp", grasp, target_id=target_id, grasp=grasp)
        available = state.remaining()
        if not available:
            return state.result(
                "UNKNOWN", "place", "抓取完成后动作预算不足", target_id=target_id, grasp=grasp
            )
        dropped = state.note(
            "place",
            place(
                runtime,
                target_id,
                grasp["held_candidate_id"],
                destination_id,
                relation,
                available,
                preparation,
                withdraw_after_release=withdraw_after_release,
            ),
        )
        return state.result(
            dropped["status"],
            "place",
            dropped["reason"],
            target_id=target_id,
            grasp=grasp,
            place=dropped,
        )
    finally:
        preparation.close()
