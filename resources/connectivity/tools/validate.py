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
     junction, every listed pivot belongs to one, and every entity path listed as restated has none;
  5. complete: an independent enumeration of linked entity sequences within max_steps equals the
     returned paths plus the restated ones, with no duplicates.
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", required=True)
    ap.add_argument("--yaml-dir", type=Path, help="catalog YAML directory (default: the domain's yaml/)")
    args = ap.parse_args()
    version, identities, columns, defs, ents = load(args.yaml_dir or yaml_dir(args.domain))
    links = defaultdict(set)
    for node_id, by in ents.items():
        es = list(by)
        for x in es:
            if len(by[x]) > 1:
                links[x].add(x)
            for y in es:
                if x != y:
                    links[x].add(y)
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
            layers = []
            for i, st in enumerate(p["steps"]):
                li = st if isinstance(st, int) else st["link"]
                L = ref["links"][li]
                if (L["from"], L["to"]) != (seq[i], seq[i + 1]):
                    err(f"path {seq} step {i} uses link {L['from']}->{L['to']}")
                allp = link_pivots[li]
                layers.append(allp if isinstance(st, int) else [allp[j] for j in st["pivots"]])
            # check 4
            if not has_realisation(layers):
                err(f"path {seq} has no realisation without a same-record junction")
            elif len(seq) > 2:
                for i, layer in enumerate(layers):
                    for pv in layer:
                        if not has_realisation(layers, (i, pv)):
                            err(f"path {seq} step {i}: pivot {pv[0]} belongs only to restating realisations")
                            break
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
    print(f"{args.domain}: {len(files)} items, {total_paths} paths checked, {len(errors)} errors")
    for e in errors[:50]:
        print("  " + e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
