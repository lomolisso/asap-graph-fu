"""python -m graphfu kernels.py [-o out]: JAX activation functions -> one functional unit in Verilog."""
import argparse
import json
import re
import subprocess
import tomllib
from pathlib import Path

from .emit import config, emit
from .merge import merge
from .mine import mine
from .trace import trace

HERE = Path(__file__).parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kernels", help="Python file; every public function is one kernel")
    p.add_argument("-o", "--out", default="out", type=Path)
    args = p.parse_args()
    ops = tomllib.loads((HERE / "ops.toml").read_text())
    graphs = trace(args.kernels)            # JAX -> StableHLO -> operator graphs
    groups = mine(graphs, ops)              # GraMi: recurring subgraphs
    unit = merge(graphs, groups, ops)       # one graph that implements every kernel
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "graphs.json").write_text(json.dumps(graphs, indent=1))
    (args.out / "unit.json").write_text(json.dumps(unit | {"ports": config(unit)}, indent=1))
    (args.out / "unit_allo.py").write_text(emit(unit, ops))
    subprocess.run([HERE / "rtl.sh", args.out], check=True)  # Allo -> XLS -> unit.v
    # Allo numbers the ports (v12, v13, ...); give them back their names, in order.
    v, names = (args.out / "unit.v").read_text(), list(next(iter(config(unit).values())))
    for old, new in zip(re.findall(r"input wire (?:\[.*?\] )?(v\d+)", v), names):
        v = re.sub(rf"\b{old}\b", new, v)
    (args.out / "unit.v").write_text(v)
    print(f"{len(graphs)} kernels, {unit['area']:.1f} um^2 -> {args.out / 'unit.v'}")


main()
