"""只使用已保存的公开回执复演一段策略。绝不连接机器人、模型或仿真器。"""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from roz.benchmarks import interface_for
from . import Policy, reply


def replay(folder, request, code=None):
    root = Path(folder)
    with (root / "policy-events.jsonl").open() as stream:
        records = [json.loads(line) for line in stream]
    rows = [item for item in records if item["request"] == request]
    if not rows or rows[0].get("command") != "execute":
        raise ValueError("需要已记录的程序请求号")
    header = rows.pop(0)
    benchmark = header["benchmark"]
    interface = interface_for(benchmark)
    if len(rows) % 2:
        raise ValueError("动作回执不完整，禁止推断")
    for submitted, done in zip(rows[::2], rows[1::2]):
        if (
            "submitted" not in submitted
            or "receipt" not in done
            or submitted["operation"] != done["operation"]
        ):
            raise ValueError("调用与回执不匹配")
        for image in done["images"]:
            if (
                Path(image).name != image
                or hashlib.sha256((root / "policy-frames" / image).read_bytes()).hexdigest()
                + ".png"
                != image
            ):
                raise ValueError("画面与记录不符")

    def recorded(name, arguments):
        if not rows:
            raise ValueError("超出原记录，不执行新操作")
        submitted, done = rows[:2]
        expected = interface.control.prepare(
            submitted["submitted"], header["payload"].get("goal", ""), "execute"
        )
        if expected != (name, arguments):
            raise ValueError("操作改变，不能复用旧回执")
        del rows[:2]
        return reply(done["receipt"], ok=done["ok"])

    with TemporaryDirectory() as tmp:
        policy = Policy(interface, recorded, tmp, header["mode"])
        meta = root / "run.json"
        state_only = meta.is_file() and json.loads(meta.read_bytes()).get("backend") == "tabletop"
        observations = {
            item["request"]
            for item in records
            if item.get("command") == "observe" and item["request"] < request
        }
        policy.observed = any(
            item.get("ok") and (state_only or item.get("images"))
            for item in records
            if item["request"] in observations
        )
        policy.used = header["operation"]
        policy.requests = request - 1
        payload = header["payload"]
        if code is not None:
            payload = {**payload, "code": code}
        _, data = policy.handle("robot", dict(command="execute", payload=payload))
        if rows and code is None:
            raise ValueError("提前终止，未复现完整调用序列")
        return dict(replayed=policy.used - header["operation"], unused=len(rows) // 2, output=data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("request", type=int)
    parser.add_argument("--code", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            replay(args.folder, args.request, args.code.read_text() if args.code else None),
            ensure_ascii=False,
        )
    )
