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
    "several_join_keys",
]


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
    keys = item.get("several_join_keys")
    if keys:
        by_key = {k: any(p["entities"] == [s, k, t] for p in paths) for k in keys}
        if all(by_key.values()):
            observed.add("several_join_keys")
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
        "declared_kinds": item.get("kinds", []),
        "observed_kinds": sorted(observed),
        "checks": checks,
    }
    return ref, summary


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
        "coverage": {k: len(v) for k, v in coverage.items()},
        "coverage_items": coverage,
        "items": summaries,
    }
    (ddir / "summary.json").write_text(json.dumps(doc, indent=1) + "\n")
    for s in summaries:
        flag = "" if not s["checks"] else "  CHECK: " + "; ".join(s["checks"])
        print(f"{s['id']:<14} {s['source']} -> {s['target']} max {s['max_steps']}: "
              f"{s['path_count']} paths {s['path_count_by_steps']}{flag}")
    print("coverage:", json.dumps(doc["coverage"]))


if __name__ == "__main__":
    main()
