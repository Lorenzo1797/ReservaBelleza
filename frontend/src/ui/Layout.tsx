import type { ReactNode } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import type { Role } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { useBackButton } from "../telegram/ui";
import { Icon } from "../ui";

interface NavItem {
  to: string;
  label: string;
  icon: Parameters<typeof Icon>[0]["name"];
  end?: boolean;
}

export const NAV: Record<Role, NavItem[]> = {
  CLIENT: [
    { to: "/", label: "Inicio", icon: "home", end: true },
    { to: "/servicios", label: "Servicios", icon: "scissors" },
    { to: "/reservar", label: "Reservar", icon: "plus" },
    { to: "/mis-citas", label: "Mis citas", icon: "calendar" },
    { to: "/perfil", label: "Perfil", icon: "user" },
  ],
  ADMIN: [
    { to: "/", label: "Panel", icon: "home", end: true },
    { to: "/agenda", label: "Agenda", icon: "calendar" },
    { to: "/solicitudes", label: "Solicitudes", icon: "inbox" },
    { to: "/gestion", label: "Gestión", icon: "grid" },
    { to: "/perfil", label: "Perfil", icon: "user" },
  ],
  RECEPTIONIST: [
    { to: "/", label: "Agenda", icon: "calendar", end: true },
    { to: "/solicitudes", label: "Solicitudes", icon: "inbox" },
    { to: "/crear-cita", label: "Crear cita", icon: "plus" },
    { to: "/clientes", label: "Clientes", icon: "users" },
    { to: "/perfil", label: "Perfil", icon: "user" },
  ],
  PROFESSIONAL: [
    { to: "/", label: "Mi agenda", icon: "calendar", end: true },
    { to: "/disponibilidad", label: "Disponibilidad", icon: "clock" },
    { to: "/perfil", label: "Perfil", icon: "user" },
  ],
};

const ROOTS = new Set(["/", "/servicios", "/reservar", "/mis-citas", "/perfil", "/agenda", "/solicitudes", "/gestion",
  "/crear-cita", "/clientes", "/disponibilidad"]);

/** Estructura común: contenido desplazable y navegación inferior según el rol. */
export function AppShell() {
  const { state } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const isRoot = ROOTS.has(pathname);
  useBackButton(isRoot ? null : () => navigate(-1));
  if (state.status !== "authenticated") return null;
  const items = NAV[state.user.role];
  return (
    <div className="shell">
      <main className="content">
        <Outlet />
      </main>
      <nav className="tabbar" aria-label="Navegación principal">
        {items.map((item) => (
          <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => `tab${isActive ? " active" : ""}`}>
            <Icon name={item.icon} />
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  return (
    <header className="page-header">
      {!ROOTS.has(pathname) && (
        <button type="button" className="icon-btn" onClick={() => navigate(-1)} aria-label="Volver">
          <Icon name="back" />
        </button>
      )}
      <div className="page-title">
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {action}
    </header>
  );
}
