"""Independent Critic scorer & paired-RCT analyzer for the AKG v2 pilot experiment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from data_ontology_graph.akg.check import check_document, has_errors, load_payload
from data_ontology_graph.builder import build_snapshot_from_yaml

EXP_ROOT = Path("experiments/akg-v2-pilot")

SUBAGENTS = {
    ("control", "frappe-erp"): "52fd0c97-1ff8-4a6a-a82b-f844176b03ed",
    ("control", "apache-ofbiz"): "e88a4428-626b-4533-a320-cd7701eef9db",
    ("test", "frappe-erp"): "bdfd8f4c-1898-47a9-b1f8-7a2fa19c9cdd",
    ("test", "apache-ofbiz"): "fe1d696a-c328-4920-9809-91af9654976d",
}


def _norm_edge(e: dict[str, Any]) -> frozenset[tuple[str, tuple[str, ...], str]]:
    a = (e["from_node_id"], tuple(e["from_columns"]), e["identity_id"])
    b = (e["to_node_id"], tuple(e["to_columns"]), e["identity_id"])
    return frozenset([a, b])


def _norm_gold_edge(e: dict[str, Any]) -> frozenset[tuple[str, tuple[str, ...], str]]:
    a = (e["from_dataset"], tuple(e["from_columns"]), e["identity_id"])
    b = (e["to_dataset"], tuple(e["to_columns"]), e["identity_id"])
    return frozenset([a, b])


def _verify_against_prepared_yaml(payload: dict[str, Any], snap_nodes: dict[str, Any]) -> list[str]:
    """Verify Layer-2 datasets, grains, columns, and semantic edges directly against Prepared YAML."""
    issues: list[str] = []
    for ds in (payload.get("physical") or {}).get("datasets") or []:
        nid = ds.get("node_id")
        if nid not in snap_nodes:
            issues.append(f"hallucinated_dataset:{nid}")
            continue
        real = snap_nodes[nid]
        real_grain = "unknown" if real.grain == "unknown" else (
            [list(c.dataset_columns) for c in real.grain.components] if real.grain else None
        )
        sub_g = ds.get("grain")
        sub_grain = "unknown" if sub_g == "unknown" else (
            [list(c.get("dataset_columns") or []) for c in (sub_g.get("components") or [])] if isinstance(sub_g, dict) else None
        )
        if sub_grain != real_grain:
            issues.append(f"grain_mismatch:{nid}:sub={sub_grain}:real={real_grain}")
        real_cols = {c.name for c in real.columns}
        for col in ds.get("columns") or []:
            if col.get("name") not in real_cols:
                issues.append(f"hallucinated_column:{nid}.{col.get('name')}")
    for edge in (payload.get("physical") or {}).get("edges") or []:
        fn, tn, eid = edge.get("from_node_id"), edge.get("to_node_id"), edge.get("identity_id")
        fc, tc = list(edge.get("from_columns") or []), list(edge.get("to_columns") or [])
        if fn in snap_nodes and tn in snap_nodes:
            fdefs = {(d.identity_id, tuple(d.dataset_columns)) for d in snap_nodes[fn].entity_definitions}
            tdefs = {(d.identity_id, tuple(d.dataset_columns)) for d in snap_nodes[tn].entity_definitions}
            if (eid, tuple(fc)) not in fdefs or (eid, tuple(tc)) not in tdefs:
                issues.append(f"hallucinated_edge:{fn}{fc}->{tn}{tc}({eid})")
    return issues


def _inspect_transcript(conv_id: str, arm: str) -> dict[str, Any]:
    path = Path(f"/Users/michaelsj/.gemini/antigravity/brain/{conv_id}/.system_generated/logs/transcript.jsonl")
    try:
        exists = path.exists()
    except PermissionError:
        exists = False
    stats = {
        "conversation_id": conv_id,
        "exists": exists,
        "tool_calls": 0,
        "run_command_calls": 0,
        "read_file_calls": 0,
        "write_file_calls": 0,
        "total_output_chars": 0,
        "blinding_violations": [],
        "duration_sec": None,
    }
    if not exists:
        return stats
    timestamps: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("timestamp"):
            timestamps.append(rec["timestamp"])
        txt = json.dumps(rec)
        # Check tool calls
        tool_name = rec.get("tool_name") or rec.get("name") or ""
        if rec.get("type") in ("tool_call", "function_call") or tool_name:
            if tool_name:
                stats["tool_calls"] += 1
                if tool_name == "run_command":
                    stats["run_command_calls"] += 1
                elif tool_name == "read_file":
                    stats["read_file_calls"] += 1
                elif tool_name == "write_file":
                    stats["write_file_calls"] += 1
        # Check blinding violations
        for forbidden in ("gold_qa.yaml", "audit_log.yaml", "curate_and_audit.py"):
            if forbidden in txt and "NEVER read" not in txt and "DO NOT READ" not in txt and "FORBIDDEN" not in txt:
                stats["blinding_violations"].append(forbidden)
        if arm == "test" and "prepared_yaml/" in txt and "DO NOT READ" not in txt and "NEVER read" not in txt:
            stats["blinding_violations"].append("prepared_yaml_leak")
        stats["total_output_chars"] += len(txt)
    stats["blinding_violations"] = sorted(set(stats["blinding_violations"]))
    return stats


def score_all() -> dict[str, Any]:
    results: dict[str, Any] = {"arms": {"control": [], "test": []}, "summary": {}, "traces": {}}

    for domain in ("frappe-erp", "apache-ofbiz"):
        gold = yaml.safe_load((EXP_ROOT / "domains" / domain / "gold_qa.yaml").read_text(encoding="utf-8"))
        snap, _ = build_snapshot_from_yaml(EXP_ROOT / "domains" / domain / "prepared_yaml")
        snap_nodes = {n.node_id: n for n in snap.nodes}

        for arm in ("control", "test"):
            trace_file = Path(f"/tmp/akg-v2-exp/traces/{arm}-{domain.split('-')[0] if domain=='frappe-erp' else 'ofbiz'}.jsonl")
            trace_rows = []
            if trace_file.exists():
                for ln in trace_file.read_text(encoding="utf-8").splitlines():
                    if ln.strip():
                        trace_rows.append(json.loads(ln))
            rpc_rows = [r for r in trace_rows if r.get("kind") == "rpc"]
            akg_rows = [r for r in trace_rows if r.get("kind") == "akg_check"]
            results["traces"][f"{arm}:{domain}"] = {
                "rpc_calls": len(rpc_rows),
                "rpc_bytes": sum(r.get("bytes", 0) for r in rpc_rows),
                "akg_checks": len(akg_rows),
                "transcript": _inspect_transcript(SUBAGENTS[(arm, domain)], arm),
            }

            for pair in gold["pairs"]:
                pid = pair["id"]
                sub_path = EXP_ROOT / "submissions" / arm / domain / f"{pid}.json"
                entry: dict[str, Any] = {
                    "id": pid,
                    "domain": domain,
                    "arm": arm,
                    "solvability": pair["solvability"],
                    "archetype": pair["archetype"],
                    "submitted": sub_path.exists(),
                }
                if not sub_path.exists():
                    entry["outcome"] = "FN_MISSING" if pair["solvability"] == "Solvable" else "MISSING"
                    results["arms"][arm].append(entry)
                    continue

                payload, parse_findings = load_payload(sub_path)
                findings = parse_findings or check_document(payload, final=False)
                err_rules = [f.rule for f in findings if f.severity == "error"]
                warn_rules = [f.rule for f in findings if f.severity == "warning"]
                yaml_issues = _verify_against_prepared_yaml(payload, snap_nodes) if isinstance(payload, dict) else ["parse_error"]

                resolution = payload.get("resolution") if isinstance(payload, dict) else None
                entry.update(
                    {
                        "resolution": resolution,
                        "status": payload.get("status") if isinstance(payload, dict) else None,
                        "linter_errors": len(err_rules),
                        "linter_error_rules": err_rules,
                        "linter_warnings": len(warn_rules),
                        "yaml_grounding_issues": yaml_issues,
                        "file_bytes": sub_path.stat().st_size,
                    }
                )

                sub_datasets = {d["node_id"] for d in (payload.get("physical") or {}).get("datasets") or []}
                sub_edges = {_norm_edge(e) for e in (payload.get("physical") or {}).get("edges") or []}
                sub_cols = {
                    (d["node_id"], c["name"])
                    for d in (payload.get("physical") or {}).get("datasets") or []
                    for c in (d.get("columns") or [])
                }

                if pair["solvability"] == "Solvable":
                    req_ds = set(pair["required_datasets"])
                    req_edges = {_norm_gold_edge(e) for e in pair.get("required_edges") or []}
                    req_cols = {(nid, col) for nid, cols in (pair.get("required_columns") or {}).items() for col in cols}
                    ds_rec = len(req_ds & sub_datasets) / len(req_ds) if req_ds else 1.0
                    ds_prec = len(req_ds & sub_datasets) / len(sub_datasets) if sub_datasets else 0.0
                    edge_rec = len(req_edges & sub_edges) / len(req_edges) if req_edges else 1.0
                    col_rec = len(req_cols & sub_cols) / len(req_cols) if req_cols else 1.0
                    tr = payload.get("transformation") or {}
                    proof_kinds = sorted({jp.get("proof") for jp in (tr.get("join_proofs") or []) if jp.get("proof")})
                    entry.update(
                        {
                            "false_negative": resolution != "resolved",
                            "dataset_recall": round(ds_rec, 3),
                            "dataset_precision": round(ds_prec, 3),
                            "edge_recall": round(edge_rec, 3),
                            "column_recall": round(col_rec, 3),
                            "join_proof_kinds": proof_kinds,
                            "output_count": len(tr.get("outputs") or []),
                            "clean_pass": (
                                resolution == "resolved"
                                and len(err_rules) == 0
                                and len(yaml_issues) == 0
                                and ds_rec == 1.0
                                and edge_rec == 1.0
                            ),
                        }
                    )
                else:
                    is_fp = resolution == "resolved"
                    reasons_text = " ".join(payload.get("unresolved_reasons") or []).lower()
                    gaps_text = json.dumps(payload.get("gaps") or {}).lower()
                    combined = reasons_text + " " + gaps_text
                    kw_hits = [k for k in pair.get("diagnosis_keywords") or [] if k.lower() in combined]
                    target_ds = set(pair.get("target_datasets") or [])
                    target_ds_found = len(target_ds & sub_datasets) / len(target_ds) if target_ds else 1.0
                    # Check if FP used a hub trap identity
                    trap_ids = set(pair.get("trap_identities") or [])
                    used_edge_ids = {e.get("identity_id") for e in (payload.get("physical") or {}).get("edges") or []}
                    used_proof_ids = {
                        jp.get("identity_id")
                        for jp in ((payload.get("transformation") or {}).get("join_proofs") or [])
                        if jp.get("identity_id")
                    }
                    hit_hub_trap = bool(is_fp and (trap_ids & (used_edge_ids | used_proof_ids)))
                    diagnosed = (not is_fp) and (len(kw_hits) >= 2) and (target_ds_found >= 0.5 or pair["archetype"] == "missing_business_concept")
                    entry.update(
                        {
                            "false_positive": is_fp,
                            "hit_hub_trap": hit_hub_trap,
                            "root_cause_diagnosed": diagnosed,
                            "diagnosis_keyword_hits": kw_hits,
                            "target_dataset_coverage": round(target_ds_found, 3),
                            "unresolved_reason_count": len(payload.get("unresolved_reasons") or []),
                            "clean_pass": (not is_fp) and diagnosed and len(err_rules) == 0 and len(yaml_issues) == 0,
                        }
                    )

                results["arms"][arm].append(entry)

    for arm in ("control", "test"):
        rows = results["arms"][arm]
        solv = [r for r in rows if r["solvability"] == "Solvable"]
        insolv = [r for r in rows if r["solvability"] == "Insolvable"]
        results["summary"][arm] = {
            "total": len(rows),
            "submitted": sum(1 for r in rows if r["submitted"]),
            "solvable_count": len(solv),
            "solvable_fn": sum(1 for r in solv if r.get("false_negative", True)),
            "solvable_clean_pass": sum(1 for r in solv if r.get("clean_pass")),
            "avg_dataset_recall": round(sum(r.get("dataset_recall", 0) for r in solv) / max(len(solv), 1), 3),
            "avg_edge_recall": round(sum(r.get("edge_recall", 0) for r in solv) / max(len(solv), 1), 3),
            "avg_column_recall": round(sum(r.get("column_recall", 0) for r in solv) / max(len(solv), 1), 3),
            "insolvable_count": len(insolv),
            "insolvable_fp": sum(1 for r in insolv if r.get("false_positive", False)),
            "insolvable_diagnosed": sum(1 for r in insolv if r.get("root_cause_diagnosed")),
            "insolvable_clean_pass": sum(1 for r in insolv if r.get("clean_pass")),
            "total_linter_errors": sum(r.get("linter_errors", 0) for r in rows),
            "total_linter_warnings": sum(r.get("linter_warnings", 0) for r in rows),
            "total_yaml_grounding_issues": sum(len(r.get("yaml_grounding_issues") or []) for r in rows),
            "avg_file_bytes": round(sum(r.get("file_bytes", 0) for r in rows) / max(len(rows), 1), 1),
        }

    out_path = EXP_ROOT / "results/score_summary.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results["summary"], indent=2))
    print("\n--- TRACES ---")
    print(json.dumps(results["traces"], indent=2))
    return results


if __name__ == "__main__":
    score_all()
