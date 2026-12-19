"use client";

import { useEffect, useMemo, useState } from "react";
import { FileText, Printer, RefreshCw, Search, X } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

type Locale = "ar" | "fr" | "en";
type SaleLine = {
  id: string;
  sku: string;
  name: string;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  tax_rate: string;
  tax_amount: string;
  unit_cost: string;
  line_total: string;
};
type SalePayment = {
  id: string;
  method: "cash" | "bank_transfer" | "tpe";
  state: string;
  amount: string;
  provider_name: string | null;
  terminal_reference: string | null;
  provider_transaction_reference: string | null;
};
type Sale = {
  id: string;
  receipt_number: string;
  branch_id: string;
  cash_session_id: string;
  warehouse_id: string;
  status: string;
  currency_code: string;
  subtotal: string;
  discount_total: string;
  tax_total: string;
  total_amount: string;
  total_cost: string;
  journal_entry_id: string;
  journal_entry_number: string;
  created_at: string;
  completed_at: string;
  items: SaleLine[];
  payments: SalePayment[];
};

const messages: Record<Locale, Record<string, string>> = {
  ar: {
    title: "سجل المبيعات", subtitle: "الفواتير المكتملة والمدفوعات والقيود المحاسبية المرتبطة بها.",
    search: "ابحث برقم الفاتورة", receipt: "الفاتورة", date: "التاريخ",
    total: "الإجمالي", status: "الحالة", completed: "مكتملة",
    items: "المنتجات", payments: "المدفوعات", accounting: "القيد المحاسبي",
    subtotal: "المجموع", discount: "الخصم", tax: "الضريبة",
    quantity: "الكمية", unitPrice: "سعر الوحدة", lineTotal: "إجمالي السطر",
    method: "طريقة الدفع", reference: "المرجع", state: "حالة الدفع",
    cash: "نقداً", bank_transfer: "تحويل بنكي", tpe: "TPE",
    captured: "مسجل", journalNumber: "رقم القيد",
    noSales: "لا توجد فواتير مكتملة بعد", loading: "جارٍ تحميل المبيعات...",
    failed: "تعذر تحميل المبيعات.", refresh: "تحديث",
    details: "تفاصيل", print: "طباعة", close: "إغلاق",
    cost: "تكلفة البضاعة", margin: "هامش أولي",
  },
  fr: {
    title: "Historique des ventes", subtitle: "Factures finalisées, paiements et écritures comptables associées.",
    search: "Rechercher un numéro de facture", receipt: "Facture", date: "Date",
    total: "Total", status: "Statut", completed: "Finalisée",
    items: "Articles", payments: "Paiements", accounting: "Écriture comptable",
    subtotal: "Sous-total", discount: "Remise", tax: "TVA",
    quantity: "Quantité", unitPrice: "Prix unitaire", lineTotal: "Total ligne",
    method: "Mode de paiement", reference: "Référence", state: "État du paiement",
    cash: "Espèces", bank_transfer: "Virement", tpe: "TPE",
    captured: "Enregistré", journalNumber: "Numéro d'écriture",
    noSales: "Aucune facture finalisée", loading: "Chargement des ventes...",
    failed: "Impossible de charger les ventes.", refresh: "Actualiser",
    details: "Détails", print: "Imprimer", close: "Fermer",
    cost: "Coût des marchandises", margin: "Marge brute indicative",
  },
  en: {
    title: "Sales history", subtitle: "Completed receipts, payment records and linked accounting entries.",
    search: "Search receipt number", receipt: "Receipt", date: "Date",
    total: "Total", status: "Status", completed: "Completed",
    items: "Items", payments: "Payments", accounting: "Accounting entry",
    subtotal: "Subtotal", discount: "Discount", tax: "Tax",
    quantity: "Quantity", unitPrice: "Unit price", lineTotal: "Line total",
    method: "Payment method", reference: "Reference", state: "Payment state",
    cash: "Cash", bank_transfer: "Bank transfer", tpe: "TPE",
    captured: "Recorded", journalNumber: "Journal number",
    noSales: "No completed receipts yet", loading: "Loading sales...",
    failed: "Could not load sales.", refresh: "Refresh",
    details: "Details", print: "Print", close: "Close",
    cost: "Cost of goods sold", margin: "Indicative gross margin",
  },
};

