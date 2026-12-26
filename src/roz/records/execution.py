"""从公开事件读取计划和程序准入，供回放界面直接消费。"""


def execution_trace(events):
    """旧记录仅凭同一调用、分支和阶段复核，缺失时让界面保留未知。"""
    plans = []
    submissions = {}
    attempts = []
    active = {}
    pending_legacy_checks = {}

    def reference(event):
        return event["branch"], event.get("segment"), event.get("call_id")

    def checks(attempt, timing, recorded):
        declared = attempt["declared"].get(timing)
        return {
            "state": (
                "undeclared"
                if declared == []
                else "recorded"
                if recorded and (declared is None or len(declared) == len(recorded))
                else "unavailable"
            ),
            "declared": declared,
            "checks": recorded,
        }

    def row(event):
        predicate = event["predicate"]
        result = event["check"]
        evidence = result.get("evidence") or {}
        target_event = (
            evidence.get("evidence_event")
            or evidence.get("capture_evidence_event")
            or predicate.get("measurement_event")
        )
        return {
            "check_event": event["id"],
            "observation_event": target_event,
            "predicate": predicate,
            "result": result,
        }

    for event in events:
        kind = event["kind"]
        sid = event.get("submission_id")
        if kind == "plan_updated":
            plans.append(
                {
                    "event": event["id"],
                    "branch": event["branch"],
                    "step": event["env_step"],
                    "stages": event["plan"],
                }
            )
        elif kind == "segment_submitted":
            attempt = {
                "id": event["id"],
                "branch": event["branch"],
                "stage": event["stage"],
                "call_id": event.get("call_id"),
                "step": event["env_step"],
                "status": "submitted",
                "declared": {"pre": event["preconditions"], "post": event["postconditions"]},
                "pre": [],
                "post": [],
            }
            submissions[event["id"]] = attempt
            attempts.append(attempt)
        elif kind == "check" and event.get("level") == "subtask":
            if sid in submissions:
                submissions[sid][event["timing"]].append(row(event))
            elif event.get("call_id") and event.get("segment"):
                pending_legacy_checks.setdefault(reference(event), []).append(event)
        elif kind in {"segment_started", "segment_rejected"}:
            attempt = submissions.get(sid)
            if attempt is None:
                earlier = pending_legacy_checks.pop(reference(event), [])
                if kind == "segment_rejected":
                    used = {check.get("evidence_event") for check in event.get("checks", [])}
                    earlier = [check for check in earlier if check["id"] in used]
                attempt = {
                    "id": event["id"],
                    "branch": event["branch"],
                    "stage": event.get("segment"),
                    "call_id": event.get("call_id"),
                    "step": event["env_step"],
                    "declared": {},
                    "pre": [row(check) for check in earlier if check.get("segment_no") is None],
                    "post": [],
                }
                attempts.append(attempt)
            if kind == "segment_rejected":
                attempt.update(status="rejected", rejection_event=event["id"])
            else:
                number = event["segment_no"]
                attempt.update(status="started", program=number, start_event=event["id"])
                active[(event["branch"], number)] = attempt
        elif kind == "segment_finished":
            attempt = active.pop((event["branch"], event.get("segment_no")), None)
            if attempt is not None:
                earlier = pending_legacy_checks.pop(reference(event), [])
                used = {
                    item.get("evidence_event")
                    for item in event["subtask"].get("evidence", {}).get("checks", [])
                }
                attempt["post"].extend(row(check) for check in earlier if check["id"] in used)
                attempt.update(
                    status="finished",
                    finish_event=event["id"],
                    program_status=event["program"]["status"],
                    subtask_status=event["subtask"]["status"],
                )

    for attempt in attempts:
        attempt["preconditions"] = checks(attempt, "pre", attempt.pop("pre"))
        attempt["postconditions"] = checks(attempt, "post", attempt.pop("post"))
        del attempt["declared"]
    return {"schema": 1, "plans": plans, "submissions": attempts}
