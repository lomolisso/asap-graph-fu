"""Merge the kernels' operator graphs into one unit (datapath merging, Moreano et al. 2005)."""
from itertools import combinations, product
import networkx as nx


def single(name, graph, groups):
    """One kernel as a unit: its inputs in order of first use, a block per node, one output block."""
    ins = list(dict.fromkeys(a for n in graph["nodes"] for a in n.get("args", []) if isinstance(a, str)))
    at = lambda a: ins.index(a) if isinstance(a, str) else len(ins) + a
    ops = [n["op"] for n in graph["nodes"]]
    blocks = [{"kind": k, "op": o} for k, o in [("input", "input")] * len(ins)
              + [("const" if o == "const" else "op", o) for o in ops] + [("output", "output")]]
    # A super-node is a mined group, shared as a whole, or a single block outside every group.
    for i, b in enumerate(blocks):
        b["super"], b["member"] = (b["op"], name, i), 0
    for g in groups:
        for m, n in enumerate(g["nodes"]):
            blocks[at(n)].update(super=(g["pattern"], name, g["nodes"][0]), member=m)
    wires = [(at(a), at(i), p) for i, n in enumerate(graph["nodes"]) for p, a in enumerate(n.get("args", []))]
    out = len(blocks) - 1
    config = {"wires": wires + [(at(graph["out"]), out, 0)], "inputs": {at(x): x for x in ins},
              "consts": {at(i): n["value"] for i, n in enumerate(graph["nodes"]) if n["op"] == "const"}, "out": out}
    return {"blocks": blocks, "configs": {name: config}}


def wires(unit):
    """Every distinct wire (source block, destination block, port) of a unit."""
    return sorted({w for c in unit["configs"].values() for w in c["wires"]})


def sources(unit):
    """Per block and port, the sorted blocks that feed it over all kernels."""
    s = [{} for _ in unit["blocks"]]
    for a, b, p in wires(unit):
        s[b].setdefault(p, []).append(a)
    return [[ports[p] for p in sorted(ports)] for ports in s]


def price(block, ops):
    return ops.get(block["op"], {}).get("area", 0)  # inputs and outputs are free


def area(unit, ops):
    """Blocks plus one multiplexer per port with several sources."""
    muxes = [len(s) for ports in sources(unit) for s in ports if len(s) > 1]
    return sum(price(b, ops) for b in unit["blocks"]) + sum(ops["mux"]["area"][str(n)] for n in muxes)


def supers(unit):
    """Super-nodes (label, ...) -> member blocks, and the super-nodes reachable from each one."""
    blocks, members, g = unit["blocks"], {}, nx.DiGraph()
    for i in sorted(range(len(blocks)), key=lambda i: blocks[i]["member"]):
        members.setdefault(blocks[i]["super"], []).append(i)
    g.add_nodes_from(members)
    g.add_edges_from((blocks[a]["super"], blocks[b]["super"]) for a, b, _ in wires(unit))
    g.remove_edges_from(nx.selfloop_edges(g))
    return members, {s: nx.descendants(g, s) for s in g}


