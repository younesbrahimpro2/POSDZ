"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { ArrowLeftRight, Check, ChevronDown, Plus, RefreshCw } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

type Locale = "ar" | "fr" | "en";
type Branch = { id: string; code: string; name: string; is_active: boolean };
type Warehouse = { id: string; branch_id: string; code: string; name: string; is_active: boolean };
type Product = { id: string; sku: string; name: string; unit_code: string; is_active: boolean };
type TransferLine = {
  id: string;
  product_id: string;
  sku: string;
  product_name: string;
  unit_code: string;
  quantity: string;
  unit_cost: string;
  source_balance_after: string;
  destination_balance_after: string;
};
type Transfer = {
  id: string;
  transfer_reference: string;
  source_branch_id?: string;
  source_branch_code: string;
  source_branch_name: string;
  destination_branch_id?: string;
  destination_branch_code: string;
  destination_branch_name: string;
  source_warehouse_id?: string;
  source_warehouse_code: string;
  source_warehouse_name: string;
  destination_warehouse_id?: string;
  destination_warehouse_code: string;
  destination_warehouse_name: string;
  status: string;
  note: string | null;
  completed_at: string;
  item_count?: number;
  items?: TransferLine[];
};
type DraftLine = { row: number; product_id: string; quantity: string };

const labels: Record<Locale, Record<string, string>> = {
  ar: {
    title: "تحويل بين المخازن", subtitle: "نقل كميات بين مخازن المؤسسة دون تغيير إجمالي مخزونها.",
    source: "المخزن المصدر", destination: "المخزن المستلم",
    chooseWarehouse: "اختر المخزن", product: "المنتج", quantity: "الكمية",
    note: "ملاحظة التحويل", addLine: "إضافة منتج", removeLine: "حذف",
    submit: "تنفيذ التحويل", history: "سجل التحويلات", refresh: "تحديث",
    loading: "جارٍ تحميل التحويلات...", none: "لا توجد تحويلات مسجلة.",
    noWarehouses: "يجب إنشاء مخزنين نشطين على الأقل.",
    noProducts: "أضف منتجات أولاً.", required: "أكمل بيانات التحويل.",
    sameWarehouse: "يجب اختيار مخزنين مختلفين.",
    success: "تم التحويل وتحديث أرصدة المخزنين.", failed: "تعذر تنفيذ التحويل.",
    completed: "مكتمل", from: "من", to: "إلى",
    date: "التاريخ", itemCount: "المنتجات", details: "تفاصيل التحويل",
    unitCost: "تكلفة الوحدة", sourceBalance: "المتبقي في المصدر",
    destinationBalance: "الرصيد في المستلم", status: "الحالة",
  },
  fr: {
    title: "Transfert entre entrepôts", subtitle: "Déplacez des quantités entre entrepôts sans modifier le stock total.",
    source: "Entrepôt source", destination: "Entrepôt destinataire",
    chooseWarehouse: "Choisir un entrepôt", product: "Produit", quantity: "Quantité",
    note: "Note de transfert", addLine: "Ajouter un produit", removeLine: "Supprimer",
    submit: "Exécuter le transfert", history: "Historique des transferts", refresh: "Actualiser",
    loading: "Chargement des transferts...", none: "Aucun transfert enregistré.",
    noWarehouses: "Créez au moins deux entrepôts actifs.",
    noProducts: "Ajoutez d'abord des produits.", required: "Complétez les informations.",
    sameWarehouse: "Choisissez deux entrepôts différents.",
    success: "Transfert effectué et soldes mis à jour.", failed: "Impossible d'effectuer le transfert.",
    completed: "Terminé", from: "De", to: "Vers",
    date: "Date", itemCount: "Articles", details: "Détails du transfert",
    unitCost: "Coût unitaire", sourceBalance: "Solde source",
    destinationBalance: "Solde destinataire", status: "Statut",
  },
  en: {
    title: "Warehouse transfer", subtitle: "Move stock between organisation warehouses without changing total inventory.",
    source: "Source warehouse", destination: "Receiving warehouse",
    chooseWarehouse: "Choose a warehouse", product: "Product", quantity: "Quantity",
    note: "Transfer note", addLine: "Add product", removeLine: "Remove",
    submit: "Complete transfer", history: "Transfer history", refresh: "Refresh",
    loading: "Loading transfers...", none: "No transfers recorded.",
    noWarehouses: "Create at least two active warehouses.",
    noProducts: "Add products first.", required: "Complete the transfer details.",
    sameWarehouse: "Choose two different warehouses.",
    success: "Transfer completed and warehouse balances updated.", failed: "The transfer could not be completed.",
    completed: "Completed", from: "From", to: "To",
    date: "Date", itemCount: "Items", details: "Transfer details",
    unitCost: "Unit cost", sourceBalance: "Source balance after",
    destinationBalance: "Destination balance after", status: "Status",
  },
};

type Props = { locale: Locale; canWrite: boolean };

function newIdempotencyKey() {
  return crypto.randomUUID();
}

