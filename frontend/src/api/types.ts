export type Role = "ADMIN" | "RECEPTIONIST" | "PROFESSIONAL" | "CLIENT";
export type Modality = "IN_PLACE" | "HOME";
export type AppointmentStatus = "PENDING" | "CONFIRMED" | "COMPLETED" | "CANCELLED" | "NO_SHOW";
export type OperationMode = "INDEPENDENT" | "MULTI_PROFESSIONAL";

export interface CurrentUser {
  id: number;
  display_name: string;
  role: Role;
  professional_id: number | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: CurrentUser;
}

export interface Health {
  status: string;
  app: string;
  database: string;
}

export interface Interval {
  weekday: number; // 0 = lunes … 6 = domingo
  start_time: string; // HH:MM:SS
  end_time: string;
}

export interface Business {
  id: number;
  name: string;
  category: string;
  operation_mode: OperationMode;
  address: string | null;
  contact: string | null;
  home_service_enabled: boolean;
  hours: Interval[];
}

export type BusinessInput = Omit<Business, "id"> & { confirm_impact?: boolean };

export interface Service {
  id: number;
  name: string;
  description: string | null;
  price: string; // decimal serializado como texto
  duration_minutes: number;
  active: boolean;
  home_service_enabled: boolean;
}

export type ServiceInput = Omit<Service, "id">;

export interface Professional {
  id: number;
  name: string;
  active?: boolean;
  service_ids?: number[];
  telegram_user_id?: number;
}

export interface Zone {
  id: number;
  name: string;
  travel_minutes: number;
  active: boolean;
}

export interface Client {
  id: number;
  name: string;
  phone: string | null;
  notes: string | null;
  telegram_user_id: number | null;
}

export interface StaffMember {
  user_id: number;
  telegram_user_id: number;
  display_name: string;
  role: Role;
  professional_id: number | null;
  active: boolean;
}

export interface HistoryEntry {
  old_status: AppointmentStatus | null;
  new_status: AppointmentStatus;
  changed_at: string;
  actor_user_id: number;
  note: string | null;
}

export interface Appointment {
  id: number;
  status: AppointmentStatus;
  start_at: string;
  service_end_at: string;
  blocked_end_at?: string;
  service: { id: number; name: string; duration_minutes: number; price: string };
  professional: { id: number; name: string };
  client: { id: number; name: string; phone: string | null };
  modality: Modality;
  zone_id: number | null;
  address: string | null;
  price: string;
  history?: HistoryEntry[];
}

export interface AppointmentCreate {
  service_id: number;
  professional_id?: number | null;
  start_at: string;
  modality: Modality;
  zone_id?: number | null;
  address?: string | null;
  client?: { name: string; phone?: string | null };
  on_behalf_of_client_id?: number | null;
  confirm?: boolean;
  allow_duplicate_client?: boolean;
}

export interface AppointmentFilters {
  from?: string;
  to?: string;
  status?: AppointmentStatus;
  professional_id?: number;
  client_id?: number;
  limit?: number;
}

export interface AvailabilityResponse {
  date: string;
  professionals: { professional_id: number; name: string; slots: string[] }[];
}

export interface ReportSummary {
  date_from: string;
  date_to: string;
  total: number;
  by_status: Record<AppointmentStatus, number>;
  occupancy: {
    professional_id: number;
    name: string;
    booked_minutes: number;
    available_minutes: number;
    occupancy_percent: number;
  }[];
  top_services: { service_id: number; name: string; appointments: number }[];
}