function decimalToCents(value: string): bigint {
  const trimmed = value.trim();
  const negative = trimmed.startsWith("-");
  const unsigned = negative ? trimmed.slice(1) : trimmed;
  const [whole = "0", fraction = ""] = unsigned.split(".");
  const cents = BigInt(whole || "0") * 100n
    + BigInt(fraction.padEnd(2, "0").slice(0, 2) || "0");
  return negative ? -cents : cents;
}

function minorToDecimal(cents: bigint): string {
  const negative = cents < 0n;
  const absolute = negative ? -cents : cents;
  return (negative ? "-" : "")
    + (absolute / 100n).toString()
    + "."
    + (absolute % 100n).toString().padStart(2, "0");
}

function formatDzd(value: string, locale: Locale): string {
  const cents = decimalToCents(value);
  const negative = cents < 0n;
  const absolute = negative ? -cents : cents;
  const whole = absolute / 100n;
  const fraction = (absolute % 100n).toString().padStart(2, "0");
  const localeName = locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ";
  const formatter = new Intl.NumberFormat(localeName, {
    style: "currency", currency: "DZD", minimumFractionDigits: 2, maximumFractionDigits: 2,
  });
  const parts = formatter.formatToParts(0);
  const numeric = new Set(["integer", "group", "decimal", "fraction"]);
  const first = parts.findIndex((part) => numeric.has(part.type));
  const last = parts.length - 1 - [...parts].reverse().findIndex((part) => numeric.has(part.type));
  const prefix = parts.slice(0, first).map((part) => part.value).join("");
  const suffix = parts.slice(last + 1).map((part) => part.value).join("");
  const sign = negative
    ? new Intl.NumberFormat(localeName).formatToParts(-1).find((part) => part.type === "minusSign")?.value ?? "-"
    : "";
  const separator = parts.find((part) => part.type === "decimal")?.value ?? ".";
  const number = new Intl.NumberFormat(localeName, { maximumFractionDigits: 0 }).format(whole);
  const localFraction = [...fraction].map((digit) =>
    new Intl.NumberFormat(localeName, { useGrouping: false }).format(Number(digit))
  ).join("");
  return sign + prefix + number + separator + localFraction + suffix;
}

type Props = { locale: Locale };

