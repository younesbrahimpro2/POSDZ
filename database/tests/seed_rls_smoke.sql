-- CI-only fixture data. Run as the database owner before tenant_rls_smoke.sql.
INSERT INTO organizations (id, legal_name)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'POSDZ RLS Test Organisation A'),
    ('22222222-2222-4222-8222-222222222222', 'POSDZ RLS Test Organisation B');

INSERT INTO users (id, email, full_name, password_hash)
VALUES
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'rls-a@example.test', 'RLS A', 'not-a-login-hash'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'rls-b@example.test', 'RLS B', 'not-a-login-hash');

INSERT INTO branches (id, organization_id, code, name)
VALUES
    ('11111111-1111-4111-8111-111111111112', '11111111-1111-4111-8111-111111111111', 'MAIN', 'Main A'),
    ('22222222-2222-4222-8222-222222222223', '22222222-2222-4222-8222-222222222222', 'MAIN', 'Main B');

INSERT INTO memberships (id, organization_id, user_id, role)
VALUES
    ('11111111-1111-4111-8111-111111111113', '11111111-1111-4111-8111-111111111111', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'owner'),
    ('22222222-2222-4222-8222-222222222224', '22222222-2222-4222-8222-222222222222', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'owner');

INSERT INTO products (id, organization_id, sku, name, selling_price)
VALUES
    ('11111111-1111-4111-8111-111111111114', '11111111-1111-4111-8111-111111111111', 'RLS-A-1', 'Product A', 10.00),
    ('22222222-2222-4222-8222-222222222225', '22222222-2222-4222-8222-222222222222', 'RLS-B-1', 'Product B', 20.00);

INSERT INTO cash_registers (id, organization_id, branch_id, code, name)
VALUES
    ('11111111-1111-4111-8111-111111111115', '11111111-1111-4111-8111-111111111111', '11111111-1111-4111-8111-111111111112', 'REG-A', 'Register A'),
    ('22222222-2222-4222-8222-222222222226', '22222222-2222-4222-8222-222222222222', '22222222-2222-4222-8222-222222222223', 'REG-B', 'Register B');

INSERT INTO cash_sessions (
    id, organization_id, register_id, opened_by, opening_amount, idempotency_key
)
VALUES
    ('11111111-1111-4111-8111-111111111116', '11111111-1111-4111-8111-111111111111', '11111111-1111-4111-8111-111111111115', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 100.00, 'rls-smoke-open-a'),
    ('22222222-2222-4222-8222-222222222227', '22222222-2222-4222-8222-222222222222', '22222222-2222-4222-8222-222222222226', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 200.00, 'rls-smoke-open-b');

INSERT INTO warehouses (id, organization_id, branch_id, code, name)
VALUES
    ('11111111-1111-4111-8111-111111111117', '11111111-1111-4111-8111-111111111111', '11111111-1111-4111-8111-111111111112', 'WH-A', 'Warehouse A'),
    ('11111111-1111-4111-8111-111111115010', '11111111-1111-4111-8111-111111111111', '11111111-1111-4111-8111-111111111112', 'WH-A2', 'Warehouse A 2'),
    ('22222222-2222-4222-8222-222222222228', '22222222-2222-4222-8222-222222222222', '22222222-2222-4222-8222-222222222223', 'WH-B', 'Warehouse B'),
    ('22222222-2222-4222-8222-222222225010', '22222222-2222-4222-8222-222222222222', '22222222-2222-4222-8222-222222222223', 'WH-B2', 'Warehouse B 2');

