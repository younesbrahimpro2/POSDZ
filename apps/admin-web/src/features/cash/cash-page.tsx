"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Banknote, CircleDollarSign, Plus, RefreshCw, ShieldCheck } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

type Locale = "ar" | "fr" | "en";
type Branch = { id: string; code: string; name: string; is_active: boolean };
type CashRegister = { id: string; branch_id: string; code: string; name: string; is_active: boolean };
type CashSession = {
  id: string;
  register_id: string;
  register_name: string;
  status: string;
  opening_amount: string;
  expected_closing_amount: string;
  counted_closing_amount: string | null;
  difference_amount: string | null;
  opened_at: string;
  closed_at: string | null;
};

const messages: Record<Locale, Record<string, string>> = {
  ar: {
    title: "الصناديق والجلسات", subtitle: "إدارة أجهزة البيع وجلسات الكاشير ومطابقة النقد.",
    registers: "أجهزة الصندوق", sessions: "الجلسات المفتوحة",
    addRegister: "إضافة جهاز", registerName: "اسم الجهاز", registerCode: "رمز الجهاز",
    branch: "الفرع", createRegister: "حفظ الجهاز", openSession: "فتح جلسة",
    openingAmount: "رصيد الافتتاح (دج)", register: "جهاز الصندوق",
    currentExpected: "الرصيد المتوقع", movementTitle: "حركة نقدية",
    movementType: "نوع الحركة", cashIn: "إدخال نقدي", cashOut: "إخراج نقدي",
    float: "تغذية الصندوق", cashDrop: "إيداع بالخزينة",
    amount: "المبلغ (دج)", reason: "السبب", reference: "مرجع (اختياري)",
    recordMovement: "تسجيل الحركة", countedAmount: "النقد المعدود عند الإغلاق (دج)",
    closeSession: "إغلاق ومطابقة الجلسة", noRegisters: "لا توجد أجهزة صندوق بعد",
    noBranches: "أنشئ فرعاً أولاً قبل إعداد جهاز الصندوق.",
    noSessions: "لا توجد جلسات مفتوحة حالياً", loading: "جارٍ تحميل بيانات الصندوق...",
    refresh: "تحديث", createSuccess: "تم إنشاء جهاز الصندوق.",
    openSuccess: "تم فتح جلسة الكاشير.", movementSuccess: "تم تسجيل الحركة النقدية.",
    closeSuccess: "تم إغلاق الجلسة وحفظ المطابقة.", failed: "تعذر إكمال العملية.",
    balanceDifference: "فرق الصندوق", openedAt: "وقت الفتح",
    createHint: "إدارة أجهزة الصندوق متاحة لمسؤولي المؤسسة والمديرين.",
    registerCreated: "تم إنشاء الجهاز بنجاح.",
    required: "يرجى إدخال القيم المطلوبة.",
    sessionRunning: "جلسة نشطة",
  },
  fr: {
    title: "Caisses et sessions", subtitle: "Gérer les terminaux, sessions et rapprochements d'espèces.",
    registers: "Terminaux de caisse", sessions: "Sessions ouvertes",
    addRegister: "Ajouter un terminal", registerName: "Nom du terminal", registerCode: "Code terminal",
    branch: "Établissement", createRegister: "Enregistrer le terminal", openSession: "Ouvrir une session",
    openingAmount: "Fond d'ouverture (DZD)", register: "Terminal",
    currentExpected: "Solde attendu", movementTitle: "Mouvement de caisse",
    movementType: "Type de mouvement", cashIn: "Entrée d'espèces", cashOut: "Sortie d'espèces",
    float: "Appoint", cashDrop: "Dépôt en coffre",
    amount: "Montant (DZD)", reason: "Motif", reference: "Référence (facultative)",
    recordMovement: "Enregistrer le mouvement", countedAmount: "Espèces comptées à la clôture (DZD)",
    closeSession: "Clôturer et rapprocher", noRegisters: "Aucun terminal de caisse",
    noBranches: "Créez d'abord un établissement.",
    noSessions: "Aucune session ouverte", loading: "Chargement des caisses...",
    refresh: "Actualiser", createSuccess: "Terminal créé.",
    openSuccess: "Session ouverte.", movementSuccess: "Mouvement enregistré.",
    closeSuccess: "Session clôturée et rapprochée.", failed: "Opération impossible.",
    balanceDifference: "Écart de caisse", openedAt: "Ouverture",
    createHint: "La gestion des terminaux est réservée aux responsables.",
    registerCreated: "Terminal créé avec succès.",
    required: "Veuillez saisir les champs obligatoires.",
    sessionRunning: "Session active",
  },
  en: {
    title: "Registers and sessions", subtitle: "Manage checkout devices, cashier sessions and cash reconciliation.",
    registers: "Cash registers", sessions: "Open sessions",
    addRegister: "Add register", registerName: "Register name", registerCode: "Register code",
    branch: "Branch", createRegister: "Save register", openSession: "Open session",
    openingAmount: "Opening float (DZD)", register: "Register",
    currentExpected: "Expected balance", movementTitle: "Cash movement",
    movementType: "Movement type", cashIn: "Cash in", cashOut: "Cash out",
    float: "Float", cashDrop: "Cash drop",
    amount: "Amount (DZD)", reason: "Reason", reference: "Reference (optional)",
    recordMovement: "Record movement", countedAmount: "Counted cash at close (DZD)",
    closeSession: "Close and reconcile", noRegisters: "No registers yet",
    noBranches: "Create a branch before adding a register.",
    noSessions: "No open sessions", loading: "Loading cash operations...",
    refresh: "Refresh", createSuccess: "Register created.",
    openSuccess: "Cashier session opened.", movementSuccess: "Cash movement recorded.",
    closeSuccess: "Session closed and reconciled.", failed: "The operation could not be completed.",
    balanceDifference: "Cash difference", openedAt: "Opened",
    createHint: "Register setup is available to organisation administrators and managers.",
    registerCreated: "Register created successfully.",
    required: "Enter the required values.",
    sessionRunning: "Active session",
  },
};

