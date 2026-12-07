# Critic — Functional Product Requirements

## Actors

<a id="1.1"></a>

**1.1** Domain Authors define and certify external Gold question-answer sets in business terms.
Evaluators curate and freeze prepared YAML catalogs against those Gold sets, configure and run
controlled benchmark experiments, and inspect validation reports. Ontology graph service developers
use those reports to identify improvements and regressions in the service’s benefit to
question-answering agents. Answering agents discover relevant evidence through their assigned tools
and construct an AKG for each question.

## Capabilities

<a id="2.1"></a>

**2.1** Critic runs controlled experiments comparing incremental discovery through raw YAML search
and reading with incremental discovery through graph API tools backed by the same prepared YAML
snapshot. Both cells receive only the business-term questions—never Gold answers or false-positive
traps—and share the same answer requirements and agent configuration unless a factor is
deliberately varied. Experiments support repeated trials and additional cells for comparing service
builds, models, reasoning settings, or tool configurations. The graph-access cell uses the
service's bundled question-answering skill, including its answer validation. The raw-YAML cell uses
Critic-provided guidance for the same answer contract, with instruction-only validation and no
service tools. Cell-specific assembly guidance is identified as part of the experimental conditions.

<a id="2.2"></a>

**2.2** Critic quantitatively assesses answering-agent outputs against externally certified Gold
question-answer sets while capturing execution traces (tool and file discovery activity) and tokens
consumed throughout evidence discovery and answer construction. Validation evaluates answers by
separately tracking false negatives (failing to solve or omitting essential knowledge on certified
Solvable questions) and false positives (claiming a solution on certified Insolvable questions,
selecting spurious coincidence paths, or asserting unsupported claims), while recognizing certified
valid alternatives. Quality (false negatives, false positives, recall, precision, and
anti-falsification) and token cost remain separately visible when ranking answers and comparing
cells. Scoring definitions and token-accounting methods are recorded with results so comparisons
can be interpreted and reproduced.

<a id="2.3"></a>

**2.3** Critic renders saved benchmark results through a reusable template containing a text summary
and graph visualizations. Reports show experimental conditions, aggregate and per-question
differences in false-negative and false-positive rates, recall, precision, AKG quality, and token
consumption, variability across trials, and representative failures and limitations. Repeating an
experiment after a service change shows whether the graph’s marginal benefit has improved, remained
unchanged, or regressed.

<a id="2.4"></a>

**2.4** Critic maintains external Gold question-answer sets and deliberately prepared YAML schema
metadata organized by business domain. Starting from base catalog YAML, test catalog content is
curated against pre-defined Gold question sets under strict audit control: verified repairs are
applied to guarantee required metadata exists for Solvable questions, while controlled ablations
and targeted `unknown` injections are applied—preserving realistic distractors—to guarantee no
valid business solution exists for Insolvable questions. Pre-defined question sets and catalog
adjustments are screened against pretraining-memorization ceilings so controlled experiments retain
measurement sensitivity. Every catalog adjustment is recorded in an audit log and verified not to
break any certified Solvable Gold pair before the prepared YAML snapshot and Gold set are frozen.
Benchmark assets use qualified dataset names and column references, and each experiment identifies
its prepared YAML snapshot, audit log, Gold set, scoring definitions, agent configuration, and
service under assessment. Saved submissions, traces, and measurements support subsequent reporting
and re-scoring.

## Concepts

<a id="3.1"></a>

**3.1** An AKG is a task-specific selection of datasets and relationships from the knowledge in the
YAML evidence, preserving its meaning. Every value in an AKG can be inferred from that YAML, so an
answer built through graph API tools and one built from the YAML alone take the same form. An AKG may
contain multiple disconnected components. Separate candidate interpretations remain separate AKGs.
Critic follows the canonical AKG definition and public contract maintained by `data-ontology-graph`
with its bundled question-answering skill; Critic owns the external Gold question-answer sets,
raw-YAML cell guidance, and assessment criteria used to measure agent outputs.

<a id="3.2"></a>

**3.2** A Gold answer is an externally certified question-answer pair expressed in business terms,
with questions free of physical table and column hints, paired with certified catalog groundings
for deterministic evaluation. Gold truth is established from domain knowledge and independent
review rather than derived from the evaluated agent’s output, graph API responses, or mechanical
closure over raw YAML. Each Gold pair carries an explicit solvability certification against its
prepared YAML evidence set:

- **Solvable:** Certified answerable from the prepared YAML set, guaranteeing that all required
  knowledge metadata and at least one business-valid path exist as known knowledge in that YAML set.
  A Solvable question may have multiple certified valid business interpretations.
- **Insolvable:** Certified unanswerable from the prepared YAML set—whether due to an absent
  business concept or measure, the lack of any business-valid path, or a blocking certified
  `unknown` claim—so any claimed solution constitutes a falsified answer.

Ubiquitous scoping and audit entities (such as users, tenants, or companies) routinely create short
structural paths between unrelated entities; graph reachability alone never establishes business
solvability, and hub-mediated coincidence paths are recognized as false-positive traps rather than
valid answers.

<a id="3.3"></a>

**3.3** The graph service’s marginal benefit is the observed difference between graph-access and
raw-YAML cells in AKG quality and token consumption under comparable conditions. Greater similarity
to a Gold answer, lower false-negative and false-positive rates, fewer tokens, or a better
combination of these can demonstrate benefit. The measured benefit includes the effect of the
service's bundled skill and answer validation. A smaller AKG is useful when it remains sufficient;
size reduction alone does not establish correctness.

## Exclusions

<a id="4.1"></a>

**4.1** YAML collector performance and output quality are outside Critic’s measurement scope. Critic
evaluates the ontology graph service independently through its public interfaces and does not import
actor implementation code. Benchmark cases, Gold selections, and submissions remain independent of
actor-specific graph identifiers.
