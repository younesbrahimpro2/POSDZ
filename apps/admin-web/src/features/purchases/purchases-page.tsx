"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import {
  Check, ChevronDown, FileText, Plus, RefreshCw, Truck, Warehouse, X,
} from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";
import { SupplierStatementPanel } from "@/features/purchases/supplier-statement-panel";

type Locale = "ar" | "fr" | "en";
type Branch = { id: string; code: string; name: string; is_active: boolean };
type Product = {
  id: string;
  sku: string;
  name: string;
  unit_code: string;
  is_active: boolean;
};
type Warehouse = { id: string; branch_id: string; code: string; name: string; is_active: boolean };
type Supplier = {
  id: string;
  code: string;
  legal_name: string;
  phone: string | null;
  email: string | null;
  tax_identifier: string | null;
  is_active: boolean;
};
type PurchaseItem = {
  id: string;
  product_id: string;
  sku: string;
  product_name: string;
  quantity_ordered: string;
  quantity_received: string;
  unit_cost: string;
  tax_amount: string;
};
type Purchase = {
  id: string;
  branch_id: string;
  supplier_id: string;
  supplier_name: string;
  document_number: string | null;
  status: "draft" | "ordered" | "part_received" | "received" | "cancelled";
  currency_code: string;
  subtotal: string;
  tax_total: string;
  total_amount: string;
  created_at: string;
  received_at: string | null;
  items: PurchaseItem[];
};
type PurchaseSummary = Omit<Purchase, "items"> & { item_count: number };
type ReceiptItem = {
  id: string;
  purchase_item_id: string;
  product_id: string;
  product_name: string;
  quantity_received: string;
  unit_cost: string;
  subtotal: string;
  tax_amount: string;
  total_amount: string;
};
type Receipt = {
  id: string;
  purchase_id: string;
  receipt_number: string;
  warehouse_id: string;
  journal_entry_id: string;
  supplier_delivery_note: string | null;
  subtotal: string;
  tax_total: string;
  total_amount: string;
  created_at: string;
  items: ReceiptItem[];
};
type DraftLine = {
  row: number;
  product_id: string;
  quantity_ordered: string;
  unit_cost: string;
  tax_amount: string;
};
type ReceiveLine = { purchase_item_id: string; product_name: string; remaining: string; quantity_received: string };

