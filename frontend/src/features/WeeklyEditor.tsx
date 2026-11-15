import type { Interval } from "../api/types";
import { WEEKDAYS, hm } from "../lib/format";
import { Button } from "../ui";

/** Editor semanal: varios intervalos por día permiten representar pausas. */
export function WeeklyEditor({ value, onChange }: { value: Interval[]; onChange: (next: Interval[]) => void }) {
  const update = (target: Interval, patch: Partial<Interval>) =>
    onChange(value.map((i) => (i === target ? { ...i, ...patch } : i)));

  return (
    <div className="weekly">
      {WEEKDAYS.map((label, weekday) => {
        const rows = value.filter((i) => i.weekday === weekday);
        return (
          <fieldset key={weekday} className="weekday">
            <legend>{label}</legend>
            {rows.length === 0 && <p className="muted small">Cerrado</p>}
            {rows.map((row, idx) => (
              <div key={idx} className="interval">
                <input type="time" step={1800} aria-label={`${label} desde`} value={hm(row.start_time)} onChange={(e) => update(row, { start_time: `${e.target.value}:00` })} />
                <span>a</span>
                <input type="time" step={1800} aria-label={`${label} hasta`} value={hm(row.end_time)} onChange={(e) => update(row, { end_time: `${e.target.value}:00` })} />
                <button type="button" className="icon-btn" aria-label={`Quitar intervalo de ${label}`} onClick={() => onChange(value.filter((i) => i !== row))}>✕</button>
              </div>
            ))}
            <Button
              variant="ghost"
              onClick={() => onChange([...value, { weekday, start_time: rows.length ? "14:00:00" : "09:00:00", end_time: rows.length ? "18:00:00" : "13:00:00" }])}
            >
              + Añadir horario
            </Button>
          </fieldset>
        );
      })}
    </div>
  );
}

/** Validación mínima en cliente; el backend sigue siendo la autoridad. */
export function intervalsError(value: Interval[]): string | null {
  for (const i of value) {
    if (!i.start_time || !i.end_time || i.start_time.startsWith(":") || i.end_time.startsWith(":")) return "Completa todas las horas.";
    if (i.start_time >= i.end_time) return "La hora de inicio debe ser anterior a la de fin.";
  }
  return null;
}
