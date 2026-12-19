"use client";

import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { Banknote, Landmark, RefreshCw, X } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

type Locale = "ar" | "fr" | "en";
type Supplier = { id: string; code: string; legal_name: string };
type Branch = { id: string; code: string; name: string };
type StatementReceipt = {
  receipt_id: string;
  receipt_number: string;
  branch_id: string;
  total_amount: string;
  paid_amount: string;
  outstanding_amount: string;
  created_at: string;
};
type StatementPayment = {
  id: string;
  branch_id: string;
  payment_method: "cash" | "bank_transfer";
  reference: string | null;
  amount: string;
  journal_entry_id: string;
  paid_at: string;
};
type Statement = {
  supplier_id: string;
  code: string;
  legal_name: string;
  total_receipts: string;
  total_paid: string;
  outstanding_amount: string;
  receipts: StatementReceipt[];
  payments: StatementPayment[];
};
type CashRegister = {
  id: string;
  branch_id: string;
  code: string;
  name: string;
  is_active: boolean;
};
type CashSession = {
  id: string;
  register_id: string;
  register_name: string;
  status: string;
  opening_amount: string;
  expected_closing_amount: string;
};

const text: Record<Locale, Record<string, string>> = {
  ar: {
    statement: "كشف حساب المورد", close: "إغلاق", refresh: "تحديث",
    totalReceipts: "إجمالي الاستلامات", totalPaid: "المدفوع",
    outstanding: "المبلغ المتبقي", receipt: "وصل الاستلام",
    gross: "القيمة", paid: "المسدد", remaining: "المتبقي",
    date: "التاريخ", payments: "سجل التسديدات",
    noReceipts: "لا توجد وصولات استلام لهذا المورد.",
    noPayments: "لم تسجل أي دفعات بعد.", method: "طريقة الدفع",
    bank: "تحويل بنكي", cash: "نقداً من الصندوق",
    branch: "الفرع", cashSession: "جلسة الصندوق المفتوحة",
    selectBranch: "اختر الفرع", selectSession: "اختر جلسة صندوق",
    noSession: "لا توجد جلسة صندوق مفتوحة لهذا الفرع.",
    reference: "مرجع التحويل البنكي", amount: "مبلغ التخصيص",
    pay: "تسجيل التسديد", saving: "جارٍ تسجيل الدفعة...",
    success: "تم تسجيل التسديد وترحيل القيد.",
    failed: "تعذر تنفيذ عملية التسديد.", required: "أكمل معلومات التسديد.",
    amountInvalid: "أدخل مبالغ صحيحة لا تتجاوز المبلغ المتبقي.",
    bankReference: "مرجع التحويل مطلوب.", journal: "القيد المحاسبي",
    bankManual: "يتم تسجيل التحويل يدوياً؛ لا يوجد تحقق مصرفي تلقائي.",
    allocateHelp: "أدخل المبلغ المراد تخصيصه لكل وصل. اترك الباقي فارغاً.",
    paymentTotal: "إجمالي الدفعة", noOutstanding: "لا توجد مبالغ مستحقة على هذا المورد.",
  },
  fr: {
    statement: "Relevé fournisseur", close: "Fermer", refresh: "Actualiser",
    totalReceipts: "Total réceptionné", totalPaid: "Payé",
    outstanding: "Solde restant", receipt: "Bon de réception",
    gross: "Montant", paid: "Réglé", remaining: "Restant",
    date: "Date", payments: "Historique des paiements",
    noReceipts: "Aucun bon de réception pour ce fournisseur.",
    noPayments: "Aucun paiement enregistré.", method: "Mode de paiement",
    bank: "Virement bancaire", cash: "Espèces depuis la caisse",
    branch: "Établissement", cashSession: "Session de caisse ouverte",
    selectBranch: "Choisir un établissement", selectSession: "Choisir une session",
    noSession: "Aucune session de caisse ouverte pour cet établissement.",
    reference: "Référence du virement", amount: "Montant à affecter",
    pay: "Enregistrer le règlement", saving: "Enregistrement du paiement...",
    success: "Paiement enregistré et écriture comptabilisée.",
    failed: "Impossible d'enregistrer le paiement.", required: "Complétez les informations.",
    amountInvalid: "Saisissez des montants valides sans dépasser le solde restant.",
    bankReference: "La référence du virement est obligatoire.", journal: "Écriture comptable",
    bankManual: "Le virement est saisi manuellement, sans vérification bancaire automatique.",
    allocateHelp: "Saisissez le montant affecté à chaque réception. Laissez vide sinon.",
    paymentTotal: "Total du paiement", noOutstanding: "Aucun solde fournisseur à régler.",
  },
  en: {
    statement: "Supplier statement", close: "Close", refresh: "Refresh",
    totalReceipts: "Total received", totalPaid: "Paid",
    outstanding: "Outstanding", receipt: "Goods receipt",
    gross: "Amount", paid: "Paid", remaining: "Remaining",
    date: "Date", payments: "Payment history",
    noReceipts: "No goods receipts for this supplier.",
    noPayments: "No supplier payments recorded.", method: "Payment method",
    bank: "Bank transfer", cash: "Cash from register",
    branch: "Branch", cashSession: "Open cash session",
    selectBranch: "Select a branch", selectSession: "Select a cash session",
    noSession: "No open cash session is available for this branch.",
    reference: "Bank transfer reference", amount: "Allocation amount",
    pay: "Record payment", saving: "Recording payment...",
    success: "Supplier payment recorded and journal posted.",
    failed: "The supplier payment could not be recorded.", required: "Complete the payment details.",
    amountInvalid: "Enter valid amounts that do not exceed the outstanding balance.",
    bankReference: "A bank transfer reference is required.", journal: "Journal entry",
    bankManual: "The transfer is recorded manually; no automatic bank verification is performed.",
    allocateHelp: "Enter the amount allocated to each receipt. Leave others blank.",
    paymentTotal: "Payment total", noOutstanding: "This supplier has no outstanding balance.",
  },
};

