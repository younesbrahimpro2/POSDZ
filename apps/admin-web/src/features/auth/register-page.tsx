"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Building2, Copy, KeyRound } from "lucide-react";
import { useAuth, type OrganizationRegistration } from "@/features/auth/auth-provider";

export function RegisterPage() {
  const { registerOrganization } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [legalName, setLegalName] = useState("");
  const [tradingName, setTradingName] = useState("");
  const [branchName, setBranchName] = useState("المقر الرئيسي");
  const [branchCode, setBranchCode] = useState("MAIN");
  const [result, setResult] = useState<OrganizationRegistration | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [copied, setCopied] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const created = await registerOrganization({
        email,
        password,
        full_name: fullName,
        legal_name: legalName,
        trading_name: tradingName || undefined,
        branch_name: branchName,
        branch_code: branchCode,
      });
      setResult(created);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "تعذر إنشاء المؤسسة.");
    } finally {
      setSubmitting(false);
    }
  }

  async function copyOrganizationId() {
    if (!result) return;
    try {
      await navigator.clipboard.writeText(result.organization_id);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <main className="auth-page" dir="rtl">
      <section className="auth-card auth-card-wide">
        <Link className="auth-brand" href="/" aria-label="Smart Retail DZ">
          <span className="brand-mark">SR</span>
          <span><strong>سمارت ريتيل DZ</strong><small>إدارة متجرك من مكان واحد</small></span>
        </Link>

        {!result ? (
          <>
            <div className="auth-heading">
              <span className="auth-icon"><Building2 size={22} /></span>
              <h1>أنشئ مؤسستك</h1>
              <p>سننشئ المؤسسة والفرع الأول وحساب المالك ضمن معاملة واحدة.</p>
            </div>

            <form className="auth-form auth-form-grid" onSubmit={handleSubmit}>
              <div>
                <label htmlFor="owner-name">اسم المالك</label>
                <input id="owner-name" required minLength={2} maxLength={120}
                  autoComplete="name" value={fullName}
                  onChange={(event) => setFullName(event.target.value)} />
              </div>
              <div>
                <label htmlFor="owner-email">البريد الإلكتروني</label>
                <input id="owner-email" type="email" required autoComplete="email"
                  value={email} onChange={(event) => setEmail(event.target.value)} />
              </div>
              <div className="auth-span">
                <label htmlFor="business-legal-name">الاسم القانوني للمؤسسة</label>
                <input id="business-legal-name" required minLength={2} maxLength={200}
                  value={legalName} onChange={(event) => setLegalName(event.target.value)} />
              </div>
              <div className="auth-span">
                <label htmlFor="business-trading-name">الاسم التجاري (اختياري)</label>
                <input id="business-trading-name" maxLength={200}
                  value={tradingName} onChange={(event) => setTradingName(event.target.value)} />
              </div>
              <div>
                <label htmlFor="branch-name">اسم الفرع الأول</label>
                <input id="branch-name" required minLength={2} maxLength={120}
                  value={branchName} onChange={(event) => setBranchName(event.target.value)} />
              </div>
              <div>
                <label htmlFor="branch-code">رمز الفرع</label>
                <input id="branch-code" required minLength={2} maxLength={20}
                  value={branchCode} onChange={(event) => setBranchCode(event.target.value)} dir="ltr" />
              </div>
              <div className="auth-span">
                <label htmlFor="owner-password">كلمة المرور (12 حرفاً على الأقل)</label>
                <input id="owner-password" type="password" required minLength={12} maxLength={128}
                  autoComplete="new-password" value={password}
                  onChange={(event) => setPassword(event.target.value)} />
              </div>

              {error && <div className="auth-error auth-span" role="alert">{error}</div>}

              <button className="auth-submit auth-span" type="submit" disabled={submitting}>
                {submitting ? "جارٍ إنشاء المؤسسة..." : "إنشاء المؤسسة وحساب المالك"}
                <ArrowLeft size={17} />
              </button>
            </form>
            <div className="auth-divider"><span>لديك حساب بالفعل؟</span></div>
            <Link className="auth-secondary" href="/login">العودة إلى تسجيل الدخول</Link>
          </>
        ) : (
          <div className="registration-success">
            <span className="auth-icon success-icon"><KeyRound size={23} /></span>
            <h1>تم إنشاء المؤسسة</h1>
            <p>تم إنشاء حساب المالك والفرع الأول. احتفظ بمعرّف المؤسسة؛ ستحتاجه عند تسجيل الدخول.</p>
            <div className="organization-id-panel">
              <span>معرّف المؤسسة</span>
              <code dir="ltr">{result.organization_id}</code>
              <button className="copy-id-button" onClick={copyOrganizationId} type="button">
                <Copy size={15} /> {copied ? "تم النسخ" : "نسخ المعرّف"}
              </button>
            </div>
            <div className="registration-meta">
              <span>معرّف الفرع</span>
              <code dir="ltr">{result.branch_id}</code>
              <span>معرّف المالك</span>
              <code dir="ltr">{result.owner_user_id}</code>
            </div>
            <Link className="auth-submit auth-link-submit" href="/login">
              الانتقال إلى تسجيل الدخول <ArrowLeft size={17} />
            </Link>
          </div>
        )}
        <p className="auth-footnote">هذه عملية إنشاء أولية. لا تبدأ بإدخال بيانات تجارية حقيقية قبل إعداد النسخ الاحتياطي ومراجعة الأمان والامتثال.</p>
      </section>
    </main>
  );
}
