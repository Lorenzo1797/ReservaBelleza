import type {
  Appointment,
  AppointmentCreate,
  AppointmentFilters,
  AvailabilityResponse,
  Business,
  BusinessInput,
  Client,
  CurrentUser,
  Health,
  Interval,
  Modality,
  Professional,
  ReportSummary,
  Role,
  Service,
  ServiceInput,
  StaffMember,
  TokenResponse,
  Zone,
} from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// El token vive solo en memoria: nunca en localStorage/sessionStorage.
let accessToken: string | null = null;
let onUnauthorized: (() => void) | null = null;

export const setAccessToken = (token: string | null) => {
  accessToken = token;
};
export const getAccessToken = () => accessToken;
export const setUnauthorizedHandler = (handler: (() => void) | null) => {
  onUnauthorized = handler;
};

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);

  let response: Response;
  try {
    response = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError(0, "network_error", "No se pudo conectar con el servidor");
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const error = new ApiError(
      response.status,
      body?.code ?? "http_error",
      body?.message ?? `Error ${response.status}`,
      Array.isArray(body?.details) ? body.details : [],
    );
    if (response.status === 401 && accessToken) {
      accessToken = null;
      onUnauthorized?.();
    }
    throw error;
  }
  return (await response.json()) as T;
}

const qs = (params: Record<string, string | number | undefined | null>) => {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
};

const send = <T>(method: string, path: string, body?: unknown) =>
  request<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  loginWithTelegram: (initData: string) =>
    request<TokenResponse>("/api/auth/telegram", {
      method: "POST",
      body: JSON.stringify({ init_data: initData }),
    }),
  me: () => request<CurrentUser>("/api/me"),
  health: () => request<Health>("/health"),

  business: () => request<Business>("/api/business"),
  saveBusiness: (data: BusinessInput) => send<Business>("PUT", "/api/business", data),
  services: () => request<Service[]>("/api/services"),
  createService: (data: ServiceInput) => send<Service>("POST", "/api/services", data),
  updateService: (id: number, data: Partial<ServiceInput>) => send<Service>("PATCH", `/api/services/${id}`, data),
  professionals: () => request<Professional[]>("/api/professionals"),
  createProfessional: (data: { name: string; service_ids: number[]; telegram_user_id?: number | null }) =>
    send<Professional>("POST", "/api/professionals", data),
  updateProfessional: (
    id: number,
    data: { name?: string; active?: boolean; service_ids?: number[]; telegram_user_id?: number | null },
  ) => send<Professional>("PATCH", `/api/professionals/${id}`, data),
  availabilityOf: (id: number) =>
    request<{ professional_id: number; intervals: Interval[] }>(`/api/professionals/${id}/availability`),
  saveAvailability: (id: number, intervals: Interval[], confirmImpact = false) =>
    send<{ professional_id: number; intervals: Interval[] }>("PUT", `/api/professionals/${id}/availability`, {
      intervals,
      ...(confirmImpact ? { confirm_impact: true } : {}),
    }),
  zones: () => request<Zone[]>("/api/zones"),
  createZone: (data: Omit<Zone, "id">) => send<Zone>("POST", "/api/zones", data),
  updateZone: (id: number, data: Partial<Omit<Zone, "id">>) => send<Zone>("PATCH", `/api/zones/${id}`, data),

  slots: (p: {
    service_id: number;
    date: string;
    modality: Modality;
    professional_id?: number | null;
    zone_id?: number | null;
  }) => request<AvailabilityResponse>(`/api/availability${qs(p)}`),

  appointments: (filters: AppointmentFilters = {}) =>
    request<Appointment[]>(`/api/appointments${qs({ limit: 200, ...filters })}`),
  appointment: (id: number) => request<Appointment>(`/api/appointments/${id}`),
  createAppointment: (data: AppointmentCreate) => send<Appointment>("POST", "/api/appointments", data),
  actOnAppointment: (
    id: number,
    data: { action: "CONFIRM" | "CANCEL" | "RESCHEDULE"; start_at?: string; professional_id?: number },
  ) => send<Appointment>("PATCH", `/api/appointments/${id}`, data),
  closeAppointment: (id: number, status: "COMPLETED" | "NO_SHOW") =>
    send<Appointment>("PATCH", `/api/appointments/${id}/status`, { status }),

  clients: (q?: string) => request<Client[]>(`/api/clients${qs({ q, limit: 100 })}`),
  updateClient: (id: number, data: Partial<Pick<Client, "name" | "phone" | "notes">>) =>
    send<Client>("PATCH", `/api/clients/${id}`, data),

  staff: () => request<StaffMember[]>("/api/staff/roles"),
  addStaff: (data: { telegram_user_id: number; role: Role; professional_id?: number | null }) =>
    send<StaffMember>("POST", "/api/staff/roles", data),
  updateStaff: (userId: number, data: { role?: Role; professional_id?: number | null; active?: boolean }) =>
    send<StaffMember>("PATCH", `/api/staff/roles/${userId}`, data),

  report: (from: string, to: string) => request<ReportSummary>(`/api/reports/summary${qs({ from, to })}`),
};
