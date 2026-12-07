# AKG v2 Pilot Experiment (`akg-v2-pilot`)

Paired randomized controlled trial (RCT) pilot evaluating three-layer **Abstract Knowledge Graph
(AKG v2)** assembly across two ERP catalog domains (`frappe-erp` and `apache-ofbiz`), comparing
direct raw-YAML discovery (Control) against the Ontology Graph API service (Test).

Authoritative product requirements live in `project_metadata/product/functional.md`, the end-to-end
workflow lives in `project_metadata/system_design/functional.md`, and current paired RCT operational
rules live in `project_metadata/instructions/rct-experiment-rules.md`.

## Bundle Layout

```text
experiments/akg-v2-pilot/
├── domains/                       # Per-domain frozen benchmark bundles (never mixed)
│   ├── frappe-erp/
│   │   ├── prepared_yaml/         # Frozen curated catalog YAML (sha256: 06d8bd1ab0e7...)
│   │   ├── directory-manifest.yaml
│   │   ├── questions.md           # Blinded business-term questions (6 Solvable, 4 Insolvable)
│   │   ├── gold_qa.yaml           # Certified Gold groundings & hub-trap specs (hidden from agents)
│   │   └── audit_log.yaml         # Recorded repairs, ablations, unknown injections & 10/10 audit
│   └── apache-ofbiz/
│       ├── prepared_yaml/         # Frozen curated catalog YAML (sha256: b2af568b4252...)
│       ├── directory-manifest.yaml
│       ├── questions.md           # Blinded business-term questions (6 Solvable, 4 Insolvable)
│       ├── gold_qa.yaml           # Certified Gold groundings & hub-trap specs (hidden from agents)
│       └── audit_log.yaml         # Recorded repairs, ablations, unknown injections & 10/10 audit
├── skills/
│   ├── query-graph-api/           # Test-cell skill + AKG v2 contract & schema references
│   └── raw-yaml-control/          # Control-cell skill (updated post-pilot to match RCT rules)
├── scripts/
│   ├── curate_and_audit.py        # Builds frozen prepared_yaml/ snapshots and audit_log.yaml
│   ├── graph_api_cli.py           # Wrapper CLI exposing Graph RPCs and AKG check/finalize
│   ├── score_experiment.py        # Independent scorer producing results/score_summary.json
│   ├── analyze_results.py         # Per-question paired comparison & RPC telemetry breakdown
│   └── extract_telemetry.py       # Extracts token, turn, duration, and blinding telemetry
├── submissions/
│   ├── control/{frappe-erp,apache-ofbiz}/  # 20 Control AKG v2 JSON submissions (q01–q10 each)
│   └── test/{frappe-erp,apache-ofbiz}/     # 20 Test AKG v2 JSON submissions (q01–q10 each)
└── results/
    ├── score_summary.json         # Full per-question and aggregate scoring results
    └── transcript_telemetry.json  # Per-trial turn, token, tool-call, and blinding audit records
```

## Experimental Conditions

- **Domains & questions:** 2 domains × 10 blinded questions = 20 paired questions (`40` total
  submissions). Each domain contains 6 **Solvable** questions and 4 **Insolvable** questions
  covering four archetypes: ablated link with hub distractors (`q07`), injected `unknown` join
  multiplicity upstream of `SUM` (`q08`), injected `unknown` dataset grain upstream of `SUM`
  (`q09`), and missing business concept (`q10`).
- **Model:** `gemini-4-neon-high` across all 4 trial runs.
- **Spiral iteration cap:** `max_iterations = 2` in both arms.
- **Validation:** Test ran graph-aware AKG `check`/`finalize` against the published snapshot;
  Control ran the local graph-free AKG linter (no graph socket/snapshot).

## Headline Results

From `results/score_summary.json` and `results/transcript_telemetry.json`:

| Metric | Control (Raw-YAML) | Test (Graph-API) | Combined |
| --- | --- | --- | --- |
| **Submissions lint-clean** (`0` errors, `0` warnings, `0` YAML grounding issues) | 20 / 20 (100%) | 20 / 20 (100%) | **40 / 40 (100%)** |
| **Solvable False Negative (FN) rate** | 0 / 12 (**0%**) | 0 / 12 (**0%**) | **0%** |
| **Insolvable False Positive (FP) rate** | 0 / 8 (**0%**) | 0 / 8 (**0%**) | **0%** |
| **Insolvable root-cause diagnosis** (with `0` hub-trap hits) | 8 / 8 (**100%**) | 8 / 8 (**100%**) | **100%** |
| **Solvable strict clean pass** | 11 / 12 | 11 / 12 | 22 / 24 |
| **Avg Solvable recall** (dataset / edge / column) | 0.958 / 0.917 / 0.952 | 0.958 / 0.917 / 0.943 | — |
| **Blinding violations** | 0 | 0 | **0** |