const messages: Record<Locale, Record<string, string>> = {
  ar: {
    title: "الموردون والمشتريات",
    subtitle: "إدارة الموردين وطلبات الشراء واستلام البضائع إلى المخازن.",
    suppliers: "الموردون", addSupplier: "إضافة مورد", supplierCode: "رمز المورد",
    supplierName: "اسم المورد القانوني", phone: "الهاتف", saveSupplier: "حفظ المورد",
    supplierCreated: "تم تسجيل المورد.", orders: "طلبات الشراء",
    createOrder: "طلب شراء جديد", branch: "الفرع", supplier: "المورد",
    documentNumber: "رقم فاتورة المورد / المرجع", product: "المنتج",
    quantity: "الكمية المطلوبة", unitCost: "تكلفة الوحدة (دج)",
    taxAmount: "الضريبة (دج)", addLine: "إضافة منتج", removeLine: "حذف",
    saveOrder: "حفظ كطلب مسودة", orderCreated: "تم إنشاء طلب الشراء.",
    noSuppliers: "لا يوجد موردون بعد.", noOrders: "لا توجد طلبات شراء بعد.",
    noBranches: "أنشئ فرعاً أولاً.", noProducts: "أضف منتجات أولاً.",
    loading: "جارٍ تحميل بيانات المشتريات...", refresh: "تحديث",
    view: "التفاصيل", status: "الحالة", date: "التاريخ", total: "الإجمالي",
    itemCount: "عدد المنتجات", draft: "مسودة", ordered: "مؤكد",
    part_received: "استلام جزئي", received: "مستلم بالكامل", cancelled: "ملغى",
    details: "تفاصيل طلب الشراء", confirm: "تأكيد الطلب", cancel: "إلغاء الطلب",
    cancelSuccess: "تم إلغاء طلب الشراء.",
    confirmSuccess: "تم تأكيد طلب الشراء.", receive: "استلام البضائع",
    warehouse: "المخزن المستلم", deliveryNote: "رقم وصل التسليم",
    receivedQuantity: "كمية الاستلام الآن", remaining: "المتبقي",
    postReceipt: "تسجيل الاستلام وترحيل القيد", receiptSuccess: "تم تسجيل الاستلام وترحيل القيد.",
    receipts: "سجلات الاستلام", receipt: "وصل الاستلام",
    journal: "رقم القيد المحاسبي", noReceipts: "لا توجد عمليات استلام لهذا الطلب.",
    closedOrder: "لا يمكن استلام طلب ملغى أو غير مؤكد.",
    noWarehouse: "لا يوجد مخزن نشط تابع لهذا الفرع.",
    required: "أكمل الحقول المطلوبة.", failed: "تعذر تنفيذ العملية.",
    retryHint: "تحقق من إعداد حساب الموردين المستحق والفترة المحاسبية المفتوحة قبل الاستلام.",
    close: "إغلاق", active: "نشط", inactive: "غير نشط",
    selectSupplier: "اختر المورد", selectProduct: "اختر المنتج",
    selectBranch: "اختر الفرع", selectWarehouse: "اختر المخزن",
    summary: "ملخص الطلب", subtotal: "دون الضريبة", tax: "الضريبة",
  },
  fr: {
    title: "Fournisseurs et achats",
    subtitle: "Gérez les fournisseurs, les commandes et la réception des marchandises.",
    suppliers: "Fournisseurs", addSupplier: "Ajouter un fournisseur", supplierCode: "Code fournisseur",
    supplierName: "Raison sociale", phone: "Téléphone", saveSupplier: "Enregistrer",
    supplierCreated: "Fournisseur créé.", orders: "Commandes d'achat",
    createOrder: "Nouvelle commande", branch: "Établissement", supplier: "Fournisseur",
    documentNumber: "Référence du document fournisseur", product: "Produit",
    quantity: "Quantité commandée", unitCost: "Coût unitaire (DZD)",
    taxAmount: "Taxe (DZD)", addLine: "Ajouter un produit", removeLine: "Supprimer",
    saveOrder: "Enregistrer en brouillon", orderCreated: "Commande créée.",
    noSuppliers: "Aucun fournisseur.", noOrders: "Aucune commande.",
    noBranches: "Créez d'abord un établissement.", noProducts: "Ajoutez d'abord des produits.",
    loading: "Chargement des achats...", refresh: "Actualiser",
    view: "Détails", status: "Statut", date: "Date", total: "Total",
    itemCount: "Articles", draft: "Brouillon", ordered: "Confirmée",
    part_received: "Partiellement reçue", received: "Entièrement reçue", cancelled: "Annulée",
    details: "Détails de la commande", confirm: "Confirmer la commande",
    cancel: "Annuler la commande", cancelSuccess: "Commande annulée.",
    confirmSuccess: "Commande confirmée.", receive: "Réceptionner",
    warehouse: "Entrepôt de réception", deliveryNote: "Bon de livraison",
    receivedQuantity: "Quantité reçue maintenant", remaining: "Restant",
    postReceipt: "Enregistrer la réception et comptabiliser",
    receiptSuccess: "Réception enregistrée et écriture comptabilisée.",
    receipts: "Historique des réceptions", receipt: "Bon de réception",
    journal: "Écriture comptable", noReceipts: "Aucune réception pour cette commande.",
    closedOrder: "Seules les commandes confirmées peuvent être réceptionnées.",
    noWarehouse: "Aucun entrepôt actif pour cet établissement.",
    required: "Veuillez renseigner les champs requis.", failed: "Opération impossible.",
    retryHint: "Vérifiez le compte fournisseur et la période comptable ouverte avant la réception.",
    close: "Fermer", active: "Actif", inactive: "Inactif",
    selectSupplier: "Choisir un fournisseur", selectProduct: "Choisir un produit",
    selectBranch: "Choisir un établissement", selectWarehouse: "Choisir un entrepôt",
    summary: "Résumé", subtotal: "Hors taxe", tax: "Taxe",
  },
  en: {
    title: "Suppliers and purchasing",
    subtitle: "Manage suppliers, purchase orders and stock receipts into warehouses.",
    suppliers: "Suppliers", addSupplier: "Add supplier", supplierCode: "Supplier code",
    supplierName: "Legal supplier name", phone: "Phone", saveSupplier: "Save supplier",
    supplierCreated: "Supplier created.", orders: "Purchase orders",
    createOrder: "New purchase order", branch: "Branch", supplier: "Supplier",
    documentNumber: "Supplier invoice / reference", product: "Product",
    quantity: "Quantity ordered", unitCost: "Unit cost (DZD)",
    taxAmount: "Tax (DZD)", addLine: "Add product", removeLine: "Remove",
    saveOrder: "Save as draft", orderCreated: "Purchase order created.",
    noSuppliers: "No suppliers yet.", noOrders: "No purchase orders yet.",
    noBranches: "Create a branch first.", noProducts: "Add products first.",
    loading: "Loading purchasing data...", refresh: "Refresh",
    view: "Details", status: "Status", date: "Date", total: "Total",
    itemCount: "Items", draft: "Draft", ordered: "Confirmed",
    part_received: "Partially received", received: "Fully received", cancelled: "Cancelled",
    details: "Purchase order details", confirm: "Confirm order",
    cancel: "Cancel order", cancelSuccess: "Purchase order cancelled.",
    confirmSuccess: "Purchase order confirmed.", receive: "Receive goods",
    warehouse: "Receiving warehouse", deliveryNote: "Supplier delivery note",
    receivedQuantity: "Quantity received now", remaining: "Remaining",
    postReceipt: "Record receipt and post journal", receiptSuccess: "Receipt recorded and journal posted.",
    receipts: "Receipt history", receipt: "Goods receipt",
    journal: "Journal entry", noReceipts: "No receipts recorded for this order.",
    closedOrder: "Only confirmed purchase orders can receive stock.",
    noWarehouse: "No active warehouse belongs to this branch.",
    required: "Complete the required fields.", failed: "The operation could not be completed.",
    retryHint: "Before receiving, configure the accounts payable account and an open accounting period.",
    close: "Close", active: "Active", inactive: "Inactive",
    selectSupplier: "Select a supplier", selectProduct: "Select a product",
    selectBranch: "Select a branch", selectWarehouse: "Select a warehouse",
    summary: "Order summary", subtotal: "Subtotal", tax: "Tax",
  },
};

