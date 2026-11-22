# Connectivity reference answers: frappe-erp

32 items (16 from `questions.md`, 16 invented), 2,694 reference paths, 537 entity paths
collapsed as same-record restatements. Generated from the catalog YAML (`catalog_version` in `summary.json`); the catalog was not
changed for these items.

## Coverage

Items that declare a kind and observe it (`summary.json`). The minimum is 2 per kind where the
catalog has an example.

| Kind | Items | Minimum |
| --- | ---: | ---: |
| `one_step_link` | 8 | 2 |
| `two_step_junction_between_datasets` | 9 | 2 |
| `three_plus_steps` | 2 | 2 |
| `self_relationship` | 2 | 2 |
| `composite_containment` | 0 | none: the catalog has no composite entity definition |
| `many_many_link_dataset` | 2 | 2 |
| `one_to_one` | 2 | 2 |
| `role_columns` | 4 | 2 |
| `hub_only` | 2 | 2 |
| `same_record_restatement` | 3 | 2 |
| `stated_realised` | 3 | 2 |
| `stated_other_way` | 2 | 2 |
| `stated_differs` | 2 | 2 |
| `no_path` | 3 | 2 |
| `several_join_keys` | 2 | 2 |

`no_path` items use `max_steps: 1`: `user_identity` is on every dataset, so every pair has a path
within 2 steps.

## Set sizes

| Item | Pair | Bound | Paths | Restated |
| --- | --- | ---: | ---: | ---: |
| frappe-conn-28 | batch → item_group | 3 | 1,845 | 471 |
| frappe-conn-29 | invoice_discounting → customer | 3 | 339 | 31 |
| frappe-conn-25 | company → warehouse | 2 | 98 | 7 |
| frappe-conn-02 | sales_invoice → company | 2 | 71 | 1 |
| others | | 1–2 | 0–54 | 0–10 |

Most 2-step paths run through `user_identity` (`owner`, `modified_by`) or `company_identity`.
They exist under the rule; the large sets are stored in full.

## Catalog gaps

Found with `resources/connectivity/tools/scan_gaps.py --domain frappe-erp`. None was fixed: none can be
expressed in the current YAML schema with support from the source, or the gap is deliberate.

| Gap | Count | Example | Effect on the reference answers | Why not fixed |
| --- | ---: | --- | --- | --- |
| Polymorphic reference with no entity definition (`Dynamic Link`) | 69 columns | `accounts.payment_entry.party`, `accounts.payment_entry_reference.reference_name`, `accounts.gl_entry.voucher_no` | Question #3 joins on `party`; that join has no path. frappe-conn-04 and frappe-conn-06 hold the paths that do exist (through company, currency, project, ...). | A definition names one logical entity. `party` holds customer, supplier, employee or other names chosen by `party_type`, so a definition as `customer_identity` would claim non-customers as customers; `conforms: false` marks bad data, not a mixed population (graph-model 1.5, 1.13). A conditional definition (`party_type = 'Customer'`) is not expressible. |
| `grain: unknown` | 41 datasets | `accounts.sales_invoice`, `accounts.bank_transaction` | None on the reference: the existence rule uses entity definitions, not grain. A search that takes the record entity from the grain will miss these datasets. | Deliberate memory loss (`resources/test_yamls/frappe-erp/memory-loss.md`); the originals are in `forget-log.yaml`. Restoring them changes the benchmark condition. |
| Grain component with no logical entity | 40 datasets | `accounts.purchase_invoice` | As above. | Deliberate memory loss; `memory-loss.md` says it stays forgotten because it creates no relationship. |
| Copied master attributes on transactions | — | `sales_invoice.customer_group`, `attendance.department` | Gives 1-step paths with another meaning than the question's 2-step path (frappe-conn-01, frappe-conn-14). Both are in the complete set. | Not a gap: the columns exist and are references. |
