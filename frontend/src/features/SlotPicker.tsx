import { useMemo, useState } from "react";

import { api } from "../api/client";
import type { Modality } from "../api/types";
import { MAX_ADVANCE_DAYS } from "../lib/constants";
import { addDays, fmtTime, localDate } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import { Async, Empty } from "../ui";

export interface SlotChoice {
  professional_id: number;
  professional_name: string;
  start_at: string;
}

interface Props {
  serviceId: number;
  modality: Modality;
  zoneId?: number | null;
  professionalId?: number | null;
  value: SlotChoice | null;
  onChange: (choice: SlotChoice | null) => void;
  /** Cambia para forzar una nueva consulta de horarios (p. ej. tras un conflicto). */
  refreshKey?: number;
}

const MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
const HEAD = ["L", "M", "X", "J", "V", "S", "D"];

function monthCells(year: number, month: number) {
  const first = new Date(Date.UTC(year, month, 1));
  const lead = (first.getUTCDay() + 6) % 7;
  const days = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const cells: (string | null)[] = Array(lead).fill(null);
  for (let d = 1; d <= days; d++) cells.push(`${year}-${String(month + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`);
  return cells;
}

/** Selector de fecha (hoy a 60 días) y de horario libre según el backend. */
export function SlotPicker({ serviceId, modality, zoneId, professionalId, value, onChange, refreshKey = 0 }: Props) {
  const today = localDate();
  const last = addDays(today, MAX_ADVANCE_DAYS);
  const [day, setDay] = useState<string | null>(null);
  const [cursor, setCursor] = useState(() => ({ y: Number(today.slice(0, 4)), m: Number(today.slice(5, 7)) - 1 }));
  const cells = useMemo(() => monthCells(cursor.y, cursor.m), [cursor]);

  const slots = useAsync(
    () =>
      day
        ? api.slots({ service_id: serviceId, date: day, modality, zone_id: zoneId, professional_id: professionalId })
        : Promise.resolve(null),
    [day, serviceId, modality, zoneId, professionalId, refreshKey],
  );

  const canPrev = `${cursor.y}-${String(cursor.m + 1).padStart(2, "0")}` > today.slice(0, 7);
  const canNext = `${cursor.y}-${String(cursor.m + 1).padStart(2, "0")}` < last.slice(0, 7);
  const move = (delta: number) =>
    setCursor(({ y, m }) => {
      const t = y * 12 + m + delta;
      return { y: Math.floor(t / 12), m: t % 12 };
    });

  return (
    <div className="slotpicker">
      <div className="calendar">
        <div className="calendar-head">
          <button type="button" className="icon-btn" onClick={() => move(-1)} disabled={!canPrev} aria-label="Mes anterior">
            ‹
          </button>
          <strong>
            {MONTHS[cursor.m]} {cursor.y}
          </strong>
          <button type="button" className="icon-btn" onClick={() => move(1)} disabled={!canNext} aria-label="Mes siguiente">
            ›
          </button>
        </div>
        <div className="calendar-grid" role="grid">
          {HEAD.map((h) => (
            <span key={h} className="calendar-dow">
              {h}
            </span>
          ))}
          {cells.map((cell, i) =>
            cell === null ? (
              <span key={`e${i}`} />
            ) : (
              <button
                key={cell}
                type="button"
                className={`day${cell === day ? " selected" : ""}${cell === today ? " today" : ""}`}
                disabled={cell < today || cell > last}
                aria-pressed={cell === day}
                aria-label={cell}
                onClick={() => {
                  setDay(cell);
                  onChange(null);
                }}
              >
                {Number(cell.slice(8))}
              </button>
            ),
          )}
        </div>
      </div>

      {day && (
        <div className="slots">
          <Async state={slots}>
            {(data) => {
              const groups = data?.professionals.filter((p) => p.slots.length) ?? [];
              if (!groups.length) {
                return <Empty title="Sin horarios disponibles" text="Prueba con otro día." />;
              }
              return (
                <>
                  {groups.map((p) => (
                    <div key={p.professional_id} className="slot-group">
                      {groups.length > 1 && <h3>{p.name}</h3>}
                      <div className="slot-list">
                        {p.slots.map((slot) => {
                          const selected = value?.start_at === slot && value.professional_id === p.professional_id;
                          return (
                            <button
                              key={slot}
                              type="button"
                              className={`slot${selected ? " selected" : ""}`}
                              aria-pressed={selected}
                              onClick={() =>
                                onChange({ professional_id: p.professional_id, professional_name: p.name, start_at: slot })
                              }
                            >
                              {fmtTime(slot)}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </>
              );
            }}
          </Async>
        </div>
      )}
    </div>
  );
}
