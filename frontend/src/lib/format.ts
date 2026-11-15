import { ApiError } from "../api/client";
import type { AppointmentStatus, Modality, Role } from "../api/types";

const TZ = "America/Bogota";
const OFFSET = "-05:00"; // Colombia no usa horario de verano

export const STATUS_LABEL: Record<AppointmentStatus, string> = {
  PENDING: "Pendiente",
  CONFIRMED: "Confirmada",
  COMPLETED: "Completada",
  CANCELLED: "Cancelada",
  NO_SHOW: "No asistió",
};

export const ROLE_LABEL: Record<Role, string> = {
  ADMIN: "Administrador",
  RECEPTIONIST: "Recepcionista",
  PROFESSIONAL: "Profesional",
  CLIENT: "Cliente",
};

export const MODALITY_LABEL: Record<Modality, string> = {
  IN_PLACE: "En el establecimiento",
  HOME: "A domicilio",
};

export const WEEKDAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];

export const money = (value: string | number) =>
  new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 }).format(
    Number(value),
  );

const fmt = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("es-CO", { timeZone: TZ, ...options });

export const fmtTime = (iso: string) => fmt({ hour: "numeric", minute: "2-digit", hour12: true }).format(new Date(iso));
export const fmtDay = (iso: string) => fmt({ weekday: "long", day: "numeric", month: "long" }).format(new Date(iso));
export const fmtShortDay = (iso: string) => fmt({ weekday: "short", day: "numeric", month: "short" }).format(new Date(iso));
export const fmtDateTime = (iso: string) => `${fmtShortDay(iso)}, ${fmtTime(iso)}`;

/** Fecha local de Bogotá (YYYY-MM-DD) de un instante. */
export const localDate = (moment: Date = new Date()) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" }).format(moment);

export const addDays = (day: string, n: number) => {
  const d = new Date(`${day}T12:00:00${OFFSET}`);
  d.setUTCDate(d.getUTCDate() + n);
  return localDate(d);
};

export const dayRange = (day: string) => ({
  from: `${day}T00:00:00${OFFSET}`,
  to: `${addDays(day, 1)}T00:00:00${OFFSET}`,
});

export const toIso = (day: string, hm: string) => `${day}T${hm.slice(0, 5)}:00${OFFSET}`;

/** Día de la semana con lunes = 0, como en el backend. */
export const weekdayOf = (day: string) => (new Date(`${day}T12:00:00${OFFSET}`).getUTCDay() + 6) % 7;

export const hm = (time: string) => time.slice(0, 5);

type Detail = { start_at?: string; service?: string; professional?: string; name?: string; phone?: string | null };

/** Líneas legibles de los detalles que devuelve el backend (D-1, D-2 y D-8). */
export const detailLines = (error: unknown): string[] =>
  error instanceof ApiError
    ? (error.details as Detail[]).slice(0, 5).map((d) =>
        d.start_at
          ? `${fmtDateTime(d.start_at)} · ${d.service ?? ""}${d.professional ? ` · ${d.professional}` : ""}`
          : `${d.name ?? ""}${d.phone ? ` · ${d.phone}` : ""}`,
      )
    : [];

export const errorMessage = (error: unknown) => {
  if (!(error instanceof ApiError)) return "Ocurrió un error inesperado. Intenta de nuevo.";
  const lines = detailLines(error);
  return lines.length ? `${error.message} ${lines.join("; ")}.` : error.message;
};

export const sortByStart = <T extends { start_at: string }>(items: T[]) =>
  [...items].sort((a, b) => a.start_at.localeCompare(b.start_at));
