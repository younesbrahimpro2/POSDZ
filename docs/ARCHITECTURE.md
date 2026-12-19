# POSDZ architecture

## Decision
Start with a modular monolith. Split deployables only when measured scale, independent release cadence or fault isolation justifies it.

## Components
- Admin Web: organisation, catalogue, purchasing, inventory, accounting and reports.
- POS Web: touch-first checkout surface sharing domain rules and typed API contracts.
- POS Desktop: later Tauri shell around POS Web; no duplicated sale logic.
- Local Store Node: FastAPI API, PostgreSQL and sync worker per store.
- Cloud Control Plane: organisation coordination, reporting, device registry, sync endpoints and backup coordination.

## Data ownership
Each store-local DB owns its local sales, cash sessions and inventory movements. Cloud coordinates and aggregates, but never silently overwrites local financial history. A payment terminal/provider is authoritative for its payment result. Posted journals are immutable; corrections are reversals.

## Synchronisation
Use transactional outbox + idempotent inbox:
1. Business transaction and outbox event commit in one local DB transaction.
2. Worker reads pending events in bounded batches.
3. Cloud persists each immutable event ID once and acknowledges a durable checkpoint.
4. Local node marks delivery only after acknowledgement.
5. Retries use exponential backoff with jitter.
6. Conflicts are explicit; never last-write-wins for sales, payments, stock movements or posted journals.

Events include ProductCreated, ProductPriceChanged, SaleCompleted, SaleReturned, PaymentRecorded, StockMovementCreated, PurchaseReceived, JournalEntryPosted and CashSessionClosed.

## Tenant boundary and transaction boundary
Cloud tenant records carry organisation_id and are protected by membership-aware API checks and PostgreSQL RLS. API sets tenant context only after server-side membership validation. A finalised sale atomically writes sale header/lines, payments, stock movements, journal and outbox event; any required failure rolls the whole transaction back.

## Runtime
Next.js/React, FastAPI modular monolith, PostgreSQL, async worker, Docker Compose locally and a separately documented production cloud topology.
