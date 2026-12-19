# Stock transfers

## Supported workflow

A stock transfer moves one or more active catalogue products from a source warehouse to a different active warehouse within the same organisation. The source and destination may belong to different branches owned by that organisation.

The operation completes in one database transaction:

1. The API serialises retries with an organisation-scoped idempotency lock.
2. Product rows are locked in stable product-ID order.
3. Both warehouse rows are locked in stable warehouse-ID order.
4. The source quantity and weighted average inventory cost are read from the immutable inventory movement ledger.
5. The request is rejected if any source balance is below the requested quantity or the product has no usable cost basis.
6. Each transfer line is snapshotted in stock_transfer_items.
7. Two append-only inventory movements are posted per product: transfer_out at the source and transfer_in at the destination, using the same unit cost.
8. An audit event and outbox event are committed with the transfer.

A committed transfer cannot be edited or deleted. A future correction must be represented by a separate reversal workflow.

## Valuation and accounting

The destination receives the source warehouse's weighted average cost at transfer time. This preserves the cost carried by the transferred stock. Both quantity movements carry the same cost basis, so total organisation quantity and inventory value are unchanged by an internal transfer.

The current implementation is an internal movement within one organisation and therefore does not create a general-ledger journal entry. Inter-company transfers, branch-specific legal entities, freight/landed-cost allocation and in-transit shipment workflows are not represented.

## Concurrency and integrity

- Product locks are acquired before warehouse locks, consistent with inventory adjustments and purchase receipts.
- Warehouse locks are acquired by sorted ID to reduce deadlock risk when opposite-direction transfers are submitted concurrently.
- Each transfer request requires an Idempotency-Key; reusing a key for a different request returns a conflict.
- Source and destination warehouses must be active and different.
- Composite foreign keys enforce that each warehouse belongs to the branch and organisation recorded on the transfer.
- PostgreSQL RLS protects transfer headers and lines.
- Runtime role receives SELECT/INSERT only; immutable triggers additionally reject transfer mutations.
- Transfer ledger rows, both stock movements, audit and outbox events commit atomically.

## Current limits

Transfers complete immediately inside the organisation. Draft approvals, shipment dispatch/arrival, in-transit stock, transfer cancellation/reversal, serial/lot tracking and transfers between separate legal entities are not implemented.