export function SalesHistoryPage({ locale }: Props) {
  const t = messages[locale];
  const { apiFetch } = useAuth();
  const [sales, setSales] = useState<Sale[]>([]);
  const [selected, setSelected] = useState<Sale | null>(null);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    async function loadSales() {
      try {
        const response = await apiFetch("/sales");
        if (!response.ok) {
          const body = (await response.json().catch(() => ({}))) as { detail?: string };
          throw new Error(body.detail ?? t.failed);
        }
        const data = (await response.json()) as Sale[];
        if (active) {
          setSales(data);
          setError("");
        }
      } catch (cause) {
        if (active) setError(cause instanceof Error ? cause.message : t.failed);
      } finally {
        if (active) setLoading(false);
      }
    }
    void loadSales();
    return () => { active = false; };
  }, [apiFetch, reload, t.failed]);

  const visibleSales = useMemo(() => {
    const term = query.trim().toLowerCase();
    return sales.filter((sale) => !term || sale.receipt_number.toLowerCase().includes(term));
  }, [sales, query]);

  async function openSale(sale: Sale) {
    setSelected(sale);
    try {
      const response = await apiFetch(`/sales/${sale.id}`);
      if (!response.ok) throw new Error(t.failed);
      const detail = (await response.json()) as Sale;
      setSelected(detail);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    }
  }

  const selectedMargin = selected
    ? decimalToCents(selected.total_amount) - decimalToCents(selected.tax_total) - decimalToCents(selected.total_cost)
    : 0n;

  return (
    <section className="sales-history-workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="sales-history-heading">
        <div><h1>{t.title}</h1><p>{t.subtitle}</p></div>
        <button className="icon-button" type="button" aria-label={t.refresh}
          onClick={() => { setLoading(true); setReload((value) => value + 1); }}>
          <RefreshCw size={16} />
        </button>
      </div>
      {error && <div className="auth-error" role="alert">{error}</div>}
      <label className="sales-history-search">
        <Search size={16} />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t.search} />
      </label>

      {loading ? <div className="sales-history-empty">{t.loading}</div> : visibleSales.length === 0 ? (
        <div className="sales-history-empty"><FileText size={22} /><strong>{t.noSales}</strong></div>
      ) : (
        <div className="sales-history-table-panel">
          <div className="sales-history-table-scroll">
            <table className="sales-history-table">
              <thead>
                <tr><th>{t.receipt}</th><th>{t.date}</th><th>{t.status}</th><th>{t.total}</th><th /></tr>
              </thead>
              <tbody>
                {visibleSales.map((sale) => (
                  <tr key={sale.id}>
                    <td><strong dir="ltr">{sale.receipt_number}</strong></td>
                    <td>{new Date(sale.completed_at).toLocaleString(locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ")}</td>
                    <td><span className="sales-history-status">{t.completed}</span></td>
                    <td className="sales-history-money">{formatDzd(sale.total_amount, locale)}</td>
                    <td><button type="button" className="auth-secondary sales-history-details"
                      onClick={() => void openSale(sale)}>{t.details}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {selected && (
        <div className="receipt-overlay" role="dialog" aria-modal="true" aria-label={t.receipt}>
          <div className="sales-detail-card">
            <div className="receipt-heading">
              <div><strong>POSDZ</strong><small>{t.receipt}</small></div>
              <button className="icon-button no-print" type="button" onClick={() => setSelected(null)} aria-label={t.close}>
                <X size={16} />
              </button>
            </div>
            <div className="sales-detail-receipt-number"><span>{t.receipt}</span><strong dir="ltr">{selected.receipt_number}</strong></div>
            <div className="sales-detail-summary">
              <div><span>{t.subtotal}</span><strong>{formatDzd(selected.subtotal, locale)}</strong></div>
              <div><span>{t.discount}</span><strong>{formatDzd(selected.discount_total, locale)}</strong></div>
              <div><span>{t.tax}</span><strong>{formatDzd(selected.tax_total, locale)}</strong></div>
              <div className="sales-detail-grand"><span>{t.total}</span><strong>{formatDzd(selected.total_amount, locale)}</strong></div>
            </div>
            <h3>{t.items}</h3>
            <div className="sales-detail-lines">
              {selected.items.map((item) => (
                <div key={item.id}>
                  <span>{item.name} × {item.quantity}</span>
                  <strong>{formatDzd(item.line_total, locale)}</strong>
                </div>
              ))}
            </div>
            <h3>{t.payments}</h3>
            <div className="sales-detail-lines">
              {selected.payments.map((payment) => (
                <div key={payment.id}>
                  <span>{t[payment.method] ?? payment.method}{payment.provider_transaction_reference ? ` · ${payment.provider_transaction_reference}` : ""}</span>
                  <strong>{formatDzd(payment.amount, locale)}</strong>
                </div>
              ))}
            </div>
            <h3>{t.accounting}</h3>
            <div className="sales-detail-journal">
              <span>{t.journalNumber}</span><strong dir="ltr">{selected.journal_entry_number}</strong>
            </div>
            <div className="sales-detail-journal">
              <span>{t.cost}</span><strong>{formatDzd(selected.total_cost, locale)}</strong>
            </div>
            <div className="sales-detail-journal">
              <span>{t.margin}</span><strong>{formatDzd(selectedMargin.toString().replace(/(\d+)(\d{2})$/, "$1.$2"), locale)}</strong>
            </div>
            <button className="primary-button no-print" type="button" onClick={() => window.print()}>
              <Printer size={16} />{t.print}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
