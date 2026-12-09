"""List catalog metadata gaps that limit what a connectivity reference answer can follow from.

Usage: python3 scan_gaps.py --domain <domain> [--examples N]

Reads the domain's catalog YAML only. Reports, per kind, a count and examples:
- reference-like columns with no entity definition (Frappe `Link` / `Dynamic Link` value
  descriptions; columns named `*_id` elsewhere);
- datasets whose grain is `unknown` or has a component with no logical entity;
- column sets defined as more than one logical entity on one dataset;
- entity definitions with `unique: unknown` (their multiplicity is unknown).
"""
from __future__ import annotations

import argparse
import sys
import json
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_yaml import read_catalog, yaml_dir  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", required=True)
    ap.add_argument("--examples", type=int, default=8)
    args = ap.parse_args()
    nodes = read_catalog(yaml_dir(args.domain))[0]["nodes"]
    gaps: dict[str, list[str]] = defaultdict(list)
    for n in nodes:
        nid = n["node_id"]
        defined = set()
        by_cols = defaultdict(set)
        for d in n["entity_definitions"]:
            defined.update(d["dataset_columns"])
            by_cols[tuple(sorted(d["dataset_columns"]))].add(d["identity_id"])
            if d["unique"] == "unknown":
                gaps["unique_unknown"].append(f"{nid} {d['dataset_columns']}")
        for cols, ids in by_cols.items():
            if len(ids) > 1:
                gaps["one_column_set_several_entities"].append(f"{nid} {list(cols)} -> {sorted(ids)}")
        g = n.get("grain")
        if g == "unknown" or g is None:
            gaps["grain_unknown"].append(nid)
        else:
            for comp in g.get("components", []):
                if not comp.get("identity_id"):
                    gaps["grain_component_without_entity"].append(f"{nid} {comp.get('dataset_columns')}")
        for c in n.get("columns", []):
            vd = c.get("value_description") or ""
            name = c["name"]
            if name in defined:
                continue
            if vd == "Dynamic Link":
                gaps["dynamic_link_without_definition"].append(f"{nid}.{name}")
            elif vd == "Link":
                gaps["link_without_definition"].append(f"{nid}.{name}")
            elif name.endswith("_id") and "frappe-erp" not in nid:
                gaps["id_column_without_definition"].append(f"{nid}.{name}")
    print(f"datasets: {len(nodes)}")
    for kind in sorted(gaps):
        items = gaps[kind]
        print(f"\n{kind}: {len(items)}")
        for x in items[: args.examples]:
            print(f"  {x}")


if __name__ == "__main__":
    main()