function dateLabel(value: string, locale: Locale) {
  return new Intl.DateTimeFormat(
    locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ",
    { dateStyle: "medium", timeStyle: "short" },
  ).format(new Date(value));
}

export function StockTransfersPanel({ locale, canWrite }: Props) {
  const t = labels[locale];
  const { apiFetch } = useAuth();
  const [branches, setBranches] = useState<Branch[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [transfers, setTransfers] = useState<Transfer[]>([]);
  const [selectedTransfer, setSelectedTransfer] = useState<Transfer | null>(null);
  const [sourceWarehouse, setSourceWarehouse] = useState("");
  const [destinationWarehouse, setDestinationWarehouse] = useState("");
  const [note, setNote] = useState("");
  const [lines, setLines] = useState<DraftLine[]>([
    { row: 1, product_id: "", quantity: "1" },
  ]);
  const [nextRow, setNextRow] = useState(2);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const requestKey = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const [branchResponse, warehouseResponse, productResponse, transferResponse] =
          await Promise.all([
            apiFetch("/branches"),
            apiFetch("/inventory/warehouses"),
            apiFetch("/products?page=1&page_size=100&active_only=true"),
            apiFetch("/inventory/transfers?limit=100"),
          ]);
        if (
          !branchResponse.ok || !warehouseResponse.ok
          || !productResponse.ok || !transferResponse.ok
        ) {
          throw new Error(t.failed);
        }
        const [branchData, warehouseData, productData, transferData] = await Promise.all([
          branchResponse.json() as Promise<Branch[]>,
          warehouseResponse.json() as Promise<Warehouse[]>,
          productResponse.json() as Promise<{ items: Product[] }>,
          transferResponse.json() as Promise<Transfer[]>,
        ]);
        if (!active) return;
        setBranches(branchData);
        setWarehouses(warehouseData.filter((item) => item.is_active));
        setProducts(productData.items.filter((item) => item.is_active));
        setTransfers(transferData);
        setSourceWarehouse((current) => current || warehouseData.find((item) => item.is_active)?.id || "");
        setDestinationWarehouse((current) => current || warehouseData.find(
          (item) => item.is_active && item.id !== sourceWarehouse,
        )?.id || "");
        setError("");
      } catch (cause) {
        if (!active) return;
        setError(cause instanceof Error ? cause.message : t.failed);
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => { active = false; };
  }, [apiFetch, reload, t.failed, sourceWarehouse]);

  function updateLine(row: number, field: keyof Omit<DraftLine, "row">, value: string) {
    requestKey.current = null;
    setLines((current) => current.map((line) => line.row === row ? { ...line, [field]: value } : line));
  }

  async function createTransfer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (
      !sourceWarehouse || !destinationWarehouse || sourceWarehouse === destinationWarehouse
      || !lines.length || lines.some((line) => !line.product_id || !line.quantity.trim())
    ) {
      setError(sourceWarehouse === destinationWarehouse ? t.sameWarehouse : t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    const key = requestKey.current ?? newIdempotencyKey();
    requestKey.current = key;
    try {
      const response = await apiFetch("/inventory/transfers", {
        method: "POST",
        headers: { "Idempotency-Key": key },
        body: JSON.stringify({
          source_warehouse_id: sourceWarehouse,
          destination_warehouse_id: destinationWarehouse,
          note: note.trim() || null,
          items: lines.map((line) => ({
            product_id: line.product_id,
            quantity: line.quantity.trim(),
          })),
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      const created = await response.json() as Transfer;
      requestKey.current = null;
      setLines([{ row: nextRow, product_id: "", quantity: "1" }]);
      setNextRow((value) => value + 1);
      setNote("");
      setSelectedTransfer(created);
      setNotice(t.success);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function openTransfer(transferId: string) {
    try {
      const response = await apiFetch("/inventory/transfers/" + transferId);
      if (!response.ok) throw new Error(t.failed);
      setSelectedTransfer(await response.json() as Transfer);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    }
  }

  const activeBranches = branches.filter((branch) => branch.is_active);
  const availableDestinationWarehouses = warehouses.filter(
    (warehouse) => warehouse.id !== sourceWarehouse,
  );

  return (
    <section className="stock-transfers-panel" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="inventory-section-heading">
        <div className="stock-transfer-heading">
          <ArrowLeftRight size={17} />
          <div><h2>{t.title}</h2><p>{t.subtitle}</p></div>
        </div>
        <button className="icon-button" type="button" aria-label={t.refresh}
          onClick={() => { setLoading(true); setReload((value) => value + 1); }}>
          <RefreshCw size={15} />
        </button>
      </div>

      {error ? <div className="auth-error" role="alert">{error}</div> : null}
      {notice ? <div className="products-success" role="status">{notice}</div> : null}

      {canWrite ? (
        <form className="inventory-form-panel" onSubmit={createTransfer}>
          <div className="inventory-form-grid">
            <label>{t.source}
              <select value={sourceWarehouse} onChange={(event) => {
                requestKey.current = null;
                setSourceWarehouse(event.target.value);
                if (event.target.value === destinationWarehouse) setDestinationWarehouse("");
              }} required>
                <option value="">{t.chooseWarehouse}</option>
                {warehouses.map((warehouse) => {
                  const branch = branches.find((item) => item.id === warehouse.branch_id);
                  return <option key={warehouse.id} value={warehouse.id}>
                    {branch ? branch.code + " · " : ""}{warehouse.code} — {warehouse.name}
                  </option>;
                })}
              </select>
            </label>
            <label>{t.destination}
              <select value={destinationWarehouse} onChange={(event) => {
                requestKey.current = null;
                setDestinationWarehouse(event.target.value);
              }} required>
                <option value="">{t.chooseWarehouse}</option>
                {availableDestinationWarehouses.map((warehouse) => {
                  const branch = branches.find((item) => item.id === warehouse.branch_id);
                  return <option key={warehouse.id} value={warehouse.id}>
                    {branch ? branch.code + " · " : ""}{warehouse.code} — {warehouse.name}
                  </option>;
                })}
              </select>
            </label>
            <label className="inventory-full-field">{t.note}
              <input value={note} maxLength={300} onChange={(event) => {
                requestKey.current = null;
                setNote(event.target.value);
              }} />
            </label>
          </div>

          <div className="stock-transfer-lines">
            {lines.map((line) => (
              <div className="stock-transfer-line" key={line.row}>
                <label>{t.product}
                  <select value={line.product_id} onChange={(event) => updateLine(line.row, "product_id", event.target.value)} required>
                    <option value="">{t.product}</option>
                    {products.map((product) => (
                      <option key={product.id} value={product.id}
                        disabled={lines.some((other) => other.row !== line.row && other.product_id === product.id)}>
                        {product.sku} — {product.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>{t.quantity}
                  <input inputMode="decimal" value={line.quantity}
                    onChange={(event) => updateLine(line.row, "quantity", event.target.value)} required />
                </label>
                {lines.length > 1 ? (
                  <button className="icon-button" type="button" aria-label={t.removeLine}
                    onClick={() => {
                      requestKey.current = null;
                      setLines((current) => current.filter((item) => item.row !== line.row));
                    }}>
                    <ChevronDown size={14} />
                  </button>
                ) : null}
              </div>
            ))}
          </div>

          <div className="inventory-transfer-actions">
            <button className="auth-secondary" type="button" onClick={() => {
              requestKey.current = null;
              setLines((current) => [...current, { row: nextRow, product_id: "", quantity: "1" }]);
              setNextRow((value) => value + 1);
            }}>
              <Plus size={14} />{t.addLine}
            </button>
            <button className="primary-button" disabled={
              busy || warehouses.length < 2 || products.length === 0
              || !sourceWarehouse || !destinationWarehouse || sourceWarehouse === destinationWarehouse
            }>
              <Check size={15} />{t.submit}
            </button>
          </div>
          {warehouses.length < 2 ? <p className="inventory-hint">{t.noWarehouses}</p> : null}
          {products.length === 0 ? <p className="inventory-hint">{t.noProducts}</p> : null}
        </form>
      ) : null}

      <div className="inventory-section-heading">
        <h3>{t.history}</h3>
        <span>{transfers.length}</span>
      </div>
      {loading ? <div className="inventory-empty">{t.loading}</div> : transfers.length === 0 ? (
        <div className="inventory-empty">{t.none}</div>
      ) : (
        <div className="stock-transfer-history">
          {transfers.map((transfer) => (
            <button type="button" className="stock-transfer-history-row" key={transfer.id}
              onClick={() => void openTransfer(transfer.id)}>
              <span><strong>{transfer.transfer_reference}</strong>
                <small>{transfer.source_warehouse_name} → {transfer.destination_warehouse_name}</small></span>
              <span>{transfer.item_count ?? 0} {t.itemCount}</span>
              <span>{dateLabel(transfer.completed_at, locale)}</span>
            </button>
          ))}
        </div>
      )}

      {selectedTransfer ? (
        <div className="stock-transfer-detail">
          <div className="inventory-section-heading">
            <h3>{t.details} · {selectedTransfer.transfer_reference}</h3>
            <button className="icon-button" type="button" onClick={() => setSelectedTransfer(null)}>
              ×
            </button>
          </div>
          <p>{selectedTransfer.source_warehouse_name} → {selectedTransfer.destination_warehouse_name}</p>
          {selectedTransfer.items?.map((item) => (
            <div className="stock-transfer-detail-row" key={item.id}>
              <strong>{item.product_name} ({item.sku})</strong>
              <span>{t.quantity}: {item.quantity}</span>
              <span>{t.unitCost}: {item.unit_cost}</span>
              <small>{t.sourceBalance}: {item.source_balance_after} · {t.destinationBalance}: {item.destination_balance_after}</small>
            </div>
          ))}
        </div>
      ) : null}
    </section>
  );
}
