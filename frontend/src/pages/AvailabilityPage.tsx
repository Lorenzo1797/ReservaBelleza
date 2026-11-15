import { useEffect, useState } from "react";

import { api, ApiError } from "../api/client";
import type { Interval } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { WeeklyEditor, intervalsError } from "../features/WeeklyEditor";
import { errorMessage } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { Async, Button, Card, ConfirmDialog, Empty, Notice } from "../ui";
import { PageHeader } from "../ui/Layout";

/** El profesional define su propia disponibilidad; el backend la limita al horario del establecimiento. */
export function AvailabilityPage() {
  const { state } = useAuth();
  const professionalId = state.status === "authenticated" ? state.user.professional_id : null;
  const current = useAsync(() => (professionalId ? api.availabilityOf(professionalId) : Promise.resolve(null)), [professionalId]);
  const [draft, setDraft] = useState<Interval[]>([]);
  const [message, setMessage] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [impact, setImpact] = useState<ApiError | null>(null);

  useEffect(() => {
    if (current.data) setDraft(current.data.intervals);
  }, [current.data]);

  if (!professionalId) {
    return (
      <>
        <PageHeader title="Mi disponibilidad" />
        <Empty title="Tu usuario no está vinculado a un profesional" text="Pide al administrador que complete tu vinculación." />
      </>
    );
  }

  const save = async (confirmImpact = false) => {
    const problem = intervalsError(draft);
    if (problem) return setMessage({ kind: "error", text: problem });
    setBusy(true);
    setMessage(null);
    setImpact(null);
    try {
      await api.saveAvailability(professionalId, draft, confirmImpact);
      setMessage({ kind: "success", text: "Disponibilidad guardada." });
      current.reload();
    } catch (e) {
      if (e instanceof ApiError && e.code === "schedule_change_affects_appointments") setImpact(e);
      else setMessage({ kind: "error", text: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Mi disponibilidad" subtitle="Horas en las que atiendes cada semana" />
      <Async state={current}>
        {() => (
          <div className="stack">
            <Card>
              <WeeklyEditor value={draft} onChange={setDraft} />
            </Card>
            {message && <Notice kind={message.kind}>{message.text}</Notice>}
            <Button block disabled={busy} onClick={() => save()}>{busy ? "Guardando…" : "Guardar disponibilidad"}</Button>
          </div>
        )}
      </Async>
      {impact && (
        <ConfirmDialog
          title="Hay citas fuera del nuevo horario"
          message={`${errorMessage(impact)} Las citas se conservan, pero quedarán fuera de tu horario. ¿Guardar de todos modos?`}
          confirmLabel="Guardar de todos modos"
          onConfirm={() => save(true)}
          onCancel={() => setImpact(null)}
        />
      )}
    </>
  );
}
