# Critic — Functional System Design

## 1. End-to-End Test Preparation and Validation Workflow

Deliver Critic's benchmark lifecycle as a three-stage vertical workflow driven by external Gold
question-answer sets—from preparing controlled YAML test catalogs to executing paired RCT
experiments and validating agent answers for false negatives and false positives.

### Structure

![End-to-End Test Preparation and Validation Workflow](./workflow-component-diagram.svg)

The workflow enforces three strict architectural boundaries:

- **Prepare Test (Gold-Driven Catalog Curation):** `Domain Author` certifies business-term Gold
  Q&A pairs, and `Catalog Curator & Auditor` adjusts `Base Catalog YAML` to satisfy Solvable and
  Insolvable preconditions, freezing `Prepared YAML + Audit Log` and `Certified Gold Q&A + Traps`.
- **Execute Test (Paired RCT Harness):** Both cells consume the exact same frozen `Prepared YAML`
  snapshot (`Test Cell: Graph-API Agent` via `Ontology Graph Service (SUT)`; `Control Cell:
  Raw-YAML Agent` via direct file reads) and receive only the pure business-term questions—never
  Gold answers or traps.
- **Validate Test (Independent Critic):** `Independent Critic` scores recorded AKGs, traces, and
  token usage strictly against `Certified Gold Q&A + Traps`—with no runtime dependency on
  `Ontology Graph Service` as an oracle—and feeds `Paired Benchmark Report`.

### Data

Each frozen domain benchmark bundle pairs two versioned artifact groups, joined downstream by
execution records:

- **Prepared YAML + Audit Log:** Content-digested catalog YAML adjusted to satisfy all Gold
  preconditions, paired with an audited record of every verified repair (supporting Solvable
  recall) and every controlled ablation or targeted `unknown` injection (supporting Insolvable
  precision and anti-falsification).
- **Certified Gold Q&A + Traps:** Business-term questions (free of physical table or column hints),
  certified solvability class (`Solvable` or `Insolvable`), certified business interpretations,
  catalog groundings, and cataloged ubiquitous-entity false-positive traps.
- **Trial records and reports:** Per-trial AKG submissions, tool/file execution traces, token
  consumption, experimental conditions, and paired FN/FP, recall, precision, and cost comparisons.

### Flows

1. **Prepare Test:**
   - `Domain Author` authors and certifies business-term questions spanning Solvable and Insolvable
     cases, screened against pretraining memorization ceilings.
   - `Catalog Curator & Auditor` adjusts `Base Catalog YAML`: applying verified repairs where a
     Solvable question lacks authentic metadata, and controlled ablations or `unknown`
     injections—keeping realistic distractors intact—to construct Insolvable test cases.
   - `Catalog Curator & Auditor` audits preconditions across the full Gold set (confirming every
     Solvable pair has all required metadata and a valid business path, every Insolvable pair has
     no valid business solution with remaining hub-mediated coincidence paths logged as traps, and
     no adjustment breaks another Solvable pair), then freezes `Prepared YAML + Audit Log` and
     `Certified Gold Q&A + Traps`.
2. **Execute Test (Paired RCT Harness):**
   - Publish `Prepared YAML` to `Ontology Graph Service (SUT)` for the Test Cell and expose the
     same frozen `Prepared YAML` files to the Control Cell.
   - Dispatch only the business-term questions across repeated trials to `Graph-API Agent` and
     `Raw-YAML Agent`, capturing each cell's AKG submission, tool/file trace, and token usage.
3. **Validate Test:**
   - `Independent Critic` scores submissions against `Certified Gold Q&A + Traps`, measuring false
     negatives and recall on Solvable questions, false positives and anti-falsification on
     Insolvable questions and coincidence traps, and element-level precision/recall alongside token
     cost.
   - `Paired Benchmark Report` renders comparative results across cells and service builds from
     saved trial records and bundle provenance.
