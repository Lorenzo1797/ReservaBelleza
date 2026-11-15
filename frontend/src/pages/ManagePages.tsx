import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { api, ApiError } from "../api/client";
import type { Business, Client, Interval, OperationMode, Role, Service, ServiceInput, StaffMember, Zone } from "../api/types";
import { WeeklyEditor, intervalsError } from "../features/WeeklyEditor";
import { BookingWizard } from "../features/BookingWizard";
import { ROLE_LABEL, addDays, errorMessage, localDate, money } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { Async, Button, Card, ConfirmDialog, Empty, Field, Notice } from "../ui";
import { PageHeader } from "../ui/Layout";

/** Definiciones del informe (D-5): Atendidas = COMPLETED, Canceladas = CANCELLED, Ausencias = NO_SHOW. */
const REPORT_LABEL: Record<string, string> = {
  PENDING: "Pendientes",
  CONFIRMED: "Confirmadas",
  COMPLETED: "Atendidas",
  CANCELLED: "Canceladas",
  NO_SHOW: "Ausencias",
};

/** Ejecuta una operación mostrando un aviso de éxito o el error del backend. */
function useAction() {
  const [message, setMessage] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, ok: string, after?: () => void, handled?: (e: unknown) => boolean) => {
    setBusy(true);
    setMessage(null);
    try {
      await fn();
      setMessage({ kind: "success", text: ok });
      after?.();
    } catch (e) {
      if (!handled?.(e)) setMessage({ kind: "error", text: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };
  return { message, busy, run, notice: message && <Notice kind={message.kind}>{message.text}</Notice> };
}

export function ManageHubPage() {
  const navigate = useNavigate();
  const items: [string, string, string][] = [
    ["/gestion/servicios", "Servicios", "Catálogo, precios y duración"],
    ["/gestion/profesionales", "Profesionales", "Equipo y servicios que atienden"],
    ["/gestion/personal", "Personal", "Roles y acceso del equipo"],
    ["/gestion/clientes", "Clientes", "Búsqueda, datos e historial"],
    ["/gestion/configuracion", "Configuración", "Establecimiento, horarios y zonas"],
    ["/informes", "Informes", "Resumen, ocupación y servicios más reservados"],
  ];
  return (
    <>
      <PageHeader title="Gestión" />
      <div className="stack">
        {items.map(([to, title, text]) => (
          <Card key={to} onClick={() => navigate(to)}>
            <strong>{title}</strong>
            <p className="muted small">{text}</p>
          </Card>
        ))}
      </div>
    </>
  );
}

const EMPTY_SERVICE: ServiceInput = { name: "", description: "", price: "", duration_minutes: 60, active: true, home_service_enabled: false };

export function ServicesAdminPage() {
  const list = useAsync(api.services, []);
  const [editing, setEditing] = useState<{ id: number | null; data: ServiceInput } | null>(null);
  const action = useAction();

  const save = (e: FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    const { id, data } = editing;
    const body = { ...data, description: data.description || null };
    action.run(
      () => (id ? api.updateService(id, body) : api.createService(body)),
      "Servicio guardado.",
      () => {
        setEditing(null);
        list.reload();
      },
    );
  };

  return (
    <>
      <PageHeader title="Servicios" />
      <div className="stack">
        {action.notice}
        <Button onClick={() => setEditing({ id: null, data: EMPTY_SERVICE })}>Nuevo servicio</Button>
        {editing && (
          <form className="card stack" onSubmit={save}>
            <Field label="Nombre">
              <input required value={editing.data.name} onChange={(e) => setEditing({ ...editing, data: { ...editing.data, name: e.target.value } })} />
            </Field>
            <Field label="Descripción">
              <textarea value={editing.data.description ?? ""} onChange={(e) => setEditing({ ...editing, data: { ...editing.data, description: e.target.value } })} />
            </Field>
            <Field label="Precio (COP)">
              <input required inputMode="decimal" value={editing.data.price} onChange={(e) => setEditing({ ...editing, data: { ...editing.data, price: e.target.value } })} />
            </Field>
            <Field label="Duración (minutos)" hint="Múltiplos de 5">
              <input required type="number" min={5} step={5} value={editing.data.duration_minutes} onChange={(e) => setEditing({ ...editing, data: { ...editing.data, duration_minutes: Number(e.target.value) } })} />
            </Field>
            <label className="check">
              <input type="checkbox" checked={editing.data.active} onChange={(e) => setEditing({ ...editing, data: { ...editing.data, active: e.target.checked } })} /> Activo
            </label>
            <label className="check">
              <input type="checkbox" checked={editing.data.home_service_enabled} onChange={(e) => setEditing({ ...editing, data: { ...editing.data, home_service_enabled: e.target.checked } })} /> Permite domicilio
            </label>
            <div className="row">
              <Button type="submit" disabled={action.busy}>Guardar</Button>
              <Button variant="ghost" onClick={() => setEditing(null)}>Cancelar</Button>
            </div>
          </form>
        )}
        <Async state={list}>
          {(items: Service[]) =>
            items.length ? (
              items.map((s) => (
                <Card key={s.id} onClick={() => setEditing({ id: s.id, data: { name: s.name, description: s.description, price: s.price, duration_minutes: s.duration_minutes, active: s.active, home_service_enabled: s.home_service_enabled } })}>
                  <div className="between">
                    <strong>{s.name}</strong>
                    <span className="price">{money(s.price)}</span>
                  </div>
                  <p className="muted small">{s.duration_minutes} min · {s.active ? "Activo" : "Inactivo"}</p>
                </Card>
              ))
            ) : (
              <Empty title="Aún no hay servicios" />
            )
          }
        </Async>
        <p className="muted small">Cambiar precio, nombre o duración no afecta a las citas ya creadas.</p>
      </div>
    </>
  );
}

export function ProfessionalsAdminPage() {
  const pros = useAsync(api.professionals, []);
  const services = useAsync(api.services, []);
  const [editing, setEditing] = useState<{ id: number | null; name: string; service_ids: number[]; active: boolean } | null>(null);
  const action = useAction();

  const save = (e: FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    const { id, name, service_ids, active } = editing;
    action.run(
      () => (id ? api.updateProfessional(id, { name, service_ids, active }) : api.createProfessional({ name, service_ids })),
      "Profesional guardado.",
      () => {
        setEditing(null);
        pros.reload();
      },
    );
  };

  const toggle = (id: number) =>
    editing && setEditing({ ...editing, service_ids: editing.service_ids.includes(id) ? editing.service_ids.filter((x) => x !== id) : [...editing.service_ids, id] });

  return (
    <>
      <PageHeader title="Profesionales" />
      <div className="stack">
        {action.notice}
        <Button onClick={() => setEditing({ id: null, name: "", service_ids: [], active: true })}>Nuevo profesional</Button>
        {editing && (
          <form className="card stack" onSubmit={save}>
            <Field label="Nombre">
              <input required value={editing.name} onChange={(e) => setEditing({ ...editing, name: e.target.value })} />
            </Field>
            <fieldset>
              <legend>Servicios que atiende</legend>
              {(services.data ?? []).map((s) => (
                <label key={s.id} className="check">
                  <input type="checkbox" checked={editing.service_ids.includes(s.id)} onChange={() => toggle(s.id)} /> {s.name}
                </label>
              ))}
            </fieldset>
            {editing.id && (
              <label className="check">
                <input type="checkbox" checked={editing.active} onChange={(e) => setEditing({ ...editing, active: e.target.checked })} /> Activo
              </label>
            )}
            <div className="row">
              <Button type="submit" disabled={action.busy}>Guardar</Button>
              <Button variant="ghost" onClick={() => setEditing(null)}>Cancelar</Button>
            </div>
          </form>
        )}
        <Async state={pros}>
          {(items) =>
            items.length ? (
              items.map((p) => (
                <Card key={p.id} onClick={() => setEditing({ id: p.id, name: p.name, service_ids: p.service_ids ?? [], active: p.active ?? true })}>
                  <strong>{p.name}</strong>
                  <p className="muted small">{p.active === false ? "Inactivo" : "Activo"} · {(p.service_ids ?? []).length} servicios</p>
                </Card>
              ))
            ) : (
              <Empty title="Aún no hay profesionales" />
            )
          }
        </Async>
      </div>
    </>
  );
}

const ASSIGNABLE: Role[] = ["RECEPTIONIST", "PROFESSIONAL", "ADMIN"];

export function StaffAdminPage() {
  const staff = useAsync(api.staff, []);
  const pros = useAsync(api.professionals, []);
  const action = useAction();
  const [confirm, setConfirm] = useState<StaffMember | null>(null);
  const [form, setForm] = useState({ telegram_user_id: "", role: "RECEPTIONIST" as Role, professional_id: "" });

  const add = (e: FormEvent) => {
    e.preventDefault();
    action.run(
      () => api.addStaff({ telegram_user_id: Number(form.telegram_user_id), role: form.role, professional_id: form.role === "PROFESSIONAL" && form.professional_id ? Number(form.professional_id) : null }),
      "Acceso registrado.",
      () => {
        setForm({ ...form, telegram_user_id: "" });
        staff.reload();
      },
    );
  };

  const change = (m: StaffMember, data: { role?: Role; active?: boolean }, ok: string) =>
    action.run(() => api.updateStaff(m.user_id, data), ok, staff.reload);

  return (
    <>
      <PageHeader title="Personal" subtitle="Roles y acceso" />
      <div className="stack">
        {action.notice}
        <form className="card stack" onSubmit={add}>
          <h3>Dar acceso</h3>
          <Field label="ID de Telegram">
            <input required inputMode="numeric" pattern="[0-9]+" value={form.telegram_user_id} onChange={(e) => setForm({ ...form, telegram_user_id: e.target.value })} />
          </Field>
          <Field label="Rol">
            <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
              {ASSIGNABLE.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
            </select>
          </Field>
          {form.role === "PROFESSIONAL" && (
            <Field label="Profesional vinculado">
              <select required value={form.professional_id} onChange={(e) => setForm({ ...form, professional_id: e.target.value })}>
                <option value="">Selecciona…</option>
                {(pros.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </Field>
          )}
          <Button type="submit" disabled={action.busy}>Registrar</Button>
        </form>
        <Async state={staff}>
          {(items) =>
            items.length ? (
              items.map((m) => (
                <Card key={m.user_id}>
                  <div className="between">
                    <strong>{m.display_name}</strong>
                    <span className={`badge ${m.active ? "badge-ok" : "badge-off"}`}>{m.active ? "Activo" : "Desactivado"}</span>
                  </div>
                  <p className="muted small">{ROLE_LABEL[m.role]}</p>
                  <div className="row">
                    <select aria-label={`Rol de ${m.display_name}`} value={m.role} onChange={(e) => change(m, { role: e.target.value as Role }, "Rol actualizado.")}>
                      {ASSIGNABLE.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
                    </select>
                    {m.active ? (
                      <Button variant="danger" onClick={() => setConfirm(m)}>Desactivar</Button>
                    ) : (
                      <Button variant="secondary" onClick={() => change(m, { active: true }, "Acceso reactivado.")}>Reactivar</Button>
                    )}
                  </div>
                </Card>
              ))
            ) : (
              <Empty title="Sin personal registrado" />
            )
          }
        </Async>
      </div>
      {confirm && (
        <ConfirmDialog
          title={`¿Desactivar a ${confirm.display_name}?`}
          message="Perderá el acceso a la aplicación. Sus citas e historial se conservan."
          confirmLabel="Desactivar"
          danger
          onConfirm={() => {
            const m = confirm;
            setConfirm(null);
            change(m, { active: false }, "Acceso desactivado.");
          }}
          onCancel={() => setConfirm(null)}
        />
      )}
    </>
  );
}

export function ClientsPage() {
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  const list = useAsync(() => api.clients(term || undefined), [term]);
  const [open, setOpen] = useState<Client | null>(null);
  const action = useAction();
  const history = useAsync(() => (open ? api.appointments({ client_id: open.id, limit: 20 }) : Promise.resolve([])), [open?.id]);
  const navigate = useNavigate();

  return (
    <>
      <PageHeader title="Clientes" />
      <div className="stack">
        <form className="row" onSubmit={(e) => { e.preventDefault(); setTerm(q.trim()); }}>
          <input type="search" placeholder="Buscar por nombre o teléfono" aria-label="Buscar cliente" value={q} onChange={(e) => setQ(e.target.value)} />
          <Button type="submit" variant="secondary">Buscar</Button>
        </form>
        {action.notice}
        {open && (
          <form
            className="card stack"
            onSubmit={(e) => {
              e.preventDefault();
              action.run(() => api.updateClient(open.id, { name: open.name, phone: open.phone || null, notes: open.notes || null }), "Cliente actualizado.", list.reload);
            }}
          >
            <Field label="Nombre"><input required value={open.name} onChange={(e) => setOpen({ ...open, name: e.target.value })} /></Field>
            <Field label="Teléfono"><input value={open.phone ?? ""} onChange={(e) => setOpen({ ...open, phone: e.target.value })} /></Field>
            <Field label="Notas"><textarea value={open.notes ?? ""} onChange={(e) => setOpen({ ...open, notes: e.target.value })} /></Field>
            <div className="row">
              <Button type="submit" disabled={action.busy}>Guardar</Button>
              <Button variant="ghost" onClick={() => setOpen(null)}>Cerrar</Button>
            </div>
            <h3>Historial</h3>
            <Async state={history}>
              {(items) => items.length ? items.map((a) => (
                <button key={a.id} type="button" className="linkrow" onClick={() => navigate(`/citas/${a.id}`)}>
                  {new Date(a.start_at).toLocaleDateString("es-CO")} · {a.service.name} · {a.status}
                </button>
              )) : <p className="muted">Sin citas.</p>}
            </Async>
          </form>
        )}
        <Async state={list}>
          {(items) =>
            items.length ? (
              items.map((c) => (
                <Card key={c.id} onClick={() => setOpen(c)}>
                  <strong>{c.name}</strong>
                  <p className="muted small">{c.phone ?? "Sin teléfono"}</p>
                </Card>
              ))
            ) : (
              <Empty title="No se encontraron clientes" />
            )
          }
        </Async>
      </div>
    </>
  );
}

export function SettingsPage() {
  const business = useAsync(() => api.business().catch(() => null), []);
  const zones = useAsync(api.zones, []);
  const action = useAction();
  const [form, setForm] = useState<Omit<Business, "id" | "hours">>({ name: "", category: "Belleza", operation_mode: "INDEPENDENT" as OperationMode, address: "", contact: "", home_service_enabled: false });
  const [hours, setHours] = useState<Interval[]>([]);
  const [zone, setZone] = useState({ name: "", travel_minutes: "15" });
  const [impact, setImpact] = useState<ApiError | null>(null);

  useEffect(() => {
    if (business.data) {
      const { id: _id, hours: h, ...rest } = business.data;
      void _id;
      setForm(rest);
      setHours(h);
    }
  }, [business.data]);

  const persist = (confirmImpact: boolean) => {
    setImpact(null);
    action.run(
      () => api.saveBusiness({ ...form, address: form.address || null, contact: form.contact || null, hours, ...(confirmImpact ? { confirm_impact: true } : {}) }),
      "Configuración guardada.",
      business.reload,
      (e) => {
        if (e instanceof ApiError && e.code === "schedule_change_affects_appointments") {
          setImpact(e);
          return true;
        }
        return false;
      },
    );
  };

  const save = (e: FormEvent) => {
    e.preventDefault();
    const problem = intervalsError(hours);
    if (problem) return action.run(() => Promise.reject(new Error(problem)), "");
    persist(false);
  };

  return (
    <>
      <PageHeader title="Configuración" />
      <div className="stack">
        {action.notice}
        {!business.loading && !business.data && <Notice>El establecimiento aún no está configurado. Completa el formulario.</Notice>}
        <form className="stack" onSubmit={save}>
          <Card>
            <div className="stack">
              <Field label="Nombre"><input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
              <Field label="Categoría"><input required value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></Field>
              <Field label="Modo de operación">
                <select value={form.operation_mode} onChange={(e) => setForm({ ...form, operation_mode: e.target.value as OperationMode })}>
                  <option value="INDEPENDENT">Independiente</option>
                  <option value="MULTI_PROFESSIONAL">Varios profesionales</option>
                </select>
              </Field>
              <Field label="Dirección"><input value={form.address ?? ""} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
              <Field label="Contacto"><input value={form.contact ?? ""} onChange={(e) => setForm({ ...form, contact: e.target.value })} /></Field>
              <label className="check">
                <input type="checkbox" checked={form.home_service_enabled} onChange={(e) => setForm({ ...form, home_service_enabled: e.target.checked })} /> Atiende a domicilio
              </label>
            </div>
          </Card>
          <h2>Horario del establecimiento</h2>
          <Card><WeeklyEditor value={hours} onChange={setHours} /></Card>
          <Button type="submit" block disabled={action.busy}>Guardar configuración</Button>
        </form>

        <h2>Zonas a domicilio</h2>
        <form
          className="card stack"
          onSubmit={(e) => {
            e.preventDefault();
            action.run(() => api.createZone({ name: zone.name, travel_minutes: Number(zone.travel_minutes), active: true }), "Zona creada.", () => {
              setZone({ name: "", travel_minutes: "15" });
              zones.reload();
            });
          }}
        >
          <Field label="Nombre de la zona"><input required value={zone.name} onChange={(e) => setZone({ ...zone, name: e.target.value })} /></Field>
          <Field label="Minutos de desplazamiento"><input required type="number" min={0} step={5} value={zone.travel_minutes} onChange={(e) => setZone({ ...zone, travel_minutes: e.target.value })} /></Field>
          <Button type="submit" variant="secondary" disabled={action.busy}>Añadir zona</Button>
        </form>
        <Async state={zones}>
          {(items: Zone[]) =>
            items.map((z) => (
              <Card key={z.id}>
                <div className="between">
                  <strong>{z.name}</strong>
                  <Button variant="ghost" onClick={() => action.run(() => api.updateZone(z.id, { active: !z.active }), "Zona actualizada.", zones.reload)}>
                    {z.active ? "Desactivar" : "Activar"}
                  </Button>
                </div>
                <p className="muted small">{z.travel_minutes} min · {z.active ? "Activa" : "Inactiva"}</p>
              </Card>
            ))
          }
        </Async>
        {impact && (
          <ConfirmDialog
            title="Hay citas fuera del nuevo horario"
            message={`${errorMessage(impact)} Las citas se conservan y quedan registradas en su historial. ¿Guardar de todos modos?`}
            confirmLabel="Guardar de todos modos"
            onConfirm={() => persist(true)}
            onCancel={() => setImpact(null)}
          />
        )}
      </div>
    </>
  );
}

export function ReportsPage() {
  const monthStart = `${localDate().slice(0, 8)}01`;
  const [from, setFrom] = useState(monthStart);
  const [to, setTo] = useState(localDate());
  const report = useAsync(() => api.report(from, to), [from, to]);
  return (
    <>
      <PageHeader title="Informes" subtitle="Resumen del periodo" />
      <div className="stack">
        <div className="row">
          <Field label="Desde"><input type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} /></Field>
          <Field label="Hasta"><input type="date" value={to} min={from} max={addDays(localDate(), 366)} onChange={(e) => e.target.value && setTo(e.target.value)} /></Field>
        </div>
        <Async state={report}>
          {(r) => (
            <>
              <Card>
                <span className="stat">{r.total}</span>
                <span className="muted small">Citas en el periodo (todos los estados)</span>
                <ul className="plain">
                  {Object.entries(r.by_status).map(([k, v]) => <li key={k}>{REPORT_LABEL[k] ?? k}: {v}</li>)}
                </ul>
              </Card>
              <h2>Tiempo comprometido</h2>
              <p className="muted small">Minutos reservados en citas no canceladas sobre los minutos disponibles. No es tiempo atendido.</p>
              {r.occupancy.length ? r.occupancy.map((o) => (
                <Card key={o.professional_id}>
                  <div className="between"><strong>{o.name}</strong><span>{o.occupancy_percent}%</span></div>
                  <div className="bar" role="progressbar" aria-valuenow={o.occupancy_percent} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${Math.min(100, o.occupancy_percent)}%` }} /></div>
                  <p className="muted small">{o.booked_minutes} de {o.available_minutes} min</p>
                </Card>
              )) : <p className="muted">Sin profesionales activos.</p>}
              <h2>Servicios más reservados</h2>
              <p className="muted small">Citas no canceladas por servicio.</p>
              {r.top_services.length ? (
                <Card><ol className="plain">{r.top_services.map((s) => <li key={s.service_id}>{s.name} · {s.appointments}</li>)}</ol></Card>
              ) : <p className="muted">Sin datos en este periodo.</p>}
            </>
          )}
        </Async>
      </div>
    </>
  );
}

export function CreateAppointmentPage() {
  return <BookingWizard />;
}
