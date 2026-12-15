"""各个并发名额一次只运行一个隔离进程。收到停止请求后保留已启动项。"""

import threading
from collections import defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from roz.eval.schedule import slot_for


def dispatch(plan, cases, execute, admit):
    """主线程负责准入与信号。一个用例中断时，未启动的项留给下次显式续跑。"""
    pending = defaultdict(deque)
    for case in cases:
        index, _ = slot_for(plan, case)
        pending[index].append(case)
    if not pending:
        return
    cancelled = threading.Event()
    running = {}
    with ThreadPoolExecutor(max_workers=len(pending), thread_name_prefix="roz-slot") as pool:

        def launch(index):
            if pending[index] and not cancelled.is_set():
                case = pending[index][0]
                if not admit(case):
                    return
                running[pool.submit(execute, pending[index].popleft(), cancelled)] = index

        try:
            for index in pending:
                launch(index)
            while running:
                done, _ = wait(running, timeout=0.25, return_when=FIRST_COMPLETED)
                ready = []
                for future in done:
                    ready.append(running.pop(future))
                    if future.result() == "protocol_error":
                        cancelled.set()
                for index in sorted(ready):
                    launch(index)
        except BaseException:
            cancelled.set()
            raise