INSERT INTO chart_of_accounts (
    id, organization_id, account_code, account_name, account_class, is_postable
)
VALUES
    ('11111111-1111-4111-8111-111111112001', '11111111-1111-4111-8111-111111111111', '5300', 'Cash', 'asset', TRUE),
    ('11111111-1111-4111-8111-111111112002', '11111111-1111-4111-8111-111111111111', '5120', 'Bank transfer', 'asset', TRUE),
    ('11111111-1111-4111-8111-111111112003', '11111111-1111-4111-8111-111111111111', '5110', 'TPE clearing', 'asset', TRUE),
    ('11111111-1111-4111-8111-111111112004', '11111111-1111-4111-8111-111111111111', '7000', 'Sales revenue', 'income', TRUE),
    ('11111111-1111-4111-8111-111111112005', '11111111-1111-4111-8111-111111111111', '4457', 'Output tax', 'liability', TRUE),
    ('11111111-1111-4111-8111-111111112006', '11111111-1111-4111-8111-111111111111', '3000', 'Inventory', 'asset', TRUE),
    ('11111111-1111-4111-8111-111111112007', '11111111-1111-4111-8111-111111111111', '6000', 'Cost of goods sold', 'expense', TRUE),

    ('22222222-2222-4222-8222-222222222201', '22222222-2222-4222-8222-222222222222', '5300', 'Cash', 'asset', TRUE),
    ('22222222-2222-4222-8222-222222222202', '22222222-2222-4222-8222-222222222222', '5120', 'Bank transfer', 'asset', TRUE),
    ('22222222-2222-4222-8222-222222222203', '22222222-2222-4222-8222-222222222222', '5110', 'TPE clearing', 'asset', TRUE),
    ('22222222-2222-4222-8222-222222222204', '22222222-2222-4222-8222-222222222222', '7000', 'Sales revenue', 'income', TRUE),
    ('22222222-2222-4222-8222-222222222205', '22222222-2222-4222-8222-222222222222', '4457', 'Output tax', 'liability', TRUE),
    ('22222222-2222-4222-8222-222222222206', '22222222-2222-4222-8222-222222222222', '3000', 'Inventory', 'asset', TRUE),
    ('22222222-2222-4222-8222-222222222207', '22222222-2222-4222-8222-222222222222', '6000', 'Cost of goods sold', 'expense', TRUE),
    ('11111111-1111-4111-8111-111111112008', '11111111-1111-4111-8111-111111111111', '2100', 'Accounts payable', 'liability', TRUE),
    ('22222222-2222-4222-8222-222222222208', '22222222-2222-4222-8222-222222222222', '2100', 'Accounts payable', 'liability', TRUE);

INSERT INTO organization_accounting_mappings (
    id, organization_id, cash_account_id, bank_transfer_account_id,
    tpe_clearing_account_id, sales_revenue_account_id, output_tax_account_id,
    inventory_account_id, cost_of_goods_sold_account_id, accounts_payable_account_id
)
VALUES
    (
        '11111111-1111-4111-8111-111111113001',
        '11111111-1111-4111-8111-111111111111',
        '11111111-1111-4111-8111-111111112001',
        '11111111-1111-4111-8111-111111112002',
        '11111111-1111-4111-8111-111111112003',
        '11111111-1111-4111-8111-111111112004',
        '11111111-1111-4111-8111-111111112005',
        '11111111-1111-4111-8111-111111112006',
        '11111111-1111-4111-8111-111111112007',
        '11111111-1111-4111-8111-111111112008'
    ),
    (
        '22222222-2222-4222-8222-222222223001',
        '22222222-2222-4222-8222-222222222222',
        '22222222-2222-4222-8222-222222222201',
        '22222222-2222-4222-8222-222222222202',
        '22222222-2222-4222-8222-222222222203',
        '22222222-2222-4222-8222-222222222204',
        '22222222-2222-4222-8222-222222222205',
        '22222222-2222-4222-8222-222222222206',
        '22222222-2222-4222-8222-222222222207',
        '22222222-2222-4222-8222-222222222208'
    );


-- Purchasing fixtures exercise the new receipt tables under runtime-role RLS.
INSERT INTO suppliers (
    id, organization_id, code, legal_name, phone
)
VALUES
    ('11111111-1111-4111-8111-111111115001',
     '11111111-1111-4111-8111-111111111111', 'SUP-A', 'Supplier A', '0550000001'),
    ('22222222-2222-4222-8222-222222225001',
     '22222222-2222-4222-8222-222222222222', 'SUP-B', 'Supplier B', '0550000002');

