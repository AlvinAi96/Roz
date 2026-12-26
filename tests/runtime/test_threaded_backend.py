import threading
import unittest

from roz.envs.threaded import ThreadedBackend


class ThreadedBackendTests(unittest.TestCase):
    def test_constructor_calls_and_close_share_same_worker(self):
        log = []

        class Backend:
            def __init__(self):
                log.append(threading.get_ident())

            def step(self):
                log.append(threading.get_ident())
                return threading.get_ident()

            def close(self):
                log.append(threading.get_ident())

        backend = ThreadedBackend(Backend)
        try:
            first = backend.step()
            other = []
            caller = threading.Thread(target=lambda: other.append(backend.step()))
            caller.start()
            caller.join()
            self.assertEqual(other, [first])
            self.assertNotEqual(first, threading.get_ident())
        finally:
            backend.close()
        self.assertEqual(set(log), {first})
        backend.close()
