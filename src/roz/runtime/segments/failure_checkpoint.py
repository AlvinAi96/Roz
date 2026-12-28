"""在程序动起来之前暂存快照，只将失败段快照写入宿主私有目录。"""

import time
from concurrent.futures import ThreadPoolExecutor

from roz.records.store import digest
from roz.runtime.checkpoint.archive import Archive
from roz.runtime.checkpoint.evidence import references


class FailureCheckpoints:
    def __init__(self, runtime, enabled):
        self.runtime = runtime
        self.writer = ThreadPoolExecutor(max_workers=1) if enabled else None

    def capture(self, submission, number):
        if self.writer is None:
            return None
        runtime = self.runtime
        started = time.monotonic()
        try:
            with runtime.tool_lock:
                value = {
                    "schema": 1,
                    "backend": runtime.backend.name,
                    "submission_id": submission,
                    "number": number,
                    "branch": runtime.branch,
                    "env_step": runtime.sim_step,
                    "scene_revision": runtime.scene_revision,
                    "state": runtime.backend.snapshot(),
                    "sensor_state": runtime.sensing.randomness.snapshot(),
                    "visual": references(runtime),
                }
        except Exception as error:
            runtime.event(
                "failure_checkpoint_capture",
                submission_id=submission,
                status="UNKNOWN",
                wait_s=time.monotonic() - started,
                error=type(error).__name__,
            )
            return None
        runtime.event(
            "failure_checkpoint_capture",
            submission_id=submission,
            status="PASS",
            wait_s=time.monotonic() - started,
        )
        return value

    def complete(self, value, *, failed):
        if not failed or value is None:
            return
        submitted = time.monotonic()
        self.writer.submit(self._write, value, submitted)

    def _write(self, value, submitted):
        runtime = self.runtime
        started = time.monotonic()
        status = "PASS"
        error = {}
        try:
            relative = f"private/failure-{value['number']:03d}.json"
            value["visual"] = Archive(runtime.records.root).pack(value["visual"])
            runtime.records.artifact(relative, {"snapshot": value, "sha256": digest(value)})
        except Exception as failure:
            status = "UNKNOWN"
            error = {"error": type(failure).__name__}
        runtime.records.event(
            "failure_checkpoint_saved",
            value["branch"],
            submission_id=value["submission_id"],
            segment_no=value["number"],
            env_step=value["env_step"],
            status=status,
            queue_s=started - submitted,
            write_s=time.monotonic() - started,
            **error,
        )

    def close(self):
        if self.writer is not None:
            self.writer.shutdown(wait=True)
