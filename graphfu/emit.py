"""Unit -> Allo source. Values are bf16 bit patterns in uint16; every operator is an external Verilog module."""
import struct
from graphlib import TopologicalSorter

PERIOD = 1000  # ps, declared delay of pass16: each one takes a whole pipeline stage


def _bits(value):
    """bf16 bit pattern of a float: the top half of its float32."""
    return int.from_bytes(struct.pack(">f", value)[:2])


def _type(op, port):
    """Type of an operand; port -1 is the result."""
    return "uint1" if (op, port) == ("select", 0) or (op[:7], port) == ("compare", -1) else "uint16"


def _ports(unit):
    """({input or const block: name}, {port of the top function: type}, {constant tied to a value: bit pattern},
    output blocks). A constant with one value over all kernels is tied; the others are ports."""
    blocks, configs = unit["blocks"], unit["configs"].values()
    val, tied = {}, {}
    for i, b in enumerate(blocks):
        if b["kind"] == "input":
            val[i] = f"in{i}"
    for i, b in enumerate(blocks):
        if b["kind"] == "const":
            values = {c["consts"][str(i)] for c in configs if str(i) in c["consts"]}
            val[i] = f"k{i}"
            if len(values) == 1:
                tied[val[i]] = _bits(values.pop())
    ports = {v: "uint16" for v in val.values() if v not in tied}
    for i, b in enumerate(blocks):
        for p, sources in enumerate(b["sources"]):
            if len(sources) > 1:
                ports[f"sel{i}_{p}"] = f"uint{(len(sources) - 1).bit_length()}"
    outs = [i for i, b in enumerate(blocks) if b["kind"] == "output"]
    if len(outs) > 1:
        ports["sel_out"] = f"uint{(len(outs) - 1).bit_length()}"
    return val, ports, tied, outs


def config(unit):
    """Per kernel, what to drive on every port of the top function, in port order: an input port gets the kernel's
    parameter name, a constant port its bf16 bit pattern, a select port its index. Unused ports are 0."""
    val, ports, _, outs = _ports(unit)
    result = {}
    for kernel, c in unit["configs"].items():
        d = dict.fromkeys(ports, 0)
        d |= {val[int(i)]: x for i, x in c["inputs"].items()}
        d |= {val[int(i)]: _bits(x) for i, x in c["consts"].items() if val[int(i)] in ports}
        d |= {"sel" + k.replace(",", "_"): j for k, j in c["selects"].items()}
        if len(outs) > 1:
            d["sel_out"] = outs.index(c["out"])
        result[kernel] = d
    return result


def _extern(fn, module, types, delay):
    """An Allo function implemented by a Verilog module with ports a, b, c, out. Its body is a placeholder."""
    args = [f"a{j}" for j in range(len(types) - 1)]
    pins = ", ".join(f".{pin}({{{a}}})" for pin, a in zip("abc", args))
    return [f"@allo.extern_verilog('{module} {{fn}} ({pins}, .out({{return}}))', delay_ps={round(delay)})",
            f"def {fn}({', '.join(f'{a}: {t}' for a, t in zip(args, types))}) -> {types[-1]}:",
            f"    r: {types[-1]} = {' ^ '.join(args + ['1'])}",
            "    return r", ""]


def _mux(name, ty, select, values):
    """Lines that set `name` to values[select]."""
    lines = [f"    {name}: {ty} = {values[0]}"]
    for j, v in enumerate(values[1:], 1):
        lines += [f"    if {select} == {j}:", f"        {name} = {v}"]
    return lines


def emit(unit, ops, name="unit"):
    """Allo source of the unit. Running it writes the xlscc project `<name>_xls`."""
    blocks = unit["blocks"]
    val, ports, tied, outs = _ports(unit)
    arity = {b["op"]: len(b["sources"]) for b in blocks if b["kind"] == "op"}
    L = ["import allo", "from allo.ir.types import uint1, uint2, uint3, uint16", ""]
    for op, n in sorted(arity.items()):
        types = [_type(op, p) for p in [*range(n), -1]]
        L += _extern("bf16_" + op.replace(".", "_"), ops[op]["module"], types, ops[op]["delay"])
    if any(ops[op]["stages"] > 1 for op in arity):
        L += _extern("pass16", "pass16", ["uint16", "uint16"], PERIOD)
    L.append(f"def {name}({', '.join(f'{p}: {t}' for p, t in ports.items())}) -> uint16:")
    L += [f"    {k}: uint16 = 0x{bits:04X}" for k, bits in tied.items()]
    order = TopologicalSorter({i: {s for port in b["sources"] for s in port} for i, b in enumerate(blocks)})
    for i in order.static_order():
        b, args = blocks[i], []
        for p, sources in enumerate(b["sources"]):
            args.append(val[sources[0]])
            if len(sources) > 1:
                args[p] = f"m{i}_{p}"
                L += _mux(args[p], _type(b["op"], p), f"sel{i}_{p}", [val[s] for s in sources])
        if b["kind"] == "output":
            val[i] = args[0]
        elif b["kind"] == "op":
            val[i] = f"v{i}"
            call = f"bf16_{b['op'].replace('.', '_')}({', '.join(args)})"
            for _ in range(ops[b["op"]]["stages"] - 1):
                call = f"pass16({call})"
            L.append(f"    v{i}: {_type(b['op'], -1)} = {call}")
    if len(outs) > 1:
        L += _mux("result", "uint16", "sel_out", [val[o] for o in outs])
        val[outs[0]] = "result"
    L += [f"    return {val[outs[0]]}", "",
          f"allo.customize({name}).build(target='xls', project='{name}_xls')", ""]
    return "\n".join(L)
