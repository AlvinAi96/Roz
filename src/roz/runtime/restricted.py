"""逐条求值受限 Python 语法树。脚本只使用 JSON 值和登记的工具，禁止导入、反射以及文件和进程访问。"""

import ast
import math
import operator


def enforce_worker_limits():
    """OS resource caps supplement AST/value limits; they do not grant file access."""
    import resource

    maximum = 512 * 1024 * 1024
    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    cap = maximum if hard == resource.RLIM_INFINITY else min(maximum, hard)
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    _, hard_cpu = resource.getrlimit(resource.RLIMIT_CPU)
    cpu = 30 if hard_cpu == resource.RLIM_INFINITY else min(30, hard_cpu)
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))


class RejectedProgram(ValueError):
    pass


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


class _Function:
    def __init__(self, node, closure):
        self.node, self.closure = node, closure


BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
CMP = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
}


class Interpreter:
    def __init__(self, tools, guard=lambda: None, max_operations=100000, max_items=10000):
        self.tools = tools
        self.guard = guard
        self.remaining = max_operations
        self.max_items = max_items
        self.depth = 0
        self.functions = {}
        self.builtins = {
            "abs": abs,
            "min": min,
            "max": max,
            "sum": sum,
            "len": len,
            "float": float,
            "int": int,
            "bool": bool,
            "round": round,
            "sorted": sorted,
            "all": all,
            "any": any,
        }
        self.builtins.update(
            {
                name: getattr(math, name)
                for name in (
                    "sqrt",
                    "sin",
                    "cos",
                    "atan2",
                    "acos",
                    "asin",
                    "tan",
                    "exp",
                    "log",
                    "isfinite",
                )
            }
        )

    def tick(self):
        self.remaining -= 1
        if self.remaining < 0:
            raise RejectedProgram("interpreter operation budget exhausted")
        self.guard()

    def value_cost(self, value):
        # Values from a tool cannot smuggle callable Python objects into the VM.
        def walk(v, depth=0):
            if depth > 30:
                raise RejectedProgram("value nesting limit")
            if v is None or type(v) in (bool, str, int, float):
                if isinstance(v, str) and len(v) > 200000:
                    raise RejectedProgram("string size limit")
                if type(v) is int and v.bit_length() > 256:
                    raise RejectedProgram("integer size limit")
                if type(v) is float and not math.isfinite(v):
                    raise RejectedProgram("nonfinite arithmetic")
                return 1 + (len(v) + 7) // 8 if isinstance(v, str) else 1
            if type(v) in (list, tuple, dict):
                if len(v) > self.max_items:
                    raise RejectedProgram("container size limit")
                values = list(v.keys()) + list(v.values()) if type(v) is dict else v
                n = 1
                for item in values:
                    n += walk(item, depth + 1)
                    if n > self.max_items:
                        raise RejectedProgram("value size limit")
                return n
            raise RejectedProgram("only JSON values are permitted")

        return walk(value)

    def bounded(self, value):
        if self.value_cost(value) > self.max_items:
            raise RejectedProgram("aggregate value size limit")
        return value

    def run(self, source):
        if not isinstance(source, str) or len(source) > 64000:
            raise RejectedProgram("source limit is 64000 characters")
        tree = ast.parse(source)
        nodes = list(ast.walk(tree))
        if len(nodes) > 8000:
            raise RejectedProgram("source AST size limit")
        allowed = (
            ast.Module,
            ast.Expr,
            ast.Assign,
            ast.AugAssign,
            ast.If,
            ast.For,
            ast.While,
            ast.FunctionDef,
            ast.Return,
            ast.Break,
            ast.Continue,
            ast.Pass,
            ast.Constant,
            ast.Name,
            ast.List,
            ast.Tuple,
            ast.Dict,
            ast.Subscript,
            ast.Slice,
            ast.BinOp,
            ast.UnaryOp,
            ast.BoolOp,
            ast.Compare,
            ast.Call,
            ast.keyword,
            ast.IfExp,
            ast.ListComp,
            ast.comprehension,
            ast.arguments,
            ast.arg,
            ast.Load,
            ast.Store,
            ast.operator,
            ast.unaryop,
            ast.boolop,
            ast.cmpop,
        )
        for node in nodes:
            if not isinstance(node, allowed):
                raise RejectedProgram("unsupported syntax: " + type(node).__name__)
            if isinstance(node, ast.Name) and node.id.startswith("_") and node.id != "_":
                raise RejectedProgram("private names forbidden")
            if isinstance(node, ast.Call) and not isinstance(node.func, ast.Name):
                raise RejectedProgram("only named calls permitted")
            if isinstance(node, ast.FunctionDef):
                if (
                    node.decorator_list
                    or node.returns
                    or node.args.vararg
                    or node.args.kwarg
                    or node.args.kwonlyargs
                    or node.args.posonlyargs
                    or any(a.annotation for a in node.args.args)
                ):
                    raise RejectedProgram(
                        "only plain functions with positional/default arguments supported"
                    )
            if isinstance(node, ast.comprehension) and node.is_async:
                raise RejectedProgram("async comprehension forbidden")
        env = {}
        self.block(tree.body, env)
        return self.bounded(env.get("result"))

    def block(self, nodes, env):
        for node in nodes:
            self.statement(node, env)

    def assign(self, target, value, env):
        if isinstance(target, ast.Name):
            if (
                target.id in self.tools
                or target.id in self.builtins
                or target.id in ("range", "zip", "enumerate")
            ):
                raise RejectedProgram("reserved function name")
            env[target.id] = self.bounded(value)
        elif isinstance(target, (ast.List, ast.Tuple)):
            if len(target.elts) != len(value):
                raise RejectedProgram("unpacking length mismatch")
            for item, val in zip(target.elts, value):
                self.assign(item, val, env)
        elif isinstance(target, ast.Subscript):
            container = self.expression(target.value, env)
            if not isinstance(container, (dict, list)):
                raise RejectedProgram("subscript assignment requires JSON container")
            container[self.expression(target.slice, env)] = self.bounded(value)
            self.bounded(container)
        else:
            raise RejectedProgram("invalid assignment target")

    def statement(self, node, env):
        self.tick()
        if isinstance(node, ast.Expr):
            self.expression(node.value, env)
        elif isinstance(node, ast.Assign):
            value = self.expression(node.value, env)
            for target in node.targets:
                self.assign(target, value, env)
        elif isinstance(node, ast.AugAssign):
            value = self.binary(
                node.op, self.expression(node.target, env), self.expression(node.value, env)
            )
            self.assign(node.target, value, env)
        elif isinstance(node, ast.If):
            self.block(node.body if self.expression(node.test, env) else node.orelse, env)
        elif isinstance(node, (ast.For, ast.While)):
            iterator = iter(self.expression(node.iter, env)) if isinstance(node, ast.For) else None
            broken = False
            while True:
                self.tick()
                if iterator is not None:
                    try:
                        value = next(iterator)
                    except StopIteration:
                        break
                    self.assign(node.target, value, env)
                elif not self.expression(node.test, env):
                    break
                try:
                    self.block(node.body, env)
                except _Break:
                    broken = True
                    break
                except _Continue:
                    continue
            if not broken:
                self.block(node.orelse, env)
        elif isinstance(node, ast.FunctionDef):
            if node.name in self.tools or node.name in self.builtins:
                raise RejectedProgram("reserved function name")
            self.functions[node.name] = _Function(node, env)
        elif isinstance(node, ast.Return):
            raise _Return(self.expression(node.value, env) if node.value else None)
        elif isinstance(node, ast.Break):
            raise _Break()
        elif isinstance(node, ast.Continue):
            raise _Continue()
        elif not isinstance(node, ast.Pass):
            raise RejectedProgram("unsupported statement")

    def binary(self, op, a, b):
        if type(op) not in BIN:
            raise RejectedProgram("unsupported arithmetic")
        if isinstance(op, ast.Mod) and isinstance(a, str):
            raise RejectedProgram("string formatting allocation is not supported")
        if isinstance(op, ast.Pow) and (
            not isinstance(b, (int, float)) or abs(b) > 64 or (isinstance(a, int) and abs(a) > 1e10)
        ):
            raise RejectedProgram("exponent limit")
        if isinstance(op, ast.Mult):
            for sequence, count in ((a, b), (b, a)):
                if (
                    isinstance(sequence, (str, list, tuple))
                    and isinstance(count, int)
                    and len(sequence) * max(0, count) > self.max_items
                ):
                    raise RejectedProgram("sequence allocation limit")
        return self.bounded(BIN[type(op)](a, b))

    def expression(self, node, env):
        self.tick()
        self.depth += 1
        try:
            if self.depth > 60:
                raise RejectedProgram("expression/call depth limit")
            return self._expression(node, env)
        finally:
            self.depth -= 1

    def _expression(self, n, e):
        if isinstance(n, ast.Constant):
            return self.bounded(n.value)
        if isinstance(n, ast.Name):
            if n.id == "pi":
                return math.pi
            if n.id not in e:
                raise RejectedProgram("undefined variable: " + n.id)
            return e[n.id]
        if isinstance(n, (ast.List, ast.Tuple)):
            return self.bounded([self.expression(x, e) for x in n.elts])
        if isinstance(n, ast.Dict):
            if any(k is None for k in n.keys):
                raise RejectedProgram("dictionary expansion forbidden")
            return self.bounded(
                {self.expression(k, e): self.expression(v, e) for k, v in zip(n.keys, n.values)}
            )
        if isinstance(n, ast.Slice):
            return slice(
                *(self.expression(x, e) if x else None for x in (n.lower, n.upper, n.step))
            )
        if isinstance(n, ast.Subscript):
            return self.expression(n.value, e)[self.expression(n.slice, e)]
        if isinstance(n, ast.BinOp):
            return self.binary(n.op, self.expression(n.left, e), self.expression(n.right, e))
        if isinstance(n, ast.UnaryOp):
            op = {ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Not: operator.not_}.get(
                type(n.op)
            )
            if op is None:
                raise RejectedProgram("unsupported unary operation")
            return self.bounded(op(self.expression(n.operand, e)))
        if isinstance(n, ast.BoolOp):
            value = None
            for x in n.values:
                value = self.expression(x, e)
                if isinstance(n.op, ast.And) and not value or isinstance(n.op, ast.Or) and value:
                    break
            return value
        if isinstance(n, ast.Compare):
            a = self.expression(n.left, e)
            for op, x in zip(n.ops, n.comparators):
                b = self.expression(x, e)
                if type(op) not in CMP:
                    raise RejectedProgram("unsupported comparison")
                if not CMP[type(op)](a, b):
                    return False
                a = b
            return True
        if isinstance(n, ast.IfExp):
            return self.expression(n.body if self.expression(n.test, e) else n.orelse, e)
        if isinstance(n, ast.ListComp):
            result = []
            cost = 1

            def visit(index, local):
                nonlocal cost
                self.tick()
                if index == len(n.generators):
                    value = self.expression(n.elt, local)
                    cost += self.value_cost(value)
                    if cost > self.max_items:
                        raise RejectedProgram("comprehension aggregate size limit")
                    result.append(value)
                    return
                g = n.generators[index]
                for value in self.expression(g.iter, local):
                    self.tick()
                    self.assign(g.target, value, local)
                    if all(self.expression(test, local) for test in g.ifs):
                        visit(index + 1, dict(local))

            visit(0, dict(e))
            return self.bounded(result)
        if isinstance(n, ast.Call):
            name = n.func.id
            args = [self.expression(x, e) for x in n.args]
            if any(k.arg is None for k in n.keywords):
                raise RejectedProgram("keyword expansion forbidden")
            kwargs = {k.arg: self.expression(k.value, e) for k in n.keywords}
            if name == "range":
                r = range(*args, **kwargs)
                if len(r) > self.max_items:
                    raise RejectedProgram("range size limit")
                return list(r)
            if name in ("zip", "enumerate"):
                return self.bounded(list((zip if name == "zip" else enumerate)(*args, **kwargs)))
            if name in self.builtins:
                return self.bounded(self.builtins[name](*args, **kwargs))
            if name in self.tools:
                return self.bounded(self.tools[name](*args, **kwargs))
            if name == "assert_true":
                if not args or not args[0]:
                    raise RejectedProgram("program assertion failed")
                return None
            if name in self.functions:
                f = self.functions[name]
                params = f.node.args.args
                if len(args) > len(params):
                    raise RejectedProgram("too many function arguments")
                local = dict(f.closure)
                defaults = f.node.args.defaults
                bound = {p.arg: v for p, v in zip(params, args)}
                for k, v in kwargs.items():
                    if k in bound or k not in [p.arg for p in params]:
                        raise RejectedProgram("invalid function keyword")
                    bound[k] = v
                for i, p in enumerate(params):
                    if p.arg not in bound:
                        di = i - (len(params) - len(defaults))
                        if di < 0:
                            raise RejectedProgram("missing function argument")
                        bound[p.arg] = self.expression(defaults[di], f.closure)
                local.update(bound)
                try:
                    self.block(f.node.body, local)
                except _Return as value:
                    return self.bounded(value.value)
                return None
            raise RejectedProgram("call not permitted: " + name)
        raise RejectedProgram("unsupported expression: " + type(n).__name__)