type Props = { locale: Locale };

function newIdempotencyKey() {
  return crypto.randomUUID();
}

function quantityRemaining(ordered: string, received: string) {
  const difference = Math.round(Number(ordered) * 1000) - Math.round(Number(received) * 1000);
  return (difference / 1000).toFixed(3).replace(/\.000$/, "");
}

function formatMoney(value: string | number, locale: Locale) {
  const number = Number(value);
  return new Intl.NumberFormat(
    locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ",
    { style: "currency", currency: "DZD", maximumFractionDigits: 2 },
  ).format(Number.isFinite(number) ? number : 0);
}

function formatDate(value: string, locale: Locale) {
  return new Intl.DateTimeFormat(
    locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ",
    { dateStyle: "medium" },
  ).format(new Date(value));
}

export function PurchasesPage({ locale }: Props) {
  const t = messages[locale];
  const { apiFetch, user } = useAuth();
  const canWrite = ["owner", "admin", "manager", "stock_manager"].includes(user?.role ?? "");
  const canSettle = ["owner", "admin", "manager", "accountant"].includes(user?.role ?? "");
  const canCashSettle = ["owner", "admin", "manager"].includes(user?.role ?? "");
  const [selectedSupplier, setSelectedSupplier] = useState<Supplier | null>(null);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [orders, setOrders] = useState<PurchaseSummary[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<Purchase | null>(null);
  const [receipts, setReceipts] = useState<Receipt[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const [supplierOpen, setSupplierOpen] = useState(false);
  const [supplierCode, setSupplierCode] = useState("");
  const [supplierName, setSupplierName] = useState("");
  const [supplierPhone, setSupplierPhone] = useState("");
  const [branchId, setBranchId] = useState("");
  const [supplierId, setSupplierId] = useState("");
  const [documentNumber, setDocumentNumber] = useState("");
  const [draftLines, setDraftLines] = useState<DraftLine[]>([
    { row: 1, product_id: "", quantity_ordered: "1", unit_cost: "", tax_amount: "0" },
  ]);
  const [nextLine, setNextLine] = useState(2);
  const [receivingOpen, setReceivingOpen] = useState(false);
  const [receiveWarehouse, setReceiveWarehouse] = useState("");
  const [deliveryNote, setDeliveryNote] = useState("");
  const [receiveLines, setReceiveLines] = useState<ReceiveLine[]>([]);
  const purchaseKey = useRef<string | null>(null);
  const receiptKey = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadData() {
      try {
        const [branchResponse, productResponse, warehouseResponse, supplierResponse, orderResponse] =
          await Promise.all([
            apiFetch("/branches"),
            apiFetch("/products?page=1&page_size=100&active_only=true"),
            apiFetch("/inventory/warehouses"),
            apiFetch("/purchases/suppliers"),
            apiFetch("/purchases?limit=100"),
          ]);
        if (
          !branchResponse.ok || !productResponse.ok || !warehouseResponse.ok
          || !supplierResponse.ok || !orderResponse.ok
        ) {
          throw new Error(t.failed);
        }
        const [branchData, productData, warehouseData, supplierData, orderData] = await Promise.all([
          branchResponse.json() as Promise<Branch[]>,
          productResponse.json() as Promise<{ items: Product[] }>,
          warehouseResponse.json() as Promise<Warehouse[]>,
          supplierResponse.json() as Promise<Supplier[]>,
          orderResponse.json() as Promise<PurchaseSummary[]>,
        ]);
        if (!active) return;
        setBranches(branchData.filter((item) => item.is_active));
        setProducts(productData.items.filter((item) => item.is_active));
        setWarehouses(warehouseData.filter((item) => item.is_active));
        setSuppliers(supplierData);
        setOrders(orderData);
        setBranchId((current) => current || branchData.find((item) => item.is_active)?.id || "");
        setSupplierId((current) => current || supplierData.find((item) => item.is_active)?.id || "");
        setReceiveWarehouse((current) => current || warehouseData.find((item) => item.is_active)?.id || "");
        setError("");
      } catch (cause) {
        if (!active) return;
        setError(cause instanceof Error ? cause.message : t.failed);
      } finally {
        if (active) setLoading(false);
      }
    }
    void loadData();
    return () => { active = false; };
  }, [apiFetch, reload, t.failed]);

  async function loadOrderDetails(orderId: string) {
    const [orderResponse, receiptResponse] = await Promise.all([
      apiFetch("/purchases/" + orderId),
      apiFetch("/purchases/" + orderId + "/receipts"),
    ]);
    if (!orderResponse.ok) throw new Error(t.failed);
    const orderData = await orderResponse.json() as Purchase;
    const receiptData = receiptResponse.ok ? await receiptResponse.json() as Receipt[] : [];
    setSelectedOrder(orderData);
    setReceipts(receiptData);
    setReceiveWarehouse((current) => (
      warehouses.find((warehouse) => warehouse.id === current && warehouse.branch_id === orderData.branch_id)?.id
      ?? warehouses.find((warehouse) => warehouse.branch_id === orderData.branch_id)?.id
      ?? ""
    ));
  }

  async function createSupplier(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!supplierCode.trim() || !supplierName.trim()) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/purchases/suppliers", {
        method: "POST",
        body: JSON.stringify({
          code: supplierCode.trim(),
          legal_name: supplierName.trim(),
          phone: supplierPhone.trim() || null,
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      const saved = await response.json() as Supplier;
      setSupplierCode("");
      setSupplierName("");
      setSupplierPhone("");
      setSupplierId(saved.id);
      setSupplierOpen(false);
      setNotice(t.supplierCreated);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  function updateDraftLine(row: number, field: keyof Omit<DraftLine, "row">, value: string) {
    purchaseKey.current = null;
    setDraftLines((current) => current.map((line) => (
      line.row === row ? { ...line, [field]: value } : line
    )));
  }

  function addDraftLine() {
    purchaseKey.current = null;
    setDraftLines((current) => [
      ...current,
      { row: nextLine, product_id: "", quantity_ordered: "1", unit_cost: "", tax_amount: "0" },
    ]);
    setNextLine((value) => value + 1);
  }

  async function createPurchase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (
      !branchId || !supplierId || draftLines.length === 0
      || draftLines.some((line) => !line.product_id || !line.quantity_ordered.trim() || !line.unit_cost.trim())
    ) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    const key = purchaseKey.current ?? newIdempotencyKey();
    purchaseKey.current = key;
    try {
      const response = await apiFetch("/purchases", {
        method: "POST",
        headers: { "Idempotency-Key": key },
        body: JSON.stringify({
          branch_id: branchId,
          supplier_id: supplierId,
          document_number: documentNumber.trim() || null,
          items: draftLines.map((line) => ({
            product_id: line.product_id,
            quantity_ordered: line.quantity_ordered.trim(),
            unit_cost: line.unit_cost.trim(),
            tax_amount: line.tax_amount.trim() || "0",
          })),
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      const created = await response.json() as Purchase;
      purchaseKey.current = null;
      setDocumentNumber("");
      setDraftLines([{ row: nextLine, product_id: "", quantity_ordered: "1", unit_cost: "", tax_amount: "0" }]);
      setNextLine((value) => value + 1);
      setNotice(t.orderCreated);
      setLoading(true);
      setReload((value) => value + 1);
      await loadOrderDetails(created.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function confirmOrder() {
    if (!selectedOrder) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/purchases/" + selectedOrder.id + "/order", { method: "POST" });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      await loadOrderDetails(selectedOrder.id);
      setNotice(t.confirmSuccess);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function cancelOrder() {
    if (!selectedOrder) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch(
        "/purchases/" + selectedOrder.id + "/cancel",
        { method: "POST" },
      );
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      await loadOrderDetails(selectedOrder.id);
      setNotice(t.cancelSuccess);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  function startReceiving() {
    if (!selectedOrder) return;
    const eligible = warehouses.filter((item) => item.branch_id === selectedOrder.branch_id && item.is_active);
    if (eligible.length === 0) {
      setError(t.noWarehouse);
      return;
    }
    setReceiveWarehouse((current) => (
      eligible.some((item) => item.id === current) ? current : eligible[0].id
    ));
    setReceiveLines(
      selectedOrder.items
        .map((item) => {
          const remaining = quantityRemaining(item.quantity_ordered, item.quantity_received);
          return {
            purchase_item_id: item.id,
            product_name: item.product_name,
            remaining,
            quantity_received: Number(remaining) > 0 ? remaining : "",
          };
        })
        .filter((item) => Number(item.remaining) > 0),
    );
    receiptKey.current = null;
    setDeliveryNote("");
    setReceivingOpen(true);
  }

  async function receivePurchase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedOrder || !receiveWarehouse || !receiveLines.some((line) => line.quantity_received.trim())) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    const key = receiptKey.current ?? newIdempotencyKey();
    receiptKey.current = key;
    try {
      const response = await apiFetch("/purchases/" + selectedOrder.id + "/receipts", {
        method: "POST",
        headers: { "Idempotency-Key": key },
        body: JSON.stringify({
          warehouse_id: receiveWarehouse,
          supplier_delivery_note: deliveryNote.trim() || null,
          items: receiveLines
            .filter((line) => line.quantity_received.trim())
            .map((line) => ({
              purchase_item_id: line.purchase_item_id,
              quantity_received: line.quantity_received.trim(),
            })),
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      const receipt = await response.json() as Receipt;
      receiptKey.current = null;
      setReceivingOpen(false);
      await loadOrderDetails(selectedOrder.id);
      setNotice(t.receiptSuccess);
      setReload((value) => value + 1);
      setReceipts((current) => [receipt, ...current.filter((item) => item.id !== receipt.id)]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  const statusLabel = (status: Purchase["status"]) => t[status] ?? status;
  const activeSuppliers = suppliers.filter((supplier) => supplier.is_active);
  const activeBranches = branches.filter((branch) => branch.is_active);
  const selectedWarehouses = selectedOrder
    ? warehouses.filter((warehouse) => warehouse.branch_id === selectedOrder.branch_id && warehouse.is_active)
    : warehouses;

  return (
    <section className="purchases-workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="purchases-heading">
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
      {error && (
        <div className="auth-error" role="alert">
          <span>{error}</span>
          {error.includes("accounting") || error.includes("accounts payable") || error.includes("period")
            ? <small>{t.retryHint}</small>
            : null}
        </div>
      )}
      {loading && <div className="purchases-empty">{t.loading}</div>}

      <div className="purchases-supplier-strip">
        <div className="purchases-section-title">
          <div><Truck size={18} /><h2>{t.suppliers}</h2></div>
          <span>{suppliers.length}</span>
        </div>
        {canWrite ? (
          <button className="secondary-button" type="button" onClick={() => setSupplierOpen((value) => !value)}>
            {supplierOpen ? <X size={15} /> : <Plus size={15} />}{t.addSupplier}
          </button>
        ) : null}
      </div>

      {supplierOpen && canWrite && (
        <form className="purchases-form-panel" onSubmit={createSupplier}>
          <div className="purchases-form-grid">
            <label>{t.supplierCode}
              <input value={supplierCode} onChange={(event) => setSupplierCode(event.target.value)}
                maxLength={40} required />
            </label>
            <label>{t.supplierName}
              <input value={supplierName} onChange={(event) => setSupplierName(event.target.value)}
                maxLength={200} required />
            </label>
            <label>{t.phone}
              <input value={supplierPhone} onChange={(event) => setSupplierPhone(event.target.value)}
                maxLength={40} />
            </label>
          </div>
          <button className="primary-button" disabled={busy}><Plus size={15} />{t.saveSupplier}</button>
        </form>
      )}

      <div className="purchases-supplier-list">
        {suppliers.length === 0 && !loading ? <div className="purchases-empty">{t.noSuppliers}</div> : null}
        {suppliers.slice(0, 8).map((supplier) => (
          <article key={supplier.id} className={"purchases-supplier-card" + (!supplier.is_active ? " is-inactive" : "")}>
            <strong>{supplier.legal_name}</strong>
            <span>{supplier.code}</span>
            {supplier.phone ? <small dir="ltr">{supplier.phone}</small> : null}
            <button className="purchases-statement-link" type="button"
              onClick={() => setSelectedSupplier(supplier)}>
              {locale === "ar" ? "كشف الحساب والتسديد" : locale === "fr" ? "Relevé et règlement" : "Statement & payment"}
            </button>
          </article>
        ))}
      </div>

      {selectedSupplier ? (
        <SupplierStatementPanel
          key={selectedSupplier.id}
          supplier={{
            id: selectedSupplier.id,
            code: selectedSupplier.code,
            legal_name: selectedSupplier.legal_name,
          }}
          branches={branches}
          locale={locale}
          canSettle={canSettle}
          canCashSettle={canCashSettle}
          onClose={() => setSelectedSupplier(null)}
        />
      ) : null}

      <div className="purchases-layout">
        <div className="purchases-left-column">
          {canWrite && (
            <form className="purchases-form-panel" onSubmit={createPurchase}>
              <div className="purchases-panel-heading">
                <div><FileText size={18} /><h2>{t.createOrder}</h2></div>
              </div>
              <div className="purchases-form-grid">
                <label>{t.branch}
                  <select value={branchId} onChange={(event) => { setBranchId(event.target.value); purchaseKey.current = null; }} required>
                    <option value="">{t.selectBranch}</option>
                    {activeBranches.map((branch) => <option key={branch.id} value={branch.id}>{branch.code} — {branch.name}</option>)}
                  </select>
                </label>
                <label>{t.supplier}
                  <select value={supplierId} onChange={(event) => { setSupplierId(event.target.value); purchaseKey.current = null; }} required>
                    <option value="">{t.selectSupplier}</option>
                    {activeSuppliers.map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.code} — {supplier.legal_name}</option>)}
                  </select>
                </label>
                <label className="purchases-field-wide">{t.documentNumber}
                  <input value={documentNumber} onChange={(event) => { setDocumentNumber(event.target.value); purchaseKey.current = null; }}
                    maxLength={120} />
                </label>
              </div>
              <div className="purchases-line-heading">
                <strong>{t.product}</strong>
                <span>{draftLines.length}</span>
              </div>
              <div className="purchases-draft-lines">
                {draftLines.map((line) => (
                  <div className="purchases-draft-line" key={line.row}>
                    <label className="purchases-field-wide">{t.product}
                      <select value={line.product_id}
                        onChange={(event) => updateDraftLine(line.row, "product_id", event.target.value)} required>
                        <option value="">{t.selectProduct}</option>
                        {products.map((product) => (
                          <option key={product.id} value={product.id}
                            disabled={draftLines.some((other) => (
                              other.row !== line.row && other.product_id === product.id
                            ))}>
                            {product.sku} — {product.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>{t.quantity}
                      <input inputMode="decimal" value={line.quantity_ordered}
                        onChange={(event) => updateDraftLine(line.row, "quantity_ordered", event.target.value)} required />
                    </label>
                    <label>{t.unitCost}
                      <input inputMode="decimal" value={line.unit_cost}
                        onChange={(event) => updateDraftLine(line.row, "unit_cost", event.target.value)} required />
                    </label>
                    <label>{t.taxAmount}
                      <input inputMode="decimal" value={line.tax_amount}
                        onChange={(event) => updateDraftLine(line.row, "tax_amount", event.target.value)} />
                    </label>
                    {draftLines.length > 1 && (
                      <button className="icon-button purchases-remove-line" type="button"
                        aria-label={t.removeLine} onClick={() => {
                          purchaseKey.current = null;
                          setDraftLines((current) => current.filter((item) => item.row !== line.row));
                        }}>
                        <X size={15} />
                      </button>
                    )}
                  </div>
                ))}
              </div>
              <div className="purchases-form-actions">
                <button className="secondary-button" type="button" onClick={addDraftLine}>
                  <Plus size={15} />{t.addLine}
                </button>
                <button className="primary-button" disabled={busy || !activeBranches.length || !activeSuppliers.length || !products.length}>
                  <FileText size={15} />{t.saveOrder}
                </button>
              </div>
              {activeBranches.length === 0 ? <p className="purchases-inline-note">{t.noBranches}</p> : null}
              {products.length === 0 ? <p className="purchases-inline-note">{t.noProducts}</p> : null}
            </form>
          )}

          <section className="purchases-orders-panel">
            <div className="purchases-panel-heading">
              <div><FileText size={18} /><h2>{t.orders}</h2></div>
              <span>{orders.length}</span>
            </div>
            {orders.length === 0 && !loading ? <div className="purchases-empty">{t.noOrders}</div> : null}
            <div className="purchases-order-list">
              {orders.map((order) => (
                <button type="button" key={order.id}
                  className={"purchases-order-row" + (selectedOrder?.id === order.id ? " is-selected" : "")}
                  onClick={() => {
                    setError("");
                    void loadOrderDetails(order.id).catch((cause) => {
                      setError(cause instanceof Error ? cause.message : t.failed);
                    });
                  }}>
                  <span className="purchases-order-main">
                    <strong>{order.document_number || order.supplier_name}</strong>
                    <small>{order.supplier_name} · {formatDate(order.created_at, locale)}</small>
                  </span>
                  <span className="purchases-order-total">{formatMoney(order.total_amount, locale)}</span>
                  <span className={"purchases-status status-" + order.status}>{statusLabel(order.status)}</span>
                  <ChevronDown size={15} />
                </button>
              ))}
            </div>
          </section>
        </div>

        <div className="purchases-right-column">
          {selectedOrder ? (
            <section className="purchases-detail-panel">
              <div className="purchases-panel-heading">
                <div><FileText size={18} /><h2>{t.details}</h2></div>
                <button className="icon-button" type="button" aria-label={t.close}
                  onClick={() => { setSelectedOrder(null); setReceipts([]); }}>
                  <X size={15} />
                </button>
              </div>
              <div className="purchases-detail-meta">
                <div><span>{t.supplier}</span><strong>{selectedOrder.supplier_name}</strong></div>
                <div><span>{t.date}</span><strong>{formatDate(selectedOrder.created_at, locale)}</strong></div>
                <div><span>{t.status}</span><strong className={"purchases-status status-" + selectedOrder.status}>{statusLabel(selectedOrder.status)}</strong></div>
              </div>
              <div className="purchases-item-table-wrap">
                <table className="purchases-item-table">
                  <thead><tr><th>{t.product}</th><th>{t.quantity}</th><th>{t.receivedQuantity}</th><th>{t.unitCost}</th></tr></thead>
                  <tbody>
                    {selectedOrder.items.map((item) => (
                      <tr key={item.id}>
                        <td><strong>{item.product_name}</strong><small>{item.sku}</small></td>
                        <td>{item.quantity_ordered}</td>
                        <td>{item.quantity_received}</td>
                        <td>{formatMoney(item.unit_cost, locale)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="purchases-total-summary">
                <div><span>{t.subtotal}</span><strong>{formatMoney(selectedOrder.subtotal, locale)}</strong></div>
                <div><span>{t.tax}</span><strong>{formatMoney(selectedOrder.tax_total, locale)}</strong></div>
                <div className="purchases-grand-total"><span>{t.total}</span><strong>{formatMoney(selectedOrder.total_amount, locale)}</strong></div>
              </div>
              {canWrite && selectedOrder.status === "draft" && (
                <button className="primary-button purchases-action" type="button" disabled={busy}
                  onClick={() => void confirmOrder()}>
                  <Check size={15} />{t.confirm}
                </button>
              )}
              {canWrite && ["draft", "ordered"].includes(selectedOrder.status) && (
                <button className="secondary-button purchases-action" type="button" disabled={busy}
                  onClick={() => void cancelOrder()}>
                  <X size={15} />{t.cancel}
                </button>
              )}
              {canWrite && ["ordered", "part_received"].includes(selectedOrder.status) && (
                <button className="primary-button purchases-action" type="button" disabled={busy}
                  onClick={startReceiving}>
                  <Warehouse size={15} />{t.receive}
                </button>
              )}

              <div className="purchases-receipts">
                <div className="purchases-line-heading"><strong>{t.receipts}</strong><span>{receipts.length}</span></div>
                {receipts.length === 0 ? <p className="purchases-inline-note">{t.noReceipts}</p> : null}
                {receipts.map((receipt) => (
                  <article className="purchases-receipt-card" key={receipt.id}>
                    <div><strong>{receipt.receipt_number}</strong><small>{formatDate(receipt.created_at, locale)}</small></div>
                    <strong>{formatMoney(receipt.total_amount, locale)}</strong>
                    <small>{t.journal}: {receipt.journal_entry_id.slice(0, 8).toUpperCase()}</small>
                    <ul>
                      {receipt.items.map((item) => (
                        <li key={item.id}>{item.product_name} · {item.quantity_received}</li>
                      ))}
                    </ul>
                  </article>
                ))}
              </div>
            </section>
          ) : (
            <section className="purchases-detail-placeholder">
              <span><Truck size={28} /></span>
              <h2>{t.details}</h2>
              <p>{t.noOrders}</p>
            </section>
          )}
        </div>
      </div>

      {receivingOpen && selectedOrder ? (
        <div className="purchases-modal-backdrop" role="presentation">
          <form className="purchases-receive-modal" onSubmit={receivePurchase}>
            <div className="purchases-panel-heading">
              <div><Warehouse size={18} /><h2>{t.receive}</h2></div>
              <button className="icon-button" type="button" aria-label={t.close}
                onClick={() => setReceivingOpen(false)}><X size={15} /></button>
            </div>
            <label>{t.warehouse}
              <select value={receiveWarehouse} onChange={(event) => {
                setReceiveWarehouse(event.target.value);
                receiptKey.current = null;
              }} required>
                <option value="">{t.selectWarehouse}</option>
                {selectedWarehouses.map((warehouse) => (
                  <option key={warehouse.id} value={warehouse.id}>{warehouse.code} — {warehouse.name}</option>
                ))}
              </select>
            </label>
            <label>{t.deliveryNote}
              <input value={deliveryNote} onChange={(event) => {
                setDeliveryNote(event.target.value);
                receiptKey.current = null;
              }} maxLength={120} />
            </label>
            <div className="purchases-receive-lines">
              {receiveLines.map((line) => (
                <div className="purchases-receive-line" key={line.purchase_item_id}>
                  <div><strong>{line.product_name}</strong><small>{t.remaining}: {line.remaining}</small></div>
                  <label>{t.receivedQuantity}
                    <input inputMode="decimal" min="0.001" max={line.remaining} step="0.001"
                      value={line.quantity_received}
                      onChange={(event) => {
                        receiptKey.current = null;
                        setReceiveLines((current) => current.map((item) => (
                          item.purchase_item_id === line.purchase_item_id
                            ? { ...item, quantity_received: event.target.value }
                            : item
                        )));
                      }} />
                  </label>
                </div>
              ))}
            </div>
            <div className="purchases-form-actions">
              <button className="secondary-button" type="button" onClick={() => setReceivingOpen(false)}>
                {t.close}
              </button>
              <button className="primary-button" disabled={busy || !receiveWarehouse}>
                <Check size={15} />{t.postReceipt}
              </button>
            </div>
          </form>
        </div>
      ) : null}
    </section>
  );
}
