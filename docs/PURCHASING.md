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

## Supplier statements and settlement

The supplier statement endpoint totals received goods, allocated payments and the outstanding balance per receipt. The web workspace exposes the same information with payment history.

A payment can be allocated across one or more unpaid receipts for the same supplier and branch. The sum of all allocations must equal the payment amount, and no allocation may exceed a receipt's remaining balance. Receipt rows are locked while outstanding amounts are checked, so concurrent payments cannot over-allocate the same receipt. A transaction-scoped advisory lock makes retries idempotent.

Supported settlement methods:

- **Cash:** requires an open cash session in the same branch, checks available cash while holding the session lock, and records an immutable cash-out movement.
- **Bank transfer:** requires a manual transfer reference and records a bank settlement. It does not verify the transfer against a bank or payment provider.

The settlement journal is:

| Account | Debit | Credit |
|---|---:|---:|
| Accounts payable | Allocated payment amount | |
| Cash or bank | | Payment amount |

Only manager/owner roles and accountants can settle supplier balances. Cash settlement additionally requires the normal cash-session permission; an accountant without that permission can record bank transfers but cannot withdraw cash from a register.

Payment records and allocations are immutable. Corrections must be represented by a future reversal workflow, not by editing historic payments.

## Purchase cancellation and current limits

Draft or confirmed purchase orders may be cancelled before any goods have been received and before a receipt has been posted. Cancellation is serialized by locking the purchase order, checks received quantities and receipt history, and creates an audit/outbox event. Repeating cancellation for an already-cancelled order is safe.

A partially received or fully received order cannot be cancelled. Its correction requires a separate supplier-return or reversal workflow.

Supplier returns, customer returns, landed-cost allocation, automated bank verification, supplier-payment refunds and full statutory accounting reports are not implemented yet. The settlement journal reduces the payable balance, but does not represent bank confirmation or statutory approval.
