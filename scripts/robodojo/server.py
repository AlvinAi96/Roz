import asyncio
import json
import os
import sys
from pathlib import Path

from client_server.ws.model_server import PolicyServer, PolicyServerConfig
from roz.benchmarks.robodojo.joint.planner import Planner
from roz import settings


class Probe(Planner):
    def _run(self):
        try:

            def request(command):
                response, record = self._handle(
                    "robot", dict(goal="offline check", program=json.dumps(command))
                )
                assert response["success"]
                return record

            first = request([])
            target = first["state"]["left_ee_pose"]
            preview = request({"preview": [{"left": target}]})
            assert preview["frame"] == first["frame"] and preview["remaining"] == first["remaining"]
            assert len(preview["paths"]) == 1 and "status" in preview["paths"][0]
            request({"hold": 4})
        finally:
            self.actions.put({"finish": True})


async def main():
    n = int(sys.argv[1])
    root = Path(os.environ["ROZ_DOJO_EPISODE_DIR"])
    if n == 0:
        model = Probe("", root)
    else:
        row = settings.read(settings.suite_dir("robodojo") / "tasks.json")[n - 1]
        assert root.name == row["task"]
        model = Planner(row["description"], root)
    server = PolicyServer(model, PolicyServerConfig(host="127.0.0.1", port=0))
    await server.start()
    try:
        (root / "ready.tmp").write_text(server.url.rsplit(":", 1)[1])
        (root / "ready.tmp").rename(root / "ready")
        while not (root / "host.exited").exists():
            await asyncio.sleep(0.5)
        if model.thread and model.thread.is_alive():
            model.abort()
            await asyncio.to_thread(model.on_trial_end, {})
    finally:
        await server.stop()


asyncio.run(main())