def merge_pair(A, B, ops):
    """Share as much of B with A as the maximum-weight clique of their compatibility graph allows."""
    (sa, ra), (sb, rb), ba, bb = supers(A), supers(B), A["blocks"], B["blocks"]

    def clash(x, y):  # two pairings that reuse a super-node, or order two super-nodes oppositely
        (a1, b1), (a2, b2) = x, y
        return x != y and (a1 == a2 or b1 == b2 or (a2 in ra[a1] and b1 in rb[b2]) or (a1 in ra[a2] and b2 in rb[b1]))

    # Vertex mappings pair super-nodes with the same label and save the shared blocks.
    weight = {(x, y): sum(price(ba[i], ops) for i in sa[x]) for x, y in product(sa, sb) if x[0] == y[0]}
    ends = {v: [v] for v in weight}
    # Arc mappings pair wires with the same ends and port and save a multiplexer input.
    tag = lambda b: (b["super"][0], b["member"])
    for e, f in product(wires(A), wires(B)):
        if tag(ba[e[0]]) != tag(bb[f[0]]) or tag(ba[e[1]]) != tag(bb[f[1]]):
            continue
        src, dst = [(ba[i]["super"], bb[j]["super"]) for i, j in zip(e[:2], f[:2])]
        # The ports may differ only on a commutative operator outside every group.
        swappable = len(sa[dst[0]]) == 1 and ops.get(ba[e[1]]["op"], {}).get("commutative")
        if (e[2] == f[2] or swappable) and not clash(src, dst):
            ends[e, f], weight[e, f] = [src, dst], ops["mux"]["area"]["2"]

    def compatible(m, n):
        if any(clash(x, y) for x, y in product(ends[m], ends[n])):
            return False
        if len(ends[m]) == 1 or len(ends[n]) == 1:
            return True
        (e, f), (g, h) = m, n  # two arc mappings: one swap per destination, every wire used once
        return e != g and f != h and not (ends[m][1] == ends[n][1] and (e[2] != f[2]) != (g[2] != h[2]))

    cg = nx.Graph()
    cg.add_nodes_from(n for n, w in weight.items() if w > 0)
    cg.add_edges_from((m, n) for m, n in combinations(cg, 2) if compatible(m, n))

    def rebuild(clique):  # A's blocks stay, shared blocks of B map onto them, the rest of B is appended
        to = {j: i for n in clique for x, y in ends[n] for i, j in zip(sa[x], sb[y])}
        flip = {f[1] for n in clique if len(ends[n]) == 2 for e, f in [n] if e[2] != f[2]}
        blocks = list(ba)
        for j, b in enumerate(bb):
            if j not in to:
                to[j] = len(blocks)
                blocks.append(b)
        configs = dict(A["configs"])
        for k, c in B["configs"].items():
            configs[k] = {"wires": [(to[s], to[d], 1 - p if d in flip else p) for s, d, p in c["wires"]],
                          "inputs": {to[b]: v for b, v in c["inputs"].items()},
                          "consts": {to[b]: v for b, v in c["consts"].items()}, "out": to[c["out"]]}
        return {"blocks": blocks, "configs": configs}

    # Among the maximum-weight cliques, keep the one that gives the smallest unit. Sorting them makes ties
    # between equal units break the same way on every run.
    cliques = [sorted(c, key=str) for c in nx.find_cliques(cg)] or [[]]
    cliques.sort(key=str, reverse=True)
    total = lambda c: round(sum(weight[n] for n in c), 6)
    best = max(map(total, cliques))
    return min((rebuild(c) for c in cliques if total(c) == best), key=lambda u: area(u, ops))


def merge(graphs, groups, ops):
    """Merge all kernels into one unit: repeatedly merge the pair of units that saves the most area."""
    units = [single(k, g, groups.get(k, [])) for k, g in graphs.items()]
    while len(units) > 1:
        gain = lambda t: area(t[0], ops) + area(t[1], ops) - area(t[2], ops)
        a, b, m = max(((a, b, merge_pair(a, b, ops)) for a, b in combinations(units, 2)), key=gain)
        units = [u for u in units if u is not a and u is not b] + [m]
    unit, src = units[0], sources(units[0])
    configs = {k: {"inputs": {str(b): v for b, v in c["inputs"].items()},
                   "consts": {str(b): v for b, v in c["consts"].items()},
                   "selects": {f"{d},{p}": src[d][p].index(s) for s, d, p in c["wires"] if len(src[d][p]) > 1},
                   "out": c["out"]} for k, c in unit["configs"].items()}
    blocks = [{"kind": b["kind"], "op": b["op"], "sources": s} for b, s in zip(unit["blocks"], src)]
    return {"blocks": blocks, "configs": configs, "area": area(unit, ops)}
