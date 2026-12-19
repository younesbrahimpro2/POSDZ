# Domain model overview

## Organisation and access
Organization -> Branch -> Warehouse / Cash Register / Device.
User -> Membership -> Organization. A user may belong to multiple organisations. Membership is the source of organisation role assignment; API actions also require explicit permission checks.

## Catalogue and stock
Product belongs to an organisation and optionally a category and a versioned tax rule. Warehouse belongs to one branch. InventoryMovement is append-only and references a product, warehouse and originating document. On-hand balances are derived from the movement ledger.

## POS and cash
CashRegister has CashSessions. A session belongs to one register and has a cashier opener/closer. Sale belongs to a branch and optionally the active cash session. SaleItem preserves immutable product/SKU/unit/price/tax snapshots. Payment belongs to a sale and follows a controlled provider/payment state machine.

## Purchasing
Supplier -> Purchase -> PurchaseItem. Receiving a purchase creates inventory ledger movements and, when configured, accounting postings. Partial receipt must be modelled explicitly rather than overwriting ordered quantities.

## Accounting
AccountingPeriod owns JournalEntry records. JournalEntry owns JournalLine records. Each journal line references a same-organisation account in ChartOfAccounts. Posted entries are immutable and balance is enforced when posting; corrections are reversals.

## Local/cloud synchronisation
OutboxEvent is committed with the local domain transaction. Cloud inbox deduplicates on immutable event_id. DeviceNodes identify registered local devices. AuditEvents record consequential actions without storing secrets or raw payment credentials.

## Main relationships
```mermaid
erDiagram
  ORGANIZATIONS ||--o{ BRANCHES : owns
  ORGANIZATIONS ||--o{ MEMBERSHIPS : grants
  USERS ||--o{ MEMBERSHIPS : joins
  ORGANIZATIONS ||--o{ PRODUCTS : owns
  PRODUCT_CATEGORIES ||--o{ PRODUCTS : groups
  BRANCHES ||--o{ WAREHOUSES : contains
  PRODUCTS ||--o{ INVENTORY_MOVEMENTS : moves
  WAREHOUSES ||--o{ INVENTORY_MOVEMENTS : records
  CASH_REGISTERS ||--o{ CASH_SESSIONS : opens
  CASH_SESSIONS ||--o{ SALES : collects
  SALES ||--|{ SALE_ITEMS : contains
  SALES ||--o{ PAYMENTS : paid_by
  SUPPLIERS ||--o{ PURCHASES : supplies
  PURCHASES ||--|{ PURCHASE_ITEMS : contains
  ACCOUNTING_PERIODS ||--o{ JOURNAL_ENTRIES : contains
  JOURNAL_ENTRIES ||--|{ JOURNAL_LINES : posts
  CHART_OF_ACCOUNTS ||--o{ JOURNAL_LINES : classifies
  ORGANIZATIONS ||--o{ OUTBOX_EVENTS : publishes
  ORGANIZATIONS ||--o{ AUDIT_EVENTS : audits
```

This diagram is a conceptual overview, not a substitute for the executable migration or future API contract.
