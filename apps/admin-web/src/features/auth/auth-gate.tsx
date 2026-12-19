"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/features/auth/auth-provider";

export function AuthGate({ children }: Readonly<{ children: ReactNode }>) {
  const { ready, user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (ready && !user) router.replace("/login");
  }, [ready, user, router]);

  if (!ready || !user) {
    return (
      <main className="auth-loading" aria-live="polite">
        <div className="auth-loading-mark">SR</div>
        <p>جارٍ التحقق من جلسة الدخول...</p>
      </main>
    );
  }

  return children;
}
