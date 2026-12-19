"use client";

import { type FormEvent, useEffect, useState } from "react";
import { BookOpen, Calculator, Plus, RefreshCw, Save, Scale } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

type Locale = "ar" | "fr" | "en";
type AccountClass = "asset" | "liability" | "equity" | "income" | "expense";
type Account = {
  id: string;
  account_code: string;
  account_name: string;
  account_class: AccountClass;
  is_postable: boolean;
  is_active: boolean;
};
type TaxRule = {
  id: string;
  code: string;
  label: string;
  rate: string;
  valid_from: string;
  valid_until: string | null;
  is_active: boolean;
};
type Period = { id: string; name: string; starts_on: string; ends_on: string; status: string };
type Mapping = {
  id: string;
  cash_account_id: string;
  bank_transfer_account_id: string;
  tpe_clearing_account_id: string;
  sales_revenue_account_id: string;
  output_tax_account_id: string | null;
  inventory_account_id: string;
  cost_of_goods_sold_account_id: string;
  accounts_payable_account_id: string | null;
  input_tax_account_id: string | null;
};

const messages: Record<Locale, Record<string, string>> = {
  ar: {
    title: "إعداد المحاسبة", subtitle: "دليل الحسابات، قواعد الضريبة وربط قيود البيع.",
    periods: "الفترات المحاسبية", periodName: "اسم الفترة", startsOn: "تاريخ البداية",
    endsOn: "تاريخ النهاية", createPeriod: "إنشاء فترة محاسبية", periodCreated: "تم إنشاء الفترة المحاسبية.",
    open: "مفتوحة", closed: "مغلقة",
    chart: "دليل الحسابات", addAccount: "إضافة حساب", code: "رقم الحساب",
    accountName: "اسم الحساب", accountClass: "تصنيف الحساب",
    asset: "أصل", liability: "خصوم", equity: "حقوق الملكية",
    income: "إيراد", expense: "مصروف", saveAccount: "حفظ الحساب",
    mapping: "ربط حسابات البيع والمشتريات", cash: "حساب النقدية",
    bank: "حساب التحويل البنكي", tpe: "حساب تسوية TPE",
    revenue: "حساب الإيرادات", outputTax: "حساب TVA المستحقة",
    inventory: "حساب المخزون", cogs: "حساب تكلفة البضاعة المباعة",
    payables: "حساب الموردين المستحق", inputTax: "حساب TVA القابلة للاسترجاع",
    optionalNone: "غير محدد", saveMapping: "حفظ الربط المحاسبي",
    taxRules: "قواعد الضريبة", taxCode: "رمز الضريبة", taxLabel: "وصف الضريبة",
    taxRate: "النسبة (مثال 0.19)", validFrom: "تاريخ السريان",
    validUntil: "تاريخ الانتهاء (اختياري)", saveTax: "حفظ قاعدة الضريبة",
    loading: "جارٍ تحميل الإعدادات...", refresh: "تحديث",
    created: "تم الحفظ بنجاح.", mappingSaved: "تم حفظ ربط الحسابات.",
    failed: "تعذر إكمال العملية.", required: "أكمل الحقول المطلوبة.",
    notConfigured: "لم يتم إعداد ربط الحسابات بعد.",
    setupHint: "لا يمكن ترحيل فاتورة بيع قبل إعداد الحسابات ومراجعتها من محاسب المؤسسة.",
    postable: "قابل للترحيل", inactive: "غير نشط",
  },
  fr: {
    title: "Configuration comptable", subtitle: "Plan comptable, taxes et comptes de vente.",
    periods: "Périodes comptables", periodName: "Nom de la période", startsOn: "Date de début",
    endsOn: "Date de fin", createPeriod: "Créer une période", periodCreated: "Période comptable créée.",
    open: "Ouverte", closed: "Clôturée",
    chart: "Plan comptable", addAccount: "Ajouter un compte", code: "Code du compte",
    accountName: "Intitulé", accountClass: "Classe",
    asset: "Actif", liability: "Passif", equity: "Capitaux propres",
    income: "Produit", expense: "Charge", saveAccount: "Enregistrer le compte",
    mapping: "Comptes de vente et achats", cash: "Compte de caisse",
    bank: "Compte de virement", tpe: "Compte de compensation TPE",
    revenue: "Compte de ventes", outputTax: "TVA collectée",
    inventory: "Compte de stock", cogs: "Coût des marchandises vendues",
    payables: "Compte fournisseurs", inputTax: "TVA déductible",
    optionalNone: "Non défini", saveMapping: "Enregistrer le paramétrage",
    taxRules: "Règles fiscales", taxCode: "Code taxe", taxLabel: "Libellé",
    taxRate: "Taux (ex. 0.19)", validFrom: "Date de début",
    validUntil: "Date de fin (facultative)", saveTax: "Enregistrer la taxe",
    loading: "Chargement des paramètres...", refresh: "Actualiser",
    created: "Enregistré.", mappingSaved: "Comptes de vente enregistrés.",
    failed: "Opération impossible.", required: "Veuillez remplir les champs requis.",
    notConfigured: "Les comptes de vente ne sont pas configurés.",
    setupHint: "Aucune vente ne peut être comptabilisée avant la configuration et la validation des comptes par le comptable.",
    postable: "Lettrable", inactive: "Inactif",
  },
  en: {
    title: "Accounting setup", subtitle: "Chart of accounts, tax rules and sale posting accounts.",
    periods: "Accounting periods", periodName: "Period name", startsOn: "Start date",
    endsOn: "End date", createPeriod: "Create accounting period", periodCreated: "Accounting period created.",
    open: "Open", closed: "Closed",
    chart: "Chart of accounts", addAccount: "Add account", code: "Account code",
    accountName: "Account name", accountClass: "Account class",
    asset: "Asset", liability: "Liability", equity: "Equity",
    income: "Income", expense: "Expense", saveAccount: "Save account",
    mapping: "Sales and purchasing posting map", cash: "Cash account",
    bank: "Bank transfer account", tpe: "TPE clearing account",
    revenue: "Sales revenue account", outputTax: "Output VAT payable",
    inventory: "Inventory account", cogs: "Cost of goods sold account",
    payables: "Accounts payable", inputTax: "Input tax receivable",
    optionalNone: "Not configured", saveMapping: "Save accounting map",
    taxRules: "Tax rules", taxCode: "Tax code", taxLabel: "Tax label",
    taxRate: "Rate (e.g. 0.19)", validFrom: "Effective from",
    validUntil: "Effective until (optional)", saveTax: "Save tax rule",
    loading: "Loading settings...", refresh: "Refresh",
    created: "Saved successfully.", mappingSaved: "Sale posting map saved.",
    failed: "The operation could not be completed.", required: "Complete the required fields.",
    notConfigured: "Sale posting accounts are not configured.",
    setupHint: "A sale cannot be posted until the organisation's accountant has configured and reviewed these accounts.",
    postable: "Postable", inactive: "Inactive",
  },
};