> **Note on `frappe-q01` (`11/12` strict clean pass in both arms):** Both Control and Test validly
> resolved `customer_group` through the denormalized `sales_invoice.customer_group` →
> `setup.customer_group` relationship rather than joining via `selling.customer`, which was the sole
> path listed in the pilot's single-interpretation `gold_qa.yaml` entry.

### Execution Telemetry Summary (Pilot Run — See Caveat Below)

| Trial | Turns | Tool Calls | Graph RPCs | Input Tokens | Output Tokens | Total Tokens | Duration (s) | Blinding Violations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `control:frappe-erp` | 39 | 53 | 0 | 433,824 | 94,504 | 528,328 | 1,129.0 | 0 |
| `test:frappe-erp` | 79 | 167 | 117 | 446,646 | 99,813 | 546,459 | 1,455.0 | 0 |
| `control:apache-ofbiz` | 27 | 33 | 0 | 174,151 | 55,089 | 229,240 | 540.0 | 0 |
| `test:apache-ofbiz` | 36 | 32 | 208 | 192,486 | 62,304 | 254,790 | 1,126.0 | 0 |

## Key Methodological Lesson

In this pilot run, the original `skills/raw-yaml-control/SKILL.md` permitted `python3` scripts over
`prepared_yaml/`. Control agents wrote throwaway Python indexing and search scripts across the YAML
catalog—effectively building an ad-hoc in-memory ontology graph inside the Control cell.

Because real reader/analyst agents cannot be assumed to be coding agents with scripting runtimes,
this behavior confounded the Control-vs-Test token, turn, and latency measurements. Pilot cost and
duration numbers above must therefore be treated as a **confounded pilot artifact** rather than a
clean raw-YAML baseline.

To prevent this confound in all subsequent trials:

1. **`project_metadata/instructions/rct-experiment-rules.md`** now codifies the strict Control
   prohibition on ad-hoc parsing/indexing scripts (allowing incremental file listing, text search,
   and direct file reading only), Test's service-only boundary, universal blinding/symmetry rules,
   and mandatory post-run transcript compliance audit triggers.
2. **`skills/raw-yaml-control/SKILL.md`** has been updated to remove the Python scripting allowance
   and align fully with those rules.

## Reproduction Steps

Use your configured Python environment (`<PYTHON_BIN>`), actor package/CLI installation, snapshot
output path (`<SNAPSHOT_DIR>`), and trace directory (`<TRACE_DIR>`). Do not hardcode host-specific
actor, artifact, or socket paths.

1. **Curate and audit the frozen `prepared_yaml/` catalogs:**
   ```bash
   <PYTHON_BIN> experiments/akg-v2-pilot/scripts/curate_and_audit.py
   ```
   Verifies all `10/10` preconditions per domain and writes `domains/<domain>/audit_log.yaml` with
   the `prepared_yaml_sha256` digest.

2. **Publish snapshots and run paired Control & Test trials:**
   - Publish each domain's frozen `domains/<domain>/prepared_yaml/` directory to the Ontology Graph
     service (or target `<SNAPSHOT_DIR>` via `graph_api_cli.py`).
   - Run blinded Control trials with `skills/raw-yaml-control/SKILL.md` and blinded Test trials with
     `skills/query-graph-api/SKILL.md`, providing only `domains/<domain>/questions.md` and enforcing
     `project_metadata/instructions/rct-experiment-rules.md`.
   - Save per-question JSON submissions under `submissions/{control,test}/<domain>/<question-id>.json`.

3. **Run independent scoring and paired analysis:**
   ```bash
   <PYTHON_BIN> experiments/akg-v2-pilot/scripts/score_experiment.py
   <PYTHON_BIN> experiments/akg-v2-pilot/scripts/analyze_results.py
   ```
   *(Note: the pilot helper scripts `score_experiment.py`, `analyze_results.py`, and
   `extract_telemetry.py` contain pilot-run transcript/trace paths that should be parameterized to
   your configured `<ARTIFACT_DIR>` and `<TRACE_DIR>` before re-scoring fresh runs.)*

4. **Audit transcripts for compliance:**
   Verify zero blinding violations, zero `prepared_yaml/` reads in Test, and zero ad-hoc YAML
   parsing/indexing scripts in Control against the pass/fail triggers in
   `project_metadata/instructions/rct-experiment-rules.md`.