function formatDzd(value: string, locale: Locale) {
  const localeName = locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ";
  const normalised = value.trim();
  const negative = normalised.startsWith("-");
  const unsigned = negative ? normalised.slice(1) : normalised;
  const [wholePart = "0", fractionPart = "00"] = unsigned.split(".");
  const whole = BigInt(wholePart || "0");
  const integer = new Intl.NumberFormat(localeName, { maximumFractionDigits: 0 }).format(whole);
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
  return prefix + integer + separator + fractionPart.padEnd(2, "0").slice(0, 2) + suffix;
}

function newIdempotencyKey() {
  return crypto.randomUUID();
}

type Props = { locale: Locale };

export function CashPage({ locale }: Props) {
  const t = messages[locale];
  const { apiFetch, user } = useAuth();
  const canManageRegisters = user?.role === "owner" || user?.role === "admin" || user?.role === "manager";
  const [branches, setBranches] = useState<Branch[]>([]);
  const [registers, setRegisters] = useState<CashRegister[]>([]);
  const [sessions, setSessions] = useState<CashSession[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const [registerFormOpen, setRegisterFormOpen] = useState(false);
  const [registerBranch, setRegisterBranch] = useState("");
  const [registerCode, setRegisterCode] = useState("");
  const [registerName, setRegisterName] = useState("");
  const [newRegisterId, setNewRegisterId] = useState("");
  const [openingAmount, setOpeningAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const openSessionKeyRef = useRef<string | null>(null);
  const movementKeyRef = useRef<Record<string, string>>({});
  const [movementAmounts, setMovementAmounts] = useState<Record<string, string>>({});
  const [movementReasons, setMovementReasons] = useState<Record<string, string>>({});
  const [movementTypes, setMovementTypes] = useState<Record<string, string>>({});
  const [countedAmounts, setCountedAmounts] = useState<Record<string, string>>({});

  useEffect(() => {
    let active = true;

    async function loadData() {
      try {
        const [branchResponse, registerResponse, sessionResponse] = await Promise.all([
          apiFetch("/branches"),
          apiFetch("/cash/registers"),
          apiFetch("/cash/sessions/open"),
        ]);
        if (!branchResponse.ok || !registerResponse.ok || !sessionResponse.ok) {
          throw new Error(t.failed);
        }

        const [branchData, registerData, sessionData] = await Promise.all([
          branchResponse.json() as Promise<Branch[]>,
          registerResponse.json() as Promise<CashRegister[]>,
          sessionResponse.json() as Promise<CashSession[]>,
        ]);

        if (!active) return;
        setBranches(branchData);
        setRegisters(registerData);
        setSessions(sessionData);
        setRegisterBranch((current) => current || branchData[0]?.id || "");
        setNewRegisterId((current) => current || registerData[0]?.id || "");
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

  async function createRegister(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/cash/registers", {
        method: "POST",
        body: JSON.stringify({
          branch_id: registerBranch,
          code: registerCode.trim(),
          name: registerName.trim(),
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      const created = (await response.json()) as CashRegister;
      setRegisters((current) => [...current, created]);
      setNewRegisterId(created.id);
      setRegisterCode("");
      setRegisterName("");
      setRegisterFormOpen(false);
      setNotice(t.registerCreated);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function openSession(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!newRegisterId || !openingAmount.trim()) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    const idempotencyKey = openSessionKeyRef.current ?? newIdempotencyKey();
    openSessionKeyRef.current = idempotencyKey;
    try {
      const response = await apiFetch("/cash/sessions/open", {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify({
          register_id: newRegisterId,
          opening_amount: openingAmount.trim(),
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      setOpeningAmount("");
      openSessionKeyRef.current = null;
      setNotice(t.openSuccess);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function recordMovement(event: FormEvent<HTMLFormElement>, sessionId: string) {
    event.preventDefault();
    const amount = movementAmounts[sessionId] ?? "";
    const reason = movementReasons[sessionId] ?? "";
    const movementType = movementTypes[sessionId] ?? "cash_in";
    if (!amount.trim() || !reason.trim()) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    const idempotencyKey = movementKeyRef.current[sessionId] ?? newIdempotencyKey();
    movementKeyRef.current[sessionId] = idempotencyKey;
    try {
      const response = await apiFetch(`/cash/sessions/${sessionId}/movements`, {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify({ movement_type: movementType, amount: amount.trim(), reason: reason.trim() }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      setMovementAmounts((current) => ({ ...current, [sessionId]: "" }));
      setMovementReasons((current) => ({ ...current, [sessionId]: "" }));
      const nextMovementKeys = { ...movementKeyRef.current };
      delete nextMovementKeys[sessionId];
      movementKeyRef.current = nextMovementKeys;
      setNotice(t.movementSuccess);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function closeSession(event: FormEvent<HTMLFormElement>, sessionId: string) {
    event.preventDefault();
    const counted = countedAmounts[sessionId] ?? "";
    if (!counted.trim()) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch(`/cash/sessions/${sessionId}/close`, {
        method: "POST",
        body: JSON.stringify({ counted_closing_amount: counted.trim() }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      setNotice(t.closeSuccess);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="cash-workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="cash-heading">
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

      <div className="cash-section-title">
        <h2>{t.registers}</h2>
        {canManageRegisters && (
          <button className="primary-button" type="button"
            onClick={() => setRegisterFormOpen((value) => !value)}>
            <Plus size={16} />{t.addRegister}
          </button>
        )}
      </div>

      {registerFormOpen && canManageRegisters && (
        <form className="cash-form-panel" onSubmit={createRegister}>
          <div className="cash-form-grid">
            <label>{t.branch}
              <select value={registerBranch} onChange={(event) => setRegisterBranch(event.target.value)} required>
                <option value="" disabled>{t.branch}</option>
                {branches.map((branch) => (
                  <option key={branch.id} value={branch.id}>{branch.name} ({branch.code})</option>
                ))}
              </select>
            </label>
            <label>{t.registerCode}
              <input value={registerCode} onChange={(event) => setRegisterCode(event.target.value)} required maxLength={40} />
            </label>
            <label>{t.registerName}
              <input value={registerName} onChange={(event) => setRegisterName(event.target.value)} required maxLength={120} />
            </label>
          </div>
          {branches.length === 0 && <p className="cash-hint">{t.noBranches}</p>}
          <button className="primary-button" disabled={busy || branches.length === 0}>{t.createRegister}</button>
        </form>
      )}

      {loading ? <div className="cash-empty">{t.loading}</div> : registers.length === 0 ? (
        <div className="cash-empty"><Banknote size={22} /><strong>{t.noRegisters}</strong></div>
      ) : (
        <div className="cash-register-grid">
          {registers.map((register) => (
            <button className={"cash-register-card" + (newRegisterId === register.id ? " selected" : "")}
              key={register.id} type="button" onClick={() => setNewRegisterId(register.id)}>
              <span className="cash-card-icon"><Banknote size={19} /></span>
              <span><strong>{register.name}</strong><small>{register.code}</small></span>
              {newRegisterId === register.id && <ShieldCheck size={17} />}
            </button>
          ))}
        </div>
      )}

      <form className="cash-form-panel cash-open-form" onSubmit={openSession}>
        <div className="cash-section-title">
          <h2>{t.openSession}</h2>
          <span>{t.sessionRunning}</span>
        </div>
        <div className="cash-form-grid">
          <label>{t.register}
            <select value={newRegisterId} onChange={(event) => { setNewRegisterId(event.target.value); openSessionKeyRef.current = null; }} required>
              {registers.map((register) => (
                <option key={register.id} value={register.id}>{register.name} ({register.code})</option>
              ))}
            </select>
          </label>
          <label>{t.openingAmount}
            <input value={openingAmount} onChange={(event) => { setOpeningAmount(event.target.value); openSessionKeyRef.current = null; }}
              inputMode="decimal" placeholder="0.00" required />
          </label>
        </div>
        <button className="primary-button" type="submit" disabled={busy || registers.length === 0}>
          <CircleDollarSign size={16} />{t.openSession}
        </button>
      </form>

      <div className="cash-section-title">
        <h2>{t.sessions}</h2>
        <span>{sessions.length}</span>
      </div>

      {loading ? <div className="cash-empty">{t.loading}</div> : sessions.length === 0 ? (
        <div className="cash-empty"><CircleDollarSign size={22} /><strong>{t.noSessions}</strong></div>
      ) : (
        <div className="cash-session-grid">
          {sessions.map((session) => (
            <article className="cash-session-card" key={session.id}>
              <div className="cash-session-head">
                <div><strong>{session.register_name}</strong><small>{t.openedAt}: {new Date(session.opened_at).toLocaleString(locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ")}</small></div>
                <span className="cash-session-status">{t.sessionRunning}</span>
              </div>
              <div className="cash-balance">
                <span>{t.currentExpected}</span>
                <strong>{formatDzd(session.expected_closing_amount, locale)}</strong>
              </div>
              <form className="cash-inline-form" onSubmit={(event) => recordMovement(event, session.id)}>
                <h3>{t.movementTitle}</h3>
                <select value={movementTypes[session.id] ?? "cash_in"}
                  onChange={(event) => { setMovementTypes((current) => ({ ...current, [session.id]: event.target.value })); const keys = { ...movementKeyRef.current }; delete keys[session.id]; movementKeyRef.current = keys; }}>
                  <option value="cash_in">{t.cashIn}</option>
                  <option value="cash_out">{t.cashOut}</option>
                  <option value="float">{t.float}</option>
                  <option value="cash_drop">{t.cashDrop}</option>
                </select>
                <input value={movementAmounts[session.id] ?? ""}
                  onChange={(event) => { setMovementAmounts((current) => ({ ...current, [session.id]: event.target.value })); const keys = { ...movementKeyRef.current }; delete keys[session.id]; movementKeyRef.current = keys; }}
                  inputMode="decimal" placeholder={t.amount} aria-label={t.amount} />
                <input value={movementReasons[session.id] ?? ""}
                  onChange={(event) => { setMovementReasons((current) => ({ ...current, [session.id]: event.target.value })); const keys = { ...movementKeyRef.current }; delete keys[session.id]; movementKeyRef.current = keys; }}
                  placeholder={t.reason} aria-label={t.reason} />
                <button className="auth-secondary cash-action-button" disabled={busy}>{t.recordMovement}</button>
              </form>
              <form className="cash-inline-form cash-close-form" onSubmit={(event) => closeSession(event, session.id)}>
                <h3>{t.closeSession}</h3>
                <input value={countedAmounts[session.id] ?? ""}
                  onChange={(event) => setCountedAmounts((current) => ({ ...current, [session.id]: event.target.value }))}
                  inputMode="decimal" placeholder={t.countedAmount} aria-label={t.countedAmount} />
                <button className="primary-button cash-close-button" disabled={busy}>{t.closeSession}</button>
              </form>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
