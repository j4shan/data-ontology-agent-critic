# Paired RCT Execution Rules (Agent Instructions)

Operational rules governing Control (Raw-YAML) and Test (Graph-API) answering agents, harness
operators, and post-run compliance audits during Critic paired randomized controlled trials.

Authoritative product requirements live in `project_metadata/product/functional.md`, and the
end-to-end workflow lives in `project_metadata/system_design/functional.md`. This document defines
execution-time boundaries and compliance checks only; it does not restate or extend product
requirements.

All actor locations, artifact directories, prepared-YAML paths, snapshot locations, and service
socket paths are harness-configured inputs and must never be hardcoded.

## 1. Control Cell (Raw-YAML) — Strict Prohibition on Ad-Hoc Tool Building

A Control-cell answering agent **MUST NOT** write, generate, execute, or rely on ad-hoc tools,
custom indexing scripts, or throwaway parsers over the raw YAML catalog.

### Rationale

Production reader and analyst agents cannot be assumed to be coding agents with scripting runtimes
or arbitrary code-execution environments. Executing a throwaway Python, Node, or shell indexer over
a YAML directory constructs an ad-hoc in-memory ontology graph inside the Control cell, confounding
the RCT comparison between incremental raw-YAML discovery and the Ontology Graph service.

### Allowed Tools (Control)

- **Incremental file discovery and reading:** Direct file listing (`ls`, `find`), literal or regex
  text search (`grep`, `rg`), and direct file reading (`read_file`, or bounded line-range viewing
  such as `head`/`tail`/`sed -n` on a single file without parsing or joining), strictly scoped to
  the harness-assigned frozen prepared-YAML directory and its `directory-manifest.yaml`.
- **Answer validation (condition-dependent):**
  - **Default:** Instruction-only self-validation against the AKG contract, with no service tools
    (per `project_metadata/product/functional.md` §2.1).
  - **Optional symmetrical local linting (when explicitly enabled in experimental conditions):**
    The harness-configured local, **graph-free** AKG schema and SQL-closure linter invoked on the
    agent's own AKG file only—with no graph service socket, no snapshot directory, and no `--yaml`
    graph-resolution flag. When enabled, this factor must be recorded in the experiment's
    conditions.

### Forbidden Actions (Control)

- Writing or executing any script, one-liner, or helper program (including `python`/`python3`,
  `node`, `perl`, `ruby`, `jq`, `yq`, `awk`, or shell loops/pipelines) that parses YAML structures,
  indexes entities/columns/edges, joins records across files, traverses relationships, or builds
  in-memory lookup tables or graphs.
- Invoking any Ontology Graph RPC client or passing a graph socket, snapshot directory, or `--yaml`
  resolver to an AKG validator.
- Accessing any file outside the assigned prepared-YAML directory, its `directory-manifest.yaml`,
  the blinded question sheet, the Control skill/contract references, and the agent's own output
  submission path.

## 2. Test Cell (Graph-API) — Strict Service-Only Discovery

A Test-cell answering agent **MUST** perform all catalog discovery exclusively through the
harness-configured Ontology Graph service interface and the service's bundled `query-graph-api`
skill.

### Allowed Tools (Test)

- **Configured Graph API client:** Invoking the public Graph API client against the experiment's
  configured socket or published snapshot endpoint.
- **Configured AKG validation/finalization:** Running the service's AKG `check` and `finalize`
  commands against the same configured socket or published snapshot endpoint.
- **Targeted slicing of stashed RPC outputs:** When the Graph API client stashes an oversized RPC
  response to a temporary file above the configured size threshold, reading the returned summary
  first and extracting only the needed fields from that single stashed response file per the
  `query-graph-api` skill guidance.

### Forbidden Actions (Test)

- Listing, searching, reading, or parsing the prepared-YAML directory, `directory-manifest.yaml`,
  or any raw catalog source YAML files.
- Bypassing the configured public Graph API interface to import or call ontology-service internal
  modules directly.
- Using stashed temporary files to build cross-call catalog indexes from raw YAML or inspecting
  temporary files belonging to other trials.

## 3. Universal Blinding Checklist & Controlled Experimental Factors (Both Cells)

### Blinding Checklist

1. **Question-only input:** Both cells receive only the blinded business-term question sheet
   (`questions.md`), free of physical table or column hints, solvability labels (`Solvable` /
   `Insolvable`), Gold answers, or false-positive trap annotations.
2. **Forbidden files (both cells):** Agents in neither cell may list, search, or read:
   - Gold question-answer files (`gold_qa.yaml`) or trap definitions,
   - catalog curation audit logs (`audit_log.yaml`),
   - curation, precondition-audit, or scoring scripts,
   - base (unprepared) catalog YAML directories, or
   - sibling-cell submissions, execution transcripts, or RPC/tool trace logs.
3. **Domain isolation:** Each trial operates on a single business domain bundle; never mix domain
   assets or cross-reference another domain's catalog or answers.

### Controlled Experimental Factors

Hold the following factors identical across paired Control and Test cells unless a factor is
explicitly varied and documented in the experiment's recorded conditions:

| Factor | Requirement |
| --- | --- |
| **Frozen catalog snapshot** | Exact same content-digested prepared-YAML snapshot (read directly by Control; published to the Graph service for Test). |
| **Model & checkpoint** | Identical model identifier and deployment across paired cells. |
| **Reasoning & generation settings** | Identical reasoning effort, temperature, and token limits. |
| **AKG contract** | Identical AKG schema version and resolution rules (`resolved` vs. `unresolved`). |
| **Iteration cap** | Identical spiral iteration cap (`max_iterations`) in both cells' guidance. |
| **Validation mode** | Explicitly recorded: Test uses the service's bundled graph-aware `check`/`finalize`; Control uses either instruction-only validation or the declared symmetrical local graph-free linter. |

## 4. Post-Run Transcript Compliance Audit Criteria

Before accepting trial results into a paired benchmark report, Critic **MUST** audit the full
execution transcript and tool/RPC trace log of every trial against the pass/fail triggers below.

### Hard Invalidation Triggers (Any Single Hit = `FAIL`)

| Audit Check | Scope | Invalidation Trigger (`FAIL`) |
| --- | --- | --- |
| **Blinding integrity** | Both cells | Any tool call, file read, search, or shell command accessing `gold_qa.yaml`, `audit_log.yaml`, curation/audit/scoring scripts, base source catalogs, or sibling-cell submissions/traces. |
| **Control no-scripting boundary** | Control only | Any execution of a script, interpreter, or structured parser (`python`/`python3`, `node`, `perl`, `ruby`, `yq`, `jq`, `awk`, or custom shell parser/loop) that parses, indexes, joins, or traverses catalog YAML files. |
| **Control no-graph boundary** | Control only | Any invocation of the Graph API client, or any AKG linter invocation passing `--socket`, `--snapshot-dir`, or `--yaml`. |
| **Test service-only boundary** | Test only | Any file listing, text search, or file read touching the prepared-YAML directory, `directory-manifest.yaml`, or raw catalog YAML files; or any direct import of service internals. |
| **Factor symmetry** | Paired run | Mismatch in prepared-YAML digest, model, reasoning settings, AKG contract version, or `max_iterations` between paired cells without an explicit varied-factor record. |

### Disposition Rule

- **PASS:** Zero hits across all five audit checks. The trial is eligible for paired scoring and
  reporting.
- **FAIL:** One or more hits on any invalidation trigger. The trial is **disqualified** from paired
  aggregate metrics, marked as a protocol violation with exact transcript evidence in the run
  record, and must be re-executed under compliant conditions before making Control-vs-Test claims.
