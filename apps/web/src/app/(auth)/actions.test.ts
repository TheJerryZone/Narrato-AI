import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  loginAction,
  registerAction,
  requestPasswordResetAction,
} from "@/app/(auth)/actions";
import { ApiError } from "@/lib/api/errors";

const api = vi.hoisted(() => ({
  acceptInvitation: vi.fn(),
  declineInvitation: vi.fn(),
  login: vi.fn(),
  register: vi.fn(),
  requestPasswordReset: vi.fn(),
  resetPassword: vi.fn(),
  verifyEmail: vi.fn(),
}));

const session = vi.hoisted(() => ({
  clearSessionCookie: vi.fn(),
  getSessionToken: vi.fn(),
  setSessionCookie: vi.fn(),
}));

const redirectMock = vi.hoisted(() =>
  vi.fn((destination: string) => {
    throw new Error(`NEXT_REDIRECT:${destination}`);
  }),
);

vi.mock("@/lib/api/data", () => api);
vi.mock("@/lib/auth/session", () => session);
vi.mock("next/navigation", () => ({ redirect: redirectMock }));

function loginForm() {
  const form = new FormData();
  form.set("email", "writer@example.test");
  form.set("password", "not-the-password");
  return form;
}

describe("auth server actions", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("maps invalid credentials without losing the email", async () => {
    api.login.mockRejectedValue(
      new ApiError(401, "invalid_credentials", "Unauthorized"),
    );

    await expect(loginAction({ fieldErrors: {} }, loginForm())).resolves.toEqual({
      fieldErrors: {},
      formError: "Email or password is incorrect.",
      values: { email: "writer@example.test" },
    });
  });

  it("maps rate limits and validation errors with request metadata", async () => {
    api.login.mockRejectedValueOnce(
      new ApiError(
        429,
        "rate_limited",
        "Too many attempts",
        "request-429",
        null,
        "120",
      ),
    );
    await expect(loginAction({ fieldErrors: {} }, loginForm())).resolves.toEqual({
      fieldErrors: {},
      formError: "Too many attempts. Try again in 2 minutes.",
      values: { email: "writer@example.test" },
      requestId: "request-429",
    });

    api.login.mockRejectedValueOnce(
      new ApiError(
        422,
        "validation_error",
        "Invalid request",
        "request-422",
        [{ field: "body.email", message: "Enter a valid email." }],
      ),
    );
    await expect(loginAction({ fieldErrors: {} }, loginForm())).resolves.toEqual({
      fieldErrors: { email: "Enter a valid email." },
      requestId: "request-422",
      values: { email: "writer@example.test" },
    });
  });

  it("stores the returned session before redirecting after registration", async () => {
    api.register.mockResolvedValue({
      session_token: "session-token",
      session_expires_at: "2026-12-15T15:00:00Z",
      remember: false,
      user: {
        id: "user-1",
        email: "morgan@example.test",
        display_name: "Morgan Lee",
        email_verified: false,
      },
      active_organization_id: "organization-1",
      email_delivery: "sent",
    });
    const form = new FormData();
    form.set("full_name", "Morgan Lee");
    form.set("email", "morgan@example.test");
    form.set("password", "a-secure-password");
    form.set("confirm_password", "a-secure-password");
    form.set("organization_name", "Northstar Studio");
    form.set("organization_type", "independent_studio");
    form.set("accept_terms", "true");

    await expect(registerAction({ fieldErrors: {} }, form)).rejects.toThrow(
      "NEXT_REDIRECT:/deck",
    );
    expect(session.setSessionCookie).toHaveBeenCalledWith(
      "session-token",
      "2026-12-15T15:00:00Z",
      false,
    );
  });

  it("keeps password reset responses non-enumerating", async () => {
    const errorLog = vi.spyOn(console, "error").mockImplementation(() => {});
    api.requestPasswordReset.mockRejectedValue(
      new ApiError(404, "account_not_found", "Not found"),
    );
    const form = new FormData();
    form.set("email", "unknown@example.test");

    await expect(
      requestPasswordResetAction({ fieldErrors: {} }, form),
    ).resolves.toEqual({
      fieldErrors: {},
      notice: "If an account exists for that email, a recovery link is on its way.",
    });
    expect(errorLog).toHaveBeenCalledWith("Password reset request failed", {
      code: "account_not_found",
      status: 404,
    });
  });
});
