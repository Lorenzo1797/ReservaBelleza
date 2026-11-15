import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { ApiError, api } from "../api/client";
import type { Business, Client, Modality, Professional, Service, Zone } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { MODALITY_LABEL, errorMessage, fmtDay, fmtTime, money } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { Async, Button, Card, Empty, Field, Notice } from "../ui";
import { PageHeader } from "../ui/Layout";
import { SlotPicker, type SlotChoice } from "./SlotPicker";

type Step = "service" | "modality" | "when" | "client" | "summary";

interface Catalog {
  business: Business;
  services: Service[];
  professionals: Professional[];
  zones: Zone[];
}

const loadCatalog = async (): Promise<Catalog> => {
  const [business, services, professionals, zones] = await Promise.all([
    api.business(),
    api.services(),
    api.professionals(),
    api.zones(),
  ]);
  return { business, services: services.filter((s) => s.active), professionals, zones: zones.filter((z) => z.active) };
};

/** Flujo de reserva compartido: el cliente solicita; recepción/administración crea por un cliente. */
export function BookingWizard() {
  const { state } = useAuth();
  const role = state.status === "authenticated" ? state.user.role : "CLIENT";
  const staff = role === "ADMIN" || role === "RECEPTIONIST";
  const catalog = useAsync(loadCatalog, []);

  return (
    <>
      <PageHeader title={staff ? "Crear cita" : "Reservar"} />
      <Async state={catalog}>{(data) => <Wizard catalog={data} staff={staff} />}</Async>
    </>
  );
}

