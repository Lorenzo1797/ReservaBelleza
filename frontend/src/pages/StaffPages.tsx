import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { api } from "../api/client";
import type { Appointment } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { AppointmentCard } from "../features/AppointmentCard";
import { addDays, dayRange, errorMessage, fmtDay, fmtDateTime, localDate, money, sortByStart } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { Async, Button, Card, Empty, Notice, StatusBadge } from "../ui";
import { PageHeader } from "../ui/Layout";

/** Agenda diaria. El backend ya limita al profesional a sus propias citas. */
export function AgendaPage() {
  const { state } = useAuth();
  const role = state.status === "authenticated" ? state.user.role : "CLIENT";
  const [day, setDay] = useState(localDate());
  const [pro, setPro] = useState<number | null>(null);
  const pros = useAsync(() => (role === "PROFESSIONAL" ? Promise.resolve([]) : api.professionals()), [role]);
  const list = useAsync(() => {
    const { from, to } = dayRange(day);
    return api.appointments({ from, to, professional_id: pro ?? undefined });
  }, [day, pro]);

  return (
    <>
      <PageHeader title={role === "PROFESSIONAL" ? "Mi agenda" : "Agenda"} subtitle={fmtDay(`${day}T12:00:00-05:00`)} />
      <div className="stack">
        <div className="daynav">
          <Button variant="secondary" onClick={() => setDay(addDays(day, -1))} aria-label="Día anterior">‹</Button>
          <input type="date" value={day} onChange={(e) => e.target.value && setDay(e.target.value)} aria-label="Fecha" />
          <Button variant="secondary" onClick={() => setDay(addDays(day, 1))} aria-label="Día siguiente">›</Button>
          <Button variant="ghost" onClick={() => setDay(localDate())}>Hoy</Button>
        </div>
        {pros.data && pros.data.length > 1 && (
          <div className="chips" role="radiogroup" aria-label="Filtrar por profesional">
            <button type="button" role="radio" aria-checked={pro === null} className={pro === null ? "selected" : ""} onClick={() => setPro(null)}>Todos</button>
            {pros.data.map((p) => (
              <button key={p.id} type="button" role="radio" aria-checked={pro === p.id} className={pro === p.id ? "selected" : ""} onClick={() => setPro(p.id)}>{p.name}</button>
            ))}
          </div>
        )}
        <Async state={list}>
          {(items) =>
            items.length ? (
              sortByStart(items).map((a) => <AppointmentCard key={a.id} appointment={a} showClient />)
            ) : (
              <Empty title="Sin citas este día" text="Cuando haya reservas aparecerán aquí." />
            )
          }
        </Async>
      </div>
    </>
  );
}

/** Solicitudes pendientes con acciones rápidas. */
export function RequestsPage() {
  const navigate = useNavigate();
  const list = useAsync(() => api.appointments({ status: "PENDING" }), []);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<number | null>(null);

  const act = async (a: Appointment, action: "CONFIRM" | "CANCEL") => {
    setBusy(a.id);
    setError(null);
    try {
      await api.actOnAppointment(a.id, { action });
      list.reload();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <PageHeader title="Solicitudes" subtitle="Citas pendientes de confirmar" />
      <div className="stack">
        {error && <Notice kind="error">{error}</Notice>}
        <Async state={list}>
          {(items) =>
            items.length ? (
              sortByStart(items).map((a) => (
                <Card key={a.id}>
                  <div className="between">
                    <strong>{a.client.name}</strong>
                    <StatusBadge status={a.status} />
                  </div>
                  <p>{a.service.name} · {money(a.price)}</p>
                  <p className="muted small">{fmtDateTime(a.start_at)} · {a.professional.name}</p>
                  <div className="row">
                    <Button disabled={busy === a.id} onClick={() => act(a, "CONFIRM")}>Confirmar</Button>
                    <Button variant="danger" disabled={busy === a.id} onClick={() => act(a, "CANCEL")}>Cancelar</Button>
                    <Button variant="ghost" onClick={() => navigate(`/citas/${a.id}`)}>Detalle</Button>
                  </div>
                </Card>
              ))
            ) : (
              <Empty title="No hay solicitudes pendientes" text="Las nuevas solicitudes de clientes aparecerán aquí." />
            )
          }
        </Async>
      </div>
    </>
  );
}

/** Panel del administrador: resumen del día calculado con la agenda. */
export function DashboardPage() {
  const navigate = useNavigate();
  const today = localDate();
  const day = useAsync(() => {
    const { from, to } = dayRange(today);
    return api.appointments({ from, to });
  }, [today]);
  const pending = useAsync(() => api.appointments({ status: "PENDING" }), []);
  return (
    <>
      <PageHeader title="Panel" subtitle={fmtDay(`${today}T12:00:00-05:00`)} />
      <div className="stack">
        <div className="stats">
          <Card onClick={() => navigate("/agenda")}>
            <span className="stat">{day.data ? day.data.filter((a) => a.status !== "CANCELLED").length : "–"}</span>
            <span className="muted small">Citas de hoy</span>
          </Card>
          <Card onClick={() => navigate("/solicitudes")}>
            <span className="stat">{pending.data ? pending.data.length : "–"}</span>
            <span className="muted small">Solicitudes pendientes</span>
          </Card>
        </div>
        <h2>Próximas de hoy</h2>
        <Async state={day}>
          {(items) => {
            const rest = sortByStart(items).filter((a) => ["PENDING", "CONFIRMED"].includes(a.status) && new Date(a.service_end_at) > new Date());
            return rest.length ? rest.slice(0, 5).map((a) => <AppointmentCard key={a.id} appointment={a} showClient />) : <Empty title="Sin más citas hoy" />;
          }}
        </Async>
        <div className="row">
          <Button variant="secondary" onClick={() => navigate("/crear-cita")}>Crear cita</Button>
          <Button variant="secondary" onClick={() => navigate("/informes")}>Ver informes</Button>
        </div>
      </div>
    </>
  );
}
