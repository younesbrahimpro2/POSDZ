"use client";

import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { Minus, Plus, Printer, Search, ShoppingCart, Trash2 } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

type Locale = "ar" | "fr" | "en";
type Product = {
  id: string;
  sku: string;
  barcode: string | null;
  name: string;
  unit_code: string;
  selling_price: string;
  cost_price: string | null;
  tax_rule_id: string | null;
};
type TaxRule = { id: string; code: string; rate: string; valid_from: string; valid_until: string | null; is_active: boolean };
type Register = { id: string; branch_id: string; name: string; code: string };
type CashSession = { id: string; register_id: string; register_name: string; expected_closing_amount: string };
type Warehouse = { id: string; branch_id: string; name: string; code: string };
type CartLine = { product_id: string; quantity: number };
type PaymentMethod = "cash" | "bank_transfer" | "tpe";
type PaymentDraft = {
  id: string;
  method: PaymentMethod;
  amount: string;
  providerName: string;
  terminalReference: string;
  transactionReference: string;
};
type CheckoutResult = {
  id: string;
  receipt_number: string;
  total_amount: string;
  subtotal: string;
  discount_total: string;
  tax_total: string;
  total_cost: string;
  created_at: string;
  items: Array<{
    id: string;
    name: string;
    sku: string;
    quantity: string;
    unit_price: string;
    tax_amount: string;
    line_total: string;
  }>;
  payments: Array<{ method: string; amount: string; state: string }>;
};

const messages: Record<Locale, Record<string, string>> = {
  ar: {
    title: "نقطة البيع", subtitle: "امسح الباركود أو ابحث عن المنتج لإضافته إلى السلة.",
    search: "اسم المنتج أو الرمز أو الباركود", products: "المنتجات",
    cart: "سلة البيع", emptyCart: "السلة فارغة", add: "إضافة",
    quantity: "الكمية", remove: "حذف", subtotal: "المجموع قبل الضريبة",
    tax: "الضريبة", total: "الإجمالي", registerSession: "جلسة الكاشير",
    warehouse: "المخزن", paymentMethod: "طريقة الدفع", cash: "نقداً",
    transfer: "تحويل بنكي", tpe: "بطاقة عبر TPE",
    provider: "البنك أو المزود (اختياري)", terminalRef: "مرجع جهاز TPE",
    transactionRef: "رقم العملية / مرجع التحويل",
    checkout: "تأكيد البيع وطباعة الفاتورة", loading: "جارٍ التحميل...", addPayment: "إضافة وسيلة دفع", removePayment: "حذف وسيلة الدفع", paymentMismatch: "مجموع الدفعات يجب أن يساوي إجمالي الفاتورة.",
    noProducts: "لا توجد منتجات مطابقة", noSession: "افتح جلسة صندوق أولاً",
    noWarehouse: "لا يوجد مخزن لهذا الفرع", failed: "تعذر إتمام البيع.",
    required: "اختر جلسة ومخزناً وأضف منتجاً وأكمل مراجع الدفع المطلوبة.",
    paymentHint: "يُسجل التحويل وTPE بعد أن يتحقق الكاشير من مرجع العملية في القناة الخارجية.",
    success: "تم إتمام البيع وترحيل القيد المحاسبي.",
    receipt: "الفاتورة", receiptNo: "رقم الفاتورة", print: "طباعة",
    closeReceipt: "إغلاق", stock: "المتوفر", noCost: "لا يوجد أساس تكلفة مسجل لهذا المنتج.",
    missingPeriod: "أنشئ فترة محاسبية مفتوحة تغطي تاريخ اليوم.",
  },
  fr: {
    title: "Point de vente", subtitle: "Scannez un code-barres ou recherchez un produit pour l'ajouter au panier.",
    search: "Nom, référence ou code-barres", products: "Produits",
    cart: "Panier", emptyCart: "Panier vide", add: "Ajouter",
    quantity: "Quantité", remove: "Retirer", subtotal: "Sous-total hors taxe",
    tax: "TVA", total: "Total", registerSession: "Session de caisse",
    warehouse: "Entrepôt", paymentMethod: "Mode de paiement", cash: "Espèces",
    transfer: "Virement", tpe: "Carte via TPE",
    provider: "Banque ou prestataire (facultatif)", terminalRef: "Référence TPE",
    transactionRef: "Référence de transaction / virement",
    checkout: "Valider la vente et imprimer", loading: "Chargement...", addPayment: "Ajouter un paiement", removePayment: "Supprimer le paiement", paymentMismatch: "La somme des paiements doit correspondre au total.",
    noProducts: "Aucun produit correspondant", noSession: "Ouvrez d'abord une session de caisse",
    noWarehouse: "Aucun entrepôt pour cet établissement", failed: "Vente impossible.",
    required: "Sélectionnez une session, un entrepôt, un produit et les références requises.",
    paymentHint: "Le virement et le TPE sont enregistrés manuellement après vérification de la référence externe.",
    success: "Vente finalisée et écriture comptable validée.",
    receipt: "Ticket", receiptNo: "Numéro du ticket", print: "Imprimer",
    closeReceipt: "Fermer", stock: "Disponible", noCost: "Aucun coût de stock n'est enregistré pour ce produit.",
    missingPeriod: "Créez une période comptable ouverte couvrant la date du jour.",
  },
  en: {
    title: "Point of sale", subtitle: "Scan a barcode or search for a product to add it to the cart.",
    search: "Product name, SKU or barcode", products: "Products",
    cart: "Sale cart", emptyCart: "Cart is empty", add: "Add",
    quantity: "Quantity", remove: "Remove", subtotal: "Subtotal before tax",
    tax: "Tax", total: "Total", registerSession: "Cashier session",
    warehouse: "Warehouse", paymentMethod: "Payment method", cash: "Cash",
    transfer: "Bank transfer", tpe: "Card via TPE",
    provider: "Bank or provider (optional)", terminalRef: "TPE terminal reference",
    transactionRef: "Transaction / transfer reference",
    checkout: "Complete sale and print receipt", loading: "Loading...", addPayment: "Add payment method", removePayment: "Remove payment", paymentMismatch: "Payment amounts must equal the invoice total.",
    noProducts: "No matching products", noSession: "Open a cash register session first",
    noWarehouse: "No warehouse belongs to this branch", failed: "Checkout could not be completed.",
    required: "Select a session, warehouse, add a product and complete required payment references.",
    paymentHint: "Transfers and TPE payments are recorded manually after the cashier verifies the external transaction reference.",
    success: "Sale completed and journal entry posted.",
    receipt: "Receipt", receiptNo: "Receipt number", print: "Print",
    closeReceipt: "Close", stock: "Available", noCost: "No inventory cost basis is recorded for this product.",
    missingPeriod: "Create an open accounting period that includes today's date.",
  },
};

