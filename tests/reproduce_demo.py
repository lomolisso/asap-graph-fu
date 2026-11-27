"""Check the tool against the demo's three units (tests/demo.json): graphs, mined groups, merged units, RTL.

    python -m tests.reproduce_demo        (from the repo root)
"""
import json
import re
import subprocess
import tomllib
from collections import Counter
from pathlib import Path

import networkx as nx

from graphfu.emit import emit
from graphfu.merge import merge
from graphfu.mine import mine
from graphfu.trace import trace

ROOT = Path(__file__).parent.parent
ops = tomllib.loads((ROOT / "graphfu/ops.toml").read_text())
demo = json.loads((ROOT / "tests/demo.json").read_text())


def as_graph(unit):
    """A unit as a labelled graph: what each block is and does per kernel, which kernels use each wire."""
    g, cfg = nx.DiGraph(), unit["configs"]
    for i, b in enumerate(unit["blocks"]):
        # Which equal-cost constant registers two kernels share is a free choice, so constants are not told apart.
        role = {(k, c["inputs"].get(str(i)), c["out"] == i) for k, c in cfg.items()}
        g.add_node(i, label=(b["kind"], b["op"], frozenset(role)))
        for p, srcs in enumerate(b["sources"]):
            port = "*" if ops.get(b["op"], {}).get("commutative") else p
            for j, s in enumerate(srcs):
                users = frozenset(k for k, c in cfg.items() if c["selects"].get(f"{i},{p}") == j)
                g.add_edge(s, i, label=(port, users))
    return g


same = lambda a, b: a["label"] == b["label"]

graphs = trace(ROOT / "examples/activations.py")
assert graphs == demo["graphs"], "kernel graphs differ"
groups = mine(graphs, ops)
key = lambda gs: {k: {(g["pattern"], *g["nodes"]) for g in v} for k, v in gs.items() if v}
assert key(groups) == key(demo["groups"]), "mined groups differ"
print("graphs and mined groups match")

for ref in demo["units"]:
    unit = merge({k: graphs[k] for k in ref["kernels"]}, groups, ops)
    assert abs(unit["area"] - ref["area"]) < 0.01, "area differs"
    assert nx.is_isomorphic(as_graph(unit), as_graph(ref), node_match=same, edge_match=same), "unit differs"
    consts = lambda u: {k: sorted(c["consts"].values()) for k, c in u["configs"].items()}
    assert consts(unit) == consts(ref), "constants differ"
    d = ROOT / "out" / "-".join(ref["kernels"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "unit_allo.py").write_text(emit(unit, ops))
    subprocess.run([ROOT / "graphfu/rtl.sh", d], check=True, capture_output=True)
    latency = int(re.search(r"latency: (\d+)", (d / "unit.sig.textproto").read_text()).group(1))
    instances = Counter(re.findall(r"^\s*(\w+) \w+_inst \(", (d / "unit.v").read_text(), re.M))
    assert latency == ref["latency"] and instances == ref["instances"], "RTL differs"
    print(f"{', '.join(ref['kernels'])}: {unit['area']:.2f} um^2, latency {latency}, same graph and operators")
