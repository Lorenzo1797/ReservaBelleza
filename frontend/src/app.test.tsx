import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "./AppRoutes";
import { ApiError, api, getAccessToken, setAccessToken } from "./api/client";
import type { CurrentUser, TokenResponse } from "./api/types";
import { AuthProvider } from "./auth/AuthContext";
import { ProtectedRoute } from "./auth/ProtectedRoute";
import * as telegram from "./telegram/telegram";

vi.mock("./telegram/telegram", () => ({ getInitData: vi.fn() }));

const user = (role: CurrentUser["role"]): CurrentUser => ({
  id: 1,
  display_name: "Ana",
  role,
  professional_id: null,
});
const session = (role: CurrentUser["role"]): TokenResponse => ({
  access_token: "tok",
  token_type: "bearer",
  expires_in: 28800,
  user: user(role),
});

const renderApp = (ui = <AppRoutes />) =>
  render(
    <MemoryRouter initialEntries={["/"]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>,
  );

afterEach(() => {
  vi.restoreAllMocks();
  setAccessToken(null);
});

describe("session handling and protected routes", () => {
  it("outside Telegram redirects to the notice page and never calls the backend", async () => {
    vi.mocked(telegram.getInitData).mockResolvedValue(null);
    const login = vi.spyOn(api, "loginWithTelegram");
    renderApp();
    expect(await screen.findByText(/funciona dentro de Telegram/)).toBeInTheDocument();
    expect(login).not.toHaveBeenCalled();
  });

  it("shows a loading state, then the authenticated home", async () => {
    vi.mocked(telegram.getInitData).mockResolvedValue("signed");
    vi.spyOn(api, "loginWithTelegram").mockResolvedValue(session("CLIENT"));
    vi.spyOn(api, "business").mockResolvedValue(null as never);
    vi.spyOn(api, "appointments").mockResolvedValue([]);
    renderApp();
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(await screen.findByText("Hola, Ana")).toBeInTheDocument();
    expect(await screen.findByText("No tienes citas próximas")).toBeInTheDocument();
    expect(getAccessToken()).toBe("tok");
  });

  it("shows an error state with retry when the backend rejects the login", async () => {
    vi.mocked(telegram.getInitData).mockResolvedValue("signed");
    vi.spyOn(api, "loginWithTelegram").mockRejectedValue(new ApiError(401, "invalid_init_data", "x"));
    renderApp();
    expect(await screen.findByRole("alert")).toHaveTextContent(/no es válida o caducó/);
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });

  it("blocks a route when the role is not allowed", async () => {
    vi.mocked(telegram.getInitData).mockResolvedValue("signed");
    vi.spyOn(api, "loginWithTelegram").mockResolvedValue(session("CLIENT"));
    renderApp(
      <ProtectedRoute roles={["ADMIN"]}>
        <p>panel admin</p>
      </ProtectedRoute>,
    );
    expect(await screen.findByText("Sin permiso")).toBeInTheDocument();
    expect(screen.queryByText("panel admin")).not.toBeInTheDocument();
  });

  it("allows a route when the role is allowed", async () => {
    vi.mocked(telegram.getInitData).mockResolvedValue("signed");
    vi.spyOn(api, "loginWithTelegram").mockResolvedValue(session("ADMIN"));
    renderApp(
      <ProtectedRoute roles={["ADMIN"]}>
        <p>panel admin</p>
      </ProtectedRoute>,
    );
    expect(await screen.findByText("panel admin")).toBeInTheDocument();
  });
});
