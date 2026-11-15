import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import type { Role } from "../api/types";
import { ErrorScreen, LoadingScreen } from "../components/Status";
import { useAuth } from "./AuthContext";

interface Props {
  roles?: Role[];
  children: ReactNode;
}

/** La UI solo oculta pantallas; la autorización real siempre la aplica el backend. */
export function ProtectedRoute({ roles, children }: Props) {
  const { state, retry } = useAuth();
  switch (state.status) {
    case "loading":
      return <LoadingScreen />;
    case "outside-telegram":
      return <Navigate to="/fuera-de-telegram" replace />;
    case "unauthenticated":
      return <ErrorScreen message="Tu sesión expiró. Vuelve a abrir la Mini App." onRetry={retry} />;
    case "error":
      return <ErrorScreen message={state.message} onRetry={retry} />;
    case "authenticated":
      if (roles && !roles.includes(state.user.role)) {
        return <ErrorScreen title="Sin permiso" message="No tienes acceso a esta sección." />;
      }
      return <>{children}</>;
  }
}
