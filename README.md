# asap-graph-fu

Turns a Python file of JAX activation functions into the RTL of one functional unit that implements all of them.

```
JAX functions -> StableHLO graph -> GraMi (frequent subgraphs) -> merge -> Allo -> Verilog (Google XLS)
```

## Run

```
git clone --recurse-submodules <this repo> && cd asap-graph-fu
docker build -t asap-graph-fu .          # once, about 75 minutes (LLVM for Allo, Bazel for xlscc)
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/work asap-graph-fu \
  python -m graphfu examples/activations.py -o out
```

Every public function in the input file is one kernel (see `examples/activations.py`). Outputs in `out/`:

| File | Content |
|---|---|
| `graphs.json` | one operator graph per kernel |
| `unit.json` | the merged graph, and per kernel which inputs, constants and selects configure it (`ports`) |
| `unit_allo.py` | the unit as Allo code |
| `unit.v` | pipelined Verilog, 1 GHz clock target, one result per cycle |

## Code

| File | Step |
|---|---|
| `graphfu/trace.py` | JAX -> StableHLO -> operator graphs |
| `graphfu/mine.py` | GraMi, then non-overlapping occurrences of the frequent subgraphs in each kernel |
| `graphfu/merge.py` | datapath merging (Moreano et al., 2005): pairs of units, largest area saving first, until one is left |
| `graphfu/emit.py` | merged graph -> Allo |
| `graphfu/rtl.sh` | Allo -> xlscc -> XLS -> Verilog |
| `graphfu/ops.toml` | the operators: area, delay, pipeline stages, Verilog module |

## Notes

- Values are bf16. Operators are external Verilog modules (`rtl/ops_bf16.v`); the float cores inside them are
  Synopsys DesignWare, needed only to simulate or synthesize the result, not to generate it.
- A constant with the same value in every kernel is hard-wired; the others are configuration ports.
- An occurrence of a mined subgraph is shared as a whole, only with another occurrence of the same subgraph.
- `third_party/` pins GraMi, Allo and XLS; `patches/` holds the changes they need (applied by the Dockerfile).
- `python tests/reproduce_demo.py` (same `docker run`) checks the three reference units in `tests/demo.json`.