function parseDecimal(value: string, decimals: number): bigint {
  const trimmed = value.trim();
  const negative = trimmed.startsWith("-");
  const unsigned = negative ? trimmed.slice(1) : trimmed;
  const [whole = "0", fraction = ""] = unsigned.split(".");
  const scale = 10n ** BigInt(decimals);
  const amount = BigInt(whole || "0") * scale
    + BigInt(fraction.padEnd(decimals, "0").slice(0, decimals) || "0");
  return negative ? -amount : amount;
}

function roundDivide(value: bigint, divisor: bigint): bigint {
  if (value >= 0n) return (value + divisor / 2n) / divisor;
  return -((-value + divisor / 2n) / divisor);
}

function minorToDecimal(value: bigint): string {
  const negative = value < 0n;
  const absolute = negative ? -value : value;
  const whole = absolute / 100n;
  const fraction = (absolute % 100n).toString().padStart(2, "0");
  return (negative ? "-" : "") + whole.toString() + "." + fraction;
}

function formatDzd(cents: bigint, locale: Locale): string {
  const localeName = locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ";
  const negative = cents < 0n;
  const absolute = negative ? -cents : cents;
  const whole = absolute / 100n;
  const fraction = (absolute % 100n).toString().padStart(2, "0");
  const integerText = new Intl.NumberFormat(localeName, { maximumFractionDigits: 0 }).format(whole);
  const template = new Intl.NumberFormat(localeName, {
    style: "currency", currency: "DZD", minimumFractionDigits: 2, maximumFractionDigits: 2,
  }).formatToParts(negative ? -0 : 0);
  const numeric = new Set(["integer", "group", "decimal", "fraction"]);
  const first = template.findIndex((part) => numeric.has(part.type));
  const reverseOffset = [...template].reverse().findIndex((part) => numeric.has(part.type));
  const last = template.length - 1 - reverseOffset;
  const prefix = template.slice(0, first).map((part) => part.value).join("");
  const suffix = template.slice(last + 1).map((part) => part.value).join("");
  const separator = template.find((part) => part.type === "decimal")?.value ?? ".";
  const digits = new Intl.NumberFormat(localeName, { useGrouping: false });
  const localFraction = [...fraction].map((digit) => digits.format(BigInt(digit))).join("");
  return prefix + integerText + separator + localFraction + suffix;
}

