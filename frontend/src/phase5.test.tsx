import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "./AppRoutes";
import { ApiError, api, setAccessToken } from "./api/client";
import type { Appointment, Business, CurrentUser, Service, StaffMember } from "./api/types";
import { AuthProvider } from "./auth/AuthContext";
import { localDate } from "./lib/format";
import * as telegram from "./telegram/telegram";

vi.mock("./telegram/telegram", () => ({ getInitData: vi.fn() }));

const login = (role: CurrentUser["role"], professional_id: number | null = null) =>
  vi.spyOn(api, "loginWithTelegram").mockResolvedValue({
    access_token: "tok",
    token_type: "bearer",
    expires_in: 28800,
    user: { id: 1, display_name: "Ana", role, professional_id },
  });

const renderAt = (path: string) =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  );

const business: Business = {
  id: 1,
  name: "Salón Aurora",
  category: "Belleza",
  operation_mode: "INDEPENDENT",
  address: null,
  contact: "300 111 2222",
  home_service_enabled: false,
  hours: [],
};
const corte: Service = { id: 1, name: "Corte", description: null, price: "50000.00", duration_minutes: 60, active: true, home_service_enabled: false };

const appt = (over: Partial<Appointment> = {}): Appointment => ({
  id: 7,
  status: "PENDING",
  start_at: `${localDate()}T15:00:00-05:00`,
  service_end_at: `${localDate()}T16:00:00-05:00`,
  service: { id: 1, name: "Corte", duration_minutes: 60, price: "50000.00" },
  professional: { id: 2, name: "Marta" },
  client: { id: 3, name: "Luis", phone: null },
  modality: "IN_PLACE",
  zone_id: null,
  address: null,
  price: "50000.00",
  ...over,
});

beforeEach(() => {
  vi.mocked(telegram.getInitData).mockResolvedValue("signed");
});
afterEach(() => {
  vi.restoreAllMocks();
  setAccessToken(null);
});

describe("navegación por rol", () => {
  it.each([
    ["CLIENT", ["Servicios", "Reservar", "Mis citas"], ["Gestión"]],
    ["ADMIN", ["Agenda", "Solicitudes", "Gestión"], ["Mis citas"]],
    ["RECEPTIONIST", ["Solicitudes", "Crear cita", "Clientes"], ["Gestión"]],
    ["PROFESSIONAL", ["Mi agenda", "Disponibilidad"], ["Gestión", "Solicitudes"]],
  ] as const)("%s ve solo sus pestañas", async (role, visible, hidden) => {
    login(role, role === "PROFESSIONAL" ? 2 : null);
    vi.spyOn(api, "business").mockResolvedValue(business);
    vi.spyOn(api, "appointments").mockResolvedValue([]);
    vi.spyOn(api, "professionals").mockResolvedValue([]);
    renderAt("/");
    const nav = await screen.findByRole("navigation");
    for (const label of visible) expect(within(nav).getByText(label)).toBeInTheDocument();
    for (const label of hidden) expect(within(nav).queryByText(label)).not.toBeInTheDocument();
  });

  it("un cliente no puede abrir pantallas de administración", async () => {
    login("CLIENT");
    renderAt("/gestion/personal");
    expect(await screen.findByText("Sin permiso")).toBeInTheDocument();
  });
});

