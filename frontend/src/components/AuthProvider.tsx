"use client";

import { useLocale } from "next-intl";
import { createContext, use, useCallback, useEffect, useMemo, useState } from "react";
import { api, type LoginAnswer, refresh, setAccessToken, type User } from "@/lib/api-client";

type Auth = {
  /** undefined: not known yet. null: a guest. */
  user: User | null | undefined;
  /** Save the answer of login, registration or a password change. */
  accept: (answer: LoginAnswer) => void;
  /** Ask the server again who is logged in. */
  reload: () => Promise<void>;
  logout: () => Promise<boolean>;
};

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const locale = useLocale();

  const accept = useCallback((answer: LoginAnswer) => {
    setAccessToken(answer.access);
    setUser(answer.user);
  }, []);

  const reload = useCallback(async () => {
    const result = await refresh();
    setUser(result.status === "user" ? result.user : null);
  }, []);

  const logout = useCallback(async () => {
    const result = await api("POST", "auth/logout");
    if (!result.ok) return false;
    setAccessToken(null);
    setUser(null);
    return true;
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  // Emails are written in the language that the person uses on the site.
  const savedLanguage = user?.site_language;
  useEffect(() => {
    if (!savedLanguage || savedLanguage === locale) return;
    void api<User>("PATCH", "me", { site_language: locale }).then((result) => {
      if (result.ok) setUser(result.data);
    });
  }, [savedLanguage, locale]);

  const value = useMemo(() => ({ user, accept, reload, logout }), [user, accept, reload, logout]);
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth() {
  const auth = use(AuthContext);
  if (!auth) throw new Error("useAuth needs AuthProvider");
  return auth;
}
