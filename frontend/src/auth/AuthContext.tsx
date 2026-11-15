import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiError, api, setAccessToken, setUnauthorizedHandler } from "../api/client";
import type { CurrentUser } from "../api/types";
import { getInitData } from "../telegram/telegram";
import { setupTelegramUi } from "../telegram/ui";

export type AuthState =
  | { status: "loading" }
  | { status: "outside-telegram" }
  | { status: "unauthenticated" }
  | { status: "error"; message: string }
  | { status: "authenticated"; user: CurrentUser };

interface AuthContextValue {
  state: AuthState;
  retry: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setUnauthorizedHandler(() => setState({ status: "unauthenticated" }));
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    (async () => {
      const initData = await getInitData();
      if (cancelled) return;
      if (!initData) {
        setState({ status: "outside-telegram" });
        return;
      }
      setupTelegramUi();
      try {
        const session = await api.loginWithTelegram(initData);
        if (cancelled) return;
        setAccessToken(session.access_token);
        setState({ status: "authenticated", user: session.user });
      } catch (error) {
        if (cancelled) return;
        const message =
          error instanceof ApiError && error.status === 401
            ? "Tu sesión de Telegram no es válida o caducó. Vuelve a abrir la Mini App."
            : error instanceof ApiError
              ? error.message
              : "Error inesperado";
        setState({ status: "error", message });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const value = useMemo(() => ({ state, retry }), [state, retry]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de AuthProvider");
  return ctx;
}
