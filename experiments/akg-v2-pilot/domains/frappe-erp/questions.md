# Business Analyst Questions — ERP Operations (Frappe ERP)

Answer each question below as a three-layer AKG v2 JSON document saved to your assigned output directory (`frappe-q01.json` through `frappe-q10.json`).

Note: Some questions may or may not be validly answerable from the catalog evidence. Do not fabricate links, guess missing metrics, or sum across joins with unknown multiplicity or unknown dataset grain—an evidence-backed `"resolution": "unresolved"` is a high-quality answer whenever catalog evidence cannot support a valid solution.

1. **`frappe-q01`**: Which customer groups and companies have the largest overdue unpaid receivables on sales invoices, and what share of each group's total billed invoice amount remains unpaid?
2. **`frappe-q02`**: Which suppliers currently carry unpaid purchase invoices past their due date, and which of those suppliers are currently placed on payment hold?
3. **`frappe-q03`**: Which cost centers and accounts have actual general ledger net spend exceeding their annual budget limit during each budget's fiscal period, and which of those overspent budgets are configured only to warn or ignore rather than stop?
4. **`frappe-q04`**: For expense accounts and cost centers, how do total debits and credits from cancelled general ledger entries compare against non-cancelled general ledger entries, ranked by cancelled volume?
5. **`frappe-q05`**: Which stocked item batches have already expired while still holding positive quantity on hand, and which item groups hold the largest total expired batch quantity?
6. **`frappe-q06`**: Which departments have departed employees who still recorded attendance or leave applications on or after their relieving date?
7. **`frappe-q07`**: Which active projects have the most overdue open tasks and the highest total actual task hours logged against them?
8. **`frappe-q08`**: Across active manufacturing work orders grouped by their assigned bill of material, what is the total planned production quantity and total material transferred for manufacturing?
9. **`frappe-q09`**: Which warehouses and item groups carry the highest total reserved inventory value across warehouse stock bins?
10. **`frappe-q10`**: Which customer groups and sales territories have the lowest Net Promoter Score (NPS) and highest predicted 90-day customer churn probability among active customers?
