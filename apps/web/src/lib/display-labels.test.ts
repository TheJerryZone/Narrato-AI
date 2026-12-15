import { describe, expect, it } from "vitest";
import {
  ORGANIZATION_ROLE_LABELS,
  organizationRoleLabel,
  READINESS_CHECK_LABELS,
  READINESS_STATUS_LABELS,
  readinessCheckLabel,
  readinessStatusLabel,
} from "@/lib/display-labels";

describe("display labels", () => {
  it("shows human-readable organization roles", () => {
    expect(ORGANIZATION_ROLE_LABELS).toEqual({
      owner: "Owner",
      admin: "Admin",
      member: "Member",
      viewer: "Viewer",
    });
    expect(organizationRoleLabel("owner")).toBe("Owner");
    expect(organizationRoleLabel("custom")).toBe("custom");
    expect(organizationRoleLabel("custom", "Creative partner")).toBe(
      "Creative partner",
    );
  });

  it("shows human-readable readiness states", () => {
    expect(READINESS_STATUS_LABELS).toEqual({
      ready: "Ready",
      not_ready: "Not ready",
    });
    expect(READINESS_CHECK_LABELS).toEqual({
      ok: "OK",
      not_configured: "Not configured",
      unavailable: "Unavailable",
    });
    expect(readinessStatusLabel("ready")).toBe("Ready");
    expect(readinessCheckLabel("not_configured")).toBe("Not configured");
  });
});
