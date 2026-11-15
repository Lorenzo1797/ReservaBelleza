import type { ReactElement } from "react";
import { Route, Routes } from "react-router-dom";

import type { Role } from "./api/types";
import { ProtectedRoute } from "./auth/ProtectedRoute";
import { AppointmentDetailPage } from "./features/AppointmentDetail";
import { BookingWizard } from "./features/BookingWizard";
import { AvailabilityPage } from "./pages/AvailabilityPage";
import { ClientsPage, CreateAppointmentPage, ManageHubPage, ProfessionalsAdminPage, ReportsPage, ServicesAdminPage, SettingsPage, StaffAdminPage } from "./pages/ManagePages";
import { MyAppointmentsPage, ProfilePage, ServicesPage } from "./pages/ClientPages";
import { HomePage } from "./pages/HomePage";
import { AgendaPage, RequestsPage } from "./pages/StaffPages";
import { NotFoundPage, OutsideTelegramPage } from "./pages/StaticPages";
import { AppShell } from "./ui/Layout";

const guard = (roles: Role[] | undefined, element: ReactElement) => <ProtectedRoute roles={roles}>{element}</ProtectedRoute>;

const STAFF: Role[] = ["ADMIN", "RECEPTIONIST"];

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/fuera-de-telegram" element={<OutsideTelegramPage />} />
      <Route element={<ProtectedRoute><AppShell /></ProtectedRoute>}>
        <Route path="/" element={<HomePage />} />
        <Route path="/perfil" element={<ProfilePage />} />
        <Route path="/citas/:id" element={<AppointmentDetailPage />} />

        <Route path="/servicios" element={guard(["CLIENT"], <ServicesPage />)} />
        <Route path="/reservar" element={guard(["CLIENT"], <BookingWizard />)} />
        <Route path="/mis-citas" element={guard(["CLIENT"], <MyAppointmentsPage />)} />

        <Route path="/agenda" element={guard(["ADMIN", "RECEPTIONIST", "PROFESSIONAL"], <AgendaPage />)} />
        <Route path="/solicitudes" element={guard(STAFF, <RequestsPage />)} />
        <Route path="/crear-cita" element={guard(STAFF, <CreateAppointmentPage />)} />
        <Route path="/clientes" element={guard(STAFF, <ClientsPage />)} />
        <Route path="/disponibilidad" element={guard(["PROFESSIONAL"], <AvailabilityPage />)} />

        <Route path="/gestion" element={guard(["ADMIN"], <ManageHubPage />)} />
        <Route path="/gestion/servicios" element={guard(["ADMIN"], <ServicesAdminPage />)} />
        <Route path="/gestion/profesionales" element={guard(["ADMIN"], <ProfessionalsAdminPage />)} />
        <Route path="/gestion/personal" element={guard(["ADMIN"], <StaffAdminPage />)} />
        <Route path="/gestion/clientes" element={guard(STAFF, <ClientsPage />)} />
        <Route path="/gestion/configuracion" element={guard(["ADMIN"], <SettingsPage />)} />
        <Route path="/informes" element={guard(["ADMIN"], <ReportsPage />)} />
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