function toMinorUnits(value: string): bigint | null {
  const trimmed = value.trim();
  if (!/^\d+(?:\.\d{1,2})?$/.test(trimmed)) return null;
  const [whole, fraction = ""] = trimmed.split(".");
  try {
    return BigInt(whole) * 100n + BigInt((fraction + "00").slice(0, 2));
  } catch {
    return null;
  }
}

function fromMinorUnits(value: bigint): string {
  const sign = value < 0n ? "-" : "";
  const absolute = value < 0n ? -value : value;
  return sign + (absolute / 100n).toString() + "." + (absolute % 100n).toString().padStart(2, "0");
}

function currency(value: string | bigint, locale: Locale) {
  const number = typeof value === "bigint" ? Number(value) / 100 : Number(value);
  return new Intl.NumberFormat(
    locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ",
    { style: "currency", currency: "DZD", maximumFractionDigits: 2 },
  ).format(Number.isFinite(number) ? number : 0);
}

function dateLabel(value: string, locale: Locale) {
  return new Intl.DateTimeFormat(
    locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ",
    { dateStyle: "medium" },
  ).format(new Date(value));
}

type Props = {
  supplier: Supplier;
  branches: Branch[];
  locale: Locale;
  canSettle: boolean;
  canCashSettle: boolean;
  onClose: () => void;
};

