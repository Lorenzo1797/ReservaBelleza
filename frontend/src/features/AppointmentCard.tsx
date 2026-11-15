import { useNavigate } from "react-router-dom";

import type { Appointment } from "../api/types";
import { MODALITY_LABEL, fmtShortDay, fmtTime } from "../lib/format";
import { Card, StatusBadge } from "../ui";

/** Elemento de lista de citas; muestra a la persona relevante según quién consulta. */
export function AppointmentCard({ appointment: a, showClient = false }: { appointment: Appointment; showClient?: boolean }) {
  const navigate = useNavigate();
  return (
    <Card onClick={() => navigate(`/citas/${a.id}`)}>
      <div className="between">
        <strong>
          {fmtTime(a.start_at)} – {fmtTime(a.service_end_at)}
        </strong>
        <StatusBadge status={a.status} />
      </div>
      <p>{a.service.name}</p>
      <p className="muted small">
        {showClient ? `${a.client.name} · ` : ""}
        {a.professional.name} · {MODALITY_LABEL[a.modality]}
      </p>
      <p className="muted small">{fmtShortDay(a.start_at)}</p>
    </Card>
  );
}
