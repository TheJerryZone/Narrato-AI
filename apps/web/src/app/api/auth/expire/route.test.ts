import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api/errors";
import { SESSION_COOKIE } from "@/lib/auth/constants";

const { clearSessionCookieMock, getMeMock, getSessionTokenMock } = vi.hoisted(
  () => ({
    clearSessionCookieMock: vi.fn(),
    getMeMock: vi.fn(),
    getSessionTokenMock: vi.fn(),
  }),
);

vi.mock("@/lib/api/data", () => ({ getMe: getMeMock }));
vi.mock("@/lib/auth/session", () => ({
  clearSessionCookie: clearSessionCookieMock,
  getSessionToken: getSessionTokenMock,
}));

import { GET } from "./route";

function request(next?: string) {
  const url = new URL("http://localhost/api/auth/expire");
  if (next) url.searchParams.set("next", next);
  return new NextRequest(url);
}

describe("session expiry route", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    getSessionTokenMock.mockResolvedValue("session-token");
    getMeMock.mockResolvedValue({});
  });

  it("preserves a valid session and redirects to its destination", async () => {
    const response = await GET(request("/settings"));

    expect(getMeMock).toHaveBeenCalledOnce();
    expect(clearSessionCookieMock).not.toHaveBeenCalled();
    expect(response.headers.get("location")).toBe("http://localhost/settings");
    expect(response.headers.get("set-cookie")).toBeNull();
  });

  it("clears a cookie rejected by the API and redirects to login", async () => {
    getMeMock.mockRejectedValue(
      new ApiError(401, "authentication_required", "Authentication required"),
    );

    const response = await GET(request("/settings"));
    const location = new URL(response.headers.get("location") ?? "");

    expect(clearSessionCookieMock).toHaveBeenCalledOnce();
    expect(location.pathname).toBe("/login");
    expect(location.searchParams.get("notice")).toBe("expired");
    expect(location.searchParams.get("next")).toBe("/settings");
    expect(response.cookies.get(SESSION_COOKIE)?.value).toBe("");
  });

  it("clears when no session cookie is present", async () => {
    getSessionTokenMock.mockResolvedValue(undefined);

    const response = await GET(request());
    const location = new URL(response.headers.get("location") ?? "");

    expect(getMeMock).not.toHaveBeenCalled();
    expect(clearSessionCookieMock).toHaveBeenCalledOnce();
    expect(location.pathname).toBe("/login");
    expect(response.cookies.get(SESSION_COOKIE)?.value).toBe("");
  });

  it("preserves the cookie and destination when the API is unavailable", async () => {
    getMeMock.mockRejectedValue(new TypeError("fetch failed"));

    const response = await GET(request("/settings"));

    expect(clearSessionCookieMock).not.toHaveBeenCalled();
    expect(response.headers.get("location")).toBe("http://localhost/settings");
    expect(response.headers.get("set-cookie")).toBeNull();
  });
});
