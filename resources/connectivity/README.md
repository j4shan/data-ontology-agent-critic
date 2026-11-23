# Connectivity reference answers

For each item, a pair of logical entities and a step bound, the reference answer is the
complete set of logical-entity paths, over three edge sets (`union`, `stated`, `inferred`), that exist between them within the bound, with the
datasets and columns each step can join on and the claims that follow from the catalog. Items with participants also hold the minimal connected
subgraphs and the legs through each participant. The
answers are generated mechanically from each domain's catalog YAML
(`resources/test_yamls/<domain>/yaml/`) and reviewed through the items that select them; no
graph artifact or graph service response is used (functional PRD 3.2).

## Layout

| Path | Content |
| --- | --- |
| `resources/connectivity/README.md` | This file: reference rules, bound, item fields, coverage kinds. |
| `resources/connectivity/tools/catalog_yaml.py` | Reads one domain's catalog YAML. |
| `resources/connectivity/tools/catalog.py` | Derives links, pivots and paths from the catalog. |
| `resources/connectivity/tools/edgesets.py` | Edge kinds, edge sets, paths per edge set, and the participant readings. |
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

## Edges, edge kinds and edge sets

An edge is an unordered pair of logical entities. It has kind `inferred` when the two entities
are linked (one dataset holds an entity definition of each; the link rule above), and kind
`stated` when `00_entity_relationships.yaml` states a cross-entity relationship for the pair. An
edge may have both kinds. In both domains every stated pair is also inferred (frappe-erp: 550
stated of 5,656 inferred pairs; apache-ofbiz: 790 of 3,902); `summary.json` `edge_kinds` records
the check, and `validate.py` prints it.

Each reference is computed over three edge sets: `union` (stated and inferred edges), `stated`
and `inferred`. The `inferred` paths are the top-level `paths`.

- **Paths in an edge set.** The path rule above over the set's edges. A step realises through a
  pivot (inferred edge) or through the stated relationship (stated edge). A stated step never
  meets a neighbouring step on one record, so in `union` a path is collapsed as a restatement only
  when it has no realisation without a same-record junction counting stated steps; `stated` paths
  are never collapsed. Because stated pairs are all inferred, `union` and `inferred` have the same
  edges and differ only where a stated step avoids a restatement.
- **Edge record.** Every edge in a reference records `pair` (read in the direction of travel for
  path edges; sorted for the `edges` index of the participant readings), `kinds`, and `stated`:
  the stated `multiplicity`, `match_existence` and `descriptions` read from `pair[0]` to `pair[1]`,
  or null.

## Participant readings

For an item with `participants`, the terminals are the source, the target and every participant.
Self pairs are ignored. Two readings are computed per edge set:

- **`connected`.** Every subgraph whose edges form a tree containing all terminals, whose leaves
  are all terminals (no non-terminal leaf), with at most `max_edges` edges. `min_edges` is the
  fewest edges such a tree has (the minimum Steiner size). `max_edges` is the item's, or
  `min_edges + 1` capped at 6; with no tree within 6 edges it is 6. The complete set is stored in
  the order (edge count, sorted edge list); when it has more than 5,000 subgraphs, `count` gives
  the size, the first 5,000 are stored and `truncated` is true.
- **`legs`.** For each participant P, every simple path source → ... → P → ... → target with no
  repeated entity, where the source → P half does not contain the target, the P → target half
  does not contain the source, and each half has at most `max_steps` steps. Legs are sorted by
  step count, then entity IDs. `min_union_edges` is the fewest distinct edges in a union of one
  leg per participant, with one such union in `min_union_example`; `min_union_exact` is false
  when the search ran out of its 10-second budget before reaching its lower bound (the larger of
  `min_edges` and the shortest leg of each participant). None did.
- **Expected none.** When a participant has no leg, every participant's leg list is empty and
  `empty_reason.legs` names the participants without a leg. When no tree exists within
  `max_edges`, the subgraph list is empty and `empty_reason.connected` names the terminals not
  within `max_edges` steps of the source and the participants with no tree even alone.
- `participants_only_through_hubs` lists participants whose every leg has a hub entity that is
  not a terminal. It never filters a reference.

The readings use the edges alone: pivots and the same-record restatement rule apply to paths only.

## File format

`reference/<item>.json` keeps the top-level fields of the `inferred` path reference (`paths` with
`steps` into `links`, the pivots, `restated_entity_paths`, ...) and adds `participants` (a list,
empty for path items) and `edge_sets`:

```text
edge_sets: {union|stated|inferred: {
  path_count, restated_entity_paths: [[entity, ...]],
  paths: [{entities: [...], edges: [{pair: [a, b], kinds: [...], stated: {...}|null}]}],
  # participant items only:
  connected: {max_edges, min_edges, count, truncated, subgraphs: [{edges: [[a, b], ...]}]},
  legs: {<participant>: [{entities: [...]}]}, leg_counts: {<participant>: n},
  participants_only_through_hubs: [...],
  min_union_edges, min_union_exact, min_union_example: [[a, b], ...],
  empty_reason: {connected: str|null, legs: str|null},
  edges: [{pair: [a, b], kinds, stated}]   # every edge used by a stored subgraph or leg
}}
```

Pivots for every inferred edge an edge set uses (in its paths, legs and subgraphs) are in the
top-level `links`.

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
| `participants` | Logical entities that must be in the connecting subgraph (1 to 3). Adds the `connected` and `legs` readings to every edge set. |
| `max_edges` | Bound of the `connected` reading; when absent, the minimum tree size + 1, at most 6. |
| `note` | Why the item was chosen. |

`hub_entities` in `items.yaml` names widely shared logical entities. It is used only to tag
`hub_only` items and to keep hub paths from tagging other kinds; it never filters a reference.

## Coverage kinds

A kind is observed on an item when a path in its complete set shows it. Kinds are observed on the
`inferred` edge set. Except for `hub_only`, `no_path` and the participant kinds, only paths with no hub entity between source and target are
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
| `participants` | Both participant readings are non-empty. |
| `participants_none` | A participant reading is empty within the bounds (expected none). |
| `participant_hub_only` | A participant has legs and every leg has a hub entity that is not a terminal. |
| `large_answer_set` | The `union` path set, or a `union` leg set of one participant, has 1,000 or more members. Tests response size and continuation, not search. |
