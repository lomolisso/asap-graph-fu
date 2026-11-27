"""Mine frequent operator patterns with GraMi and cover each kernel with their occurrences."""
import itertools, os, subprocess, tempfile
import networkx as nx
from networkx.algorithms.isomorphism import DiGraphMatcher, categorical_edge_match, categorical_node_match

GRAMI = ("java -Xmx6g -XX:ActiveProcessorCount=1 -XX:+UseSerialGC -cp $GRAMI_CP Dijkstra.main filename=graph.lg "
         "datasetFolder={}/ freq=2 limitedtime=false maxLabelAppearance=-1 maxNodes=6 approximate=1")


def _digraph(graph, ops):
    """Operator nodes only; an edge carries the consumer port, or 3 when the consumer is commutative."""
    g = nx.DiGraph()
    for i, n in enumerate(graph["nodes"]):
        if n["op"] != "const":
            g.add_node(i, op=n["op"])
    for i, n in enumerate(graph["nodes"]):
        for port, a in enumerate(n.get("args", [])):
            if a in g:
                g.add_edge(a, i, port=3 if ops[n["op"]].get("commutative") else port)
    return g


def _grami(kernels, names):
    """Run GraMi on the disjoint union of the kernels; return its patterns as (labels, edges)."""
    lines, edges, first = ["# t 1"], [], 0
    for g in kernels.values():
        at = {v: first + k for k, v in enumerate(g)}
        lines += [f"v {at[v]} {names.index(g.nodes[v]['op'])}" for v in g]
        edges += [(at[a], at[b], p) for a, b, p in g.edges(data="port")]
        first += len(g)
    lines += ["e %d %d %d" % e for e in sorted(edges)]
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/graph.lg", "w").write("\n".join(lines) + "\n")
        subprocess.run(GRAMI.format(d), shell=True, cwd=d, check=True, capture_output=True)
        text = open(f"{d}/Output.txt").read()  # elapsed time, pattern count, then "<i>:" and v/e lines
    patterns = []
    for line in text.splitlines()[2:]:
        t = line.split()
        if line.endswith(":"):
            patterns.append(([], []))
        elif t[0] == "v":
            patterns[-1][0].append(names[int(t[2])])
        else:
            patterns[-1][1].append((int(t[1]), int(t[2]), int(t[3])))
    return patterns


def _canonical(labels, edges):
    """Order the vertices by op name, then for the smallest edge list; return (id, pattern graph)."""
    n = range(len(labels))
    text = lambda p: "0*" if p == 3 else f"0p{p}"
    best = min(sorted((order.index(a), order.index(b), text(p)) for a, b, p in edges)
               for order in itertools.permutations(n) if [labels[v] for v in order] == sorted(labels))
    p = nx.DiGraph()
    p.add_nodes_from((i, {"op": op}) for i, op in enumerate(sorted(labels)))
    p.add_edges_from((a, b, {"port": 3 if t == "0*" else int(t[2])}) for a, b, t in best)
    return ",".join(sorted(labels)) + ";" + ",".join(f"{a}>{b}:{t}" for a, b, t in best), p


def _occurrences(g, p):
    """Convex occurrences of p in g (one node tuple, in pattern order, per node set) and all matches."""
    maps = sorted(tuple(sorted(m, key=m.get)) for m in DiGraphMatcher(
        g, p, categorical_node_match("op", None), categorical_edge_match("port", None)).subgraph_monomorphisms_iter())
    below = {v: nx.descendants(g, v) for v in g}
    convex = lambda s: not any(below[w] & s for v in s for w in below[v] - s)
    occ = {}
    for m in maps:
        if convex(set(m)):
            occ.setdefault(frozenset(m), m)
    return list(occ.values()), maps


def _disjoint(occ):
    """A maximum set of pairwise non-overlapping occurrences (a maximum clique of 'do not overlap')."""
    h = nx.Graph()
    h.add_nodes_from(occ)
    h.add_edges_from((a, b) for a, b in itertools.combinations(occ, 2) if not set(a) & set(b))
    return sorted(nx.max_weight_clique(h, weight=None)[0])


def rank(graphs, ops):
    """Mined patterns, best first: [{"pattern": id, "score": n, "mni": n, "chosen": {kernel: [nodes, ...]}}]."""
    kernels = {k: _digraph(g, ops) for k, g in graphs.items()}
    names = sorted({op for g in kernels.values() for _, op in g.nodes(data="op")})
    out = []
    for labels, edges in _grami(kernels, names):
        pid, p = _canonical(labels, edges)
        chosen, images = {}, [set() for _ in labels]
        for k, g in kernels.items():
            occ, maps = _occurrences(g, p)
            chosen[k] = _disjoint(occ)
            for m in maps:
                for i, v in enumerate(m):
                    images[i].add((k, v))
        score, mni = sum(map(len, chosen.values())), min(map(len, images))
        if score and mni >= 2:
            out.append({"pattern": pid, "score": score, "mni": mni, "chosen": chosen})
    return sorted(out, key=lambda r: (-r["score"], -r["pattern"].count(","), r["pattern"]))


def mine(graphs, ops):
    """Cover each kernel greedily, best pattern first: {kernel: [{"pattern": id, "nodes": [...]}]}."""
    groups, taken = {k: [] for k in graphs}, {k: set() for k in graphs}
    for r in rank(graphs, ops):
        for k, occ in r["chosen"].items():
            for nodes in occ:
                if len(nodes) >= 2 and not taken[k] & set(nodes):
                    taken[k] |= set(nodes)
                    groups[k].append({"pattern": r["pattern"], "nodes": list(nodes)})
    return groups
