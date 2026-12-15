import { describe, expect, it } from "vitest";
import { ApiError } from "@/lib/api/errors";
import {
  isAuthenticationExpired,
  sessionExpiryHref,
} from "@/lib/auth/session-expiry";

describe("session expiry handling", () => {
  it("recognizes only the authentication-required API error", () => {
    expect(
      isAuthenticationExpired(
        new ApiError(401, "authentication_required", "Sign in again"),
      ),
    ).toBe(true);
    expect(
      isAuthenticationExpired(
        new ApiError(401, "invalid_credentials", "Incorrect credentials"),
      ),
    ).toBe(false);
  });

  it("keeps the internal destination for the expiry route", () => {
    expect(sessionExpiryHref("/organization/team")).toBe(
      "/api/auth/expire?next=%2Forganization%2Fteam",
    );
  });
});
