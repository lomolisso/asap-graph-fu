"""Trace the kernels of a Python file with JAX and read their StableHLO into operator graphs."""
import importlib.util
import inspect
import re
import tomllib
from pathlib import Path

import jax
import jax.numpy as jnp

OPS = tomllib.loads((Path(__file__).parent / "ops.toml").read_text())
FLIP = {"GT": "LT", "GE": "LE"}  # a > b is stored as b < a
NOOPS = {"convert", "broadcast_in_dim", "reshape"}


def _tree(funcs, name, args):
    """Expression tree of one StableHLO function: an input name, or [op, operand trees...]."""
    params, body = funcs[name]
    env = dict(zip(params, args))
    for result, text in body:
        op = text.split()[0].removeprefix("stablehlo.")
        a = [env[v] for v in re.findall(r"%\w+", text)]
        if result is None:  # return
            return a[0]
        if op == "constant":
            env[result] = ["const", float(jnp.bfloat16(float(re.search(r"dense<(.*?)>", text)[1])))]
        elif op == "call":  # jnp.where and friends are separate functions: inline them
            env[result] = _tree(funcs, re.search(r"@(\w+)", text)[1], a)
        elif op in NOOPS:
            env[result] = a[0]
        elif op == "compare":
            d = text.split()[1].strip(",")
            env[result] = ["compare." + FLIP.get(d, d), *(a[::-1] if d in FLIP else a)]
        else:
            env[result] = [op, *a]


def _graph(inputs, tree):
    """Number the tree depth-first from the output, operands first."""
    nodes, ids = [], {}

    def rank(e):  # commutative ops take computed operands first, then inputs, then constants
        return 1 if isinstance(e, str) else 2 if e[0] == "const" else 0

    def visit(e):
        if isinstance(e, str):
            return e
        if id(e) not in ids:
            op, *a = e
            if op == "const":
                node = {"op": op, "value": a[0]}
            else:
                if OPS[op].get("commutative"):
                    a.sort(key=rank)
                node = {"op": op, "args": [visit(x) for x in a]}
            nodes.append(node)
            ids[id(e)] = len(nodes) - 1
        return ids[id(e)]

    return {"inputs": inputs, "nodes": nodes, "out": visit(tree)}


def trace(path):
    """Return {name: graph} for every public function defined in the Python file at path."""
    spec = importlib.util.spec_from_file_location("kernels", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    graphs = {}
    for name, f in vars(module).items():
        if not inspect.isfunction(f) or f.__module__ != "kernels" or name.startswith("_"):
            continue
        inputs = list(inspect.signature(f).parameters)
        scalars = [jnp.zeros((), jnp.bfloat16)] * len(inputs)
        funcs = {}
        for line in str(jax.jit(f).lower(*scalars).compiler_ir("stablehlo")).splitlines():
            if "func.func" in line:
                body = []
                funcs[re.search(r"@(\w+)", line)[1]] = (re.findall(r"%\w+", line), body)
            elif m := re.match(r"\s*(?:(%\w+) = |return )(.*)", line):
                body.append(m.groups())
        graphs[name] = _graph(inputs, _tree(funcs, "main", inputs))
    return graphs
