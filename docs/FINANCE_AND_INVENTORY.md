# Inventory and accounting invariants

## Inventory ledger
Stock on hand is the sum of immutable movements by organisation, warehouse and product. A cached balance is only a projection.
Movement types: purchase receipt (+), sale (-), customer return (+ after acceptance), supplier return (-), paired transfer out/in, damage/loss (-), approved count adjustment (+/-).
Each movement carries product, warehouse, quantity, unit cost where applicable, source document, actor, device, timestamp, reason, idempotency reference and resulting balance snapshot. Never update/delete posted movements. The balance view is derived by summing the movement ledger; the stored resulting balance is a historical snapshot used for audit and investigation, not the master balance.

The first inventory adjustment flow locks the product row, validates the resulting balance against the organisation's negative-stock policy (disabled by default), and commits the movement with its audit and outbox events in one transaction. Idempotency prevents duplicate adjustments on retries. Purchases, transfers and sale-linked stock movements remain later vertical slices.

## Sales
A finalised sale retains product name, SKU, unit, price, discount and tax snapshots. Later price changes must not rewrite old receipts. Returns are linked compensating documents, not silent edits.

## Accounting
Double-entry journals. Each posted entry has at least two lines and debit total equals credit total. Use NUMERIC and retain currency. Tax rules are configurable, effective-dated and snapshotted on source documents.
SCF is the principal full-accounting profile; support other lawful profiles where relevant. Qualified Algerian accountant review is required for mappings, tax, opening balances, depreciation, closing and statutory reports.

## Posting
Draft -> validated -> posted. Posted header and lines are immutable. Corrections create a reversal and replacement linked to the original.

## Required tests
Balanced journals, cross-tenant rejection, duplicate source prevention, concurrent stock issue behaviour and transaction rollback across sale/stock/payment/journal/outbox.
