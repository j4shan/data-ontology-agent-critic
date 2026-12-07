# Business Analyst Questions — ERP Operations (Apache OFBiz)

Answer each question below as a three-layer AKG v2 JSON document saved to your assigned output directory (`ofbiz-q01.json` through `ofbiz-q10.json`).

Note: Some questions may or may not be validly answerable from the catalog evidence. Do not fabricate links, guess missing metrics, or sum across joins with unknown multiplicity or unknown dataset grain—an evidence-backed `"resolution": "unresolved"` is a high-quality answer whenever catalog evidence cannot support a valid solution.

1. **`ofbiz-q01`**: Which customer order lines have inventory reservation shortfalls where requested stock is unavailable, and at which fulfillment facilities are those ship groups assigned?
2. **`ofbiz-q02`**: For each stocked inventory item record, where does the current on-hand quantity disagree with the cumulative sum of its inventory detail adjustments?
3. **`ofbiz-q03`**: Which payments have not been fully applied to invoices, comparing each payment's face amount against the total amount applied across its payment applications?
4. **`ofbiz-q04`**: Which unposted accounting transactions reference either an invoice or a shipment, and across those unposted transactions, which general ledger accounts are out of balance between total debits and total credits?
5. **`ofbiz-q05`**: Which manufacturing production runs produced fewer units than planned, and which of those short runs also lack a finished-good output specification?
6. **`ofbiz-q06`**: Which outbound shipments have missed their estimated ship date, and which of their shipment line items either have no warehouse issuance recorded or have total issued quantity below the planned shipment item quantity?
7. **`ofbiz-q07`**: Which customer requests have been converted into sales quote line items, and what is the total quoted value per customer request?
8. **`ofbiz-q08`**: For each sales invoice that is past due and unpaid, what is the total open invoice line value broken down by invoice and invoice item type?
9. **`ofbiz-q09`**: Which destination facilities and return reasons have the largest total returned merchandise value across customer return items?
10. **`ofbiz-q10`**: Which warehouse facilities have the highest carbon footprint per shipped unit and the highest cold-chain temperature excursion count across outbound shipments?
