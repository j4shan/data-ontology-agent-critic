# Connectivity reference answers: frappe-erp

42 items (25 from `questions.md`, 17 invented), 2,910 reference paths (`inferred`), 556 entity paths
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
| `participants` | 10 | 2 |
| `participants_none` | 1 | 1 |
| `participant_hub_only` | 1 | 1 |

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

## Participant items and edge sets

12 participant items. Every item has `union`, `stated` and `inferred` references; every stated pair is inferred (550 stated of 5656 inferred pairs), so `union` and `inferred` differ only where a stated step avoids a restatement.

Connected: max edges / min edges / subgraphs (T = truncated at 5,000). Legs: per participant. Union: fewest distinct edges over one leg per participant.

| Item | Participants | Set | Connected | Legs | Union | Empty |
| --- | --- | --- | --- | --- | ---: | --- |
| frappe-conn-08 | account, cost_center | union | 4 / 3 / 764 | 49, 49 | 3 |  |
| frappe-conn-08 | account, cost_center | stated | 4 / 3 / 13 | 0, 0 | – | legs |
| frappe-conn-08 | account, cost_center | inferred | 4 / 3 / 764 | 49, 49 | 3 |  |
| frappe-conn-11 | item, warehouse | union | 4 / 3 / 625 | 36, 36 | 3 |  |
| frappe-conn-11 | item, warehouse | stated | 4 / 3 / 132 | 1, 1 | 4 |  |
| frappe-conn-11 | item, warehouse | inferred | 4 / 3 / 625 | 36, 36 | 3 |  |
| frappe-conn-33 | customer | union | 3 / 2 / 401 | 4301 | 2 |  |
| frappe-conn-33 | customer | stated | 6 / None / 0 | 0 | – | connected, legs |
| frappe-conn-33 | customer | inferred | 3 / 2 / 401 | 4301 | 2 |  |
| frappe-conn-34 | customer, company | union | 4 / 3 / 4,034 | 4301, 4995 | 3 |  |
| frappe-conn-34 | customer, company | stated | 6 / None / 0 | 0, 0 | – | connected, legs |
| frappe-conn-34 | customer, company | inferred | 4 / 3 / 4,034 | 4301, 4995 | 3 |  |
| frappe-conn-35 | cost_center | union | 3 / 2 / 322 | 1137 | 2 |  |
| frappe-conn-35 | cost_center | stated | 3 / 2 / 13 | 6 | 3 |  |
| frappe-conn-35 | cost_center | inferred | 3 / 2 / 322 | 1137 | 2 |  |
| frappe-conn-36 | item, warehouse | union | 4 / 3 / 1,552 | 641, 609 | 3 |  |
| frappe-conn-36 | item, warehouse | stated | 6 / None / 0 | 0, 0 | – | connected, legs |
| frappe-conn-36 | item, warehouse | inferred | 4 / 3 / 1,552 | 641, 609 | 3 |  |
| frappe-conn-37 | item, company | union | 4 / 3 / 3,195 | 3102, 2250 | 3 |  |
| frappe-conn-37 | item, company | stated | 5 / 4 / 164 | 0, 0 | – | legs |
| frappe-conn-37 | item, company | inferred | 4 / 3 / 3,195 | 3102, 2250 | 3 |  |
| frappe-conn-38 | employee, department | union | 4 / 3 / 1,167 | 93, 83 | 3 |  |
| frappe-conn-38 | employee, department | stated | 5 / 4 / 3 | 0, 0 | – | legs |
| frappe-conn-38 | employee, department | inferred | 4 / 3 / 1,167 | 93, 83 | 3 |  |
| frappe-conn-39 | employee, company, designation | union | 5 / 4 / 18,137 T | 1165, 1237, 322 | 5 |  |
| frappe-conn-39 | employee, company, designation | stated | 6 / None / 0 | 0, 0, 0 | – | connected, legs |
| frappe-conn-39 | employee, company, designation | inferred | 5 / 4 / 18,137 T | 1165, 1237, 322 | 5 |  |
| frappe-conn-40 | sales_invoice | union | 2 / None / 0 | 0 | – | connected, legs |
| frappe-conn-40 | sales_invoice | stated | 2 / None / 0 | 0 | – | connected, legs |
| frappe-conn-40 | sales_invoice | inferred | 2 / None / 0 | 0 | – | connected, legs |
| frappe-conn-41 | gratuity_applicable_component | union | 4 / 3 / 755 | 1 | 3 |  |
| frappe-conn-41 | gratuity_applicable_component | stated | 6 / None / 0 | 0 | – | connected, legs |
| frappe-conn-41 | gratuity_applicable_component | inferred | 4 / 3 / 755 | 1 | 3 |  |
| frappe-conn-42 | item | union | 3 / 2 / 449 | 5550 | 2 |  |
| frappe-conn-42 | item | stated | 6 / None / 0 | 0 | – | connected, legs |
| frappe-conn-42 | item | inferred | 3 / 2 / 449 | 5550 | 2 |  |

Expected none: frappe-conn-40. Participant reachable only through a hub: frappe-conn-41.

## Catalog gaps

Found with `resources/connectivity/tools/scan_gaps.py --domain frappe-erp`. None was fixed: none can be
expressed in the current YAML schema with support from the source, or the gap is deliberate.

| Gap | Count | Example | Effect on the reference answers | Why not fixed |
| --- | ---: | --- | --- | --- |
| Polymorphic reference with no entity definition (`Dynamic Link`) | 69 columns | `accounts.payment_entry.party`, `accounts.payment_entry_reference.reference_name`, `accounts.gl_entry.voucher_no` | Question #3 joins on `party`; that join has no path. frappe-conn-04 and frappe-conn-06 hold the paths that do exist (through company, currency, project, ...). | A definition names one logical entity. `party` holds customer, supplier, employee or other names chosen by `party_type`, so a definition as `customer_identity` would claim non-customers as customers; `conforms: false` marks bad data, not a mixed population (graph-model 1.5, 1.13). A conditional definition (`party_type = 'Customer'`) is not expressible. |
| `grain: unknown` | 41 datasets | `accounts.sales_invoice`, `accounts.bank_transaction` | None on the reference: the existence rule uses entity definitions, not grain. A search that takes the record entity from the grain will miss these datasets. | Deliberate memory loss (`resources/test_yamls/frappe-erp/memory-loss.md`); the originals are in `forget-log.yaml`. Restoring them changes the benchmark condition. |
| Grain component with no logical entity | 40 datasets | `accounts.purchase_invoice` | As above. | Deliberate memory loss; `memory-loss.md` says it stays forgotten because it creates no relationship. |
| Copied master attributes on transactions | — | `sales_invoice.customer_group`, `attendance.department` | Gives 1-step paths with another meaning than the question's 2-step path (frappe-conn-01, frappe-conn-14). Both are in the complete set. | Not a gap: the columns exist and are references. |
