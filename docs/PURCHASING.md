# Supplier purchasing and receipt workflow

## Supported workflow

1. Create a supplier with an organisation-unique supplier code.
2. Create a purchase order for a branch with one or more active catalogue products.
3. Keep the order as a draft while checking quantities, unit costs and tax amounts.
4. Confirm the purchase order before goods can be received.
5. Receive all or part of each remaining line into an active warehouse belonging to the same branch.
6. Each receipt posts immutable receipt snapshots, stock ledger movements, a balanced journal and audit/outbox events in one database transaction.

Purchase orders and receipts use DZD. Quantities are sent as decimal strings with up to three decimal places; unit cost supports four decimal places and monetary amounts are rounded to two places. The server rejects binary floating-point request values.

## Accounting setup

Configure the supplier accounts in Accounting → Account mapping:

- Accounts payable: a liability account credited when goods are received.
- Input tax: an asset account debited when a receipt carries a deductible input-tax amount.
- Inventory: the existing inventory asset account, debited for the net goods value.

For a taxable receipt, the posting is:

| Account | Debit | Credit |
|---|---:|---:|
| Inventory | Net goods value | |
| Input tax | Deductible tax | |
| Accounts payable | | Supplier invoice total |

A receipt cannot post without an open accounting period and a valid active/postable account mapping. The organisation's accountant must validate the chart and tax treatment; the software does not certify tax or statutory compliance.

Tax amounts are entered per purchase line from the supplier's document. The system allocates a line's tax proportionally across partial receipts and assigns any remaining rounding amount to the final quantity received.

## Integrity and retry behaviour

- Idempotency-Key is required for creating purchase orders and receipts.
- A canonical request fingerprint rejects reuse of the same key for a different payload.
- A transaction-scoped advisory lock serialises concurrent retries for the same organisation/key.
- Receipts and receipt lines are immutable; corrections must be represented by future reversal/return workflows.
- Inventory movements are append-only and reference the receipt.
- Receipt, purchase, item, warehouse, branch, product and journal relationships are constrained by tenant-scoped foreign keys.
- PostgreSQL row-level security protects suppliers, purchases and receipt records. Runtime credentials do not own tables and cannot bypass RLS.
- Journal posting, received quantities, stock movements, audit and outbox records commit atomically.

## Current limits

Supplier payments, settlement/reconciliation, purchase-order cancellation, returns to suppliers, landed-cost allocation, stock transfers and a dedicated vendor statement are not implemented yet. A purchase receipt records goods received and the payable balance; it does not settle the supplier invoice.
