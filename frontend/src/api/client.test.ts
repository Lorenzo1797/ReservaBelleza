import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api, getAccessToken, setAccessToken, setUnauthorizedHandler } from "./client";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

afterEach(() => {
  setAccessToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("api client", () => {
  it("sends the bearer token kept in memory", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json({ id: 1 }));
    vi.stubGlobal("fetch", fetchMock);
    setAccessToken("tok");
    await api.me();
    const headers = fetchMock.mock.calls[0][1].headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer tok");
  });

  it("does not send Authorization without a session", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json({ status: "ok", app: "up", database: "up" }));
    vi.stubGlobal("fetch", fetchMock);
    await api.health();
    expect((fetchMock.mock.calls[0][1].headers as Headers).has("Authorization")).toBe(false);
  });

  it("never persists the token in web storage", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ access_token: "secret", user: {} })));
    const session = await api.loginWithTelegram("init");
    setAccessToken(session.access_token);
    expect(JSON.stringify({ ...localStorage })).not.toContain("secret");
    expect(JSON.stringify({ ...sessionStorage })).not.toContain("secret");
    expect(getAccessToken()).toBe("secret");
  });

  it("maps backend error bodies to ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ code: "invalid_init_data", message: "no" }, 401)));
    await expect(api.loginWithTelegram("x")).rejects.toMatchObject({
      status: 401,
      code: "invalid_init_data",
    });
  });

  it("clears the session and notifies on 401 with an active session", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ code: "invalid_session", message: "x" }, 401)));
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    setAccessToken("tok");
    await expect(api.me()).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledOnce();
    expect(getAccessToken()).toBeNull();
  });

  it("reports network failures as ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    await expect(api.health()).rejects.toMatchObject({ code: "network_error" });
  });
});
