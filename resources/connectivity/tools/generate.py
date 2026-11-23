"""Generate the connectivity reference answers for one domain from its catalog YAML.

Usage (from the critic repository root):
  uv run --no-project --with pyyaml python resources/connectivity/tools/generate.py --domain frappe-erp

Reads `resources/test_yamls/<domain>/connectivity/items.yaml` and the domain's `yaml/` files, and
writes `connectivity/reference/<item id>.json` (one complete set per item) and
`connectivity/summary.json` (sizes, coverage kinds and checks). The rules are stated in
`resources/connectivity/README.md`.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_yaml import domain_dir, yaml_dir
from catalog import Catalog, pivot_multiplicity, pivot_record  # noqa: E402
import edgesets as es  # noqa: E402


KINDS = [
    "one_step_link",
    "two_step_junction_between_datasets",
    "three_plus_steps",
    "self_relationship",
    "composite_containment",
    "many_many_link_dataset",
    "one_to_one",
    "role_columns",
    "hub_only",
    "same_record_restatement",
    "stated_realised",
    "stated_other_way",
    "stated_differs",
    "no_path",
    "participants",
    "participants_none",
    "participant_hub_only",
    "large_answer_set",
]

# an item whose union path set or a union leg set has at least this many members
LARGE_ANSWER_SET = 1000


def _mirror(m: str) -> str:
    return {"1:many": "many:1", "many:1": "1:many"}.get(m, m)


def build_item(cat: Catalog, item: dict, default_max: int, hubs: set[str]) -> tuple[dict, dict]:
    s, t = item["source"], item["target"]
    max_steps = item.get("max_steps", default_max)
    seqs = cat.entity_sequences(s, t, max_steps)
    links: list[dict] = []
    link_index: dict[tuple[str, str], int] = {}
    pivot_pos: dict[tuple[str, str], dict] = {}
    paths = []
    restated = []
    pivots_dropped = 0
    observed: set[str] = set()

    def link_of(a: str, b: str) -> int:
        if (a, b) not in link_index:
            plist = cat.pivots(a, b)
            stated = cat.stated_reading(a, b)
            rec = {"from": a, "to": b, "pivots": [pivot_record(x, y) for x, y in plist]}
            if stated is not None:
                mults = [pivot_multiplicity(x, y) for x, y in plist]
                sm = stated["multiplicity"]
                other_way = sum(1 for m in mults if m != sm and m == _mirror(sm))
                if sm in mults:
                    agreement = "agrees"
                elif other_way:
                    agreement = "runs_the_other_way"
                else:
                    agreement = "differs"
                rec["stated"] = {"multiplicity": sm,
                                 "match_existence": stated["match_existence"],
                                 "agreement": agreement,
                                 "pivots_agreeing": sum(1 for m in mults if m == sm),
                                 "pivots_other_way": other_way}
            link_index[(a, b)] = len(links)
            pivot_pos[(a, b)] = {(x.key, y.key): i for i, (x, y) in enumerate(plist)}
            links.append(rec)
        return link_index[(a, b)]

    for seq in seqs:
        supported, counts = cat.supported_pivots(seq)
        if not all(supported):
            restated.append(list(seq))
            continue
        steps = []
        interior_hub = any(e in hubs for e in seq[1:-1])
        for i in range(len(seq) - 1):
            li = link_of(seq[i], seq[i + 1])
            if len(supported[i]) == counts[i]:
                steps.append(li)
            else:
                pivots_dropped += counts[i] - len(supported[i])
                pos = pivot_pos[(seq[i], seq[i + 1])]
                steps.append({"link": li, "pivots": sorted(pos[(x.key, y.key)] for x, y in supported[i])})
                if not interior_hub:
                    observed.add("same_record_restatement")
            if not interior_hub:
                sup = supported[i]
                if any(len(set(x.columns) ^ set(y.columns)) and
                       (set(x.columns) < set(y.columns) or set(y.columns) < set(x.columns)) for x, y in sup):
                    observed.add("composite_containment")
                mults = [pivot_multiplicity(x, y) for x, y in sup]
                if "many:many" in mults:
                    observed.add("many_many_link_dataset")
                if "1:1" in mults:
                    observed.add("one_to_one")
                per_ds = defaultdict(int)
                for x, _ in sup:
                    per_ds[x.node_id] += 1
                if any(v > 1 for v in per_ds.values()):
                    observed.add("role_columns")
                st = links[li].get("stated")
                if st and seq[i] != seq[i + 1]:
                    if st["pivots_agreeing"]:
                        observed.add("stated_realised")
                    if st["pivots_other_way"]:
                        observed.add("stated_other_way")
                    if st["agreement"] == "differs":
                        observed.add("stated_differs")
        n = len(seq) - 1
        if not interior_hub:
            if s == t and n == 1:
                observed.add("self_relationship")
            if s != t and n == 1:
                observed.add("one_step_link")
            if n == 2:
                d0 = {x.node_id for x, _ in supported[0]}
                d1 = {x.node_id for x, _ in supported[1]}
                if len(d0 | d1) > 1:
                    observed.add("two_step_junction_between_datasets")
            if n >= 3:
                observed.add("three_plus_steps")
        paths.append({"entities": list(seq), "steps": steps})
    if restated:
        # a whole entity path that exists only as a restatement is collapsed: it is not an existing path
        if any(not any(e in hubs for e in r[1:-1]) for r in restated):
            observed.add("same_record_restatement")
    if not paths:
        observed.add("no_path")
    elif all(any(e in hubs for e in p["entities"][1:-1]) for p in paths):
        observed.add("hub_only")
    edge_sets, set_summary = build_edge_sets(cat, item, s, t, max_steps, hubs, paths, restated)
    # every inferred edge an edge set uses (its paths, legs and subgraphs) has its pivots in `links`
    for es in edge_sets.values():
        used = [e for p in es.get("paths", []) for e in p["edges"]] + list(es.get("edges", []))
        for e in used:
            if "inferred" in e["kinds"]:
                link_of(*e["pair"])
    union = edge_sets["union"]
    if len(union["paths"]) >= LARGE_ANSWER_SET or any(
            len(v) >= LARGE_ANSWER_SET for v in (union.get("legs") or {}).values()):
        observed.add("large_answer_set")
    keys = item.get("participants")
    if keys:
        inf = edge_sets["inferred"]
        if inf["empty_reason"]["connected"] is None and inf["empty_reason"]["legs"] is None:
            observed.add("participants")
        else:
            observed.add("participants_none")
        if inf["participants_only_through_hubs"]:
            observed.add("participant_hub_only")
    checks = []
    for kind in item.get("kinds", []):
        if kind not in KINDS:
            checks.append(f"unknown kind {kind}")
        elif kind not in observed:
            checks.append(f"declared kind {kind} not observed")
    needed_status = []
    path_set = {tuple(p["entities"]) for p in paths}
    for need in item.get("question_needs", []) or []:
        found = tuple(need) in path_set
        needed_status.append({"entities": need, "in_complete_set": found})
        if not found:
            checks.append(f"question-needed path {need} is not in the complete set")
    by_steps = defaultdict(int)
    for p in paths:
        by_steps[len(p["entities"]) - 1] += 1
    ref = {
        "id": item["id"],
        "source": s,
        "target": t,
        "max_steps": max_steps,
        "catalog_version": cat.version,
        "path_count": len(paths),
        "path_count_by_steps": dict(sorted(by_steps.items())),
        "restated_entity_paths": restated,
        "restating_pivots_removed": pivots_dropped,
        "question_needs": needed_status,
        "paths": paths,
        "links": links,
        "participants": item.get("participants", []),
        "edge_sets": edge_sets,
    }
    summary = {
        "id": item["id"],
        "source": s,
        "target": t,
        "max_steps": max_steps,
        "origin": item.get("origin", "invented"),
        "path_count": len(paths),
        "path_count_by_steps": ref["path_count_by_steps"],
        "restated_entity_paths": len(restated),
        "participants": item.get("participants", []),
        "edge_sets": set_summary,
        "declared_kinds": item.get("kinds", []),
        "observed_kinds": sorted(observed),
        "checks": checks,
    }
    return ref, summary


def _edge_index(cat: Catalog, pairs) -> list[dict]:
    return [es.edge_record(cat, a, b) for a, b in sorted(pairs)]


def build_edge_sets(cat: Catalog, item: dict, s: str, t: str, max_steps: int, hubs: set[str],
                    inferred_paths: list, inferred_restated: list):
    out, summ = {}, {}
    parts = item.get("participants") or []
    for name in es.EDGE_SETS:
        ps, rest = es.paths_for(cat, name, s, t, max_steps)
        if name == "inferred":
            assert [p["entities"] for p in ps] == [p["entities"] for p in inferred_paths], item["id"]
            assert rest == inferred_restated, item["id"]
        rec = {"path_count": len(ps), "paths": ps, "restated_entity_paths": rest}
        sm = {"path_count": len(ps), "restated_entity_paths": len(rest)}
        if parts:
            adj = es.adjacency(cat, name)
            terminals = [s, t, *parts]
            mn, bound, trees = es.connected_subgraphs(adj, terminals, item.get("max_edges"))
            truncated = len(trees) > es.SUBGRAPH_STORE_LIMIT
            stored = trees[:es.SUBGRAPH_STORE_LIMIT]
            reason_c = None
            if not trees:
                d = es._bfs(es._simple_adj(adj), s, bound)
                far = [x for x in terminals[1:] if x not in d]
                alone = [p for p in parts if not es.connected_subgraphs(adj, [s, t, p], bound)[2]]
                reason_c = (f"no tree with terminal leaves within {bound} edges"
                            + (f"; not within {bound} steps of {s}: {', '.join(far)}" if far else "")
                            + (f"; no such tree for participant(s) alone: {', '.join(alone)}" if alone
                               else "; each participant alone has a tree, not all together"))
            legs_by_p, reason_l, only_hub = {}, None, []
            failed = []
            for p in parts:
                ls = es.legs(adj, s, t, p, max_steps)
                legs_by_p[p] = ls
                if not ls:
                    failed.append(p)
                elif all(any(e in hubs and e not in terminals for e in leg) for leg in ls):
                    only_hub.append(p)
            if failed:
                reason_l = f"no leg within {max_steps} steps per half for participant(s): {', '.join(failed)}"
            if failed:
                legs_store = {p: [] for p in parts}
                mu, mu_ex, mu_exact = None, None, True
            else:
                legs_store = {p: [{"entities": list(l)} for l in legs_by_p[p]] for p in parts}
                lb = max([mn or 0] + [len(legs_by_p[p][0]) - 1 for p in parts])
                mu, mu_ex, mu_exact = es.min_union(legs_by_p, lb)
            used = set()
            for tr in stored:
                used.update(tr)
            for p in parts:
                for l in legs_store[p]:
                    used.update(es.leg_edges(l["entities"]))
            rec.update({
                "connected": {
                    "max_edges": bound, "min_edges": mn if (mn is not None and mn <= bound) else None,
                    "count": len(trees), "truncated": truncated,
                    "subgraphs": [{"edges": [list(e) for e in tr]} for tr in stored],
                },
                "legs": legs_store,
                "leg_counts": {p: len(legs_store[p]) for p in parts},
                "participants_only_through_hubs": only_hub,
                "min_union_edges": mu,
                "min_union_exact": mu_exact,
                "min_union_example": [list(e) for e in mu_ex] if mu_ex else None,
                "empty_reason": {"connected": reason_c, "legs": reason_l},
                "edges": _edge_index(cat, used),
            })
            sm.update({"connected_max_edges": bound, "connected_min_edges": rec["connected"]["min_edges"],
                       "connected_count": len(trees), "connected_truncated": truncated,
                       "leg_counts": rec["leg_counts"], "min_union_edges": mu, "min_union_exact": mu_exact,
                       "participants_only_through_hubs": only_hub, "empty_reason": rec["empty_reason"]})
        out[name] = rec
        summ[name] = sm
    return out, summ


def stated_inferred_check(cat: Catalog) -> dict:
    """Whether every stated pair is also an inferred pair."""
    missing = sorted([list(p) for p in cat.stated if p[1] not in cat.links[p[0]]])
    inferred_pairs = {tuple(sorted((a, b))) for a, ys in cat.links.items() for b in ys}
    return {"stated_pairs": len(cat.stated), "inferred_pairs": len(inferred_pairs),
            "stated_and_inferred": len(cat.stated) - len(missing),
            "stated_only": len(missing), "stated_only_pairs": missing}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", required=True)
    ap.add_argument("--yaml-dir", type=Path, help="catalog YAML directory (default: the domain's yaml/)")
    args = ap.parse_args()
    ddir = domain_dir(args.domain)
    spec = yaml.safe_load((ddir / "items.yaml").read_text())
    assert spec["domain"] == args.domain, "items.yaml names another domain"
    cat = Catalog(args.yaml_dir or yaml_dir(args.domain))
    hubs = set(spec.get("hub_entities", []))
    out = ddir / "reference"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    summaries = []
    for item in spec["items"]:
        ref, summ = build_item(cat, item, spec["default_max_steps"], hubs)
        (out / f"{item['id']}.json").write_text(json.dumps(ref, separators=(",", ":")) + "\n")
        summaries.append(summ)
    coverage = {k: [s["id"] for s in summaries if k in s["declared_kinds"] and k in s["observed_kinds"]]
                for k in KINDS}
    doc = {
        "domain": args.domain,
        "catalog_version": cat.version,
        "default_max_steps": spec["default_max_steps"],
        "hub_entities": sorted(hubs),
        "edge_kinds": stated_inferred_check(cat),
        "coverage": {k: len(v) for k, v in coverage.items()},
        "coverage_items": coverage,
        "items": summaries,
    }
    (ddir / "summary.json").write_text(json.dumps(doc, indent=1) + "\n")
    for s in summaries:
        flag = "" if not s["checks"] else "  CHECK: " + "; ".join(s["checks"])
        print(f"{s['id']:<14} {s['source']} -> {s['target']} max {s['max_steps']}: "
              f"{s['path_count']} paths {s['path_count_by_steps']}{flag}")
        if s["participants"]:
            for name, v in s["edge_sets"].items():
                print(f"    {name:<8} paths {v['path_count']} connected max {v['connected_max_edges']} "
                      f"min {v['connected_min_edges']} n {v['connected_count']}"
                      f"{' TRUNC' if v['connected_truncated'] else ''} legs {v['leg_counts']} "
                      f"min_union {v['min_union_edges']}{'' if v['min_union_exact'] else '?'} "
                      f"hub {v['participants_only_through_hubs']} empty {v['empty_reason']}")
    ek = doc["edge_kinds"]
    print(f"edges: {ek['stated_pairs']} stated, {ek['inferred_pairs']} inferred, {ek['stated_only']} stated only")
    print("coverage:", json.dumps(doc["coverage"]))


if __name__ == "__main__":
    main()