function Wizard({ catalog, staff }: { catalog: Catalog; staff: boolean }) {
  const navigate = useNavigate();
  const { business, services, professionals, zones } = catalog;
  const [step, setStep] = useState<Step>("service");
  const [service, setService] = useState<Service | null>(null);
  const [modality, setModality] = useState<Modality>("IN_PLACE");
  const [zoneId, setZoneId] = useState<number | null>(null);
  const [address, setAddress] = useState("");
  const [proFilter, setProFilter] = useState<number | null>(null);
  const [slot, setSlot] = useState<SlotChoice | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [existing, setExisting] = useState<Client | null>(null);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [lastConfirm, setLastConfirm] = useState(false);

  const homePossible = !!service && business.home_service_enabled && service.home_service_enabled && zones.length > 0;
  const steps: Step[] = useMemo(
    () => ["service", ...(homePossible ? (["modality"] as Step[]) : []), "when", ...(staff ? (["client"] as Step[]) : []), "summary"],
    [homePossible, staff],
  );
  const index = steps.indexOf(step);
  const go = (delta: number) => {
    setError(null);
    setStep(steps[Math.min(Math.max(index + delta, 0), steps.length - 1)]);
  };

  const clients = useAsync(() => (staff && step === "client" ? api.clients(search || undefined) : Promise.resolve([])), [
    staff,
    step,
    search,
  ]);

  const proOptions = useMemo(
    () => professionals.filter((p) => p.active !== false && (!p.service_ids || !service || p.service_ids.includes(service.id))),
    [professionals, service],
  );
  const multi = business.operation_mode === "MULTI_PROFESSIONAL";
  const homeReady = modality === "IN_PLACE" || (zoneId !== null && address.trim().length >= 5);
  const clientReady = !staff || existing !== null || name.trim().length > 0;

  const canNext: Record<Step, boolean> = {
    service: !!service,
    modality: homeReady,
    when: !!slot,
    client: clientReady,
    summary: true,
  };

  const submit = async (confirm: boolean, allowDuplicate = false) => {
    if (!service || !slot) return;
    setBusy(true);
    setError(null);
    setLastConfirm(confirm);
    try {
      const created = await api.createAppointment({
        service_id: service.id,
        professional_id: slot.professional_id,
        start_at: slot.start_at,
        modality,
        zone_id: modality === "HOME" ? zoneId : null,
        address: modality === "HOME" ? address.trim() : null,
        ...(staff
          ? existing
            ? { on_behalf_of_client_id: existing.id }
            : { client: { name: name.trim(), phone: phone.trim() || null } }
          : phone.trim()
            ? { client: { name: "-", phone: phone.trim() } }
            : {}),
        confirm: staff && confirm,
        ...(allowDuplicate ? { allow_duplicate_client: true } : {}),
      });
      navigate(`/citas/${created.id}`, { replace: true, state: { justCreated: true } });
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, "unknown", errorMessage(e)));
    } finally {
      setBusy(false);
    }
  };

  if (!services.length) {
    return <Empty title="Aún no hay servicios" text="El establecimiento todavía no publicó servicios para reservar." />;
  }

  return (
    <div className="wizard">
      <ol className="progress" aria-label="Progreso">
        {steps.map((s, i) => (
          <li key={s} className={i <= index ? "done" : ""} aria-current={s === step ? "step" : undefined} />
        ))}
      </ol>

      {step === "service" && (
        <div className="stack">
          <h2>¿Qué servicio deseas?</h2>
          {services.map((s) => (
            <Card key={s.id} onClick={() => { setService(s); setSlot(null); setModality("IN_PLACE"); setZoneId(null); }} className={service?.id === s.id ? "selected" : ""}>
              <div className="between">
                <strong>{s.name}</strong>
                <span className="price">{money(s.price)}</span>
              </div>
              {s.description && <p className="muted">{s.description}</p>}
              <p className="muted small">{s.duration_minutes} min</p>
            </Card>
          ))}
        </div>
      )}

      {step === "modality" && (
        <div className="stack">
          <h2>¿Dónde será la cita?</h2>
          <div className="segmented" role="radiogroup" aria-label="Modalidad">
            {(["IN_PLACE", "HOME"] as Modality[]).map((m) => (
              <button key={m} type="button" role="radio" aria-checked={modality === m} className={modality === m ? "selected" : ""} onClick={() => { setModality(m); setSlot(null); }}>
                {MODALITY_LABEL[m]}
              </button>
            ))}
          </div>
          {modality === "HOME" && (
            <>
              <Field label="Zona de cobertura">
                <select value={zoneId ?? ""} onChange={(e) => { setZoneId(e.target.value ? Number(e.target.value) : null); setSlot(null); }}>
                  <option value="">Selecciona una zona</option>
                  {zones.map((z) => (
                    <option key={z.id} value={z.id}>{z.name}</option>
                  ))}
                </select>
              </Field>
              <Field label="Dirección" hint="Calle, número y datos para llegar">
                <input value={address} maxLength={255} onChange={(e) => setAddress(e.target.value)} autoComplete="street-address" />
              </Field>
            </>
          )}
        </div>
      )}

      {step === "when" && service && (
        <div className="stack">
          <h2>Elige fecha y hora</h2>
          {multi && proOptions.length > 1 && (
            <div className="chips" role="radiogroup" aria-label="Profesional">
              <button type="button" role="radio" aria-checked={proFilter === null} className={proFilter === null ? "selected" : ""} onClick={() => { setProFilter(null); setSlot(null); }}>
                Cualquiera
              </button>
              {proOptions.map((p) => (
                <button key={p.id} type="button" role="radio" aria-checked={proFilter === p.id} className={proFilter === p.id ? "selected" : ""} onClick={() => { setProFilter(p.id); setSlot(null); }}>
                  {p.name}
                </button>
              ))}
            </div>
          )}
          <SlotPicker serviceId={service.id} modality={modality} zoneId={zoneId} professionalId={proFilter} value={slot} onChange={setSlot} refreshKey={refreshKey} />
        </div>
      )}

      {step === "client" && (
        <div className="stack">
          <h2>¿Para quién es la cita?</h2>
          <Field label="Buscar cliente existente">
            <input type="search" value={search} placeholder="Nombre o teléfono" onChange={(e) => setSearch(e.target.value)} />
          </Field>
          <Async state={clients}>
            {(list) => (
              <div className="stack">
                {list.slice(0, 5).map((c) => (
                  <Card key={c.id} onClick={() => setExisting(existing?.id === c.id ? null : c)} className={existing?.id === c.id ? "selected" : ""}>
                    <strong>{c.name}</strong>
                    <p className="muted small">{c.phone ?? "Sin teléfono"}</p>
                  </Card>
                ))}
              </div>
            )}
          </Async>
          {!existing && (
            <>
              <h3>O registra un cliente nuevo</h3>
              <Field label="Nombre">
                <input value={name} maxLength={160} onChange={(e) => setName(e.target.value)} />
              </Field>
              <Field label="Teléfono (opcional)">
                <input type="tel" value={phone} maxLength={30} onChange={(e) => setPhone(e.target.value)} />
              </Field>
            </>
          )}
        </div>
      )}

      {step === "summary" && service && slot && (
        <div className="stack">
          <h2>Revisa tu cita</h2>
          <Card>
            <dl className="details">
              <dt>Servicio</dt><dd>{service.name}</dd>
              <dt>Fecha</dt><dd>{fmtDay(slot.start_at)}</dd>
              <dt>Hora</dt><dd>{fmtTime(slot.start_at)}</dd>
              <dt>Profesional</dt><dd>{slot.professional_name}</dd>
              <dt>Modalidad</dt><dd>{MODALITY_LABEL[modality]}</dd>
              {modality === "HOME" && (<><dt>Dirección</dt><dd>{address}</dd></>)}
              {staff && (<><dt>Cliente</dt><dd>{existing?.name ?? name}</dd></>)}
              <dt>Precio</dt><dd>{money(service.price)}</dd>
            </dl>
          </Card>
          {!staff && (
            <>
              <Field label="Teléfono de contacto (opcional)">
                <input type="tel" value={phone} maxLength={30} onChange={(e) => setPhone(e.target.value)} />
              </Field>
              <Notice>Tu solicitud quedará pendiente hasta que el establecimiento la confirme.</Notice>
            </>
          )}
          {error && (
            <Notice kind="error">
              {errorMessage(error)}
              {error.code === "possible_duplicate_client" && (
                <>
                  <p className="small">Si es otra persona, puedes crearla igualmente. No se fusionan clientes.</p>
                  <Button variant="secondary" disabled={busy} onClick={() => submit(lastConfirm, true)}>
                    Crear de todos modos
                  </Button>
                </>
              )}
              {error.status === 409 && error.code !== "possible_duplicate_client" && (
                <Button variant="secondary" onClick={() => { setSlot(null); setRefreshKey((k) => k + 1); setStep("when"); setError(null); }}>
                  Ver horarios actualizados
                </Button>
              )}
            </Notice>
          )}
        </div>
      )}

      <div className="actions">
        {index > 0 && (
          <Button variant="secondary" onClick={() => go(-1)} disabled={busy}>
            Atrás
          </Button>
        )}
        {step !== "summary" ? (
          <Button onClick={() => go(1)} disabled={!canNext[step]}>
            Continuar
          </Button>
        ) : staff ? (
          <>
            <Button variant="secondary" onClick={() => submit(false)} disabled={busy}>
              Crear (pendiente)
            </Button>
            <Button onClick={() => submit(true)} disabled={busy}>
              Crear y confirmar
            </Button>
          </>
        ) : (
          <Button onClick={() => submit(false)} disabled={busy}>
            {busy ? "Enviando…" : "Solicitar cita"}
          </Button>
        )}
      </div>
    </div>
  );
}
