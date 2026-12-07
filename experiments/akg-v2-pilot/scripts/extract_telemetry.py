"""Extract exact token, turn, duration, and blinding telemetry from subagent transcripts."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

SUBS = [
    ("control", "frappe-erp", "52fd0c97-1ff8-4a6a-a82b-f844176b03ed"),
    ("test", "frappe-erp", "bdfd8f4c-1898-47a9-b1f8-7a2fa19c9cdd"),
    ("control", "apache-ofbiz", "e88a4428-626b-4533-a320-cd7701eef9db"),
    ("test", "apache-ofbiz", "fe1d696a-c328-4920-9809-91af9654976d"),
]


def main() -> None:
    out = {}
    for arm, dom, cid in SUBS:
        p = Path(f"/Users/michaelsj/.gemini/antigravity/brain/{cid}/.system_generated/logs/transcript.jsonl")
        lines = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        in_tok = sum(int(r.get("input_tokens") or 0) for r in lines)
        out_tok = sum(int(r.get("output_tokens") or 0) for r in lines)
        cache_tok = sum(int(r.get("cache_read_tokens") or 0) for r in lines)
        llm_steps = sum(1 for r in lines if r.get("input_tokens") or r.get("output_tokens"))
        ts = [r["created_at"] for r in lines if r.get("created_at")]
        dur_s = (
            round(
                (
                    datetime.fromisoformat(ts[-1].replace("Z", "+00:00"))
                    - datetime.fromisoformat(ts[0].replace("Z", "+00:00"))
                ).total_seconds(),
                1,
            )
            if len(ts) >= 2
            else None
        )
        tools: dict[str, int] = {}
        violations: list[str] = []
        for r in lines:
            for tc in r.get("tool_calls") or []:
                nm = tc.get("name") or "unknown"
                tools[nm] = tools.get(nm, 0) + 1
                arg_txt = json.dumps(tc.get("arguments") or tc.get("args") or {})
                for forb in ("gold_qa.yaml", "audit_log.yaml", "curate_and_audit.py", "resources/test_yamls"):
                    if forb in arg_txt:
                        violations.append(f"{nm}:{forb}")
                if arm == "test" and "prepared_yaml" in arg_txt:
                    violations.append(f"{nm}:prepared_yaml")
                if arm == "control" and ("graph_api_cli.py rpc" in arg_txt or "--snapshot-dir" in arg_txt):
                    violations.append(f"{nm}:graph_rpc")
        rec = {
            "arm": arm,
            "domain": dom,
            "model": next((r.get("model") for r in lines if r.get("model")), None),
            "llm_turns": llm_steps,
            "duration_sec": dur_s,
            "input_tokens": in_tok,
            "cache_read_tokens": cache_tok,
            "uncached_input_tokens": in_tok - cache_tok,
            "output_tokens": out_tok,
            "total_tokens": in_tok + out_tok,
            "tool_calls": tools,
            "total_tool_calls": sum(tools.values()),
            "blinding_violations": sorted(set(violations)),
        }
        out[f"{arm}:{dom}"] = rec
        viol = rec["blinding_violations"]
        print(
            f"{arm:7s} | {dom:12s} | turns={llm_steps:3d} dur={dur_s:6.1f}s | "
            f"in={in_tok:10,} (cache={cache_tok:10,}, uncached={in_tok-cache_tok:8,}) "
            f"out={out_tok:7,} | tools={sum(tools.values()):3d} {tools} | viol={viol}"
        )

    Path("experiments/akg-v2-pilot/results/transcript_telemetry.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
