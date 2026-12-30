"""从已封存的 RGB-D 回执推导导出图像和程序计数。仅依赖标准库。"""

import re
from collections import Counter
from itertools import groupby, zip_longest
from pathlib import PurePosixPath


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def _observations(rows, calls, artifacts):
    """逐项配对。程序能采集多组图像，客户端只收到最近一组，也可能省去重复图。"""
    groups = groupby(rows, key=lambda row: row["request"])
    operation = 0
    previous_observation = None
    for number, (group, entry) in enumerate(zip_longest(groups, calls), 1):
        require(group and entry and group[0] == number, "request sequence")
        header, *events = group[1]
        args, reply = entry["arguments"], entry["reply"]
        command, payload = args["command"], args["payload"]
        require(
            header["operation"] == operation
            and header["command"] == command
            and header["payload"] == payload
            and len(events) % 2 == 0,
            "request or receipt mismatch",
        )
        last_image = None
        submitted, receipts = [], []
        for start, end in zip(events[::2], events[1::2]):
            operation += 1
            require(
                start["operation"] == end["operation"] == operation
                and "submitted" in start
                and "receipt" in end
                and type(end["ok"]) is bool,
                "operation sequence",
            )
            op, result = start["submitted"], end["receipt"]
            submitted.append(op)
            receipts.append(result)
            images = end["images"]
            if images:
                packet = result.get("after") or result
                frame = packet.get("frame") or packet.get("artifacts", {}).get("rgb")
                last_image = _frame(packet, frame, op["op"] == "inspect_candidate", artifacts)
                digest = artifacts[last_image[1]]
                require(
                    images == [digest + ".png"]
                    and artifacts.get("run/policy-frames/" + images[0]) == digest,
                    "policy image mismatch",
                )
        if command == "execute":
            require(reply.get("calls") == len(submitted), "program calls")
            if receipts:
                require(reply.get("last", reply.get("result")) == receipts[-1], "program receipt")
        elif command == "batch":
            require(submitted == payload["calls"][: len(submitted)], "batch operations")
            if "results" in reply:
                require(
                    submitted == payload["calls"] and reply["results"] == receipts, "batch results"
                )
            else:
                require(
                    reply.get("calls") == len(submitted)
                    and (reply.get("stopped") or reply.get("incident") or reply.get("error"))
                    and (not receipts or reply.get("last") == receipts[-1]),
                    "batch interruption",
                )
        elif command in ("tool", "observe"):
            expected = payload if command == "tool" else {"op": "observe"}
            if submitted:
                require(submitted == [expected], "tool call")
                visible = {k: v for k, v in reply.items() if k != "policy_budget"}
                if visible.pop("images_unchanged", False):
                    visible.pop("hint", None)
                require(visible == receipts[0], "tool receipt")
            else:
                require(reply.get("error") or reply.get("incident"), "missing tool operation")
        else:
            require(command in ("plan", "finish") and not submitted, "unexpected command")
        delivered = entry["delivery"]["images"]
        observation = artifacts[last_image[1]] if command == "observe" and last_image else None
        if reply.get("images_unchanged"):
            require(
                observation and observation == previous_observation and not payload.get("resend"),
                "unexpected image omission",
            )
            last_image = None
        previous_observation = observation
        require(delivered == int(last_image is not None), "image delivery mismatch")
        yield command, len(submitted), last_image


def _frame(packet, path, candidate, artifacts):
    require(isinstance(path, str), "missing RGB-D frame")
    relative = PurePosixPath(path)
    require(
        relative.parts[:2] in (("artifacts", "sensing"), ("artifacts", "frames"))
        and (not candidate or relative.parts[1] == "sensing")
        and ".." not in relative.parts
        and relative.suffix == ".png"
        and (relative.name == "candidate.png") == candidate,
        "unexpected image path",
    )
    key = "run/" + path
    digest = artifacts.get(key)
    require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest), "unsealed image")
    if candidate:
        return "candidate-images/" + digest + ".png", key
    camera = packet.get("camera") or packet.get("observation", {}).get("camera")
    require(camera in ("agentview", "robot0_eye_in_hand"), "unexpected camera")
    return f"final-{camera}.png", key


def _legacy_images(calls, artifacts, original):
    """旧包优先保留显式 capture。重新导出时按实际顺序计入程序结束时的观测。"""
    files = {}
    fallback = None
    for entry in calls:
        args, reply = entry["arguments"], entry["reply"]
        command = args["command"]
        result = reply.get("result") or {}
        inline = reply.get("inline_image")
        if inline:
            require(artifacts.get("run/" + inline["artifact"]) == inline["sha256"], "inline image")
        if command == "observe" and result.get("frame"):
            packet, frame = result, result["frame"]
        elif command == "execute" and not original and inline:
            packet, frame = result["observation"], inline["artifact"]
        elif command == "tool" and args["payload"]["name"] == "capture":
            packet, frame = result, result.get("artifacts", {}).get("rgb")
        elif command == "tool" and args["payload"]["name"] == "inspect_candidate" and inline:
            packet, frame = result, inline["artifact"]
        else:
            continue
        if frame:
            require(not inline or inline["artifact"] == frame, "inline image path")
            candidate = command == "tool" and args["payload"]["name"] == "inspect_candidate"
            name, key = _frame(packet, frame, candidate, artifacts)
            if original and command == "observe":
                fallback = name, key
            else:
                files[name] = key
    if fallback:
        files.setdefault(*fallback)
    return files


def evidence(transcript, artifacts, rows, *, original=False):
    """返回需导出的文件名与原封存路径。旧日志也可能有请求头，不能只看文件名。"""
    calls = [entry for entry in transcript if entry["tool"] == "robot"]
    tools = Counter()
    modern = any("submitted" in row for row in rows) or any(
        key.startswith("run/policy-frames/") for key in artifacts
    )
    for entry in calls:
        args = entry["arguments"]
        if args["command"] == "tool":
            tool = args["payload"].get("op" if modern else "name")
            if isinstance(tool, str):
                tools[tool] += 1
            else:
                reply = entry["reply"]
                require(reply.get("error") or reply.get("incident"), "missing tool name")
    if modern:
        require(not original and rows and calls, "missing operation log")
        require(all(r["benchmark"] == "libero" for r in rows), "unexpected benchmark")
        programs = operations = 0
        files = {}
        for command, count, image in _observations(rows, calls, artifacts):
            operations += count
            # 宿主在首次操作时扣一次程序预算。零操作的拒绝或异常仍计入请求统计。
            programs += command == "execute" and count > 0
            if image:
                name, key = image
                files[name] = key
    else:
        programs = operations = None
        files = _legacy_images(calls, artifacts, original)
    if "final-agentview.png" in files:
        files["final.png"] = files["final-agentview.png"]
    elif "final-robot0_eye_in_hand.png" in files:
        files["final.png"] = files["final-robot0_eye_in_hand.png"]
    return files, programs, operations, tools
