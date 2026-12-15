import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "@/components/shell/app-shell";
import type { ReadyWorkspaceContext } from "@/lib/workspace-context";

vi.mock("next/navigation", () => ({
  usePathname: () => "/organization/team",
}));

vi.mock("@/components/shell/context-bar", () => ({
  ContextBar: () => null,
}));

vi.mock("@/components/shell/systems-rail", () => ({
  SystemsRail: () => null,
}));

vi.mock("@/components/shell/mobile-dock", () => ({
  MobileDock: () => null,
}));

vi.mock("@/components/shell/control-deck", () => ({
  ControlDeck: ({ open }: { open: boolean }) => (
    <div data-testid="control-deck" data-open={String(open)} />
  ),
}));

const context = {
  status: "ready",
  user: {
    id: "user-1",
    email: "writer@example.test",
    display_name: "Studio Writer",
    email_verified: true,
  },
  organizations: [],
  organization: {
    id: "organization-1",
    name: "Northstar Studio",
    slug: "northstar-studio",
    organization_type: "independent_studio",
    role: "owner",
    role_name: "Owner",
    permissions: [],
    has_logo: false,
    workspaces: [
      {
        id: "workspace-1",
        name: "Main Workspace",
        slug: "main",
        is_default: true,
      },
    ],
  },
  workspace: {
    id: "workspace-1",
    name: "Main Workspace",
    slug: "main",
    is_default: true,
  },
  role: "owner",
  authMode: "session",
} as ReadyWorkspaceContext;

describe("AppShell", () => {
  it("toggles the control deck with the Command-K keyboard shortcut", () => {
    const { container } = render(
      <AppShell context={context}>
        <p>Content</p>
      </AppShell>,
    );

    expect(screen.getByTestId("control-deck")).toHaveAttribute("data-open", "false");
    expect(container.querySelector("[data-environment]")).toHaveAttribute(
      "data-environment",
      "settings",
    );
    expect(screen.getByRole("main")).toHaveClass("relative", "z-0", "isolate");
    fireEvent.keyDown(document, { key: "k", metaKey: true });
    expect(screen.getByTestId("control-deck")).toHaveAttribute("data-open", "true");
    fireEvent.keyDown(document, { key: "k", ctrlKey: true });
    expect(screen.getByTestId("control-deck")).toHaveAttribute("data-open", "false");
  });
});
