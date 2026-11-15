import { useState } from "react";
import { useLocation, useParams } from "react-router-dom";

import { api } from "../api/client";
import type { Appointment, AppointmentStatus } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { MODALITY_LABEL, STATUS_LABEL, errorMessage, fmtDateTime, fmtDay, fmtTime, money } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { Async, Button, Card, ConfirmDialog, Notice, StatusBadge } from "../ui";
import { PageHeader } from "../ui/Layout";
import { SlotPicker, type SlotChoice } from "./SlotPicker";

/** Detalle compartido: las acciones disponibles dependen del rol y del estado (el backend decide en última instancia). */
export function AppointmentDetailPage() {
  const id = Number(useParams().id);
  const state = useAsync(() => api.appointment(id), [id]);
  return (
    <>
      <PageHeader title="Detalle de la cita" />
      <Async state={state}>{(appt) => <Detail appt={appt} reload={state.reload} />}</Async>
    </>
  );
}

function Detail({ appt, reload }: { appt: Appointment; reload: () => void }) {
  const { state } = useAuth();
  const location = useLocation();
  const role = state.status === "authenticated" ? state.user.role : "CLIENT";
  const staff = role === "ADMIN" || role === "RECEPTIONIST";
  const active = appt.status === "PENDING" || appt.status === "CONFIRMED";
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [askCancel, setAskCancel] = useState(false);
  const [rescheduling, setRescheduling] = useState(false);
  const [slot, setSlot] = useState<SlotChoice | null>(null);
  const business = useAsync(() => api.business().catch(() => null), []);

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      setAskCancel(false);
      setRescheduling(false);
      setSlot(null);
      reload();
    } catch (e) {
      setAskCancel(false);
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      {(location.state as { justCreated?: boolean } | null)?.justCreated && (
        <Notice kind="success">
          {appt.status === "PENDING" ? "Solicitud enviada. Te avisaremos cuando sea confirmada." : "Cita creada."}
        </Notice>
      )}
      <Card>
        <div className="between">
          <h2>{appt.service.name}</h2>
          <StatusBadge status={appt.status} />
        </div>
        <dl className="details">
          <dt>Fecha</dt><dd>{fmtDay(appt.start_at)}</dd>
          <dt>Hora</dt><dd>{fmtTime(appt.start_at)} – {fmtTime(appt.service_end_at)}</dd>
          <dt>Profesional</dt><dd>{appt.professional.name}</dd>
          {role !== "CLIENT" && (<><dt>Cliente</dt><dd>{appt.client.name}{appt.client.phone ? ` · ${appt.client.phone}` : ""}</dd></>)}
          <dt>Modalidad</dt><dd>{MODALITY_LABEL[appt.modality]}</dd>
          {appt.address && (<><dt>Dirección</dt><dd>{appt.address}</dd></>)}
          <dt>Precio</dt><dd>{money(appt.price)}</dd>
        </dl>
      </Card>

      {error && <Notice kind="error">{error}</Notice>}

      {staff && appt.status === "PENDING" && (
        <Button block disabled={busy} onClick={() => run(() => api.actOnAppointment(appt.id, { action: "CONFIRM" }))}>
          Confirmar cita
        </Button>
      )}
      {staff && active && (
        <div className="row">
          <Button variant="secondary" disabled={busy} onClick={() => setRescheduling((v) => !v)}>
            Reprogramar
          </Button>
          <Button variant="danger" disabled={busy} onClick={() => setAskCancel(true)}>
            Cancelar cita
          </Button>
        </div>
      )}
      {rescheduling && (
        <Card>
          <h3>Nueva fecha y hora</h3>
          <SlotPicker serviceId={appt.service.id} modality={appt.modality} zoneId={appt.zone_id} value={slot} onChange={setSlot} />
          {slot && (
            <Button
              block
              disabled={busy}
              onClick={() =>
                run(() =>
                  api.actOnAppointment(appt.id, { action: "RESCHEDULE", start_at: slot.start_at, professional_id: slot.professional_id }),
                )
              }
            >
              Reprogramar a {fmtDateTime(slot.start_at)}
            </Button>
          )}
        </Card>
      )}

      {role !== "CLIENT" && appt.status === "CONFIRMED" && (
        <div className="row">
          <Button disabled={busy} onClick={() => run(() => api.closeAppointment(appt.id, "COMPLETED"))}>
            Marcar completada
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => run(() => api.closeAppointment(appt.id, "NO_SHOW"))}>
            No asistió
          </Button>
        </div>
      )}

      {role === "CLIENT" && active && (
        <Notice>
          Para modificar o cancelar esta cita, comunícate con el establecimiento
          {business.data?.contact ? `: ${business.data.contact}` : "."}
        </Notice>
      )}

      {appt.history && appt.history.length > 0 && (
        <Card>
          <h3>Historial</h3>
          <ul className="timeline">
            {appt.history.map((h, i) => (
              <li key={i}>
                <strong>{STATUS_LABEL[h.new_status as AppointmentStatus]}</strong>
                <span className="muted small"> · {fmtDateTime(h.changed_at)}</span>
                {h.note && <p className="muted small">{h.note}</p>}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {askCancel && (
        <ConfirmDialog
          title="¿Cancelar la cita?"
          message="El cliente recibirá un aviso y el horario quedará libre."
          confirmLabel="Sí, cancelar"
          danger
          onConfirm={() => run(() => api.actOnAppointment(appt.id, { action: "CANCEL" }))}
          onCancel={() => setAskCancel(false)}
        />
      )}
    </div>
  );
}
