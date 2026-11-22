# Connectivity reference answers: apache-ofbiz

37 items (18 from `questions.md`, 19 invented), 1,853 reference paths, 727 entity paths
collapsed as same-record restatements. Generated from the catalog YAML (`catalog_version` in `summary.json`) after the catalog fix
below.

## Coverage

Items that declare a kind and observe it (`summary.json`). The minimum is 2 per kind.

| Kind | Items | Minimum |
| --- | ---: | ---: |
| `one_step_link` | 15 | 2 |
| `two_step_junction_between_datasets` | 10 | 2 |
| `three_plus_steps` | 2 | 2 |
| `self_relationship` | 2 | 2 |
| `composite_containment` | 6 | 2 |
| `many_many_link_dataset` | 2 | 2 |
| `one_to_one` | 2 | 2 |
| `role_columns` | 7 | 2 |
| `hub_only` | 2 | 2 |
| `same_record_restatement` | 2 | 2 |
| `stated_realised` | 2 | 2 |
| `stated_other_way` | 2 | 2 |
| `stated_differs` | 2 | 2 |
| `no_path` | 3 | 2 |
| `several_join_keys` | 2 | 2 |

`stated_other_way` has only 2 examples in the catalog (`gl_journal`–`party`,
`party`–`payment_method`); both are used.

## Set sizes

| Item | Pair | Bound | Paths | Restated |
| --- | --- | ---: | ---: | ---: |
| ofbiz-conn-31 | order_item → facility | 3 | 967 | 377 |
| ofbiz-conn-32 | invoice → payment | 3 | 513 | 261 |
| ofbiz-conn-11 | work_effort → product | 2 | 44 | 8 |
| ofbiz-conn-27 | party → payment_method | 2 | 36 | 2 |
| others | | 1–3 | 0–28 | 0–23 |

## Catalog fix

**MRP run.** Question #9 joins `manufacturing.mrp_run_log` to `manufacturing.mrp_event` on
`mrp_id`, but no logical entity named the MRP run: `mrp_id` was only a column of `mrp_event`'s
4-column definition and had no definition on `mrp_run_log`. The only paths ran through
`facility`. Added the logical entity `mrp_identity` and two entity definitions:

| Dataset | Columns | `entity_universe` | `unique` | `total` | `conforms` |
| --- | --- | --- | --- | --- | --- |
| `manufacturing.mrp_event` | `mrp_id` | `unknown` | `false` | `true` (primary-key column) | `unknown` |
| `manufacturing.mrp_run_log` | `mrp_id` | `unknown` | `unknown` | `unknown` | `unknown` |

The entity model states no relation on `mrp_id`, so every claim it does not settle is `unknown`;
the step multiplicity from `mrp_run_log` to `mrp` is therefore `unknown`. ofbiz-conn-12 now finds
`mrp_run_log → mrp → mrp_event`. Files: `resources/test_yamls/apache-ofbiz/yaml/00_logical_identities.yaml`,
`yaml/manufacturing.yaml`, and the counts and a note in `README.md`.

## Open catalog gaps

Found with `resources/connectivity/tools/scan_gaps.py --domain apache-ofbiz`.

| Gap | Count | Example | Effect on the reference answers | Why not fixed |
| --- | ---: | --- | --- | --- |
| `*_id` column with no entity definition | 201 columns | `accounting.acctg_trans_entry.product_id` (listed in question #7), `accounting.fin_account.status_id`, `accounting.credit_card_type_gl_account.gl_account_id` | A step that would pivot on the column is missing from every reference. | Many are foreign keys in the OFBiz entity model, but the source checkout is not available here to confirm each relation, and some are not references (`external_account_id`, `their_*`). Needs a pass against the entity model at the catalog's commit. |
| One column set defined as several logical entities | 64 | `shipment.shipment.party_id_to` as `party`, `party_group` and `person`; `payment_method_id` as `payment_method` and `credit_card` | Several pivots on one column: role ties (ofbiz-conn-23). Correct under the rule. | Source-faithful: OFBiz relates the column to each subtype entity. Whether subtypes stay separate logical entities is a modelling decision. |
| `grain: unknown` | 67 datasets | `order.order_item_ship_group`, `accounting.fixed_asset` | None on the reference (the rule uses definitions, not grain). | Deliberate memory loss (`resources/test_yamls/apache-ofbiz/memory-loss.md`); originals in `forget-log.yaml`. |
| Grain component with no logical entity | 37 datasets | `order.order_header` | As above. | Deliberate memory loss. |
| Order line on inventory detail | 1 | `product.inventory_item_detail` has `order_id` and `order_item_seq_id` but no `order_item_identity` definition | No `inventory_item_detail` path through `order_item`. | Not confirmed against the entity model. |
