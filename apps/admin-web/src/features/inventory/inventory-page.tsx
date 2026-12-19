"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Boxes, Plus, RefreshCw, Warehouse as WarehouseIcon } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";
import { StockTransfersPanel } from "@/features/inventory/stock-transfers-panel";

type Locale = "ar" | "fr" | "en";
type Branch = { id: string; code: string; name: string; is_active: boolean };
type Product = { id: string; sku: string; name: string; barcode: string | null; unit_code: string; is_active: boolean };
type Warehouse = { id: string; branch_id: string; code: string; name: string; is_active: boolean };
type Balance = {
  organization_id: string;
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  product_id: string;
  sku: string;
  barcode: string | null;
  product_name: string;
  unit_code: string;
  quantity_on_hand: string;
};
type Movement = {
  id: string;
  product_id: string;
  warehouse_id: string;
  movement_type: string;
  quantity_delta: string;
  unit_cost: string | null;
  source_type: string;
  source_id: string;
  reason: string | null;
  occurred_at: string;
  balance_before: string | null;
  balance_after: string | null;
};

const messages: Record<Locale, Record<string, string>> = {
  ar: {
    title: "إدارة المخزون", subtitle: "الأرصدة الحالية وحركات المخزون حسب المستودع.",
    warehouses: "المخازن", balances: "الأرصدة الحالية", movements: "آخر الحركات",
    addWarehouse: "إضافة مخزن", warehouseName: "اسم المخزن", warehouseCode: "رمز المخزن",
    branch: "الفرع", createWarehouse: "حفظ المخزن",
    newAdjustment: "تسوية جرد", product: "المنتج", warehouse: "المخزن",
    quantityDelta: "فرق الكمية (+ أو -)", unitCost: "تكلفة الوحدة (اختياري)",
    reason: "سبب التسوية", saveAdjustment: "تسجيل التسوية",
    noWarehouses: "لا توجد مخازن بعد", noBalances: "لا توجد أرصدة مخزون مسجلة",
    noMovements: "لا توجد حركات مخزون بعد", noBranches: "أنشئ فرعاً أولاً.",
    noProducts: "أضف منتجات أولاً قبل تسجيل حركات المخزون.",
    loading: "جارٍ تحميل المخزون...", refresh: "تحديث",
    sku: "رمز المنتج", quantity: "الرصيد", unit: "الوحدة",
    warehouseCreated: "تم إنشاء المخزن.", adjustmentCreated: "تم تسجيل التسوية.",
    failed: "تعذر تنفيذ العملية.", required: "يرجى إدخال البيانات المطلوبة.",
    active: "نشط", negative: "المخزون السالب غير مسموح افتراضياً.",
    countAdjustment: "تسوية جرد", purchaseReceipt: "استلام مشتريات",
    sale: "بيع", customerReturn: "مرتجع زبون", supplierReturn: "مرتجع مورد",
    transferIn: "تحويل وارد", transferOut: "تحويل صادر", damage: "تالف",
  },
  fr: {
    title: "Gestion du stock", subtitle: "Soldes actuels et mouvements par entrepôt.",
    warehouses: "Entrepôts", balances: "Stocks actuels", movements: "Derniers mouvements",
    addWarehouse: "Ajouter un entrepôt", warehouseName: "Nom de l'entrepôt", warehouseCode: "Code",
    branch: "Établissement", createWarehouse: "Enregistrer",
    newAdjustment: "Ajustement d'inventaire", product: "Produit", warehouse: "Entrepôt",
    quantityDelta: "Écart de quantité (+ ou -)", unitCost: "Coût unitaire (facultatif)",
    reason: "Motif de l'ajustement", saveAdjustment: "Enregistrer l'ajustement",
    noWarehouses: "Aucun entrepôt", noBalances: "Aucun solde de stock",
    noMovements: "Aucun mouvement de stock", noBranches: "Créez d'abord un établissement.",
    noProducts: "Ajoutez des produits avant les mouvements de stock.",
    loading: "Chargement du stock...", refresh: "Actualiser",
    sku: "Référence", quantity: "Solde", unit: "Unité",
    warehouseCreated: "Entrepôt créé.", adjustmentCreated: "Ajustement enregistré.",
    failed: "Opération impossible.", required: "Veuillez renseigner les champs requis.",
    active: "Actif", negative: "Le stock négatif est désactivé par défaut.",
    countAdjustment: "Ajustement inventaire", purchaseReceipt: "Réception achat",
    sale: "Vente", customerReturn: "Retour client", supplierReturn: "Retour fournisseur",
    transferIn: "Transfert entrant", transferOut: "Transfert sortant", damage: "Perte",
  },
  en: {
    title: "Inventory management", subtitle: "Current stock balances and movement history by warehouse.",
    warehouses: "Warehouses", balances: "Current balances", movements: "Recent movements",
    addWarehouse: "Add warehouse", warehouseName: "Warehouse name", warehouseCode: "Warehouse code",
    branch: "Branch", createWarehouse: "Save warehouse",
    newAdjustment: "Stock count adjustment", product: "Product", warehouse: "Warehouse",
    quantityDelta: "Quantity difference (+ or -)", unitCost: "Unit cost (optional)",
    reason: "Adjustment reason", saveAdjustment: "Record adjustment",
    noWarehouses: "No warehouses yet", noBalances: "No stock balances recorded",
    noMovements: "No inventory movements yet", noBranches: "Create a branch first.",
    noProducts: "Add products before recording stock movements.",
    loading: "Loading inventory...", refresh: "Refresh",
    sku: "SKU", quantity: "On hand", unit: "Unit",
    warehouseCreated: "Warehouse created.", adjustmentCreated: "Adjustment recorded.",
    failed: "The operation could not be completed.", required: "Complete the required fields.",
    active: "Active", negative: "Negative stock is disabled by default.",
    countAdjustment: "Count adjustment", purchaseReceipt: "Purchase receipt",
    sale: "Sale", customerReturn: "Customer return", supplierReturn: "Supplier return",
    transferIn: "Transfer in", transferOut: "Transfer out", damage: "Damage",
  },
};

