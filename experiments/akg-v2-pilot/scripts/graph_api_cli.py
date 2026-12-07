"""Sandbox-safe CLI wrapper over published GraphReadService + JsonRpcDispatcher (identical RPC contract)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from data_ontology_graph.akg.check import check_document, has_errors, load_payload, write_payload
from data_ontology_graph.akg.resolve import ServiceSource, dispatcher_call, resolve_document
from data_ontology_graph.rpc.protocol import JsonRpcDispatcher
from data_ontology_graph.rpc.server import load_service

STASH_DIR = Path("/tmp/akg-v2-exp/stashed")


def _load_dispatcher(snapshot_dir: Path) -> JsonRpcDispatcher:
    return JsonRpcDispatcher(load_service(snapshot_dir))


def _append_trace(trace_path: Path | None, entry: dict) -> None:
    if trace_path is None:
        return
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    with trace_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def cmd_rpc(args: argparse.Namespace) -> int:
    method = args.method if args.method.startswith("graph.") else f"graph.{args.method}"
    params = json.loads(args.params) if args.params else {}
    t0 = time.monotonic()
    disp = _load_dispatcher(Path(args.snapshot_dir))
    resp = disp.dispatch({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    dt_ms = round((time.monotonic() - t0) * 1000, 1)
    raw = json.dumps(resp, ensure_ascii=False)
    _append_trace(
        Path(args.trace) if args.trace else None,
        {
            "ts": time.time(),
            "kind": "rpc",
            "method": method,
            "params": params,
            "bytes": len(raw.encode("utf-8")),
            "ok": "error" not in resp,
            "ms": dt_ms,
        },
    )
    if "error" in resp:
        print(raw)
        return 1
    result_raw = json.dumps(resp["result"], ensure_ascii=False)
    if not args.inline and len(result_raw.encode("utf-8")) > args.stash_threshold:
        STASH_DIR.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256(result_raw.encode("utf-8")).hexdigest()[:12]
        out = STASH_DIR / f"{method.replace('.', '_')}_{h}.json"
        out.write_text(result_raw, encoding="utf-8")
        res = resp["result"]
        summary = {}
        if isinstance(res, dict):
            for k in ("view", "total", "count", "fan_out_count", "truncated", "next_cursor", "filter_report", "relaxations"):
                if k in res:
                    summary[k] = res[k]
        print(
            json.dumps(
                {
                    "stashed": True,
                    "path": str(out),
                    "bytes": len(result_raw.encode("utf-8")),
                    "method": method,
                    "summary": summary,
                },
                indent=2,
            )
        )
        return 0
    print(result_raw)
    return 0


def cmd_akg(args: argparse.Namespace) -> int:
    path = Path(args.file)
    payload, findings = load_payload(path)
    if not findings:
        findings = check_document(payload, final=args.finalize)
        if not has_errors(findings) and args.snapshot_dir:
            disp = _load_dispatcher(Path(args.snapshot_dir))
            findings.extend(resolve_document(payload, ServiceSource(dispatcher_call(disp))))
    for f in findings:
        print(f"{f.severity:<7} {f.location} [{f.rule}] {f.message}")
    errs = sum(1 for f in findings if f.severity == "error")
    warns = sum(1 for f in findings if f.severity == "warning")
    _append_trace(
        Path(args.trace) if args.trace else None,
        {
            "ts": time.time(),
            "kind": "akg_check",
            "file": str(path),
            "finalize": args.finalize,
            "resolved_against_graph": bool(args.snapshot_dir),
            "errors": errs,
            "warnings": warns,
        },
    )
    print(f"{path}: {errs} error(s), {warns} warning(s)")
    if errs:
        return 1
    if args.finalize:
        payload["status"] = "final"
        write_payload(path, payload)
        print(f"{path}: final")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Experiment Graph API & AKG v2 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rpc = sub.add_parser("rpc")
    p_rpc.add_argument("--snapshot-dir", required=True)
    p_rpc.add_argument("--trace", default=None)
    p_rpc.add_argument("--inline", action="store_true")
    p_rpc.add_argument("--stash-threshold", type=int, default=16384)
    p_rpc.add_argument("method")
    p_rpc.add_argument("params", nargs="?", default="{}")

    p_akg = sub.add_parser("akg")
    p_akg.add_argument("file")
    p_akg.add_argument("--snapshot-dir", default=None, help="If provided, resolve against published graph snapshot")
    p_akg.add_argument("--finalize", action="store_true")
    p_akg.add_argument("--trace", default=None)

    args = parser.parse_args()
    return cmd_rpc(args) if args.cmd == "rpc" else cmd_akg(args)


if __name__ == "__main__":
    raise SystemExit(main())
