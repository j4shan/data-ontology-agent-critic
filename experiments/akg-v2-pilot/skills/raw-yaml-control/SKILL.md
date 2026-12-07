---
name: raw-yaml-akg-v2
description: Discover entities, datasets, grains, and relationships incrementally from raw catalog YAML files (no graph service tools and no ad-hoc parsing/indexing scripts) and express the analytical solution as a three-layer Abstract Knowledge Graph (AKG v2).
---

# Raw-YAML Discovery & Three-Layer AKG v2 Assembly

Use this guidance to answer business questions directly from a harness-assigned prepared catalog
YAML directory (`00_logical_identities.yaml`, `00_entity_relationships.yaml`, and module `*.yaml`
dataset files) without using any ontology graph service tools, and express each answer as a
**three-layer Abstract Knowledge Graph (AKG v2)**.

This skill obeys `project_metadata/instructions/rct-experiment-rules.md`.

## Allowed Tools & Experimental Boundary

- **Allowed discovery tools (incremental reading and text search only):**
  - Direct file listing (`ls`, `find`), literal/regex text search (`grep`, `rg`), and direct file
    reading (`read_file`, or bounded single-file line-range reads) strictly scoped to the assigned
    prepared-YAML directory and its `directory-manifest.yaml`.
- **Allowed local validation (when enabled by the harness):**
  - Run the harness-configured local, **graph-free** AKG v2 schema and SQL-closure linter on your
    authored JSON file:
    ```bash
    <akg-linter-cmd> check <file.json>
    ```
    For example, when `data-ontology-graph-akg` is provided on `PATH` by the experiment
    environment:
    ```bash
    data-ontology-graph-akg check <file.json>
    ```
- **Strictly forbidden:**
  - **No ad-hoc scripts or parsers:** Do **NOT** write or run `python`/`python3`, `node`, `jq`,
    `yq`, `awk`, or shell scripts/pipelines to parse YAML, build indexes, join across files, or
    traverse entity/dataset relationships. Treat the catalog strictly through incremental text
    search and file reading.
  - **No graph service tools or graph-aware linting:** Do **NOT** invoke `data-ontology-graph-client`
    or pass `--socket`, `--snapshot-dir`, or `--yaml` to the AKG linter.
  - **No blinding violations:** Do **NOT** list, search, or read `gold_qa.yaml`, `audit_log.yaml`,
    curation/scoring scripts, base catalog files, or sibling-cell submissions.

## Three-Layer Iterative Spiral Workflow (`max_iterations = 2`)

Follow the two-phase spiral (**up to 2 iterations**):

### Pass 1: Evidence Discovery (Layers 1 & 2 — Raw YAML Grounding)

1. **Discover logical entities and stated relationships:**
   - Search `00_logical_identities.yaml` and `00_entity_relationships.yaml` for the question's
     business concepts.
   - **Graph-free `stated.id` slug convention:** Raw `00_entity_relationships.yaml` entries do not
     carry graph-service `X<n>` identifiers. When populating `logical.links[].stated` in graph-free
     mode (with `graph.snapshot` omitted), assign a crisp local slug for `stated.id` (e.g., `"s1"`,
     `"s2"`, or `"rel_invoice_supplier"`) rather than fabricating a snapshot-local `X<n>` ID. Copy
     `descriptions`, `multiplicity`, `match_existence`, and `reverse_match_existence` faithfully in
     the link's direction of travel.
2. **Locate datasets, mandatory `grain`, columns, and entity definitions:**
   - Use `directory-manifest.yaml` and text search across module `*.yaml` files to locate candidate
     datasets, then read their verbatim `node_id`, `qualified_name`, `accessor`, **`grain`**
     (verbatim `{description, components}` object or explicit `"unknown"`), `columns` (including
     `value_description`), and `entity_definitions` (`identity_id`, `dataset_columns`, `unique`,
     `total`, `conforms`, `entity_universe`).
