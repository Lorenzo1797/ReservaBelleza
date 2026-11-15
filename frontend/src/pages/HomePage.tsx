import { useAuth } from "../auth/AuthContext";
import { ClientHome } from "./ClientPages";
import { AgendaPage, DashboardPage } from "./StaffPages";

/** Pantalla de inicio según el rol; la autorización real sigue siendo del backend. */
export function HomePage() {
  const { state } = useAuth();
  if (state.status !== "authenticated") return null;
  switch (state.user.role) {
    case "ADMIN":
      return <DashboardPage />;
    case "RECEPTIONIST":
    case "PROFESSIONAL":
      return <AgendaPage />;
    default:
      return <ClientHome />;
  }
}