describe("flujo de reserva del cliente", () => {
  const prepare = () => {
    vi.spyOn(api, "business").mockResolvedValue(business);
    vi.spyOn(api, "services").mockResolvedValue([corte]);
    vi.spyOn(api, "professionals").mockResolvedValue([{ id: 2, name: "Marta" }]);
    vi.spyOn(api, "zones").mockResolvedValue([]);
    vi.spyOn(api, "slots").mockResolvedValue({
      date: localDate(),
      professionals: [{ professional_id: 2, name: "Marta", slots: [`${localDate()}T15:00:00-05:00`] }],
    });
  };

  const chooseSlot = async (user: ReturnType<typeof userEvent.setup>) => {
    await user.click(await screen.findByText("Corte"));
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    await user.click(await screen.findByRole("button", { name: localDate() }));
    const slot = await waitFor(() => {
      const el = document.querySelector<HTMLButtonElement>(".slot");
      if (!el) throw new Error("sin horarios");
      return el;
    });
    await user.click(slot);
    await user.click(screen.getByRole("button", { name: "Continuar" }));
  };

  it("crea la solicitud sin enviar precio ni duración", async () => {
    login("CLIENT");
    prepare();
    const create = vi.spyOn(api, "createAppointment").mockResolvedValue(appt());
    vi.spyOn(api, "appointment").mockResolvedValue(appt());
    const user = userEvent.setup();
    renderAt("/reservar");
    await chooseSlot(user);
    await user.click(await screen.findByRole("button", { name: "Solicitar cita" }));
    await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
    const payload = create.mock.calls[0][0];
    expect(payload).toMatchObject({ service_id: 1, professional_id: 2, modality: "IN_PLACE", confirm: false });
    expect(payload).not.toHaveProperty("price");
    expect(payload).not.toHaveProperty("duration_minutes");
    expect(await screen.findByText(/Solicitud enviada/)).toBeInTheDocument();
  });

  it("muestra el conflicto 409 y permite volver a los horarios", async () => {
    login("CLIENT");
    prepare();
    vi.spyOn(api, "createAppointment").mockRejectedValue(new ApiError(409, "slot_conflict", "Ese horario ya no está disponible"));
    const user = userEvent.setup();
    renderAt("/reservar");
    await chooseSlot(user);
    await user.click(await screen.findByRole("button", { name: "Solicitar cita" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ese horario ya no está disponible");
    expect(screen.getByRole("button", { name: "Ver horarios actualizados" })).toBeInTheDocument();
  });

  it("informa cuando el establecimiento no está configurado", async () => {
    login("CLIENT");
    vi.spyOn(api, "business").mockRejectedValue(new ApiError(404, "business_not_configured", "Establecimiento sin configurar"));
    vi.spyOn(api, "services").mockResolvedValue([]);
    vi.spyOn(api, "professionals").mockResolvedValue([]);
    vi.spyOn(api, "zones").mockResolvedValue([]);
    renderAt("/reservar");
    expect(await screen.findByRole("alert")).toHaveTextContent("Establecimiento sin configurar");
  });
});

describe("agenda y detalle de citas", () => {
  it("la agenda vacía muestra un estado vacío", async () => {
    login("RECEPTIONIST");
    vi.spyOn(api, "professionals").mockResolvedValue([]);
    vi.spyOn(api, "appointments").mockResolvedValue([]);
    renderAt("/agenda");
    expect(await screen.findByText("Sin citas este día")).toBeInTheDocument();
  });

  it("el administrador confirma una solicitud pendiente", async () => {
    login("ADMIN");
    const list = vi.spyOn(api, "appointments").mockResolvedValue([appt()]);
    const act = vi.spyOn(api, "actOnAppointment").mockResolvedValue(appt({ status: "CONFIRMED" }));
    const user = userEvent.setup();
    renderAt("/solicitudes");
    await user.click(await screen.findByRole("button", { name: "Confirmar" }));
    expect(act).toHaveBeenCalledWith(7, { action: "CONFIRM" });
    await waitFor(() => expect(list.mock.calls.length).toBeGreaterThan(1));
  });

  it("muestra el error 409 de confirmación tardía", async () => {
    login("ADMIN");
    vi.spyOn(api, "appointments").mockResolvedValue([appt()]);
    vi.spyOn(api, "actOnAppointment").mockRejectedValue(new ApiError(409, "appointment_started", "La cita ya comenzó y no puede confirmarse"));
    const user = userEvent.setup();
    renderAt("/solicitudes");
    await user.click(await screen.findByRole("button", { name: "Confirmar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("ya comenzó");
  });

  it("el profesional solo puede completar o marcar inasistencia", async () => {
    login("PROFESSIONAL", 2);
    vi.spyOn(api, "appointment").mockResolvedValue(appt({ status: "CONFIRMED" }));
    const close = vi.spyOn(api, "closeAppointment").mockResolvedValue(appt({ status: "COMPLETED" }));
    const user = userEvent.setup();
    renderAt("/citas/7");
    expect(await screen.findByRole("button", { name: "Marcar completada" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancelar cita" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reprogramar" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirmar cita" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Marcar completada" }));
    expect(close).toHaveBeenCalledWith(7, "COMPLETED");
  });

  it("el cliente ve la cita sin acciones y con el contacto del establecimiento", async () => {
    login("CLIENT");
    vi.spyOn(api, "appointment").mockResolvedValue(appt());
    vi.spyOn(api, "business").mockResolvedValue(business);
    renderAt("/citas/7");
    expect(await screen.findByText(/300 111 2222/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirmar cita" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancelar cita" })).not.toBeInTheDocument();
  });
});

describe("administración", () => {
  const member = (over: Partial<StaffMember> = {}): StaffMember => ({
    user_id: 9, telegram_user_id: 99, display_name: "Rosa", role: "RECEPTIONIST", professional_id: null, active: true, ...over,
  });

  it("pide confirmación antes de desactivar personal", async () => {
    login("ADMIN");
    vi.spyOn(api, "staff").mockResolvedValue([member()]);
    vi.spyOn(api, "professionals").mockResolvedValue([]);
    const update = vi.spyOn(api, "updateStaff").mockResolvedValue(member({ active: false }));
    const user = userEvent.setup();
    renderAt("/gestion/personal");
    await user.click(await screen.findByRole("button", { name: "Desactivar" }));
    expect(update).not.toHaveBeenCalled();
    await user.click(within(document.querySelector(".dialog") as HTMLElement).getByRole("button", { name: "Desactivar" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith(9, { active: false }));
  });

  it("muestra el error del backend al cambiar un rol protegido", async () => {
    login("ADMIN");
    vi.spyOn(api, "staff").mockResolvedValue([member()]);
    vi.spyOn(api, "professionals").mockResolvedValue([]);
    vi.spyOn(api, "updateStaff").mockRejectedValue(new ApiError(403, "forbidden", "Este administrador no puede modificarse"));
    renderAt("/gestion/personal");
    const select = await screen.findByLabelText("Rol de Rosa");
    fireEvent.change(select, { target: { value: "ADMIN" } });
    expect(await screen.findByRole("alert")).toHaveTextContent("no puede modificarse");
  });

  it("el informe presenta total, ocupación y servicios", async () => {
    login("ADMIN");
    vi.spyOn(api, "report").mockResolvedValue({
      date_from: "2026-11-01",
      date_to: "2026-11-30",
      total: 12,
      by_status: { PENDING: 1, CONFIRMED: 2, COMPLETED: 8, CANCELLED: 1, NO_SHOW: 0 },
      occupancy: [{ professional_id: 2, name: "Marta", booked_minutes: 300, available_minutes: 600, occupancy_percent: 50 }],
      top_services: [{ service_id: 1, name: "Corte", appointments: 9 }],
    });
    renderAt("/informes");
    expect(await screen.findByText("12")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText(/Corte · 9/)).toBeInTheDocument();
  });

  it("el profesional guarda su disponibilidad", async () => {
    login("PROFESSIONAL", 2);
    vi.spyOn(api, "availabilityOf").mockResolvedValue({ professional_id: 2, intervals: [{ weekday: 0, start_time: "09:00:00", end_time: "13:00:00" }] });
    const save = vi.spyOn(api, "saveAvailability").mockResolvedValue({ professional_id: 2, intervals: [] });
    const user = userEvent.setup();
    renderAt("/disponibilidad");
    await user.click(await screen.findByRole("button", { name: "Guardar disponibilidad" }));
    await waitFor(() => expect(save).toHaveBeenCalledWith(2, [{ weekday: 0, start_time: "09:00:00", end_time: "13:00:00" }], false));
    expect(await screen.findByText("Disponibilidad guardada.")).toBeInTheDocument();
  });

  it("D-2: pide confirmación explícita y reenvía con confirm_impact solo al aceptar", async () => {
    login("PROFESSIONAL", 2);
    vi.spyOn(api, "availabilityOf").mockResolvedValue({ professional_id: 2, intervals: [{ weekday: 0, start_time: "09:00:00", end_time: "13:00:00" }] });
    const impact = new ApiError(409, "schedule_change_affects_appointments", "El cambio deja 1 cita fuera del horario.", [
      { appointment_id: 5, start_at: `${localDate()}T18:00:00-05:00`, service: "Corte", professional: "Marta", status: "PENDING" },
    ]);
    const save = vi.spyOn(api, "saveAvailability").mockRejectedValueOnce(impact).mockResolvedValueOnce({ professional_id: 2, intervals: [] });
    const user = userEvent.setup();
    renderAt("/disponibilidad");
    await user.click(await screen.findByRole("button", { name: "Guardar disponibilidad" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("Corte");
    expect(save).toHaveBeenCalledTimes(1);
    await user.click(within(dialog).getByRole("button", { name: "Guardar de todos modos" }));
    await waitFor(() => expect(save).toHaveBeenLastCalledWith(2, expect.any(Array), true));
  });

  it("D-1: el rechazo por citas futuras muestra el motivo y el detalle", async () => {
    login("ADMIN");
    vi.spyOn(api, "professionals").mockResolvedValue([{ id: 2, name: "Marta", active: true, service_ids: [] }]);
    vi.spyOn(api, "services").mockResolvedValue([corte]);
    vi.spyOn(api, "updateProfessional").mockRejectedValue(
      new ApiError(409, "professional_has_future_appointments", "Tiene 1 cita futura.", [
        { appointment_id: 5, start_at: `${localDate()}T18:00:00-05:00`, service: "Corte", status: "CONFIRMED" },
      ]),
    );
    const user = userEvent.setup();
    renderAt("/gestion/profesionales");
    await user.click(await screen.findByText("Marta"));
    await user.click(screen.getByLabelText("Activo"));
    await user.click(screen.getByRole("button", { name: "Guardar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Tiene 1 cita futura.*Corte/);
  });

  it("D-5: el informe usa Atendidas, Canceladas y Ausencias y aclara el tiempo comprometido", async () => {
    login("ADMIN");
    vi.spyOn(api, "report").mockResolvedValue({
      date_from: "2026-11-01",
      date_to: "2026-11-30",
      total: 5,
      by_status: { PENDING: 1, CONFIRMED: 1, COMPLETED: 1, CANCELLED: 1, NO_SHOW: 1 },
      occupancy: [],
      top_services: [],
    });
    renderAt("/informes");
    for (const label of ["Atendidas: 1", "Canceladas: 1", "Ausencias: 1"]) expect(await screen.findByText(label)).toBeInTheDocument();
    expect(screen.getByText("Tiempo comprometido")).toBeInTheDocument();
    expect(screen.getByText(/No es tiempo atendido/)).toBeInTheDocument();
  });
});
