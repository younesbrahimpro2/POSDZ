"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export type AuthUser = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  organization_id: string;
  organization_name: string;
};

type AuthPayload = {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  csrf_token: string;
  user: AuthUser;
};

export type OrganizationRegistration = {
  organization_id: string;
  branch_id: string;
  owner_user_id: string;
  message: string;
};

type LoginInput = {
  email: string;
  password: string;
  organization_id: string;
};

type RegisterInput = {
  email: string;
  password: string;
  full_name: string;
  legal_name: string;
  trading_name?: string;
  branch_name: string;
  branch_code: string;
};

type AuthContextValue = {
  ready: boolean;
  accessToken: string | null;
  user: AuthUser | null;
  login: (input: LoginInput) => Promise<void>;
  registerOrganization: (input: RegisterInput) => Promise<OrganizationRegistration>;
  logout: () => Promise<void>;
  apiFetch: (path: string, init?: RequestInit) => Promise<Response>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${name}=`;
  const match = document.cookie.split("; ").find((entry) => entry.startsWith(prefix));
  return match ? decodeURIComponent(match.slice(prefix.length)) : null;
}

async function responseError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail
        .map((item) => (typeof item === "object" && item && "msg" in item ? String(item.msg) : "Invalid input"))
        .join("، ");
    }
  } catch {
    // Use a stable generic error when the server does not return JSON.
  }
  return `Request failed (${response.status})`;
}

export function AuthProvider({ children }: Readonly<{ children: ReactNode }>) {
  const [ready, setReady] = useState(false);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);

  const applyAuth = useCallback((payload: AuthPayload) => {
    setAccessToken(payload.access_token);
    setUser(payload.user);
  }, []);

  const restoreSession = useCallback(async () => {
    const csrfToken = getCookie("posdz_csrf");
    if (!csrfToken) return false;

    try {
      const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrfToken },
      });
      if (!response.ok) return false;
      const payload = (await response.json()) as AuthPayload;
      applyAuth(payload);
      return true;
    } catch {
      return false;
    }
  }, [applyAuth]);

  useEffect(() => {
    let active = true;
    void (async () => {
      await restoreSession();
      if (active) setReady(true);
    })();
    return () => {
      active = false;
    };
  }, [restoreSession]);

  const login = useCallback(async (input: LoginInput) => {
    const response = await fetch(`${API_BASE_URL}/auth/login`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    if (!response.ok) throw new Error(await responseError(response));
    const payload = (await response.json()) as AuthPayload;
    applyAuth(payload);
  }, [applyAuth]);

  const registerOrganization = useCallback(async (input: RegisterInput) => {
    const response = await fetch(`${API_BASE_URL}/auth/organizations`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    if (!response.ok) throw new Error(await responseError(response));
    return (await response.json()) as OrganizationRegistration;
  }, []);

  const logout = useCallback(async () => {
    const csrfToken = getCookie("posdz_csrf");
    try {
      if (csrfToken) {
        await fetch(`${API_BASE_URL}/auth/logout`, {
          method: "POST",
          credentials: "include",
          headers: { "X-CSRF-Token": csrfToken },
        });
      }
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  const apiFetch = useCallback(async (path: string, init: RequestInit = {}) => {
    const headers = new Headers(init.headers);
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    if (init.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    return fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
      credentials: "include",
    });
  }, [accessToken]);

  const value = useMemo<AuthContextValue>(() => ({
    ready,
    accessToken,
    user,
    login,
    registerOrganization,
    logout,
    apiFetch,
  }), [ready, accessToken, user, login, registerOrganization, logout, apiFetch]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
