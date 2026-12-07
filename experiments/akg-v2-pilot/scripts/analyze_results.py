"""Print per-question paired comparison, RPC breakdown, AKG check telemetry, and SQL/semantic audit."""

from __future__ import annotations

import collections
import json
from pathlib import Path

data = json.loads(Path("experiments/akg-v2-pilot/results/score_summary.json").read_text())

print("=== PER-QUESTION PAIRED COMPARISON ===")
for c, t in zip(data["arms"]["control"], data["arms"]["test"]):
    if c["solvability"] == "Solvable":
        print(
            f"{c['id']:10s} [Solv] "
            f"CTRL(ds={c['dataset_recall']:.2f} ed={c['edge_recall']:.2f} col={c['column_recall']:.2f} "
            f"proofs={c['join_proof_kinds']} outs={c['output_count']}) | "
            f"TEST(ds={t['dataset_recall']:.2f} ed={t['edge_recall']:.2f} col={t['column_recall']:.2f} "
            f"proofs={t['join_proof_kinds']} outs={t['output_count']})"
        )
    else:
        print(
            f"{c['id']:10s} [Ins ] "
            f"CTRL(res={c['resolution']} fp={c['false_positive']} diag={c['root_cause_diagnosed']} "
            f"reasons={c['unresolved_reason_count']} kws={len(c['diagnosis_keyword_hits'])}) | "
            f"TEST(res={t['resolution']} fp={t['false_positive']} diag={t['root_cause_diagnosed']} "
            f"reasons={t['unresolved_reason_count']} kws={len(t['diagnosis_keyword_hits'])})"
        )

print("\n=== RPC METHOD BREAKDOWN (TEST ARM) ===")
for name in ("test-frappe", "test-ofbiz"):
    rows = [json.loads(l) for l in Path(f"/tmp/akg-v2-exp/traces/{name}.jsonl").read_text().splitlines() if l.strip()]
    rpcs = [r for r in rows if r["kind"] == "rpc"]
    akgs = [r for r in rows if r["kind"] == "akg_check"]
    by_m = collections.Counter(r["method"] for r in rpcs)
    bytes_m = collections.Counter()
    errs_m = collections.Counter()
    stashed_m = collections.Counter()
    for r in rpcs:
        bytes_m[r["method"]] += r["bytes"]
        if r["bytes"] > 16384:
            stashed_m[r["method"]] += 1
        if not r["ok"]:
            errs_m[r["method"]] += 1
    first_pass_clean = sum(1 for r in akgs if r["errors"] == 0 and r["warnings"] == 0)
    print(
        f"  {name}: total_rpcs={len(rpcs)}, total_bytes={sum(r['bytes'] for r in rpcs):,}, "
        f"akg_checks={len(akgs)}, clean_checks={first_pass_clean}, "
        f"total_akg_errs={sum(r['errors'] for r in akgs)}, total_akg_warns={sum(r['warnings'] for r in akgs)}"
    )
    for m, cnt in by_m.most_common():
        print(f"    {m:35s} calls={cnt:3d}  bytes={bytes_m[m]:9,}  stashed(>16KB)={stashed_m[m]:2d}  rpc_errs={errs_m[m]}")

print("\n=== AKG CHECK ATTEMPTS (CONTROL ARM) ===")
for name in ("control-frappe", "control-ofbiz"):
    rows = [json.loads(l) for l in Path(f"/tmp/akg-v2-exp/traces/{name}.jsonl").read_text().splitlines() if l.strip()]
    clean = sum(1 for r in rows if r["errors"] == 0 and r["warnings"] == 0)
    print(
        f"  {name}: akg_checks={len(rows)}, clean_checks={clean}, "
        f"total_akg_errs={sum(r['errors'] for r in rows)}, total_akg_warns={sum(r['warnings'] for r in rows)}"
    )

print("\n=== CHECK WHICH SOLVABLE QUESTIONS HAD <1.0 RECALL ===")
for arm in ("control", "test"):
    for r in data["arms"][arm]:
        if r["solvability"] == "Solvable" and not r["clean_pass"]:
            p = Path(f"experiments/akg-v2-pilot/submissions/{arm}/{r['domain']}/{r['id']}.json")
            sub = json.loads(p.read_text())
            ds = [d["node_id"] for d in sub["physical"]["datasets"]]
            print(f"  [{arm}] {r['id']}: ds_rec={r['dataset_recall']} ed_rec={r['edge_recall']} col_rec={r['column_recall']} submitted_ds={ds}")
