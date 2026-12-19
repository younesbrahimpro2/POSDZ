"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, LockKeyhole, Store } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

export function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [organizationId, setOrganizationId] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login({ email, password, organization_id: organizationId.trim() });
      router.replace("/");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "تعذر تسجيل الدخول. تحقق من بياناتك.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page" dir="rtl">
      <section className="auth-card">
        <Link className="auth-brand" href="/" aria-label="Smart Retail DZ">
          <span className="brand-mark">SR</span>
          <span><strong>سمارت ريتيل DZ</strong><small>إدارة متجرك من مكان واحد</small></span>
        </Link>

        <div className="auth-heading">
          <span className="auth-icon"><LockKeyhole size={22} /></span>
          <h1>مرحباً بعودتك</h1>
          <p>سجّل الدخول إلى مساحة إدارة مؤسستك.</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <label htmlFor="login-email">البريد الإلكتروني</label>
          <input id="login-email" type="email" autoComplete="username" required
            value={email} onChange={(event) => setEmail(event.target.value)}
            placeholder="name@business.dz" />

          <label htmlFor="login-password">كلمة المرور</label>
          <input id="login-password" type="password" autoComplete="current-password" required
            value={password} onChange={(event) => setPassword(event.target.value)}
            placeholder="••••••••••••" />

          <label htmlFor="organization-id">معرّف المؤسسة</label>
          <input id="organization-id" type="text" inputMode="text" autoComplete="off" required
            value={organizationId} onChange={(event) => setOrganizationId(event.target.value)}
            placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" dir="ltr" />
          <p className="auth-hint">تجده في رسالة إنشاء المؤسسة أو لدى مسؤول الحساب.</p>

          {error && <div className="auth-error" role="alert">{error}</div>}

          <button className="auth-submit" type="submit" disabled={submitting}>
            {submitting ? "جارٍ تسجيل الدخول..." : "تسجيل الدخول"}
            <ArrowLeft size={17} />
          </button>
        </form>

        <div className="auth-divider"><span>أول مرة تستخدم POSDZ؟</span></div>
        <Link className="auth-secondary" href="/register">
          <Store size={17} /> إنشاء مؤسسة جديدة
        </Link>
        <p className="auth-footnote">تُحمى الجلسة برمز قصير العمر وملف تعريف ارتباط آمن لتجديد الدخول.</p>
      </section>
    </main>
  );
}
