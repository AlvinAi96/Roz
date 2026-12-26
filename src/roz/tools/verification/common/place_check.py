"""利用松爪后两帧独立证据判断是否落入容器。只描述可见区域。"""

from roz.functions.evidence.evidence import record, sample
from roz.tools.perception.common.measurement import read_points


def check_place(
    session,
    first_id,
    after_id,
    reference_id,
    *,
    relation_kind="inside",
    target_id=None,
    destination_anchor_id=None,
):
    """用两次松爪后观测核对稳定性及目的地关系。"""
    import numpy as np

    from roz.tools.planning.common.placement_geometry import (
        placement_region,
        placement_relation,
        public_region,
        recheck_support_surface,
    )
    from roz.tools.perception.common.target_identity import verified_samples

    observations = []
    result = dict(status="UNKNOWN", outcome="uncertain", reason="未能确认松爪后目标的位置")
    try:
        if not reference_id:
            raise ValueError("需要目的地候选 reference_id")
        continuity = (
            getattr(session.measurements, "released_openings", {}).get(reference_id)
            if relation_kind == "inside"
            else None
        )
        continuity = (
            continuity
            if continuity
            and (
                continuity["anchor"] == destination_anchor_id
                and continuity["branch"] == session.branch
                and continuity["revision"] == session.scene_revision
            )
            else None
        )
        if destination_anchor_id is not None and continuity is None:
            from roz.functions.evidence.manipulation_evidence import static_destination

            item = session.measurements.for_planning(reference_id)
            group = item.get("measurement_group")
            if (
                not group
                or static_destination(
                    session,
                    destination_anchor_id,
                    [
                        cid
                        for cid, candidate in session.measurements.candidates.items()
                        if candidate.get("measurement_group") == group
                        and candidate["quality"]["usable_3d"]
                    ],
                )
                != reference_id
            ):
                raise ValueError("目的地与原观测不一致")
        if target_id is not None:
            verified_samples(
                session, target_id, {first_id: "after_release", after_id: "after_release"}
            )
        for cid in (first_id, after_id, reference_id):
            needs_unique = (
                target_id is None or cid == reference_id and destination_anchor_id is None
            )
            observations.append(sample(session, cid, require_unique=needs_unique))
        a, b, container = observations
        if b["revision"] != session.scene_revision or b["revision"] != container["revision"]:
            raise ValueError("目标或容器观测已过期")
        if target_id is not None:
            result.update(task_target_identity="PASS", target_id=target_id)
        if (
            a["camera"] != b["camera"]
            or a["target"] != b["target"]
            or b["target"] == container["target"]
        ):
            raise ValueError("无法核对同一目标和独立容器")
        if b["step"] - a["step"] < 5 or min(a["opening"], b["opening"]) < 0.075:
            raise ValueError("需要松爪后至少间隔五步的两帧观测")
        if np.linalg.norm(np.subtract(b["point"], a["point"])) > 0.006:
            raise ValueError("可见表面仍在移动或视角发生变化")

        def points(cid):
            return read_points(session, session.measurements.candidates[cid])

        region = (
            continuity["region"]
            if continuity
            else placement_region(points(reference_id), relation_kind)
        )
        if continuity is not None:
            result["destination_continuity_event"] = continuity["event"]
        clouds = [points(first_id), points(after_id)]
        locations = [placement_relation(cloud, region) for cloud in clouds]
        if destination_anchor_id is not None and relation_kind == "on" and "uncertain" in locations:
            earlier_points = points(destination_anchor_id)
            checks = [
                recheck_support_surface(earlier_points, session.sensing.captures.get(obs["obs_id"]))
                for obs in (a, b)
            ]
            if all(checks):
                region = placement_region(earlier_points, relation_kind)
                result["support_continuity"] = [
                    dict(capture_id=obs["obs_id"], **check)
                    for obs, check in zip((a, b), checks, strict=True)
                ]
                locations = [placement_relation(cloud, region) for cloud in clouds]
        result["region"] = public_region(region)
        result["relations"] = locations
        if locations == [relation_kind, relation_kind]:
            result.update(
                status="PASS",
                outcome=relation_kind,
                reason="松爪后两次观测均符合声明的目的地关系，可见表面稳定",
            )
        elif locations[0] == locations[1] and locations[0] in {"outside", "above"}:
            result.update(
                status="FAIL", outcome=locations[0], reason="松爪后物体表面未达到目的地关系"
            )
    except ValueError as exc:
        result["reason"] = str(exc)
    except (OSError, KeyError, TypeError, IndexError):
        result["reason"] = "无法复核完整观测证据"
    result["observations"] = observations
    result["requested"] = dict(
        first_id=first_id,
        after_id=after_id,
        reference_id=reference_id,
        relation=relation_kind,
        target_id=target_id,
    )
    return record(session, "place_check", result)