3. **Derive concrete directed edges (`physical.edges[]`):**
   - Two entity definitions sharing the same `identity_id` across datasets form a directed edge.
     Derive directional `multiplicity` (`1:1`, `1:many`, `many:1`, `many:many`, or `unknown`) and
     `match_existence` (`always`, `optional`, or `unknown`) strictly from each endpoint's `unique`,
     `total`, `conforms`, and `entity_universe` flags in the YAML.
   - Specifically: if either endpoint has `unique: unknown`, any multiplicity depending on that
     side's uniqueness is `"unknown"`.
   - **Graph-free `edge_id` convention:** Assign crisp local `edge_id` slugs (e.g., `"e1"`, `"e2"`)
     and omit `from_definition_id`, `to_definition_id`, and `graph.snapshot` (since no graph
     service is running).
   - **Never treat ubiquitous scoping/audit hubs (`user`, `company`, `tenant`, `department`,
     `party`, `status`) alone as a valid business path between unrelated entities.**
4. **Pass-1 Short-Circuit to `unresolved`:**
   - Record catalog gaps in `gaps` using the contract's `kind` values:
     - **Blocking gaps** (force `"resolution": "unresolved"`):
       - `missing_concept` — a requested business concept, entity, or measure does not exist in
         the catalog.
       - `missing_link` — no business-valid path connects required entities (only ubiquitous hub
         coincidence paths remain).
       - `polymorphic_link` — a polymorphic link lacks catalog discriminator support.
       - `metadata_unknown` — a required join has `multiplicity: "unknown"` (or
         `reverse_multiplicity: "unknown"`), or a joined dataset has `grain: "unknown"` upstream of
         additive aggregation (`SUM`, `COUNT`, `AVG`).
     - **Non-blocking gaps** (may coexist with `"resolution": "resolved"` when isolated via `:param`
       in `param_bindings`, unless valid query formulation is impossible): `domain_unknown`,
       `ambiguous_requirement`.
   - If Pass 1 confirms any **blocking catalog gap**, **stop immediately**: emit Layers 1 & 2 with
     verified partial evidence and `gaps`, set `"resolution": "unresolved"`, provide one or more
     clear `"unresolved_reasons"`, and **omit `transformation`** (skip Pass 2). An evidence-backed
     `"unresolved"` is a high-quality answer.

### Pass 2: Transformation Synthesis (Layer 3 — Closed Over Layers 1 & 2)

Using **only** the datasets, columns, grains, entity definitions, and edges already established in
Layers 1 & 2:

5. **Draft `transformation` (`sql`, `join_proofs`, `param_bindings`, `cte_grains`, `outputs`):**
   - Write dialect-neutral ANSI SQL using `WITH` CTEs referencing Layer-2 datasets by short table
     name.
   - Attach one closed `join_proofs` entry (`direct_edge`, `conformed_identity`,
     `polymorphic_guard`, or `domain_range`) to **every** non-`CROSS` `JOIN`. Never invent an
     unbacked equality join.
   - Pre-aggregate independent facts to their conformed grain before drill-across joins to avoid
     chasm traps.
   - Use `:param` bind placeholders for unknown domain literals and declare each in
     `param_bindings` linked to a `domain_unknown` `gap_id`.
   - Declare explicit `cte_grains` on grain-establishing/changing CTEs and list all required output
     grains in `outputs[]`.
6. **Spiral Refinement (at most 1 backtrack → `max_iterations = 2`):**
   - If Pass 2 spots a missing column or lookup table, return to Pass 1 to search and read the YAML:
     enrich Layers 1 & 2 if present, or record a blocking `gap` (e.g., `missing_concept`,
     `missing_link`, `metadata_unknown`), omit `transformation`, and emit `"resolution":
     "unresolved"` if absent or blocking `unknown`.
   - Prune unused columns from `physical.datasets[].columns` on `"resolved"` AKGs.

## Local Linting & Schema Reference

When local graph-free linting is enabled by the harness, validate every AKG JSON file with the
configured linter command (checking JSON schema, `sqlglot` table/column closure, `join_proofs`,
`param_bindings`, and `unknown` grain/multiplicity safety gates; keep `"status": "draft"` and omit
`graph.snapshot`):

```bash
<akg-linter-cmd> check <file.json>
```

Read `../query-graph-api/references/akg-format.md` and
`../query-graph-api/references/akg.schema.json` for the complete AKG v2 schema contract.
