"""Validate the connectivity reference answers of one domain against its catalog YAML.

Usage (from the critic repository root):
  uv run --no-project --with pyyaml python resources/connectivity/tools/validate.py --domain apache-ofbiz

Independent of generate.py and catalog.py (it shares only the YAML reader): it re-reads the
catalog YAML and checks every reference file in `resources/test_yamls/<domain>/connectivity/reference/`:
  1. ids exist: source, target and every path entity are registered logical entities; every
     bridge is a dataset; every pivot column is a column of that dataset;
  2. pivots are definitions on the bridge: the `from` columns are an entity definition of the
     step's first logical entity on that dataset, the `to` columns one of its second, and they are
     two different definitions; the recorded multiplicity and match existence follow from them;
  3. no repeated logical entity (source and target may be one entity for a self relationship),
     the path starts at the source, ends at the target and stays within max_steps;
  4. no restatement: each path has a realisation (one pivot per step) with no same-record
     junction, each step lists exactly the pivots that belong to one, and every entity path listed
     as restated has none;
  5. complete: an independent enumeration of linked entity sequences within max_steps equals the
     returned paths plus the restated ones, with no duplicates.
  6. edge sets: for `union`, `stated` and `inferred`, every path's edges are in the set with the
     recorded kinds and stated reading, the paths equal an independent enumeration over the set
     (the `inferred` paths equal the top-level paths), each path has a realisation in the set and
     each restated one has none, and every inferred edge a set uses has a top-level link;
  7. participant readings: every connected subgraph contains all terminals, is a tree whose leaves
     are terminals, has at most max_edges edges in the set, and a recount equals the stored count
     (and the stored subgraphs when not truncated); every leg satisfies the leg rule, and a recount
     equals the stored legs; an empty reading names its reason.
Exit status is 1 when any check fails.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_yaml import domain_dir, read_catalog, yaml_dir  # noqa: E402



def load(ydir: Path):
    nodes, _ = read_catalog(ydir)
    identities = {i["identity_id"] for i in nodes["logical_identities"]}
    columns = {}
    defs = {}  # (node_id, identity, frozenset(cols)) -> definition
    ents = defaultdict(lambda: defaultdict(list))
    for n in nodes["nodes"]:
        columns[n["node_id"]] = {c["name"] for c in n.get("columns", [])}
        for d in n["entity_definitions"]:
            k = (n["node_id"], d["identity_id"], frozenset(d["dataset_columns"]))
            defs[k] = d
            ents[n["node_id"]][d["identity_id"]].append(frozenset(d["dataset_columns"]))
    return nodes["version"], identities, columns, defs, ents


def mult(a, b):
    if "unknown" in (a["unique"], b["unique"]):
        return "unknown"
    return {(True, True): "1:1", (True, False): "many:1", (False, True): "1:many",
            (False, False): "many:many"}[(a["unique"], b["unique"])]


def existence(b):
    if b["total"] is False:
        return "optional"
    if b["total"] is True and b["conforms"] is True:
        return "always"
    return "unknown"


def has_realisation(layers, must=None):
    """DFS for one pivot per step with no same-record junction; `must` pins (step, pivot)."""
    k = len(layers)

    def rec(i, prev):
        if i == k:
            return True
        for p in layers[i]:
            if must and must[0] == i and p != must[1]:
                continue
            if prev is not None and prev[0] == p[0] and prev[2] == p[1]:
                continue  # same dataset, same definition at the junction: same record
            if rec(i + 1, p):
                return True
        return False

    return rec(0, None)


def _mirror(m):
    return {"1:many": "many:1", "many:1": "1:many"}.get(m, m)


def edge_sets_of(links, rels):
    stated = {tuple(sorted(r["endpoints"])): r for r in rels}
    inferred = {tuple(sorted((x, y))) for x, ys in links.items() for y in ys}
    sets = {"inferred": inferred, "stated": set(stated), "union": inferred | set(stated)}
    return sets, inferred, stated


def stated_read(stated, a, b):
    pair = tuple(sorted((a, b)))
    r = stated.get(pair)
    if r is None:
        return None
    if a == pair[0]:
        return {"multiplicity": r["multiplicity"], "match_existence": r["match_existence"][0],
                "descriptions": r["descriptions"]}
    return {"multiplicity": _mirror(r["multiplicity"]), "match_existence": r["match_existence"][1],
            "descriptions": r["descriptions"]}


def simple_paths(nb, a, b, avoid, max_steps):
    out = set()
    stack = [(a,)]
    while stack:
        p = stack.pop()
        if p[-1] == b:
            out.add(p)
            continue
        if len(p) - 1 >= max_steps:
            continue
        for y in nb.get(p[-1], ()):
            if y not in p and y != avoid:
                stack.append(p + (y,))
    return out


def all_trees(nb, terminals, max_edges):
    """Every tree with terminal leaves within max_edges: grow edge sets from one terminal."""
    T = set(terminals)
    start = min(T)
    seen = set()
    found = set()
    frontier = [frozenset()]
    nodes_of = lambda es: {x for e in es for x in e} or {start}  # noqa: E731
    for _ in range(max_edges):
        nxt = []
        for es_ in frontier:
            ns = nodes_of(es_)
            for x in ns:
                for y in nb.get(x, ()):
                    if y in ns:
                        continue
                    e2 = es_ | {tuple(sorted((x, y)))}
                    if e2 in seen:
                        continue
                    # each non-terminal leaf and each missing terminal needs one more edge; one
                    # edge can serve a leaf and a terminal, so the larger count is a lower bound
                    deg0 = defaultdict(int)
                    for u, v in e2:
                        deg0[u] += 1
                        deg0[v] += 1
                    dangling = sum(1 for n in ns | {y} if n not in T and deg0[n] < 2)
                    if len(e2) + max(dangling, len(T - ns - {y})) > max_edges:
                        continue
                    seen.add(e2)
                    nxt.append(e2)
                    ns2 = ns | {y}
                    if T <= ns2:
                        deg = defaultdict(int)
                        for u, v in e2:
                            deg[u] += 1
                            deg[v] += 1
                        if all(deg[n] >= 2 for n in ns2 if n not in T):
                            found.add(e2)
        frontier = nxt
    return found


def check_participants(ref, sets, inferred, stated, err):
    s, t, ms, parts = ref["source"], ref["target"], ref["max_steps"], ref["participants"]
    terminals = {s, t, *parts}
    for name, E in sets.items():
        rec = ref["edge_sets"][name]
        nb = defaultdict(set)
        for a, b in E:
            if a != b:
                nb[a].add(b)
                nb[b].add(a)
        c = rec["connected"]
        me = c["max_edges"]
        if me > 6:
            err(f"{name}: max_edges {me} above 6")
        for sg in c["subgraphs"]:
            es_ = [tuple(e) for e in sg["edges"]]
            ns = {x for e in es_ for x in e}
            if not terminals <= ns:
                err(f"{name}: subgraph misses terminals {sorted(terminals - ns)}")
            if len(es_) != len(ns) - 1 or len(es_) > me:
                err(f"{name}: subgraph with {len(es_)} edges on {len(ns)} entities, bound {me}")
            if any(tuple(sorted(e)) not in E for e in es_):
                err(f"{name}: subgraph edge outside the edge set")
            comp, stack = {min(ns)}, [min(ns)]
            while stack:
                x = stack.pop()
                for u, v in es_:
                    for p, q in ((u, v), (v, u)):
                        if p == x and q not in comp:
                            comp.add(q)
                            stack.append(q)
            if comp != ns:
                err(f"{name}: subgraph not connected")
            deg = defaultdict(int)
            for u, v in es_:
                deg[u] += 1
                deg[v] += 1
            if any(deg[x] < 2 for x in ns - terminals):
                err(f"{name}: subgraph has a leaf that is not a terminal")
        if c["count"] > 0 or c["subgraphs"]:
            if len(c["subgraphs"]) != min(c["count"], 5000) or c["truncated"] != (c["count"] > 5000):
                err(f"{name}: stored {len(c['subgraphs'])} subgraphs, count {c['count']}, truncated {c['truncated']}")
        if c["count"] <= 20000:
            trees = all_trees(nb, terminals, me)
            if len(trees) != c["count"]:
                err(f"{name}: recount {len(trees)} subgraphs, stored count {c['count']}")
            if not c["truncated"]:
                stored = {frozenset(tuple(e) for e in sg["edges"]) for sg in c["subgraphs"]}
                if stored != trees:
                    err(f"{name}: stored subgraphs differ from the recount")
            if trees and c["min_edges"] != min(len(x) for x in trees):
                err(f"{name}: min_edges {c['min_edges']}, recount {min(len(x) for x in trees)}")
        if not c["subgraphs"] and not rec["empty_reason"]["connected"]:
            err(f"{name}: empty connected reading without a reason")
        expected_legs = {}
        for p in parts:
            first = simple_paths(nb, s, p, t, ms)
            second = simple_paths(nb, p, t, s, ms)
            expected_legs[p] = {a + b[1:] for a in first for b in second if set(a).isdisjoint(b[1:])}
        any_empty = any(not v for v in expected_legs.values())
        for p in parts:
            got = [tuple(l["entities"]) for l in rec["legs"][p]]
            for l in got:
                if len(set(l)) != len(l) or l[0] != s or l[-1] != t or p not in l:
                    err(f"{name}: leg {l} breaks the leg rule")
                    continue
                i = l.index(p)
                if t in l[:i] or s in l[i + 1:] or i > ms or len(l) - 1 - i > ms:
                    err(f"{name}: leg {l} breaks the leg rule")
                if any(tuple(sorted((l[j], l[j + 1]))) not in E for j in range(len(l) - 1)):
                    err(f"{name}: leg {l} uses an edge outside the edge set")
            want = set() if any_empty else expected_legs[p]
            if set(got) != want or len(got) != len(set(got)):
                err(f"{name}: participant {p}: {len(got)} legs stored, {len(want)} recounted")
        if any_empty and not rec["empty_reason"]["legs"]:
            err(f"{name}: empty legs without a reason")
        if rec["min_union_example"]:
            ex = {tuple(e) for e in rec["min_union_example"]}
            if len(ex) != rec["min_union_edges"]:
                err(f"{name}: min_union_example has {len(ex)} edges, min_union_edges {rec['min_union_edges']}")
            for p in parts:
                if not any({tuple(sorted((l[j], l[j + 1]))) for j in range(len(l) - 1)} <= ex
                           for l in expected_legs[p]):
                    err(f"{name}: min_union_example holds no leg of {p}")
        for e in rec["edges"]:
            a, b = e["pair"]
            check_edge(e, a, b, inferred, stated, err, name)


def check_edge(e, a, b, inferred, stated, err, name):
    kinds = (["inferred"] if tuple(sorted((a, b))) in inferred else []) + \
        (["stated"] if tuple(sorted((a, b))) in stated else [])
    if e["kinds"] != kinds:
        err(f"{name}: edge {a}-{b} kinds {e['kinds']}, derived {kinds}")
    if e["stated"] != stated_read(stated, a, b):
        err(f"{name}: edge {a}-{b} stated reading differs")


def dataset_pivots(ents, a, b):
    """Every pivot of the step a -> b: one definition of each on a common dataset."""
    out = set()
    for ds, by in ents.items():
        for x in by.get(a, []):
            for y in by.get(b, []):
                if not (a == b and x == y):
                    out.add((ds, x, y))
    return sorted(out, key=lambda q: (q[0], sorted(q[1]), sorted(q[2])))


def set_layers(name, seq, inferred, stated, ents):
    """Per step, the dataset pivots (inferred, union) and the stated relationship (stated, union),
    which never meets a neighbour on a record."""
    layers = []
    for i in range(len(seq) - 1):
        a, b = seq[i], seq[i + 1]
        pair = tuple(sorted((a, b)))
        layer = dataset_pivots(ents, a, b) if name != "stated" and pair in inferred else []
        if name != "inferred" and pair in stated:
            layer.append((("stated", i), "from", "to"))
        layers.append(layer)
    return layers


def check_edge_set_paths(ref, sets, inferred, stated, ents, err):
    s, t, ms = ref["source"], ref["target"], ref["max_steps"]
    for name, E in sets.items():
        rec = ref["edge_sets"][name]
        nb = defaultdict(set)
        for a, b in E:
            nb[a].add(b)
            nb[b].add(a)
        found = set()
        frontier = [(s,)]
        for _ in range(ms):
            nxt = []
            for path in frontier:
                for y in nb[path[-1]]:
                    if y == t:
                        if y == path[-1] and not (s == t and len(path) == 1):
                            continue
                        found.add(path + (y,))
                    elif y not in path:
                        nxt.append(path + (y,))
            frontier = nxt
        listed = [tuple(p["entities"]) for p in rec["paths"]] + [tuple(r) for r in rec["restated_entity_paths"]]
        if set(listed) != found or len(listed) != len(found):
            err(f"{name}: {len(found)} sequences enumerated, {len(listed)} listed")
        for p in rec["paths"]:
            seq = p["entities"]
            for i, e in enumerate(p["edges"]):
                a, b = e["pair"]
                if (a, b) != (seq[i], seq[i + 1]) or tuple(sorted((a, b))) not in E:
                    err(f"{name}: path {seq} edge {i} is not a step of the set")
                check_edge(e, a, b, inferred, stated, err, name)
        for p in rec["paths"]:
            if not has_realisation(set_layers(name, p["entities"], inferred, stated, ents)):
                err(f"{name}: path {p['entities']} has no realisation without a same-record junction")
        for r in rec["restated_entity_paths"]:
            if has_realisation(set_layers(name, r, inferred, stated, ents)):
                err(f"{name}: restated path {r} has a realisation without a same-record junction")
        if name == "stated" and rec["restated_entity_paths"]:
            err("stated: a path over stated edges is never restated")
        if name == "inferred":
            if [p["entities"] for p in rec["paths"]] != [p["entities"] for p in ref["paths"]]:
                err("inferred edge set paths differ from the top-level paths")
            if rec["restated_entity_paths"] != ref["restated_entity_paths"]:
                err("inferred edge set restated paths differ from the top-level ones")
        if name == "union":
            inf = {tuple(p["entities"]) for p in ref["edge_sets"]["inferred"]["paths"]}
            if not inf <= {tuple(p["entities"]) for p in rec["paths"]}:
                err("union: an inferred path is missing")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", required=True)
    ap.add_argument("--yaml-dir", type=Path, help="catalog YAML directory (default: the domain's yaml/)")
    args = ap.parse_args()
    version, identities, columns, defs, ents = load(args.yaml_dir or yaml_dir(args.domain))
    _, rel_doc = read_catalog(args.yaml_dir or yaml_dir(args.domain))
    links = defaultdict(set)
    for node_id, by in ents.items():
        es = list(by)
        for x in es:
            if len(by[x]) > 1:
                links[x].add(x)
            for y in es:
                if x != y:
                    links[x].add(y)
    sets, inferred_pairs, stated_pairs = edge_sets_of(links, rel_doc["entity_relationships"])
    errors = []
    files = sorted((domain_dir(args.domain) / "reference").glob("*.json"))
    total_paths = 0
    for f in files:
        ref = json.loads(f.read_text())
        rid, s, t, ms = ref["id"], ref["source"], ref["target"], ref["max_steps"]
        err = lambda m: errors.append(f"{rid}: {m}")  # noqa: E731
        if ref["catalog_version"] != version:
            err(f"catalog version {ref['catalog_version']} is not {version}; regenerate")
        for e in (s, t):
            if e not in identities:
                err(f"unknown logical entity {e}")
        # links: check 1 and 2
        link_pivots = []
        for li, L in enumerate(ref["links"]):
            ps = []
            for pi, (ds, fc, tc, m, me) in enumerate(L["pivots"]):
                if ds not in columns:
                    err(f"link {li} pivot {pi}: unknown dataset {ds}")
                    continue
                missing = (set(fc) | set(tc)) - columns[ds]
                if missing:
                    err(f"link {li} pivot {pi}: columns {sorted(missing)} not on {ds}")
                a = defs.get((ds, L["from"], frozenset(fc)))
                b = defs.get((ds, L["to"], frozenset(tc)))
                if a is None or b is None:
                    err(f"link {li} pivot {pi}: {fc}->{tc} are not definitions of {L['from']}->{L['to']} on {ds}")
                    continue
                if L["from"] == L["to"] and set(fc) == set(tc):
                    err(f"link {li} pivot {pi}: from and to are one definition")
                if mult(a, b) != m:
                    err(f"link {li} pivot {pi}: multiplicity {m}, derived {mult(a, b)}")
                if existence(b) != me:
                    err(f"link {li} pivot {pi}: match existence {me}, derived {existence(b)}")
                ps.append((ds, frozenset(fc), frozenset(tc)))
            # the link must list every pivot that exists for the pair
            expect = set()
            for ds, by in ents.items():
                for x in by.get(L["from"], []):
                    for y in by.get(L["to"], []):
                        if not (L["from"] == L["to"] and x == y):
                            expect.add((ds, x, y))
            if expect != set(ps):
                err(f"link {li} {L['from']}->{L['to']}: {len(ps)} pivots listed, {len(expect)} exist")
            link_pivots.append(ps)
        seen = set()
        for p in ref["paths"]:
            seq = p["entities"]
            total_paths += 1
            key = tuple(seq)
            if key in seen:
                err(f"duplicate path {seq}")
            seen.add(key)
            # check 3
            if seq[0] != s or seq[-1] != t:
                err(f"path {seq} does not run from {s} to {t}")
            if len(seq) - 1 > ms or len(seq) < 2:
                err(f"path {seq} has {len(seq) - 1} steps, bound {ms}")
            inner = seq[1:-1] if s == t else seq
            if len(set(inner)) != len(inner) or (s == t and s in inner):
                err(f"path {seq} repeats a logical entity")
            for e in seq:
                if e not in identities:
                    err(f"path {seq}: unknown logical entity {e}")
            layers, full = [], []
            for i, st in enumerate(p["steps"]):
                li = st if isinstance(st, int) else st["link"]
                L = ref["links"][li]
                if (L["from"], L["to"]) != (seq[i], seq[i + 1]):
                    err(f"path {seq} step {i} uses link {L['from']}->{L['to']}")
                allp = link_pivots[li]
                full.append(allp)
                layers.append(allp if isinstance(st, int) else [allp[j] for j in st["pivots"]])
            # check 4: the listed pivots are exactly those in a realisation without a same-record junction
            if not has_realisation(full):
                err(f"path {seq} has no realisation without a same-record junction")
            else:
                for i, layer in enumerate(full):
                    supported = {pv for pv in layer if has_realisation(full, (i, pv))}
                    if set(layers[i]) != supported:
                        err(f"path {seq} step {i}: {len(layers[i])} pivots listed, {len(supported)} supported")
        for seq in ref["restated_entity_paths"]:
            layers = []
            for i in range(len(seq) - 1):
                lp = set()
                for ds, by in ents.items():
                    for x in by.get(seq[i], []):
                        for y in by.get(seq[i + 1], []):
                            if not (seq[i] == seq[i + 1] and x == y):
                                lp.add((ds, x, y))
                layers.append(sorted(lp, key=lambda q: (q[0], sorted(q[1]), sorted(q[2]))))
            if has_realisation(layers):
                err(f"restated path {seq} has a realisation without a same-record junction")
        # check 5: independent enumeration
        found = set()
        frontier = [(s,)]
        for _ in range(ms):
            nxt = []
            for path in frontier:
                for y in links[path[-1]]:
                    if y == t and (len(path) > 1 or s == t or y != path[-1]):
                        if not (y == path[-1] and len(path) > 1):
                            found.add(path + (y,))
                    if y != t and y not in path:
                        nxt.append(path + (y,))
            frontier = nxt
        listed = seen | {tuple(r) for r in ref["restated_entity_paths"]}
        if found != listed:
            err(f"enumeration mismatch: {len(found - listed)} missing, {len(listed - found)} extra")
        if ref["path_count"] != len(ref["paths"]):
            err("path_count differs from the number of paths")
        check_edge_set_paths(ref, sets, inferred_pairs, stated_pairs, ents, err)
        linked = {(L["from"], L["to"]) for L in ref["links"]}
        for name, rec in ref["edge_sets"].items():
            used = [e for p in rec.get("paths", []) for e in p["edges"]] + list(rec.get("edges", []))
            for e in used:
                if "inferred" in e["kinds"] and tuple(e["pair"]) not in linked:
                    err(f"{name}: inferred edge {e['pair'][0]}->{e['pair'][1]} has no link with its pivots")
        if ref["participants"]:
            check_participants(ref, sets, inferred_pairs, stated_pairs, err)
    stated_only = sorted(set(stated_pairs) - inferred_pairs)
    print(f"{args.domain}: {len(stated_pairs)} stated pairs, {len(stated_only)} not inferred")
    print(f"{args.domain}: {len(files)} items, {total_paths} paths checked, {len(errors)} errors")
    for e in errors[:50]:
        print("  " + e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