INSERT INTO purchases (
    id, organization_id, branch_id, supplier_id, document_number, status,
    currency_code, subtotal, tax_total, total_amount, idempotency_key,
    request_fingerprint, created_by
)
VALUES
    ('11111111-1111-4111-8111-111111115002',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111111112',
     '11111111-1111-4111-8111-111111115001',
     'RLS-PO-A', 'part_received', 'DZD', 20.00, 0.00, 20.00,
     'rls-purchase-a', repeat('a', 64),
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('22222222-2222-4222-8222-222222225002',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222222223',
     '22222222-2222-4222-8222-222222225001',
     'RLS-PO-B', 'part_received', 'DZD', 40.00, 0.00, 40.00,
     'rls-purchase-b', repeat('b', 64),
     'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');

INSERT INTO purchase_items (
    id, organization_id, purchase_id, product_id,
    quantity_ordered, quantity_received, unit_cost, tax_amount
)
VALUES
    ('11111111-1111-4111-8111-111111115003',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115002',
     '11111111-1111-4111-8111-111111111114',
     2.000, 1.000, 10.0000, 0.00),
    ('22222222-2222-4222-8222-222222225003',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225002',
     '22222222-2222-4222-8222-222222222225',
     2.000, 1.000, 20.0000, 0.00);

INSERT INTO accounting_periods (
    id, organization_id, name, starts_on, ends_on
)
VALUES
    ('11111111-1111-4111-8111-111111115004',
     '11111111-1111-4111-8111-111111111111',
     'Purchase RLS A', DATE '2026-01-01', DATE '2027-12-31'),
    ('22222222-2222-4222-8222-222222225004',
     '22222222-2222-4222-8222-222222222222',
     'Purchase RLS B', DATE '2026-01-01', DATE '2027-12-31');

INSERT INTO journal_entries (
    id, organization_id, branch_id, accounting_period_id, entry_number,
    entry_date, source_type, source_id, description, currency_code,
    status, created_by
)
VALUES
    ('11111111-1111-4111-8111-111111115005',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111111112',
     '11111111-1111-4111-8111-111111115004',
     'RLS-PURCHASE-JRN-A', CURRENT_DATE, 'purchase_receipt',
     '11111111-1111-4111-8111-111111115006',
     'RLS purchase receipt A', 'DZD', 'draft',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('22222222-2222-4222-8222-222222225005',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222222223',
     '22222222-2222-4222-8222-222222225004',
     'RLS-PURCHASE-JRN-B', CURRENT_DATE, 'purchase_receipt',
     '22222222-2222-4222-8222-222222225006',
     'RLS purchase receipt B', 'DZD', 'draft',
     'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');

INSERT INTO purchase_receipts (
    id, organization_id, purchase_id, supplier_id, branch_id, warehouse_id,
    receipt_number, supplier_delivery_note, idempotency_key,
    request_fingerprint, subtotal, tax_total, total_amount,
    journal_entry_id, received_by
)
VALUES
    ('11111111-1111-4111-8111-111111115006',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115002',
     '11111111-1111-4111-8111-111111115001',
     '11111111-1111-4111-8111-111111111112',
     '11111111-1111-4111-8111-111111111117',
     'PR-MAIN-00000001', 'SUP-DELIVERY-A', 'rls-receipt-a',
     repeat('c', 64), 10.00, 0.00, 10.00,
     '11111111-1111-4111-8111-111111115005',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('22222222-2222-4222-8222-222222225006',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225002',
     '22222222-2222-4222-8222-222222225001',
     '22222222-2222-4222-8222-222222222223',
     '22222222-2222-4222-8222-222222222228',
     'PR-MAIN-00000001', 'SUP-DELIVERY-B', 'rls-receipt-b',
     repeat('d', 64), 20.00, 0.00, 20.00,
     '22222222-2222-4222-8222-222222225005',
     'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');

INSERT INTO purchase_receipt_items (
    id, organization_id, receipt_id, purchase_id, purchase_item_id,
    product_id, quantity_received, unit_cost, subtotal, tax_amount, total_amount
)
VALUES
    ('11111111-1111-4111-8111-111111115007',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115006',
     '11111111-1111-4111-8111-111111115002',
     '11111111-1111-4111-8111-111111115003',
     '11111111-1111-4111-8111-111111111114',
     1.000, 10.0000, 10.00, 0.00, 10.00),
    ('22222222-2222-4222-8222-222222225007',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225006',
     '22222222-2222-4222-8222-222222225002',
     '22222222-2222-4222-8222-222222225003',
     '22222222-2222-4222-8222-222222222225',
     1.000, 20.0000, 20.00, 0.00, 20.00);


-- Supplier settlement fixtures use bank transfers; no bank provider is implied.
INSERT INTO journal_entries (
    id, organization_id, branch_id, accounting_period_id, entry_number,
    entry_date, source_type, source_id, description, currency_code, status, created_by
)
VALUES
    ('11111111-1111-4111-8111-111111115009',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111111112',
     '11111111-1111-4111-8111-111111115004',
     'RLS-SUPPLIER-PAYMENT-A', CURRENT_DATE, 'supplier_payment',
     '11111111-1111-4111-8111-111111115008',
     'RLS supplier payment A', 'DZD', 'draft',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('22222222-2222-4222-8222-222222225009',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222222223',
     '22222222-2222-4222-8222-222222225004',
     'RLS-SUPPLIER-PAYMENT-B', CURRENT_DATE, 'supplier_payment',
     '22222222-2222-4222-8222-222222225008',
     'RLS supplier payment B', 'DZD', 'draft',
     'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');

INSERT INTO supplier_payments (
    id, organization_id, supplier_id, branch_id, payment_method,
    reference, amount, currency_code, idempotency_key, request_fingerprint,
    journal_entry_id, paid_by
)
VALUES
    ('11111111-1111-4111-8111-111111115008',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115001',
     '11111111-1111-4111-8111-111111111112',
     'bank_transfer', 'RLS-BANK-A', 2.00, 'DZD', 'rls-payment-a',
     repeat('e', 64), '11111111-1111-4111-8111-111111115009',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('22222222-2222-4222-8222-222222225008',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225001',
     '22222222-2222-4222-8222-222222222223',
     'bank_transfer', 'RLS-BANK-B', 3.00, 'DZD', 'rls-payment-b',
     repeat('f', 64), '22222222-2222-4222-8222-222222225009',
     'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');

INSERT INTO supplier_payment_allocations (
    organization_id, payment_id, supplier_id, receipt_id, amount
)
VALUES
    ('11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115008',
     '11111111-1111-4111-8111-111111115001',
     '11111111-1111-4111-8111-111111115006', 2.00),
    ('22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225008',
     '22222222-2222-4222-8222-222222225001',
     '22222222-2222-4222-8222-222222225006', 3.00);

INSERT INTO journal_lines (
    organization_id, journal_entry_id, account_id, line_number, memo, debit, credit
)
VALUES
    ('11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115009',
     '11111111-1111-4111-8111-111111112008', 1, 'Supplier payable', 2.00, 0),
    ('11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115009',
     '11111111-1111-4111-8111-111111112002', 2, 'Bank transfer', 0, 2.00),
    ('22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225009',
     '22222222-2222-4222-8222-222222222208', 1, 'Supplier payable', 3.00, 0),
    ('22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225009',
     '22222222-2222-4222-8222-222222222202', 2, 'Bank transfer', 0, 3.00);

UPDATE journal_entries
   SET status = 'posted', posted_by = created_by, posted_at = now()
 WHERE source_type = 'supplier_payment'
   AND source_id IN (
       '11111111-1111-4111-8111-111111115008',
       '22222222-2222-4222-8222-222222225008'
   );


-- Stock transfer fixtures exercise the immutable transfer ledger under tenant RLS.
INSERT INTO stock_transfers (
    id, organization_id, transfer_reference,
    source_branch_id, destination_branch_id, source_warehouse_id, destination_warehouse_id,
    status, note, idempotency_key, request_fingerprint, created_by
)
VALUES
    ('11111111-1111-4111-8111-111111115011',
     '11111111-1111-4111-8111-111111111111', 'TRF-RLS-A',
     '11111111-1111-4111-8111-111111111112',
     '11111111-1111-4111-8111-111111111112',
     '11111111-1111-4111-8111-111111111117',
     '11111111-1111-4111-8111-111111115010',
     'completed', 'RLS transfer A', 'rls-transfer-a', repeat('a', 64),
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('22222222-2222-4222-8222-222222225011',
     '22222222-2222-4222-8222-222222222222', 'TRF-RLS-B',
     '22222222-2222-4222-8222-222222222223',
     '22222222-2222-4222-8222-222222222223',
     '22222222-2222-4222-8222-222222222228',
     '22222222-2222-4222-8222-222222225010',
     'completed', 'RLS transfer B', 'rls-transfer-b', repeat('b', 64),
     'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb');

INSERT INTO stock_transfer_items (
    id, organization_id, transfer_id, product_id, quantity, unit_cost,
    source_balance_after, destination_balance_after
)
VALUES
    ('11111111-1111-4111-8111-111111115012',
     '11111111-1111-4111-8111-111111111111',
     '11111111-1111-4111-8111-111111115011',
     '11111111-1111-4111-8111-111111111114',
     1.000, 10.0000, 4.000, 1.000),
    ('22222222-2222-4222-8222-222222225012',
     '22222222-2222-4222-8222-222222222222',
     '22222222-2222-4222-8222-222222225011',
     '22222222-2222-4222-8222-222222222225',
     1.000, 20.0000, 3.000, 1.000);
