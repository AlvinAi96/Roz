import unittest

from roz.runtime.restricted import Interpreter, RejectedProgram


class RestrictedTests(unittest.TestCase):
    def test_closed_loop_functions_and_comprehensions(self):
        position = [0.0, 0.0, 0.0]
        calls = []

        def observe():
            return {"eef": position.copy()}

        def step(action):
            calls.append(action)
            position[:] = [a + b for a, b in zip(position, action)]

        source = """
def servo(target, tolerance=0.001):
    for _ in range(40):
        p = observe()['eef']
        error = [target[i]-p[i] for i in range(3)]
        if sum([x*x for x in error])**0.5 < tolerance:
            return p
        step([max(-0.03,min(0.03,x)) for x in error])
    assert_true(False)
result = servo([0.1,0.05,0.02])
"""
        result = Interpreter({"observe": observe, "step": step}).run(source)
        self.assertEqual(result, [0.1, 0.05, 0.02])
        self.assertEqual(len(calls), 4)

    def test_attack_surface_rejected_before_any_tool(self):
        attacks = [
            "import os\nstep([])",
            'result=open("/etc/passwd").read()',
            "result=(1).__class__.__base__.__subclasses__()",
            "result=observe.__globals__",
            'result=eval("1+1")',
            'result=getattr(observe,"__globals__")',
            'result=__import__("os")',
            'with open("x") as f:\n    result=f.read()',
            "result=[x for x in [].__class__.__mro__]",
            "@observe()\ndef f():\n    pass",
            "result=(lambda: 1)()",
            'result=compile("x","x","exec")',
        ]
        for source in attacks:
            called = []
            with self.subTest(source=source), self.assertRaises((RejectedProgram, SyntaxError)):
                Interpreter(
                    {"observe": lambda: called.append(1), "step": lambda a: called.append(1)}
                ).run(source)
            self.assertEqual(called, [])

    def test_cpu_and_allocation_limits(self):
        for source in [
            "while True:\n    pass",
            "result=[0]*1000000000",
            "result=2**100000000",
            "result=list(range(100000000))",
            "result=[x for x in range(10001)]",
            'result="%1000000000s" % "x"',
            "def f():\n    return f()\nresult=f()",
        ]:
            with self.subTest(source=source), self.assertRaises((RejectedProgram, RecursionError)):
                Interpreter({}, max_operations=4000).run(source)

    def test_tool_returns_cannot_inject_callable(self):
        with self.assertRaises(RejectedProgram):
            Interpreter({"observe": lambda: {"leak": open}}).run("result=observe()")

    def test_break_continue_and_short_circuit(self):
        result = Interpreter({}).run("""
a=[]
s=0
for i in range(20):
    if i == 2:
        continue
    if i == 5:
        break
    s += i
result = s if (True or missing()) else 99
""")
        self.assertEqual(result, 8)

    def test_guard_interrupts_pure_computation(self):
        count = [0]

        def guard():
            count[0] += 1
            if count[0] > 10:
                raise TimeoutError("deadline")

        with self.assertRaises(TimeoutError):
            Interpreter({}, guard=guard).run("while True:\n    pass")

    def test_comprehension_stops_before_building_oversized_string_container(self):
        calls = []

        def observe():
            calls.append(1)
            return "a" * 100

        with self.assertRaises(RejectedProgram):
            Interpreter({"observe": observe}, max_items=100).run(
                "result=[observe() for i in range(90)]"
            )
        self.assertLess(len(calls), 10)

    def test_worker_address_space_limit_is_process_local(self):
        import subprocess
        import sys

        process = subprocess.run(
            [
                sys.executable,
                "-c",
                "from roz.runtime.restricted import enforce_worker_limits; enforce_worker_limits(); bytearray(600*1024*1024)",
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(process.returncode, 0)
        self.assertIn("MemoryError", process.stderr)


if __name__ == "__main__":
    unittest.main()
