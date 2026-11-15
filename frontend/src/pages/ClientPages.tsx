import { useNavigate } from "react-router-dom";

import { api } from "../api/client";
import type { Appointment } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { AppointmentCard } from "../features/AppointmentCard";
import { ROLE_LABEL, money, sortByStart } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { Async, Button, Card, Empty } from "../ui";
import { PageHeader } from "../ui/Layout";

const upcoming = (list: Appointment[]) =>
  sortByStart(list.filter((a) => (a.status === "PENDING" || a.status === "CONFIRMED") && new Date(a.service_end_at) > new Date()));

export function ClientHome() {
  const { state } = useAuth();
  const navigate = useNavigate();
  const business = useAsync(() => api.business().catch(() => null), []);
  const mine = useAsync(() => api.appointments({ limit: 100 }), []);
  const name = state.status === "authenticated" ? state.user.display_name : "";
  return (
    <>
      <PageHeader title={`Hola, ${name}`} subtitle={business.data?.name ?? "ReservaBelleza"} />
      <div className="stack">
        <Card className="hero">
          <h2>Reserva tu próxima cita</h2>
          <p>Elige servicio, fecha y hora en pocos pasos.</p>
          <Button onClick={() => navigate("/reservar")}>Reservar ahora</Button>
        </Card>
        <h2>Tu próxima cita</h2>
        <Async state={mine}>
          {(list) => {
            const next = upcoming(list)[0];
            return next ? (
              <AppointmentCard appointment={next} />
            ) : (
              <Empty title="No tienes citas próximas" text="Cuando reserves, aparecerá aquí." />
            );
          }}
        </Async>
      </div>
    </>
  );
}

export function ServicesPage() {
  const navigate = useNavigate();
  const services = useAsync(api.services, []);
  return (
    <>
      <PageHeader title="Servicios" subtitle="Catálogo del establecimiento" />
      <Async state={services}>
        {(list) => {
          const active = list.filter((s) => s.active);
          if (!active.length) return <Empty title="Aún no hay servicios publicados" />;
          return (
            <div className="stack">
              {active.map((s) => (
                <Card key={s.id}>
                  <div className="between">
                    <strong>{s.name}</strong>
                    <span className="price">{money(s.price)}</span>
                  </div>
                  {s.description && <p className="muted">{s.description}</p>}
                  <p className="muted small">{s.duration_minutes} min{s.home_service_enabled ? " · Disponible a domicilio" : ""}</p>
                </Card>
              ))}
              <Button onClick={() => navigate("/reservar")}>Reservar</Button>
            </div>
          );
        }}
      </Async>
    </>
  );
}

export function MyAppointmentsPage() {
  const mine = useAsync(() => api.appointments({ limit: 200 }), []);
  return (
    <>
      <PageHeader title="Mis citas" />
      <Async state={mine}>
        {(list) => {
          const next = upcoming(list);
          const past = sortByStart(list.filter((a) => !next.includes(a))).reverse();
          if (!list.length) return <Empty title="Todavía no tienes citas" text="Reserva tu primera cita desde la pestaña Reservar." />;
          return (
            <div className="stack">
              <h2>Próximas</h2>
              {next.length ? next.map((a) => <AppointmentCard key={a.id} appointment={a} />) : <p className="muted">Sin citas próximas.</p>}
              <h2>Historial</h2>
              {past.length ? past.map((a) => <AppointmentCard key={a.id} appointment={a} />) : <p className="muted">Sin historial.</p>}
            </div>
          );
        }}
      </Async>
    </>
  );
}

export function ProfilePage() {
  const { state } = useAuth();
  if (state.status !== "authenticated") return null;
  const { user } = state;
  return (
    <>
      <PageHeader title="Perfil" />
      <Card>
        <dl className="details">
          <dt>Nombre</dt>
          <dd>{user.display_name}</dd>
          <dt>Rol</dt>
          <dd>Rol: {ROLE_LABEL[user.role]}</dd>
        </dl>
        <p className="muted small">Tu identidad proviene de Telegram. Para cambiar tu nombre, actualízalo en Telegram.</p>
      </Card>
    </>
  );
}