function randomIdempotencyKey() {
  return crypto.randomUUID();
}

type Props = { locale: Locale };

export function PosPage({ locale }: Props) {
  const t = messages[locale];
  const { apiFetch } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [taxRules, setTaxRules] = useState<TaxRule[]>([]);
  const [registers, setRegisters] = useState<Register[]>([]);
  const [sessions, setSessions] = useState<CashSession[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [query, setQuery] = useState("");
  const [cashSessionId, setCashSessionId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [cart, setCart] = useState<CartLine[]>([]);
  const [paymentLines, setPaymentLines] = useState<PaymentDraft[]>([
    { id: "payment-1", method: "cash", amount: "", providerName: "", terminalReference: "", transactionReference: "" },
  ]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [receipt, setReceipt] = useState<CheckoutResult | null>(null);
  const requestKey = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadData() {
      try {
        const [productResponse, taxResponse, registerResponse, sessionResponse, warehouseResponse] =
          await Promise.all([
            apiFetch("/products?page=1&page_size=100&active_only=true"),
            apiFetch("/accounting/tax-rules"),
            apiFetch("/cash/registers"),
            apiFetch("/cash/sessions/open"),
            apiFetch("/inventory/warehouses"),
          ]);
        if (
          !productResponse.ok || !taxResponse.ok || !registerResponse.ok
          || !sessionResponse.ok || !warehouseResponse.ok
        ) throw new Error(t.failed);

        const [productData, taxData, registerData, sessionData, warehouseData] = await Promise.all([
          productResponse.json() as Promise<{ items: Product[] }>,
          taxResponse.json() as Promise<TaxRule[]>,
          registerResponse.json() as Promise<Register[]>,
          sessionResponse.json() as Promise<CashSession[]>,
          warehouseResponse.json() as Promise<Warehouse[]>,
        ]);
        if (!active) return;
        setProducts(productData.items);
        setTaxRules(taxData);
        setRegisters(registerData);
        setSessions(sessionData);
        setWarehouses(warehouseData);
        setCashSessionId((current) => current || sessionData[0]?.id || "");
      } catch (cause) {
        if (active) setError(cause instanceof Error ? cause.message : t.failed);
      } finally {
        if (active) setLoading(false);
      }
    }
    void loadData();
    return () => { active = false; };
  }, [apiFetch, t.failed]);

  const registerById = useMemo(
    () => new Map(registers.map((register) => [register.id, register])),
    [registers],
  );
  const selectedSession = sessions.find((session) => session.id === cashSessionId);
  const selectedRegister = selectedSession ? registerById.get(selectedSession.register_id) : undefined;
  const branchWarehouses = selectedRegister
    ? warehouses.filter((warehouse) => warehouse.branch_id === selectedRegister.branch_id)
    : [];
  const visibleProducts = products.filter((product) => {
    const term = query.trim().toLowerCase();
    return !term
      || product.name.toLowerCase().includes(term)
      || product.sku.toLowerCase().includes(term)
      || (product.barcode ?? "").toLowerCase().includes(term);
  });
  const taxById = useMemo(() => {
    const today = new Date().toISOString().slice(0, 10);
    return new Map(
      taxRules
        .filter((rule) => rule.is_active && rule.valid_from <= today
          && (!rule.valid_until || rule.valid_until >= today))
        .map((rule) => [rule.id, rule]),
    );
  }, [taxRules]);

  const cartDetails = useMemo(() => cart.map((line) => {
    const product = products.find((item) => item.id === line.product_id);
    if (!product) return null;
    const priceCents = parseDecimal(product.selling_price, 2);
    const subtotalCents = priceCents * BigInt(line.quantity);
    const taxRule = product.tax_rule_id ? taxById.get(product.tax_rule_id) : undefined;
    const rateMillionths = taxRule?.rate ? parseDecimal(taxRule.rate, 6) : 0n;
    const taxCents = roundDivide(subtotalCents * rateMillionths, 1_000_000n);
    return {
      product,
      quantity: line.quantity,
      subtotalCents,
      taxCents,
      totalCents: subtotalCents + taxCents,
      missingTaxRule: Boolean(product.tax_rule_id && !taxRule),
    };
  }).filter((line): line is NonNullable<typeof line> => line !== null), [cart, products, taxById]);

  const subtotalCents = cartDetails.reduce((sum, line) => sum + line.subtotalCents, 0n);
  const taxCents = cartDetails.reduce((sum, line) => sum + line.taxCents, 0n);
  const totalCents = subtotalCents + taxCents;

  function resetRequestKey() {
    requestKey.current = null;
  }

  function changeCart(next: CartLine[]) {
    setCart(next);
    resetRequestKey();
  }

  function addProduct(productId: string) {
    setSuccess("");
    const existing = cart.find((line) => line.product_id === productId);
    if (existing) {
      changeCart(cart.map((line) => line.product_id === productId
        ? { ...line, quantity: line.quantity + 1 }
        : line));
    } else {
      changeCart([...cart, { product_id: productId, quantity: 1 }]);
    }
  }

  function setLineQuantity(productId: string, nextQuantity: number) {
    if (nextQuantity <= 0) {
      changeCart(cart.filter((line) => line.product_id !== productId));
      return;
    }
    changeCart(cart.map((line) => line.product_id === productId
      ? { ...line, quantity: Math.min(999, nextQuantity) }
      : line));
  }

  async function completeSale(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!cashSessionId || !warehouseId || cartDetails.length === 0) {
      setError(t.required);
      return;
    }
    if (cartDetails.some((line) => line.missingTaxRule)) {
      setError(t.failed);
      return;
    }
    let submittedPaymentTotal = 0n;
    try {
      for (const line of paymentLines) {
        if (
          !/^-?\\d+(?:\\.\\d{1,2})?$/.test(line.amount.trim())
          || parseDecimal(line.amount, 2) <= 0n
          || (line.method === "tpe" && (!line.terminalReference.trim() || !line.transactionReference.trim()))
          || (line.method === "bank_transfer" && !line.transactionReference.trim())
        ) {
          setError(t.required);
          return;
        }
        submittedPaymentTotal += parseDecimal(line.amount, 2);
      }
    } catch {
      setError(t.required);
      return;
    }
    if (submittedPaymentTotal !== totalCents) {
      setError(t.paymentMismatch);
      return;
    }

    setBusy(true);
    setError("");
    setSuccess("");
    const key = requestKey.current ?? randomIdempotencyKey();
    requestKey.current = key;

    try {
      const payments = paymentLines.map((line) => {
        const payment: Record<string, string> = {
          method: line.method,
          amount: minorToDecimal(parseDecimal(line.amount, 2)),
        };
        if (line.providerName.trim()) payment.provider_name = line.providerName.trim();
        if (line.terminalReference.trim()) payment.terminal_reference = line.terminalReference.trim();
        if (line.transactionReference.trim()) {
          payment.provider_transaction_reference = line.transactionReference.trim();
        }
        return payment;
      });

      const response = await apiFetch("/sales/checkout", {
        method: "POST",
        headers: { "Idempotency-Key": key },
        body: JSON.stringify({
          cash_session_id: cashSessionId,
          warehouse_id: warehouseId,
          items: cart.map((line) => ({
            product_id: line.product_id,
            quantity: String(line.quantity),
            discount_amount: "0.00",
          })),
          payments,
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      const result = (await response.json()) as CheckoutResult;
      setReceipt(result);
      setCart([]);
      requestKey.current = null;
      setPaymentLines([
        { id: "payment-1", method: "cash", amount: "", providerName: "", terminalReference: "", transactionReference: "" },
      ]);
      setSuccess(t.success);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  function closeReceipt() {
    setReceipt(null);
  }

  return (
    <section className="pos-workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="pos-heading">
        <div>
          <h1>{t.title}</h1>
          <p>{t.subtitle}</p>
        </div>
        <span className="pos-session-pill">{sessions.length}</span>
      </div>
      {success && <div className="products-success" role="status">{success}</div>}
      {error && <div className="auth-error" role="alert">{error}</div>}

      <div className="pos-context-bar">
        <label>{t.registerSession}
          <select value={cashSessionId} onChange={(event) => { setCashSessionId(event.target.value); setWarehouseId(""); resetRequestKey(); }}>
            <option value="">{t.noSession}</option>
            {sessions.map((session) => (
              <option key={session.id} value={session.id}>{session.register_name} — {session.id.slice(0, 8)}</option>
            ))}
          </select>
        </label>
        <label>{t.warehouse}
          <select value={warehouseId} onChange={(event) => { setWarehouseId(event.target.value); resetRequestKey(); }}>
            <option value="">{t.warehouse}</option>
            {branchWarehouses.map((warehouse) => (
              <option key={warehouse.id} value={warehouse.id}>{warehouse.name} ({warehouse.code})</option>
            ))}
          </select>
        </label>
      </div>

      <div className="pos-layout">
        <section className="pos-product-panel">
          <div className="pos-panel-heading"><h2>{t.products}</h2><span>{visibleProducts.length}</span></div>
          <label className="pos-search">
            <Search size={17} />
            <input value={query} onChange={(event) => setQuery(event.target.value)}
              placeholder={t.search} aria-label={t.search} />
          </label>
          {loading ? <div className="pos-empty">{t.loading}</div> : visibleProducts.length === 0 ? (
            <div className="pos-empty">{t.noProducts}</div>
          ) : (
            <div className="pos-product-grid">
              {visibleProducts.map((product) => (
                <button key={product.id} className="pos-product-card" type="button"
                  onClick={() => addProduct(product.id)}>
                  <span className="pos-product-add"><Plus size={15} /></span>
                  <strong>{product.name}</strong>
                  <small dir="ltr">{product.sku}</small>
                  <b dir="ltr">{formatDzd(parseDecimal(product.selling_price, 2), locale)}</b>
                </button>
              ))}
            </div>
          )}
        </section>

        <aside className="pos-cart-panel">
          <div className="pos-panel-heading"><h2><ShoppingCart size={17} />{t.cart}</h2><span>{cart.reduce((sum, line) => sum + line.quantity, 0)}</span></div>
          {cartDetails.length === 0 ? (
            <div className="pos-empty">{t.emptyCart}</div>
          ) : (
            <div className="pos-cart-lines">
              {cartDetails.map((line) => (
                <article key={line.product.id} className="pos-cart-line">
                  <div className="pos-cart-line-heading">
                    <div><strong>{line.product.name}</strong><small dir="ltr">{line.product.sku}</small></div>
                    <button type="button" className="pos-remove-line" onClick={() => setLineQuantity(line.product.id, 0)} aria-label={t.remove}>
                      <Trash2 size={15} />
                    </button>
                  </div>
                  <div className="pos-cart-line-bottom">
                    <div className="pos-quantity-controls">
                      <button type="button" onClick={() => setLineQuantity(line.product.id, line.quantity - 1)} aria-label="−"><Minus size={13} /></button>
                      <span>{line.quantity}</span>
                      <button type="button" onClick={() => setLineQuantity(line.product.id, line.quantity + 1)} aria-label="+"><Plus size={13} /></button>
                    </div>
                    <strong dir="ltr">{formatDzd(line.totalCents, locale)}</strong>
                  </div>
                </article>
              ))}
            </div>
          )}

          <div className="pos-total-box">
            <div><span>{t.subtotal}</span><strong>{formatDzd(subtotalCents, locale)}</strong></div>
            <div><span>{t.tax}</span><strong>{formatDzd(taxCents, locale)}</strong></div>
            <div className="pos-grand-total"><span>{t.total}</span><strong>{formatDzd(totalCents, locale)}</strong></div>
          </div>

          <form className="pos-payment-form" onSubmit={completeSale}>
            <div className="pos-payment-heading">
              <strong>{t.paymentMethod}</strong>
              <button className="auth-secondary" type="button" onClick={() => {
                setPaymentLines((current) => [...current, {
                  id: randomIdempotencyKey(),
                  method: "cash",
                  amount: "",
                  providerName: "",
                  terminalReference: "",
                  transactionReference: "",
                }]);
                resetRequestKey();
              }}>
                <Plus size={14} />{t.addPayment}
              </button>
            </div>
            {paymentLines.map((line, index) => (
              <div className="pos-payment-line" key={line.id}>
                <div className="pos-payment-line-heading">
                  <strong>{t.paymentMethod} {index + 1}</strong>
                  {paymentLines.length > 1 && (
                    <button type="button" className="pos-remove-line"
                      onClick={() => {
                        setPaymentLines((current) => current.filter((item) => item.id !== line.id));
                        resetRequestKey();
                      }} aria-label={t.removePayment}>
                      <Trash2 size={14} />
                    </button>
                  )}
                </div>
                <label>{t.paymentMethod}
                  <select value={line.method} onChange={(event) => {
                    const method = event.target.value as PaymentMethod;
                    setPaymentLines((current) => current.map((item) => item.id === line.id ? {
                      ...item, method, providerName: "", terminalReference: "", transactionReference: "",
                    } : item));
                    resetRequestKey();
                  }}>
                    <option value="cash">{t.cash}</option>
                    <option value="bank_transfer">{t.transfer}</option>
                    <option value="tpe">{t.tpe}</option>
                  </select>
                </label>
                <label>{t.total}
                  <input value={line.amount}
                    onChange={(event) => {
                      setPaymentLines((current) => current.map((item) => item.id === line.id ? { ...item, amount: event.target.value } : item));
                      resetRequestKey();
                    }}
                    inputMode="decimal" placeholder="0.00" required />
                </label>
                {line.method !== "cash" && (
                  <>
                    <label>{t.provider}
                      <input value={line.providerName}
                        onChange={(event) => {
                          setPaymentLines((current) => current.map((item) => item.id === line.id ? { ...item, providerName: event.target.value } : item));
                          resetRequestKey();
                        }} />
                    </label>
                    {line.method === "tpe" && (
                      <label>{t.terminalRef}
                        <input value={line.terminalReference}
                          onChange={(event) => {
                            setPaymentLines((current) => current.map((item) => item.id === line.id ? { ...item, terminalReference: event.target.value } : item));
                            resetRequestKey();
                          }} required />
                      </label>
                    )}
                    <label>{t.transactionRef}
                      <input value={line.transactionReference}
                        onChange={(event) => {
                          setPaymentLines((current) => current.map((item) => item.id === line.id ? { ...item, transactionReference: event.target.value } : item));
                          resetRequestKey();
                        }} required />
                    </label>
                  </>
                )}
              </div>
            ))}
            <p className="pos-payment-hint">{t.paymentHint}</p>
            <button className="primary-button pos-checkout-button" disabled={busy || loading || cartDetails.length === 0 || !cashSessionId || !warehouseId}>
              {busy ? t.loading : t.checkout}
            </button>
          </form>
        </aside>
      </div>

      {receipt && (
        <div className="receipt-overlay" role="dialog" aria-modal="true" aria-label={t.receipt}>
          <div className="receipt-card">
            <div className="receipt-heading">
              <div><strong>POSDZ</strong><small>{t.receipt}</small></div>
              <button className="icon-button no-print" type="button" onClick={closeReceipt}>{t.closeReceipt}</button>
            </div>
            <div className="receipt-number"><span>{t.receiptNo}</span><strong dir="ltr">{receipt.receipt_number}</strong></div>
            <div className="receipt-lines">
              {receipt.items.map((item) => (
                <div key={item.id}>
                  <span>{item.name} × {item.quantity}</span>
                  <strong dir="ltr">{item.line_total} DZD</strong>
                </div>
              ))}
            </div>
            <div className="receipt-total"><span>{t.total}</span><strong dir="ltr">{receipt.total_amount} DZD</strong></div>
            <button className="primary-button no-print" type="button" onClick={() => window.print()}>
              <Printer size={16} />{t.print}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
