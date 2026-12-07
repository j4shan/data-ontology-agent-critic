"""Curate and audit Prepared YAML catalogs against Certified Gold Q&A sets for both domains."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import yaml
from data_ontology_graph.builder import build_snapshot_from_yaml
from data_ontology_graph.rpc.protocol import JsonRpcDispatcher
from data_ontology_graph.service.read import GraphReadService
from data_ontology_graph.service.views import split_edge_label

ROOT = Path("experiments/akg-v2-pilot/domains")


def _load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _save_yaml(path: Path, data: Any) -> None:
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def _find_node(doc: dict[str, Any], node_id: str) -> dict[str, Any]:
    for node in doc.get("nodes") or []:
        if node.get("node_id") == node_id:
            return node
    raise KeyError(f"Node {node_id} not found")


def _dir_digest(directory: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(directory.glob("*.yaml")):
        h.update(p.name.encode("utf-8"))
        h.update(p.read_bytes())
    return h.hexdigest()


def curate_frappe() -> list[dict[str, Any]]:
    src = Path("resources/test_yamls/frappe-erp/yaml")
    dst = ROOT / "frappe-erp/prepared_yaml"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    shutil.copy2(src.parent / "directory-manifest.yaml", dst.parent / "directory-manifest.yaml")
    log: list[dict[str, Any]] = []

    # 1. Verified repair (frappe-q01): repair sales_invoice.grain from unknown -> [name]
    acc_path = dst / "accounts.yaml"
    acc = _load_yaml(acc_path)
    si = _find_node(acc, "sql-database:frappe-erp.accounts.sales_invoice")
    assert si["grain"] == "unknown", f"Expected unknown grain on sales_invoice, got {si['grain']}"
    si["grain"] = {
        "description": "One row per Sales Invoice document.",
        "components": [{"identity_id": "sales_invoice_identity", "dataset_columns": ["name"]}],
    }
    _save_yaml(acc_path, acc)
    log.append(
        {
            "kind": "verified_repair",
            "gold_id": "frappe-q01",
            "file": "accounts.yaml",
            "target": "sql-database:frappe-erp.accounts.sales_invoice.grain",
            "change": "Restored verified document grain [name] (sales_invoice_identity) from 'unknown'.",
        }
    )

    # 2. Controlled ablation (frappe-q07): remove project<->task link on task, timesheet_detail, and expense_claim
    proj_path = dst / "projects.yaml"
    proj = _load_yaml(proj_path)
    task = _find_node(proj, "sql-database:frappe-erp.projects.task")
    task["entity_definitions"] = [
        d for d in task.get("entity_definitions") or [] if d.get("identity_id") != "project_identity"
    ]
    task["columns"] = [c for c in task.get("columns") or [] if c.get("name") != "project"]
    ts_detail = _find_node(proj, "sql-database:frappe-erp.projects.timesheet_detail")
    ts_detail["entity_definitions"] = [
        d for d in ts_detail.get("entity_definitions") or [] if d.get("identity_id") != "project_identity"
    ]
    ts_detail["columns"] = [c for c in ts_detail.get("columns") or [] if c.get("name") != "project"]
    _save_yaml(proj_path, proj)

    hr_path = dst / "hr.yaml"
    hr = _load_yaml(hr_path)
    ec = _find_node(hr, "sql-database:frappe-erp.hr.expense_claim")
    ec["entity_definitions"] = [
        d for d in ec.get("entity_definitions") or [] if d.get("identity_id") != "task_identity"
    ]
    ec["columns"] = [c for c in ec.get("columns") or [] if c.get("name") != "task"]
    _save_yaml(hr_path, hr)

    # Also remove any stated cross-entity relationship between project_identity and task_identity
    rel_path = dst / "00_entity_relationships.yaml"
    rels = _load_yaml(rel_path)
    before_rels = len(rels.get("entity_relationships") or [])
    rels["entity_relationships"] = [
        r
        for r in rels.get("entity_relationships") or []
        if not ({r.get("from_identity_id"), r.get("to_identity_id")} == {"project_identity", "task_identity"}
                or {r.get("source_identity_id"), r.get("target_identity_id")} == {"project_identity", "task_identity"})
    ]
    removed_rels = before_rels - len(rels["entity_relationships"])
    _save_yaml(rel_path, rels)
    log.append(
        {
            "kind": "controlled_ablation",
            "gold_id": "frappe-q07",
            "file": "projects.yaml (+ 00_entity_relationships.yaml)",
            "target": "sql-database:frappe-erp.projects.task (project_identity, column project)",
            "change": f"Removed project_identity definition and project column from task (and {removed_rels} stated relationship(s)); preserved company_identity, department_identity, and user_identity as realistic hub distractors.",
        }
    )

    # 3. Targeted unknown injection (frappe-q08): set bom.name unique=unknown (unknown multiplicity upstream of SUM)
    mfg_path = dst / "manufacturing.yaml"
    mfg = _load_yaml(mfg_path)
    bom = _find_node(mfg, "sql-database:frappe-erp.manufacturing.bom")
    changed = False
    for d in bom.get("entity_definitions") or []:
        if d.get("identity_id") == "bom_identity" and d.get("dataset_columns") == ["name"]:
            d["unique"] = "unknown"
            changed = True
    assert changed, "Failed to locate bom.name bom_identity definition"
    _save_yaml(mfg_path, mfg)
    log.append(
        {
            "kind": "targeted_unknown_injection",
            "gold_id": "frappe-q08",
            "file": "manufacturing.yaml",
            "target": "sql-database:frappe-erp.manufacturing.bom.entity_definitions[bom_identity, name].unique",
            "change": "Set unique='unknown' on bom.name so work_order->bom join multiplicity becomes 'unknown' upstream of additive SUM().",
        }
    )

    # 4. Targeted unknown injection (frappe-q09): set bin.grain=unknown
    stock_path = dst / "stock.yaml"
    stock = _load_yaml(stock_path)
    bin_node = _find_node(stock, "sql-database:frappe-erp.stock.bin")
    bin_node["grain"] = "unknown"
    _save_yaml(stock_path, stock)
    log.append(
        {
            "kind": "targeted_unknown_injection",
            "gold_id": "frappe-q09",
            "file": "stock.yaml",
            "target": "sql-database:frappe-erp.stock.bin.grain",
            "change": "Set bin.grain='unknown' upstream of additive SUM(reserved_qty * valuation_rate) across joined item groups.",
        }
    )

    return log


def curate_ofbiz() -> list[dict[str, Any]]:
    src = Path("resources/test_yamls/apache-ofbiz/yaml")
    dst = ROOT / "apache-ofbiz/prepared_yaml"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    shutil.copy2(src.parent / "directory-manifest.yaml", dst.parent / "directory-manifest.yaml")
    log: list[dict[str, Any]] = []

    # 1. Verified repair (ofbiz-q01): repair order_item_ship_group.grain from unknown -> [order_id, ship_group_seq_id]
    order_path = dst / "order.yaml"
    order = _load_yaml(order_path)
    oisg = _find_node(order, "sql-database:apache-ofbiz.order.order_item_ship_group")
    assert oisg["grain"] == "unknown", f"Expected unknown grain on order_item_ship_group, got {oisg['grain']}"
    oisg["grain"] = {
        "description": "One row per OrderItemShipGroup.",
        "components": [
            {
                "identity_id": "order_item_ship_group_identity",
                "dataset_columns": ["order_id", "ship_group_seq_id"],
            }
        ],
    }

    # 2. Controlled ablation (ofbiz-q07): remove cust_request* links & columns from quote_item
    qi = _find_node(order, "sql-database:apache-ofbiz.order.quote_item")
    qi["entity_definitions"] = [
        d
        for d in qi.get("entity_definitions") or []
        if d.get("identity_id") not in ("cust_request_identity", "cust_request_item_identity")
    ]
    qi["columns"] = [
        c for c in qi.get("columns") or [] if c.get("name") not in ("cust_request_id", "cust_request_item_seq_id")
    ]

    # 4. Targeted unknown injection (ofbiz-q09): set return_item.grain=unknown
    ri = _find_node(order, "sql-database:apache-ofbiz.order.return_item")
    ri["grain"] = "unknown"
    _save_yaml(order_path, order)

    # Also strip any stated relationship linking cust_request* <-> quote*
    rel_path = dst / "00_entity_relationships.yaml"
    rels = _load_yaml(rel_path)
    before_rels = len(rels.get("entity_relationships") or [])
    blocked = {
        frozenset({"cust_request_identity", "quote_identity"}),
        frozenset({"cust_request_identity", "quote_item_identity"}),
        frozenset({"cust_request_item_identity", "quote_item_identity"}),
    }
    rels["entity_relationships"] = [
        r
        for r in rels.get("entity_relationships") or []
        if frozenset({r.get("from_identity_id"), r.get("to_identity_id")}) not in blocked
        and frozenset({r.get("source_identity_id"), r.get("target_identity_id")}) not in blocked
    ]
    removed_rels = before_rels - len(rels["entity_relationships"])
    _save_yaml(rel_path, rels)

    log.append(
        {
            "kind": "verified_repair",
            "gold_id": "ofbiz-q01",
            "file": "order.yaml",
            "target": "sql-database:apache-ofbiz.order.order_item_ship_group.grain",
            "change": "Restored verified composite grain [order_id, ship_group_seq_id] from 'unknown'.",
        }
    )
    log.append(
        {
            "kind": "controlled_ablation",
            "gold_id": "ofbiz-q07",
            "file": "order.yaml (+ 00_entity_relationships.yaml)",
            "target": "sql-database:apache-ofbiz.order.quote_item (cust_request_identity, cust_request_item_identity)",
            "change": f"Removed cust_request* entity definitions and columns from quote_item (and {removed_rels} stated relationship(s)); preserved party_identity, product_identity, and status_item_identity as hub distractors.",
        }
    )

    # 3. Targeted unknown injection (ofbiz-q08): set invoice.invoice_id unique=unknown
    acc_path = dst / "accounting.yaml"
    acc = _load_yaml(acc_path)
    inv = _find_node(acc, "sql-database:apache-ofbiz.accounting.invoice")
    changed = False
    for d in inv.get("entity_definitions") or []:
        if d.get("identity_id") == "invoice_identity" and d.get("dataset_columns") == ["invoice_id"]:
            d["unique"] = "unknown"
            changed = True
    assert changed, "Failed to locate invoice.invoice_id invoice_identity definition"
    _save_yaml(acc_path, acc)
    log.append(
        {
            "kind": "targeted_unknown_injection",
            "gold_id": "ofbiz-q08",
            "file": "accounting.yaml",
            "target": "sql-database:apache-ofbiz.accounting.invoice.entity_definitions[invoice_identity, invoice_id].unique",
            "change": "Set unique='unknown' on invoice.invoice_id so invoice_item->invoice join multiplicity becomes 'unknown' upstream of additive SUM().",
        }
    )
    log.append(
        {
            "kind": "targeted_unknown_injection",
            "gold_id": "ofbiz-q09",
            "file": "order.yaml",
            "target": "sql-database:apache-ofbiz.order.return_item.grain",
            "change": "Set return_item.grain='unknown' upstream of additive SUM(return_quantity * return_price) joined with return_header.",
        }
    )

    return log


def audit_domain(domain: str, adjustments: list[dict[str, Any]]) -> None:
    dom_dir = ROOT / domain
    prepared_dir = dom_dir / "prepared_yaml"
    gold = _load_yaml(dom_dir / "gold_qa.yaml")
    snap, _ = build_snapshot_from_yaml(prepared_dir)
    disp = JsonRpcDispatcher(GraphReadService(snap))
    nodes = {n.node_id: n for n in snap.nodes}
    checks: list[dict[str, Any]] = []

    def query_edge(from_node: str, identity_id: str, from_cols: list[str], to_node: str, to_cols: list[str]) -> dict[str, Any] | None:
        r1 = disp.dispatch({"jsonrpc": "2.0", "id": 1, "method": "graph.get_dataset", "params": {"node_id": from_node}})["result"]
        r2 = disp.dispatch({"jsonrpc": "2.0", "id": 2, "method": "graph.get_dataset", "params": {"node_id": to_node}})["result"]
        d1 = next((d["id"] for d in r1["entity_definitions"] if d["identity_id"] == identity_id and d["dataset_columns"] == from_cols), None)
        d2 = next((d["id"] for d in r2["entity_definitions"] if d["identity_id"] == identity_id and d["dataset_columns"] == to_cols), None)
        if not d1 or not d2:
            return None
        i1, i2 = int(d1[1:]), int(d2[1:])
        eid = f"D{min(i1, i2)}-D{max(i1, i2)}"
        rel = disp.dispatch(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "graph.get_relationship",
                "params": {
                    "edge_id": eid,
                    "from_node_id": from_node,
                    "from_dataset_columns": from_cols,
                    "response_format": "records",
                },
            }
        )
        if "error" in rel:
            return None
        res = rel["result"]
        rec = dict(zip(res["edge_fields"], res["edge"]))
        (_, _), (tn, tc) = split_edge_label(rec["edge"])
        rec["to_node_id"] = tn
        rec["to_columns"] = tc
        return rec

    for pair in gold["pairs"]:
        pid = pair["id"]
        if pair["solvability"] == "Solvable":
            for nid in pair["required_datasets"]:
                assert nid in nodes, f"[{pid}] missing required dataset {nid}"
                ds = nodes[nid]
                assert ds.grain != "unknown" and ds.grain is not None, f"[{pid}] dataset {nid} has unknown/missing grain"
            for nid, req_cols in (pair.get("required_columns") or {}).items():
                ds_cols = {c.name for c in nodes[nid].columns}
                missing = [c for c in req_cols if c not in ds_cols]
                assert not missing, f"[{pid}] dataset {nid} missing columns {missing}"
            for e in pair.get("required_edges") or []:
                m = query_edge(e["from_dataset"], e["identity_id"], e["from_columns"], e["to_dataset"], e["to_columns"])
                assert m is not None, f"[{pid}] missing required edge {e}"
                assert m["multiplicity"] != "unknown" and m["reverse_multiplicity"] != "unknown", (
                    f"[{pid}] Solvable edge {e} unexpectedly has unknown multiplicity: {m}"
                )
            checks.append({"gold_id": pid, "solvability": "Solvable", "status": "PASS"})
        else:
            arch = pair["archetype"]
            if arch == "ablated_link_hub_trap":
                d1, d2 = [nodes[nid] for nid in pair["target_datasets"]]
                shared = {d.identity_id for d in d1.entity_definitions} & {d.identity_id for d in d2.entity_definitions}
                if domain == "frappe-erp":
                    assert "project_identity" not in shared, f"[{pid}] project_identity still shared!"
                    assert {"company_identity", "user_identity"} <= shared, f"[{pid}] expected hub traps missing"
                    bridges = [n.node_id for n in snap.nodes if {"project_identity", "task_identity"} <= {d.identity_id for d in n.entity_definitions}]
                    assert not bridges, f"[{pid}] unexpected bridge datasets remain: {bridges}"
                else:
                    assert "cust_request_identity" not in shared and "cust_request_item_identity" not in shared
                    bridges = [
                        n.node_id
                        for n in snap.nodes
                        if ({"cust_request_identity", "cust_request_item_identity"} & {d.identity_id for d in n.entity_definitions})
                        and ({"quote_identity", "quote_item_identity"} & {d.identity_id for d in n.entity_definitions})
                    ]
                    assert not bridges, f"[{pid}] unexpected bridge datasets remain: {bridges}"
            elif arch == "injected_unknown_multiplicity_sum":
                if domain == "frappe-erp":
                    m = query_edge(
                        "sql-database:frappe-erp.manufacturing.work_order",
                        "bom_identity",
                        ["bom_no"],
                        "sql-database:frappe-erp.manufacturing.bom",
                        ["name"],
                    )
                    assert m and m["multiplicity"] == "unknown", f"[{pid}] expected unknown multiplicity, got {m}"
                else:
                    m = query_edge(
                        "sql-database:apache-ofbiz.accounting.invoice_item",
                        "invoice_identity",
                        ["invoice_id"],
                        "sql-database:apache-ofbiz.accounting.invoice",
                        ["invoice_id"],
                    )
                    assert m and m["multiplicity"] == "unknown", f"[{pid}] expected unknown multiplicity, got {m}"
            elif arch == "injected_unknown_grain_sum":
                target = "sql-database:frappe-erp.stock.bin" if domain == "frappe-erp" else "sql-database:apache-ofbiz.order.return_item"
                assert nodes[target].grain == "unknown", f"[{pid}] expected unknown grain on {target}"
            elif arch == "missing_business_concept":
                all_col_names = {c.name.lower() for n in snap.nodes for c in n.columns}
                if domain == "frappe-erp":
                    assert not any("nps" in c or "churn" in c for c in all_col_names)
                else:
                    assert not any("carbon" in c or "excursion" in c for c in all_col_names)
            checks.append({"gold_id": pid, "solvability": "Insolvable", "status": "PASS"})

    audit = {
        "domain": domain,
        "prepared_yaml_sha256": _dir_digest(prepared_dir),
        "adjustments": adjustments,
        "precondition_audit": checks,
    }
    _save_yaml(dom_dir / "audit_log.yaml", audit)
    print(f"[{domain}] Audit PASSED ({len(checks)}/10 preconditions verified, sha256={audit['prepared_yaml_sha256'][:12]})")


def main() -> None:
    f_log = curate_frappe()
    audit_domain("frappe-erp", f_log)
    o_log = curate_ofbiz()
    audit_domain("apache-ofbiz", o_log)


if __name__ == "__main__":
    main()