const classKeys: AccountClass[] = ["asset", "liability", "equity", "income", "expense"];

type Props = { locale: Locale };

export function FinancePage({ locale }: Props) {
  const t = messages[locale];
  const { apiFetch } = useAuth();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [taxRules, setTaxRules] = useState<TaxRule[]>([]);
  const [periods, setPeriods] = useState<Period[]>([]);
  const [mapping, setMapping] = useState<Mapping | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const [accountCode, setAccountCode] = useState("");
  const [accountName, setAccountName] = useState("");
  const [accountClass, setAccountClass] = useState<AccountClass>("asset");
  const [taxCode, setTaxCode] = useState("");
  const [taxLabel, setTaxLabel] = useState("");
  const [taxRate, setTaxRate] = useState("");
  const [validFrom, setValidFrom] = useState(new Date().toISOString().slice(0, 10));
  const [validUntil, setValidUntil] = useState("");
  const [periodName, setPeriodName] = useState("");
  const [periodStart, setPeriodStart] = useState(new Date().getFullYear()+"-01-01");
  const [periodEnd, setPeriodEnd] = useState(new Date().getFullYear()+"-12-31");
  const [busy, setBusy] = useState(false);
  const [mappingValues, setMappingValues] = useState<Record<string, string>>({
    cash_account_id: "",
    bank_transfer_account_id: "",
    tpe_clearing_account_id: "",
    sales_revenue_account_id: "",
    output_tax_account_id: "",
    inventory_account_id: "",
    cost_of_goods_sold_account_id: "",
    accounts_payable_account_id: "",
    input_tax_account_id: "",
  });

  useEffect(() => {
    let active = true;

    async function loadData() {
      try {
        const [accountResponse, taxResponse, mappingResponse, periodResponse] = await Promise.all([
          apiFetch("/accounting/accounts"),
          apiFetch("/accounting/tax-rules"),
          apiFetch("/accounting/mapping"),
          apiFetch("/accounting/periods"),
        ]);
        if (!accountResponse.ok || !taxResponse.ok || !mappingResponse.ok || !periodResponse.ok) {
          throw new Error(t.failed);
        }
        const [accountData, taxData, mappingData, periodData] = await Promise.all([
          accountResponse.json() as Promise<Account[]>,
          taxResponse.json() as Promise<TaxRule[]>,
          mappingResponse.json() as Promise<Mapping | null>,
          periodResponse.json() as Promise<Period[]>,
        ]);
        if (!active) return;
        setAccounts(accountData);
        setTaxRules(taxData);
        setPeriods(periodData);
        setMapping(mappingData);
        if (mappingData) {
          setMappingValues({
            cash_account_id: mappingData.cash_account_id,
            bank_transfer_account_id: mappingData.bank_transfer_account_id,
            tpe_clearing_account_id: mappingData.tpe_clearing_account_id,
            sales_revenue_account_id: mappingData.sales_revenue_account_id,
            output_tax_account_id: mappingData.output_tax_account_id ?? "",
            inventory_account_id: mappingData.inventory_account_id,
            cost_of_goods_sold_account_id: mappingData.cost_of_goods_sold_account_id,
            accounts_payable_account_id: mappingData.accounts_payable_account_id ?? "",
            input_tax_account_id: mappingData.input_tax_account_id ?? "",
          });
        }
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

  async function createAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accountCode.trim() || !accountName.trim()) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/accounting/accounts", {
        method: "POST",
        body: JSON.stringify({
          account_code: accountCode.trim(),
          account_name: accountName.trim(),
          account_class: accountClass,
          is_postable: true,
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      setAccountCode("");
      setAccountName("");
      setNotice(t.created);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function saveMapping(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const required = [
      "cash_account_id", "bank_transfer_account_id", "tpe_clearing_account_id",
      "sales_revenue_account_id", "inventory_account_id", "cost_of_goods_sold_account_id",
    ];
    if (required.some((key) => !mappingValues[key])) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/accounting/mapping", {
        method: "PUT",
        body: JSON.stringify({
          ...mappingValues,
          output_tax_account_id: mappingValues.output_tax_account_id || null,
          accounts_payable_account_id: mappingValues.accounts_payable_account_id || null,
          input_tax_account_id: mappingValues.input_tax_account_id || null,
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      const saved = (await response.json()) as Mapping;
      setMapping(saved);
      setNotice(t.mappingSaved);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function createTaxRule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!taxCode.trim() || !taxLabel.trim() || !taxRate.trim() || !validFrom) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/accounting/tax-rules", {
        method: "POST",
        body: JSON.stringify({
          code: taxCode.trim(),
          label: taxLabel.trim(),
          rate: taxRate.trim(),
          valid_from: validFrom,
          valid_until: validUntil || null,
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      setTaxCode("");
      setTaxLabel("");
      setTaxRate("");
      setValidUntil("");
      setNotice(t.created);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  async function createPeriod(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!periodName.trim() || !periodStart || !periodEnd) {
      setError(t.required);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/accounting/periods", {
        method: "POST",
        body: JSON.stringify({
          name: periodName.trim(),
          starts_on: periodStart,
          ends_on: periodEnd,
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? t.failed);
      }
      setPeriodName("");
      setNotice(t.periodCreated);
      setLoading(true);
      setReload((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t.failed);
    } finally {
      setBusy(false);
    }
  }

  const accountOptions = (accountClass: AccountClass) =>
    accounts.filter((account) => account.account_class === accountClass && account.is_active && account.is_postable);

  const mappingFields: Array<{ key: string; label: string; className: AccountClass; optional?: boolean }> = [
    { key: "cash_account_id", label: t.cash, className: "asset" },
    { key: "bank_transfer_account_id", label: t.bank, className: "asset" },
    { key: "tpe_clearing_account_id", label: t.tpe, className: "asset" },
    { key: "sales_revenue_account_id", label: t.revenue, className: "income" },
    { key: "output_tax_account_id", label: t.outputTax, className: "liability", optional: true },
    { key: "inventory_account_id", label: t.inventory, className: "asset" },
    { key: "cost_of_goods_sold_account_id", label: t.cogs, className: "expense" },
    { key: "accounts_payable_account_id", label: t.payables, className: "liability", optional: true },
    { key: "input_tax_account_id", label: t.inputTax, className: "asset", optional: true },
  ];

  return (
    <section className="finance-workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="finance-heading">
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
      {loading ? <div className="finance-empty">{t.loading}</div> : null}

      <div className="finance-section-heading">
        <h2><BookOpen size={17} />{t.chart}</h2>
        <span>{accounts.length}</span>
      </div>

      <form className="finance-form-panel" onSubmit={createAccount}>
        <div className="finance-form-heading">
          <h3>{t.addAccount}</h3>
        </div>
        <div className="finance-form-grid">
          <label>{t.code}
            <input value={accountCode} onChange={(event) => setAccountCode(event.target.value)} required maxLength={40} />
          </label>
          <label>{t.accountName}
            <input value={accountName} onChange={(event) => setAccountName(event.target.value)} required maxLength={180} />
          </label>
          <label>{t.accountClass}
            <select value={accountClass} onChange={(event) => setAccountClass(event.target.value as AccountClass)}>
              {classKeys.map((key) => <option key={key} value={key}>{t[key]}</option>)}
            </select>
          </label>
        </div>
        <button className="primary-button" disabled={busy}><Plus size={15} />{t.saveAccount}</button>
      </form>

      <div className="finance-account-list">
        {accounts.map((account) => (
          <article key={account.id} className="finance-account-row">
            <code dir="ltr">{account.account_code}</code>
            <strong>{account.account_name}</strong>
            <span>{t[account.account_class]}</span>
            <small>{account.is_active && account.is_postable ? t.postable : t.inactive}</small>
          </article>
        ))}
      </div>

      <div className="finance-section-heading">
        <h2><Scale size={17} />{t.mapping}</h2>
        {mapping ? <span>{t.mappingSaved}</span> : <span>{t.notConfigured}</span>}
      </div>
      {!mapping && <p className="finance-hint">{t.setupHint}</p>}
      <form className="finance-form-panel" onSubmit={saveMapping}>
        <div className="finance-form-grid">
          {mappingFields.map((field) => (
            <label key={field.key}>
              {field.label}
              <select value={mappingValues[field.key] ?? ""}
                onChange={(event) => setMappingValues((current) => ({ ...current, [field.key]: event.target.value }))}>
                <option value="">{field.optional ? t.optionalNone : t.required}</option>
                {accountOptions(field.className).map((account) => (
                  <option key={account.id} value={account.id}>
                    {account.account_code} — {account.account_name}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <button className="primary-button" disabled={busy}><Save size={15} />{t.saveMapping}</button>
      </form>

      <div className="finance-section-heading">
        <h2><Calculator size={17} />{t.taxRules}</h2>
        <span>{taxRules.length}</span>
      </div>
      <form className="finance-form-panel" onSubmit={createTaxRule}>
        <div className="finance-form-grid">
          <label>{t.taxCode}
            <input value={taxCode} onChange={(event) => setTaxCode(event.target.value)} required maxLength={40} />
          </label>
          <label>{t.taxLabel}
            <input value={taxLabel} onChange={(event) => setTaxLabel(event.target.value)} required maxLength={160} />
          </label>
          <label>{t.taxRate}
            <input value={taxRate} onChange={(event) => setTaxRate(event.target.value)} inputMode="decimal" placeholder="0.19" required />
          </label>
          <label>{t.validFrom}
            <input type="date" value={validFrom} onChange={(event) => setValidFrom(event.target.value)} required />
          </label>
          <label>{t.validUntil}
            <input type="date" value={validUntil} onChange={(event) => setValidUntil(event.target.value)} />
          </label>
        </div>
        <button className="primary-button" disabled={busy}><Plus size={15} />{t.saveTax}</button>
      </form>

      <div className="finance-tax-list">
        {taxRules.map((tax) => (
          <article className="finance-tax-row" key={tax.id}>
            <div><strong>{tax.label}</strong><small>{tax.code}</small></div>
            <b>{tax.rate}</b>
            <span>{tax.valid_from}{tax.valid_until ? ` — ${tax.valid_until}` : ""}</span>
          </article>
        ))}
      </div>

      <div className="finance-section-heading">
        <h2><Calculator size={17} />{t.periods}</h2>
        <span>{periods.length}</span>
      </div>
      <form className="finance-form-panel" onSubmit={createPeriod}>
        <div className="finance-form-grid">
          <label>{t.periodName}
            <input value={periodName} onChange={(event) => setPeriodName(event.target.value)} required maxLength={120} />
          </label>
          <label>{t.startsOn}
            <input type="date" value={periodStart} onChange={(event) => setPeriodStart(event.target.value)} required />
          </label>
          <label>{t.endsOn}
            <input type="date" value={periodEnd} onChange={(event) => setPeriodEnd(event.target.value)} required />
          </label>
        </div>
        <button className="primary-button" disabled={busy}><Plus size={15} />{t.createPeriod}</button>
      </form>
      <div className="finance-tax-list">
        {periods.map((period) => (
          <article className="finance-tax-row" key={period.id}>
            <div><strong>{period.name}</strong><small>{period.starts_on} — {period.ends_on}</small></div>
            <b>{period.status === "open" ? t.open : t.closed}</b>
          </article>
        ))}
      </div>
    </section>
  );
}
