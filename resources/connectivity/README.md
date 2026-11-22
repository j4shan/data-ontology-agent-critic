# Connectivity reference answers

For each item, a pair of logical entities and a step bound, the reference answer is the
complete set of logical-entity paths that exist between them within the bound, with the
datasets and columns each step can join on and the claims that follow from the catalog. The
answers are generated mechanically from each domain's catalog YAML
(`resources/test_yamls/<domain>/yaml/`) and reviewed through the items that select them; no
graph artifact or graph service response is used (functional PRD 3.2).

## Layout

| Path | Content |
| --- | --- |
| `resources/connectivity/README.md` | This file: reference rules, bound, item fields, coverage kinds. |
| `resources/connectivity/tools/catalog_yaml.py` | Reads one domain's catalog YAML. |
| `resources/connectivity/tools/catalog.py` | Derives links, pivots and paths from the catalog. |
| `resources/connectivity/tools/generate.py` | Writes a domain's `reference/<item>.json` and `summary.json` from its `items.yaml`. |
| `resources/connectivity/tools/validate.py` | Checks every reference file against the catalog YAML, independently of the generator. |
| `resources/connectivity/tools/scan_gaps.py` | Lists catalog metadata gaps that limit what a reference can follow from. |
| `resources/test_yamls/<domain>/connectivity/items.yaml` | Authored items: endpoints, bound, origin, coverage kinds, paths a question needs. |
| `resources/test_yamls/<domain>/connectivity/reference/` | Generated complete sets, one JSON file per item. Do not edit. |
| `resources/test_yamls/<domain>/connectivity/summary.json` | Generated sizes, coverage kinds observed per item, and generator checks. |
| `resources/test_yamls/<domain>/connectivity/README.md` | The domain's coverage matrix, set sizes and catalog gaps. |

References use qualified dataset names (`node_id`) and physical columns.

## Regenerate and validate

After any catalog change, from the repository root:

```bash
uv run --no-project --with pyyaml python resources/connectivity/tools/generate.py --domain <domain>
uv run --no-project --with pyyaml python resources/connectivity/tools/validate.py --domain <domain>
```