const movementLabels: Record<string, string> = {
  count_adjustment: "countAdjustment",
  purchase_receipt: "purchaseReceipt",
  sale: "sale",
  customer_return: "customerReturn",
  supplier_return: "supplierReturn",
  transfer_in: "transferIn",
  transfer_out: "transferOut",
  damage: "damage",
};

type Props = { locale: Locale };

function newIdempotencyKey() {
  return crypto.randomUUID();
}

export function InventoryPage({ locale }: Props) {
  const t = messages[locale];
  const { apiFetch, user } = useAuth();
  const canWrite = ["owner", "admin", "manager", "stock_manager"].includes(user?.role ?? "");
  const [branches, setBranches] = useState<Branch[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [balances, setBalances] = useState<Balance[]>([]);
  const [movements, setMovements] = useState<Movement[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const [warehouseFormOpen, setWarehouseFormOpen] = useState(false);
  const [warehouseBranch, setWarehouseBranch] = useState("");
  const [warehouseCode, setWarehouseCode] = useState("");
  const [warehouseName, setWarehouseName] = useState("");
  const [adjustmentOpen, setAdjustmentOpen] = useState(false);
  const [adjustmentProduct, setAdjustmentProduct] = useState("");
  const [adjustmentWarehouse, setAdjustmentWarehouse] = useState("");
  const [quantityDelta, setQuantityDelta] = useState("");
  const [unitCost, setUnitCost] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const adjustmentRequestKey = useRef<string | null>(null);

  useEffect(() => {
    let active = true;

    async function loadData() {
      try {
        const [branchResponse, productResponse, warehouseResponse, balanceResponse, movementResponse] =
          await Promise.all([
            apiFetch("/branches"),
            apiFetch("/products?page=1&page_size=100&active_only=true"),
            apiFetch("/inventory/warehouses"),
            apiFetch("/inventory/balances?limit=500"),
            apiFetch("/inventory/movements?limit=30"),
          ]);

        if (
          !branchResponse.ok || !productResponse.ok || !warehouseResponse.ok
          || !balanceResponse.ok || !movementResponse.ok
        ) {
          throw new Error(t.failed);
        }

        const [branchData, productData, warehouseData, balanceData, movementData] = await Promise.all([
          branchResponse.json() as Promise<Branch[]>,
          productResponse.json() as Promise<{ items: Product[] }>,
          warehouseResponse.json() as Promise<Warehouse[]>,
          balanceResponse.json() as Promise<Balance[]>,
          movementResponse.json() as Promise<Movement[]>,
        ]);

        if (!active) return;
        setBranches(branchData);
        setProducts(productData.items);
        setWarehouses(warehouseData);
        setBalances(balanceData);
        setMovements(movementData);
        setWarehouseBranch((current) => current || branchData[0]?.id || "");
        setAdjustmentProduct((current) => current || productData.items[0]?.id || "");
        setAdjustmentWarehouse((current) => current || warehouseData[0]?.id || "");
        setError("");
      } catch (cause) {
        if (!active) return;
        setError(cause instanceof Error ? cause.message : t.failed);
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadData();
    return () => {
      active = false;
    };
  }, [apiFetch, reload, t.failed]);

  async function createWarehouse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!warehouseBranch || !warehouseCode.trim() || !warehouseName.trim()) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/inventory/warehouses", {
        method: "POST",
        body: JSON.stringify({
          branch_id: warehouseBranch,
          code: warehouseCode.trim(),
          name: warehouseName.trim(),
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      setWarehouseCode("");
      setWarehouseName("");
      setWarehouseFormOpen(false);
      setNotice(t.warehouseCreated);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function createAdjustment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!adjustmentProduct || !adjustmentWarehouse || !quantityDelta.trim() || !reason.trim()) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    const idempotencyKey = adjustmentRequestKey.current ?? newIdempotencyKey();
    adjustmentRequestKey.current = idempotencyKey;
    try {
      const payload: Record<string, string> = {
        product_id: adjustmentProduct,
        warehouse_id: adjustmentWarehouse,
        quantity_delta: quantityDelta.trim(),
        reason: reason.trim(),
      };
      if (unitCost.trim()) payload.unit_cost = unitCost.trim();

      const response = await apiFetch("/inventory/adjustments", {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }

      setQuantityDelta("");
      setUnitCost("");
      setReason("");
      adjustmentRequestKey.current = null;
      setNotice(t.adjustmentCreated);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="inventory-workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="inventory-heading">
        <div>
          <h1>{t.title}</h1>
          <p>{t.subtitle}</p>
        </div>
        <button className="icon-button" type="button" aria-label={t.refresh}
          onClick={() => { setLoading(true); setReload((value) => value + 1); }}>
          <RefreshCw size={16} />
        </button>
      </div>

      {notice && <div className="products-success" role="status">{notice}</div>}
      {error && <div className="auth-error" role="alert">{error}</div>}

      <div className="inventory-section-heading">
        <h2>{t.warehouses}</h2>
        {canWrite && (
          <button className="primary-button" type="button"
            onClick={() => setWarehouseFormOpen((value) => !value)}>
            <Plus size={16} />{t.addWarehouse}
          </button>
        )}
      </div>

      {warehouseFormOpen && canWrite && (
        <form className="inventory-form-panel" onSubmit={createWarehouse}>
          <div className="inventory-form-grid">
            <label>{t.branch}
              <select value={warehouseBranch} onChange={(event) => setWarehouseBranch(event.target.value)} required>
                {branches.map((branch) => (
                  <option key={branch.id} value={branch.id}>{branch.name} ({branch.code})</option>
                ))}
              </select>
            </label>
            <label>{t.warehouseCode}
              <input value={warehouseCode} onChange={(event) => setWarehouseCode(event.target.value)} required maxLength={40} />
            </label>
            <label>{t.warehouseName}
              <input value={warehouseName} onChange={(event) => setWarehouseName(event.target.value)} required maxLength={160} />
            </label>
          </div>
          {branches.length === 0 && <p className="inventory-hint">{t.noBranches}</p>}
          <button className="primary-button" disabled={busy || branches.length === 0}>{t.createWarehouse}</button>
        </form>
      )}

      {loading ? <div className="inventory-empty">{t.loading}</div> : warehouses.length === 0 ? (
        <div className="inventory-empty"><WarehouseIcon size={22} /><strong>{t.noWarehouses}</strong></div>
      ) : (
        <div className="inventory-warehouse-grid">
          {warehouses.map((warehouse) => (
            <article className="inventory-warehouse-card" key={warehouse.id}>
              <span className="inventory-warehouse-icon"><WarehouseIcon size={18} /></span>
              <div><strong>{warehouse.name}</strong><small>{warehouse.code}</small></div>
            </article>
          ))}
        </div>
      )}

      <StockTransfersPanel locale={locale} canWrite={canWrite} />

      <div className="inventory-section-heading">
        <h2>{t.balances}</h2>
        <span>{balances.length}</span>
      </div>
      {loading ? <div className="inventory-empty">{t.loading}</div> : balances.length === 0 ? (
        <div className="inventory-empty"><Boxes size={22} /><strong>{t.noBalances}</strong></div>
      ) : (
        <div className="inventory-table-panel">
          <div className="inventory-table-scroll">
            <table className="inventory-table">
              <thead>
                <tr>
                  <th>{t.product}</th>
                  <th>{t.sku}</th>
                  <th>{t.warehouse}</th>
                  <th>{t.quantity}</th>
                  <th>{t.unit}</th>
                </tr>
              </thead>
              <tbody>
                {balances.map((balance) => (
                  <tr key={balance.warehouse_id + balance.product_id}>
                    <td><strong>{balance.product_name}</strong></td>
                    <td dir="ltr">{balance.sku}</td>
                    <td>{balance.warehouse_name}</td>
                    <td className="inventory-quantity" dir="ltr">{balance.quantity_on_hand}</td>
                    <td>{balance.unit_code}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {canWrite && (
        <>
          <div className="inventory-section-heading">
            <h2>{t.newAdjustment}</h2>
            <button className="auth-secondary inventory-toggle" type="button"
              onClick={() => setAdjustmentOpen((value) => !value)}>
              {adjustmentOpen ? t.cancel : t.newAdjustment}
            </button>
          </div>
          {adjustmentOpen && (
            <form className="inventory-form-panel" onSubmit={createAdjustment}>
              <div className="inventory-form-grid">
                <label>{t.product}
                  <select value={adjustmentProduct}
                    onChange={(event) => { setAdjustmentProduct(event.target.value); adjustmentRequestKey.current = null; }} required>
                    {products.map((product) => (
                      <option key={product.id} value={product.id}>{product.name} ({product.sku})</option>
                    ))}
                  </select>
                </label>
                <label>{t.warehouse}
                  <select value={adjustmentWarehouse}
                    onChange={(event) => { setAdjustmentWarehouse(event.target.value); adjustmentRequestKey.current = null; }} required>
                    {warehouses.map((warehouse) => (
                      <option key={warehouse.id} value={warehouse.id}>{warehouse.name} ({warehouse.code})</option>
                    ))}
                  </select>
                </label>
                <label>{t.quantityDelta}
                  <input value={quantityDelta}
                    onChange={(event) => { setQuantityDelta(event.target.value); adjustmentRequestKey.current = null; }}
                    inputMode="decimal" placeholder="5.000 أو -2.000" required />
                </label>
                <label>{t.unitCost}
                  <input value={unitCost}
                    onChange={(event) => { setUnitCost(event.target.value); adjustmentRequestKey.current = null; }}
                    inputMode="decimal" placeholder="0.0000" />
                </label>
                <label className="inventory-full-field">{t.reason}
                  <input value={reason}
                    onChange={(event) => { setReason(event.target.value); adjustmentRequestKey.current = null; }}
                    maxLength={300} required />
                </label>
              </div>
              {products.length === 0 && <p className="inventory-hint">{t.noProducts}</p>}
              {warehouses.length === 0 && <p className="inventory-hint">{t.noWarehouses}</p>}
              <p className="inventory-hint">{t.negative}</p>
              <button className="primary-button" disabled={busy || products.length === 0 || warehouses.length === 0}>
                {t.saveAdjustment}
              </button>
            </form>
          )}
        </>
      )}

      <div className="inventory-section-heading">
        <h2>{t.movements}</h2>
        <span>{movements.length}</span>
      </div>
      {loading ? <div className="inventory-empty">{t.loading}</div> : movements.length === 0 ? (
        <div className="inventory-empty"><Boxes size={22} /><strong>{t.noMovements}</strong></div>
      ) : (
        <div className="inventory-movement-list">
          {movements.map((movement) => (
            <article key={movement.id} className="inventory-movement-row">
              <div>
                <strong>{t[movementLabels[movement.movement_type]] ?? movement.movement_type}</strong>
                <small>{movement.reason ?? movement.source_type} · {new Date(movement.occurred_at).toLocaleString(locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ")}</small>
              </div>
              <span dir="ltr" className={movement.quantity_delta.startsWith("-") ? "inventory-negative" : "inventory-positive"}>
                {movement.quantity_delta}
              </span>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