export function SupplierStatementPanel({
  supplier, branches, locale, canSettle, canCashSettle, onClose,
}: Props) {
  const t = text[locale];
  const { apiFetch } = useAuth();
  const [statement, setStatement] = useState<Statement | null>(null);
  const [registers, setRegisters] = useState<CashRegister[]>([]);
  const [sessions, setSessions] = useState<CashSession[]>([]);
  const [branchId, setBranchId] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [method, setMethod] = useState<"cash" | "bank_transfer">("bank_transfer");
  const [reference, setReference] = useState("");
  const [amounts, setAmounts] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const idempotencyKey = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const statementPromise = apiFetch(
          "/purchases/suppliers/" + supplier.id + "/statement",
        );
        const registerPromise = canCashSettle
          ? apiFetch("/cash/registers")
          : Promise.resolve(null);
        const sessionPromise = canCashSettle
          ? apiFetch("/cash/sessions/open")
          : Promise.resolve(null);
        const [statementResponse, registerResponse, sessionResponse] = await Promise.all([
          statementPromise, registerPromise, sessionPromise,
        ]);
        if (!statementResponse.ok) throw new Error(t.failed);
        const [statementData, registerData, sessionData] = await Promise.all([
          statementResponse.json() as Promise<Statement>,
          registerResponse?.ok ? registerResponse.json() as Promise<CashRegister[]> : Promise.resolve([]),
          sessionResponse?.ok ? sessionResponse.json() as Promise<CashSession[]> : Promise.resolve([]),
        ]);
        if (!active) return;
        setStatement(statementData);
        setRegisters(registerData.filter((item) => item.is_active));
        setSessions(sessionData.filter((item) => item.status === "open"));
        const firstBranch = statementData.receipts.find(
          (item) => Number(item.outstanding_amount) > 0,
        )?.branch_id ?? "";
        setBranchId((current) => (
          current && statementData.receipts.some((item) => item.branch_id === current)
            ? current
            : firstBranch
        ));
        setAmounts({});
        idempotencyKey.current = null;
      } catch (cause) {
        if (!active) return;
        setError(cause instanceof Error ? cause.message : t.failed);
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => { active = false; };
  }, [apiFetch, canCashSettle, reload, supplier.id, t.failed]);

  const receiptBranches = useMemo(() => {
    const ids = new Set(
      (statement?.receipts ?? [])
        .filter((receipt) => Number(receipt.outstanding_amount) > 0)
        .map((receipt) => receipt.branch_id),
    );
    return branches.filter((branch) => ids.has(branch.id));
  }, [branches, statement]);

  const availableReceipts = useMemo(
    () => (statement?.receipts ?? []).filter(
      (receipt) => receipt.branch_id === branchId
        && Number(receipt.outstanding_amount) > 0,
    ),
    [branchId, statement],
  );

  const availableSessions = useMemo(() => {
    const registerIds = new Set(
      registers
        .filter((register) => register.branch_id === branchId)
        .map((register) => register.id),
    );
    return sessions.filter((session) => registerIds.has(session.register_id));
  }, [branchId, registers, sessions]);

  const allocationTotal = useMemo(() => {
    let total = 0n;
    for (const receipt of availableReceipts) {
      const value = amounts[receipt.receipt_id] ?? "";
      if (!value.trim()) continue;
      const parsed = toMinorUnits(value);
      if (parsed === null) return null;
      const outstanding = toMinorUnits(receipt.outstanding_amount);
      if (outstanding === null || parsed > outstanding) return null;
      total += parsed;
    }
    return total;
  }, [amounts, availableReceipts]);

  useEffect(() => {
    if (method === "cash") {
      const existing = availableSessions.some((item) => item.id === sessionId);
      if (!existing) setSessionId(availableSessions[0]?.id ?? "");
    } else {
      setSessionId("");
    }
  }, [availableSessions, method, sessionId]);

  function updateAmount(receiptId: string, value: string) {
    idempotencyKey.current = null;
    setAmounts((current) => ({ ...current, [receiptId]: value }));
  }

  async function recordPayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!branchId || allocationTotal === null || allocationTotal <= 0n) {
      setError(t.amountInvalid);
      return;
    }
    if (method === "bank_transfer" && !reference.trim()) {
      setError(t.bankReference);
      return;
    }
    if (method === "cash" && !sessionId) {
      setError(t.required);
      return;
    }

    const allocations = availableReceipts
      .filter((receipt) => (amounts[receipt.receipt_id] ?? "").trim())
      .map((receipt) => ({
        receipt_id: receipt.receipt_id,
        amount: fromMinorUnits(toMinorUnits(amounts[receipt.receipt_id]) ?? 0n),
      }));
    if (!allocations.length) {
      setError(t.required);
      return;
    }

    setSaving(true);
    setError("");
    setNotice("");
    const key = idempotencyKey.current ?? crypto.randomUUID();
    idempotencyKey.current = key;
    try {
      const response = await apiFetch(
        "/purchases/suppliers/" + supplier.id + "/payments",
        {
          method: "POST",
          headers: { "Idempotency-Key": key },
          body: JSON.stringify({
            branch_id: branchId,
            payment_method: method,
            cash_session_id: method === "cash" ? sessionId : null,
            reference: method === "bank_transfer" ? reference.trim() : reference.trim() || null,
            amount: fromMinorUnits(allocationTotal),
            allocations,
          }),
        },
      );
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      idempotencyKey.current = null;
      setReference("");
      setAmounts({});
      setNotice(t.success);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="supplier-statement-panel" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="purchases-panel-heading">
        <div>
          <Landmark size={18} />
          <h2>{t.statement} · {supplier.legal_name}</h2>
        </div>
        <div className="supplier-statement-heading-actions">
          <button className="icon-button" type="button" aria-label={t.refresh}
            onClick={() => setReload((value) => value + 1)}><RefreshCw size={15} /></button>
          <button className="icon-button" type="button" aria-label={t.close} onClick={onClose}>
            <X size={15} />
          </button>
        </div>
      </div>

      {error ? <div className="auth-error" role="alert">{error}</div> : null}
      {notice ? <div className="products-success" role="status">{notice}</div> : null}
      {loading ? <div className="purchases-empty">{t.refresh}...</div> : null}

      {statement ? (
        <>
          <div className="supplier-statement-totals">
            <div><span>{t.totalReceipts}</span><strong>{currency(statement.total_receipts, locale)}</strong></div>
            <div><span>{t.totalPaid}</span><strong>{currency(statement.total_paid, locale)}</strong></div>
            <div className="supplier-statement-balance">
              <span>{t.outstanding}</span><strong>{currency(statement.outstanding_amount, locale)}</strong>
            </div>
          </div>

          <div className="supplier-statement-section">
            <div className="purchases-line-heading"><strong>{t.receipt}</strong><span>{statement.receipts.length}</span></div>
            {statement.receipts.length === 0 ? <p className="purchases-inline-note">{t.noReceipts}</p> : null}
            <div className="supplier-statement-receipts">
              {statement.receipts.map((receipt) => (
                <div className="supplier-statement-receipt" key={receipt.receipt_id}>
                  <div><strong>{receipt.receipt_number}</strong><small>{dateLabel(receipt.created_at, locale)}</small></div>
                  <span>{currency(receipt.total_amount, locale)}</span>
                  <span>{currency(receipt.paid_amount, locale)}</span>
                  <strong>{currency(receipt.outstanding_amount, locale)}</strong>
                </div>
              ))}
            </div>
          </div>

          {canSettle && Number(statement.outstanding_amount) > 0 ? (
            <form className="supplier-payment-form" onSubmit={recordPayment}>
              <div className="purchases-line-heading">
                <strong>{t.pay}</strong>
                <span>{t.allocateHelp}</span>
              </div>
              <div className="supplier-payment-fields">
                <label>{t.branch}
                  <select value={branchId} onChange={(event) => {
                    idempotencyKey.current = null;
                    setBranchId(event.target.value);
                    setAmounts({});
                  }}>
                    <option value="">{t.selectBranch}</option>
                    {receiptBranches.map((branch) => (
                      <option key={branch.id} value={branch.id}>{branch.code} — {branch.name}</option>
                    ))}
                  </select>
                </label>
                <label>{t.method}
                  <select value={method} onChange={(event) => {
                    idempotencyKey.current = null;
                    setMethod(event.target.value as "cash" | "bank_transfer");
                  }}>
                    <option value="bank_transfer">{t.bank}</option>
                    {canCashSettle ? <option value="cash">{t.cash}</option> : null}
                  </select>
                </label>
                {method === "bank_transfer" ? (
                  <label>{t.reference}
                    <input value={reference} onChange={(event) => {
                      idempotencyKey.current = null;
                      setReference(event.target.value);
                    }} maxLength={120} required />
                  </label>
                ) : (
                  <label>{t.cashSession}
                    <select value={sessionId} onChange={(event) => {
                      idempotencyKey.current = null;
                      setSessionId(event.target.value);
                    }} required>
                      <option value="">{t.selectSession}</option>
                      {availableSessions.map((session) => (
                        <option key={session.id} value={session.id}>
                          {session.register_name} · {currency(session.expected_closing_amount, locale)}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
              </div>
              {method === "bank_transfer" ? (
                <p className="purchases-inline-note">{t.bankManual}</p>
              ) : availableSessions.length === 0 ? (
                <p className="purchases-inline-note">{t.noSession}</p>
              ) : null}

              {availableReceipts.length > 0 ? (
                <div className="supplier-payment-allocation-list">
                  {availableReceipts.map((receipt) => (
                    <label className="supplier-payment-allocation" key={receipt.receipt_id}>
                      <span><strong>{receipt.receipt_number}</strong>
                        <small>{t.remaining}: {currency(receipt.outstanding_amount, locale)}</small>
                      </span>
                      <input type="number" min="0" max={receipt.outstanding_amount} step="0.01"
                        inputMode="decimal" value={amounts[receipt.receipt_id] ?? ""}
                        onChange={(event) => updateAmount(receipt.receipt_id, event.target.value)}
                        aria-label={t.amount + " " + receipt.receipt_number} />
                    </label>
                  ))}
                </div>
              ) : (
                <p className="purchases-inline-note">{t.noOutstanding}</p>
              )}

              <div className="supplier-payment-total">
                <span>{t.paymentTotal}</span>
                <strong>{allocationTotal === null ? "—" : currency(allocationTotal, locale)}</strong>
              </div>
              <button className="primary-button" disabled={
                saving || loading || allocationTotal === null || allocationTotal <= 0n
                || !branchId || (method === "cash" && !sessionId)
                || (method === "bank_transfer" && !reference.trim())
              }>
                <Banknote size={15} />{saving ? t.saving : t.pay}
              </button>
            </form>
          ) : null}

          <div className="supplier-statement-section">
            <div className="purchases-line-heading"><strong>{t.payments}</strong><span>{statement.payments.length}</span></div>
            {statement.payments.length === 0 ? <p className="purchases-inline-note">{t.noPayments}</p> : null}
            <div className="supplier-statement-history">
              {statement.payments.map((payment) => (
                <div className="supplier-statement-payment" key={payment.id}>
                  <div><strong>{payment.payment_method === "cash" ? t.cash : t.bank}</strong>
                    <small>{dateLabel(payment.paid_at, locale)}{payment.reference ? " · " + payment.reference : ""}</small></div>
                  <strong>{currency(payment.amount, locale)}</strong>
                  <small>{t.journal}: {payment.journal_entry_id.slice(0, 8).toUpperCase()}</small>
                </div>
              ))}
            </div>
          </div>
        </>
      ) : null}
    </section>
  );
}