Each reference file records the `catalog_version` (a digest of the domain's YAML files) it was
generated from; the validator fails when the YAML has changed since.

## Reference rules

These rules generate the reference answers (`tools/catalog.py`, `tools/generate.py`) and check
them (`tools/validate.py`). They are stated in terms of the catalog YAML: entity definitions
with `dataset_columns`, `unique`, `total` and `conforms`, and stated cross-entity relationships.

**Link.** Two logical entities A and B are linked when one dataset holds an entity definition of
A and an entity definition of B. A is linked to itself when one dataset holds two definitions of A.

**Pivot.** For a step from A to B, a pivot is an ordered pair of two different entity
definitions on one dataset, the bridge: `a` of A and `b` of B. It is recorded as
`[dataset, a columns, b columns, multiplicity, match existence]`.

- Multiplicity, read from A to B on the bridge's records: `a` and `b` both `unique: true` gives
  `1:1`; only `a` unique gives `many:1`; only `b` unique gives `1:many`; neither gives
  `many:many`; `unknown` on either gives `unknown`. A unique `a` means an instance of A is in at
  most one record, so it reaches at most one instance of B.
- Match existence, read from A to B: `always` when `b` is `total: true` and `conforms: true`,
  `optional` when `b` is `total: false`, otherwise `unknown`. This reading is a choice of these
  rules; the canonical graph model does not yet define claims for a step between two logical entities.

**Path.** A sequence of logical entities from source to target, consecutive entities linked,
with at most `max_steps` steps. No logical entity repeats. When source and target are one entity
(a self relationship), only those two ends coincide.

**Realisation and same-record junction.** A realisation picks one pivot per step. Two
consecutive pivots meet on the same record when the first pivot's `b` is the second pivot's `a`
(one definition, so one dataset and one record). Such a realisation restates, on the same records,
the shorter path that pivots from the first `a` to the second `b` directly; that shorter path is
itself in the complete set. A junction on another dataset, or on another definition of the same
entity on the same dataset, joins different records and is not a restatement.

**Existence.** A path exists when it has at least one realisation with no same-record junction.
A pivot is listed for a step when it belongs to at least one such realisation. An entity path
whose every realisation has a same-record junction is listed under `restated_entity_paths`; it
must not be returned.

**Stated relationship.** When a step's pair has a stated cross-entity relationship, the
reference records its multiplicity and match existence read in the direction of travel
(graph-model 3.14, 3.15) and its agreement with the pivots: `agrees` (some pivot has the stated
multiplicity), `runs_the_other_way` (none agrees; some pivot has the mirrored multiplicity) or
`differs`. `pivots_agreeing` and `pivots_other_way` count them.

**Junction claims.** Between consecutive pivots on different records, the junction is a
relationship between two definitions of the middle entity. Its multiplicity and match existence
follow from the two definitions as the canonical graph model defines a relationship between two
definitions of one logical entity. The reference does not list junctions; their number is the
product of the pivot counts, and they can be derived for any two pivots.

## Bound

`default_max_steps` is 2 in both domains. In `frappe-erp` every pair of logical entities is
at most 2 steps apart through `user_identity` (on all 653 datasets), and with 3 steps the
complete set for one pair reaches 300 to 1,900 paths. Every path a question in either
`questions.md` needs has at most 2 steps. Items that test longer paths set `max_steps: 3`, and
`no_path` items in `frappe-erp` set `max_steps: 1` because no pair there lacks a path within 2.
The complete set is stored in full for every item, including the large ones.

## Item fields

| Field | Meaning |
| --- | --- |
| `source`, `target` | Logical entity IDs; equal for a self relationship. |
| `max_steps` | The bound; `default_max_steps` when absent. |
| `origin` | `questions.md #n`, or `invented` when absent. |
| `kinds` | Coverage kinds the item was chosen for. The generator checks that each one is observed. |
| `question_needs` | Paths a natural reading of the question needs. The generator checks that each one is in the complete set. |
| `several_join_keys` | Logical entities the question joins on together. Each `[source, key, target]` path is in the complete set; the question needs all of them together. |
| `note` | Why the item was chosen. |

`hub_entities` in `items.yaml` names widely shared logical entities. It is used only to tag
`hub_only` items and to keep hub paths from tagging other kinds; it never filters a reference.

## Coverage kinds

A kind is observed on an item when a path in its complete set shows it. Except for `hub_only`,
`no_path` and `several_join_keys`, only paths with no hub entity between source and target are
considered, so the hubs do not tag every item.

| Kind | Observed when |
| --- | --- |
| `one_step_link` | A 1-step path between different logical entities. |
| `two_step_junction_between_datasets` | A 2-step path with a realisation whose two steps are on different datasets, joined by a relationship between two definitions of the middle entity. |
| `three_plus_steps` | A path of 3 or more steps. |
| `self_relationship` | Source equals target and a 1-step path exists (two definitions of the entity on one dataset). |
| `composite_containment` | A pivot whose definition columns contain the other definition's columns, such as `invoice_item` (`invoice_id`, `invoice_item_seq_id`) and `invoice` (`invoice_id`). |
| `many_many_link_dataset` | A pivot with `many:many` multiplicity (neither definition unique on the bridge). |
| `one_to_one` | A pivot with `1:1` multiplicity. |
| `role_columns` | A step with several pivots on one bridge dataset (several definitions of one entity there). |
| `hub_only` | Paths exist and every one has a hub entity between source and target. |
| `same_record_restatement` | An entity path, or a step pivot, exists only in realisations that restate a shorter path on the same records, so it is collapsed. |
| `stated_realised` | A step's stated cross-entity relationship has a pivot with the stated multiplicity. |
| `stated_other_way` | A step's stated cross-entity relationship has a pivot with the mirrored multiplicity (the reference column runs the other way). |
| `stated_differs` | A step's stated multiplicity matches no pivot, mirrored or not, such as a stated `many:many` whose bridges derive `1:many`. |
| `no_path` | The complete set is empty. |
| `several_join_keys` | Every `several_join_keys` entity has its `[source, key, target]` path in the complete set. |
