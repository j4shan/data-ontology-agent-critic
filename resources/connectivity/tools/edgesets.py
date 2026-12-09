"""Edge kinds, edge sets and participant readings for the connectivity reference answers.

An edge is an unordered pair of logical entities. Kind `inferred`: the two entities have entity
definitions on one common dataset (the link rule in `../README.md`). Kind `stated`: a stated
cross-entity relationship in `00_entity_relationships.yaml`. An edge may have both kinds. The
three edge sets are `union` (both kinds), `stated` and `inferred`. Every rule here is restated in
`../README.md`.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from itertools import combinations

from catalog import Catalog

EDGE_SETS = ("union", "stated", "inferred")
SUBGRAPH_STORE_LIMIT = 5000
MAX_EDGES_CAP = 6
UNION_SEARCH_SECONDS = 10.0


def edge_kinds(cat: Catalog, a: str, b: str) -> list[str]:
    kinds = []
    if b in cat.links[a]:
        kinds.append("inferred")
    if tuple(sorted((a, b))) in cat.stated:
        kinds.append("stated")
    return kinds


def adjacency(cat: Catalog, edge_set: str) -> dict[str, set[str]]:
    """Neighbours per entity in the edge set, self pairs included (`A` next to `A`)."""
    adj: dict[str, set[str]] = defaultdict(set)
    if edge_set in ("union", "inferred"):
        for x, ys in cat.links.items():
            adj[x] |= ys
    if edge_set in ("union", "stated"):
        for a, b in cat.stated:
            adj[a].add(b)
            adj[b].add(a)
    return adj


def edge_record(cat: Catalog, a: str, b: str) -> dict:
    """An edge read from a to b: its kinds and, when stated, the stated reading from a to b."""
    return {"pair": [a, b], "kinds": edge_kinds(cat, a, b), "stated": cat.stated_reading(a, b)}


def sequences(adj, source: str, target: str, max_steps: int):
    """Logical-entity sequences source..target over adj with no repeated entity, within max_steps.

    When source equals target, only the two ends coincide. Sorted by step count, then entity IDs.
    """
    out = []

    def walk(path):
        cur = path[-1]
        steps = len(path) - 1
        if steps >= max_steps:
            return
        for y in sorted(adj[cur]):
            if y == target:
                if y == cur and source != target:
                    continue
                if y == cur and steps > 0:
                    continue
                out.append(tuple(path + [y]))
                continue
            if y in path:
                continue
            path.append(y)
            walk(path)
            path.pop()

    walk([source])
    out.sort(key=lambda r: (len(r), r))
    return out


def realisable(cat: Catalog, seq, edge_set: str) -> bool:
    """A realisation picks per step a pivot (inferred) or the stated relationship (stated).

    Two consecutive pivots meet on the same record when the first one's `to` definition is the
    second one's `from` definition; a stated step never meets a neighbour on a record. The path
    exists when some realisation has no same-record junction.
    """
    layers = []
    for i in range(len(seq) - 1):
        a, b = seq[i], seq[i + 1]
        layer = []
        if edge_set in ("union", "inferred"):
            layer += [(x.key, y.key) for x, y in cat.pivots(a, b)]
        if edge_set in ("union", "stated") and tuple(sorted((a, b))) in cat.stated:
            layer.append((("stated", i, "from"), ("stated", i, "to")))
        layers.append(layer)
    reach = set(range(len(layers[0])))
    for i in range(1, len(layers)):
        ends = defaultdict(int)
        for j in reach:
            ends[layers[i - 1][j][1]] += 1
        n = len(reach)
        reach = {j for j, (fa, _) in enumerate(layers[i]) if n - ends[fa] > 0}
    return bool(reach)


def paths_for(cat: Catalog, edge_set: str, source: str, target: str, max_steps: int):
    adj = adjacency(cat, edge_set)
    paths, restated = [], []
    for seq in sequences(adj, source, target, max_steps):
        if realisable(cat, seq, edge_set):
            paths.append({"entities": list(seq),
                          "edges": [edge_record(cat, seq[i], seq[i + 1]) for i in range(len(seq) - 1)]})
        else:
            restated.append(list(seq))
    return paths, restated


# ---- participant readings -------------------------------------------------------------------

def _simple_adj(adj):
    return {x: {y for y in ys if y != x} for x, ys in adj.items()}


def _bfs(adj, start, limit):
    dist = {start: 0}
    q = deque([start])
    while q:
        x = q.popleft()
        if dist[x] >= limit:
            continue
        for y in adj.get(x, ()):
            if y not in dist:
                dist[y] = dist[x] + 1
                q.append(y)
    return dist


def _trees_on(nodes, adj, terminals):
    """Spanning trees of the subgraph induced on `nodes` whose leaves are all terminals."""
    nodes = sorted(nodes)
    idx = {x: i for i, x in enumerate(nodes)}
    edges = [(x, y) for x, y in combinations(nodes, 2) if y in adj.get(x, ())]
    n = len(nodes)
    need = n - 1
    out = []

    def find(par, i):
        while par[i] != i:
            i = par[i]
        return i

    def rec(k, chosen, par, deg):
        if len(chosen) == need:
            if all(deg[idx[x]] >= 2 for x in nodes if x not in terminals):
                out.append(tuple(chosen))
            return
        if len(edges) - k < need - len(chosen):
            return
        for j in range(k, len(edges)):
            x, y = edges[j]
            rx, ry = find(par, idx[x]), find(par, idx[y])
            if rx == ry:
                continue
            p2 = list(par)
            p2[rx] = ry
            deg[idx[x]] += 1
            deg[idx[y]] += 1
            chosen.append((x, y))
            rec(j + 1, chosen, p2, deg)
            chosen.pop()
            deg[idx[x]] -= 1
            deg[idx[y]] -= 1

    rec(0, [], list(range(n)), [0] * n)
    return out


def connected_subgraphs(adj_full, terminals, max_edges=None):
    """Minimum Steiner size and every tree with terminal leaves within the edge bound.

    Returns (min_edges or None, max_edges used, list of trees as sorted edge tuples).
    """
    adj = _simple_adj(adj_full)
    T = frozenset(terminals)
    cap = max_edges if max_edges is not None else MAX_EDGES_CAP
    dists = {x: _bfs(adj, x, cap) for x in T}

    def candidate(x, bound):
        ds = [dists[t].get(x) for t in T]
        ds = sorted(d for d in ds if d is not None)
        return len(ds) >= 2 and ds[0] + ds[1] <= bound

    trees_by_k: dict[int, list] = {}
    min_edges = None
    level = {frozenset()}
    bound = cap
    k = 0
    while True:
        n_edges = len(T) + k - 1
        if n_edges > bound:
            break
        found = []
        for S in sorted(level, key=lambda s: sorted(s)):
            nodes = T | S
            if any(sum(1 for y in adj.get(x, ()) if y in nodes) < 2 for x in S):
                continue
            found.extend(_trees_on(nodes, adj, T))
        if found:
            trees_by_k[k] = found
            if min_edges is None:
                min_edges = n_edges
                if max_edges is None:
                    bound = min(min_edges + 1, MAX_EDGES_CAP)
        # grow node sets by one adjacent non-terminal
        nxt = set()
        if len(T) + k - 1 + 1 <= bound:
            for S in level:
                nodes = T | S
                frontier = set()
                for x in nodes:
                    frontier |= adj.get(x, set())
                for y in frontier - nodes:
                    if candidate(y, bound):
                        nxt.add(S | {y})
        level = nxt
        k += 1
        if not level:
            break
    trees = []
    for kk in sorted(trees_by_k):
        if len(T) + kk - 1 <= bound:
            trees.extend(sorted(tuple(sorted(tuple(sorted(e)) for e in t)) for t in trees_by_k[kk]))
    trees.sort(key=lambda t: (len(t), t))
    return min_edges, bound, trees


def _halves(adj, start, end, avoid, max_steps):
    out = []

    def walk(path):
        cur = path[-1]
        if cur == end:
            out.append(tuple(path))
            return
        if len(path) - 1 >= max_steps:
            return
        for y in sorted(adj.get(cur, ())):
            if y in path or y == avoid:
                continue
            path.append(y)
            walk(path)
            path.pop()

    walk([start])
    return out


def legs(adj_full, source, target, participant, max_steps):
    """Simple paths source..participant..target; each half within max_steps; the first half
    avoids target, the second avoids source; no entity repeats across the whole leg."""
    adj = _simple_adj(adj_full)
    first = _halves(adj, source, participant, target, max_steps)
    second = _halves(adj, participant, target, source, max_steps)
    out = []
    for a in first:
        sa = set(a)
        for b in second:
            if sa.isdisjoint(b[1:]):
                out.append(a + b[1:])
    out.sort(key=lambda r: (len(r), r))
    return out


def leg_edges(leg):
    return frozenset(tuple(sorted((leg[i], leg[i + 1]))) for i in range(len(leg) - 1))


def min_union(legs_by_p: dict, lower_bound: int):
    """Fewest distinct edges in a union of one leg per participant (branch and bound).

    Returns (size, example edges, exact). `exact` is false when the time budget ran out first.
    """
    ps = sorted(legs_by_p, key=lambda p: len({leg_edges(l) for l in legs_by_p[p]}))
    options = [sorted({leg_edges(l) for l in legs_by_p[p]}, key=lambda e: (len(e), sorted(e))) for p in ps]
    best = [None, None]
    deadline = time.monotonic() + UNION_SEARCH_SECONDS
    timed_out = [False]

    def rec(i, union):
        if timed_out[0]:
            return
        if best[0] is not None and (len(union) >= best[0] or best[0] <= lower_bound):
            return
        if i == len(options):
            best[0], best[1] = len(union), union
            return
        if time.monotonic() > deadline:
            timed_out[0] = True
            return
        for e in sorted(options[i], key=lambda e: (len(e - union), sorted(e))):
            if best[0] is not None and len(union | e) >= best[0]:
                continue
            rec(i + 1, union | e)

    rec(0, frozenset())
    return best[0], sorted(best[1]) if best[1] is not None else None, not timed_out[0]
