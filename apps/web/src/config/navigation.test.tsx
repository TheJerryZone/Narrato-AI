import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Sidebar } from "@/components/shell/sidebar";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";
import { navigationItems } from "@/config/navigation";

vi.mock("next/navigation", () => ({
  usePathname: () => "/characters",
}));

const context = {
  status: "ready",
  user: { display_name: "Development User" },
  organization: { name: "Narrato Development Studio" },
  workspace: { name: "Main Workspace" },
  role: "owner",
  authMode: "development",
} as ReadyWorkspaceContext;

describe("Sidebar navigation", () => {
  it("renders all destinations with correct links and active state", () => {
    render(<Sidebar context={context} isOpen onClose={vi.fn()} />);

    expect(navigationItems).toHaveLength(11);
    for (const item of navigationItems) {
      const link = screen
        .getAllByRole("link")
        .find(
          (candidate) =>
            candidate.getAttribute("href") === item.href &&
            candidate.textContent?.includes(item.label),
        );
      expect(link).toBeDefined();
    }

    const activeLink = screen
      .getAllByRole("link")
      .find(
        (candidate) =>
          candidate.getAttribute("href") === "/characters" &&
          candidate.textContent?.includes("Characters"),
      );
    expect(activeLink).toHaveAttribute("aria-current", "page");
    expect(screen.getAllByLabelText("In development")).toHaveLength(8);
  });
});
