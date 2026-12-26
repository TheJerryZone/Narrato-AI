import { describe, expect, it } from "vitest";
import { proxyRedirect } from "@/lib/auth/proxy-decision";

describe("proxyRedirect", () => {
  it("keeps public auth, invitation, API-expiry, and static paths public", () => {
    const paths = [
      "/",
      "/login",
      "/register",
      "/invitations/accept",
      "/api/auth/expire",
      "/_next/static/chunk.js",
      "/logo.svg",
      "/discover",
      "/read/moon-tide-abc/chapter",
      "/creators/moon-press",
      "/api/reading/discover",
    ];

    for (const path of paths) {
      expect(proxyRedirect(new URL(`https://narrato.test${path}`), false)).toBeNull();
    }
  });

  it("redirects private routes to login while preserving their path and query", () => {
    const destination = proxyRedirect(
      new URL("https://narrato.test/organization/team?tab=members"),
      false,
    );
    expect(destination).not.toBeNull();
    const login = new URL(destination as string, "https://narrato.test");
    expect(login.pathname).toBe("/login");
    expect(login.searchParams.get("next")).toBe(
      "/organization/team?tab=members",
    );
  });

  it("sends signed-in visitors away from auth pages except invitation registration", () => {
    expect(
      proxyRedirect(new URL("https://narrato.test/login"), true),
    ).toBe("/deck");
    expect(
      proxyRedirect(
        new URL("https://narrato.test/register?invitation_token=invite-token"),
        true,
      ),
    ).toBeNull();
    expect(
      proxyRedirect(new URL("https://narrato.test/deck"), true),
    ).toBeNull();
  });
});
