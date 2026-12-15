import { describe, expect, it } from "vitest";
import {
  ENVIRONMENT_LABELS,
  getCurrentEnvironment,
  getCurrentNavigationItem,
  getCurrentNavigationLabel,
  isOrganizationPath,
  isNavigationItemActive,
  navigationItems,
} from "@/config/navigation";

describe("navigation", () => {
  it("defines eleven unique rail destinations with valid environments", () => {
    expect(navigationItems).toHaveLength(11);
    expect(new Set(navigationItems.map((item) => item.href)).size).toBe(11);
    expect(
      navigationItems.every((item) =>
        Object.hasOwn(ENVIRONMENT_LABELS, item.environment),
      ),
    ).toBe(true);
  });

  it("keeps Command Center at /deck and resolves nested routes", () => {
    expect(getCurrentNavigationItem("/deck").label).toBe("Command Center");
    expect(getCurrentNavigationItem("/deck").href).toBe("/deck");
    expect(isNavigationItemActive("/universes/abc", "/universes")).toBe(true);
    expect(isNavigationItemActive("/settings", "/universes")).toBe(false);
  });

  it("labels organization routes without adding a rail destination", () => {
    expect(isOrganizationPath("/organization")).toBe(true);
    expect(isOrganizationPath("/organization/team")).toBe(true);
    expect(isOrganizationPath("/organization-new")).toBe(false);
    expect(getCurrentNavigationLabel("/organization/team")).toBe("Organization");
    expect(getCurrentEnvironment("/organization")).toBe("production");
    expect(navigationItems.some((item) => item.href === "/organization")).toBe(
      false,
    );
  });
});
