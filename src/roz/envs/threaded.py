"""确保原生仿真和 OpenGL 上下文的调用都在拥有它们的线程中。"""

from concurrent.futures import ThreadPoolExecutor


class ThreadedBackend:
    def __init__(self, factory):
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="roz-simulator")
        self._closed = False
        try:
            self._backend = self._executor.submit(factory).result()
        except BaseException:
            self._executor.shutdown(wait=True)
            raise

    def __getattr__(self, name):
        if self._closed:
            raise RuntimeError("simulator backend is closed")
        attribute = self._executor.submit(lambda: getattr(self._backend, name)).result()
        if callable(attribute):

            def invoke(*args, **kwargs):
                return self._executor.submit(
                    lambda: getattr(self._backend, name)(*args, **kwargs)
                ).result()

            return invoke
        return attribute

    def close(self):
        if not self._closed:
            try:
                self._executor.submit(self._backend.close).result()
            finally:
                self._closed = True
                self._executor.shutdown(wait=True)
