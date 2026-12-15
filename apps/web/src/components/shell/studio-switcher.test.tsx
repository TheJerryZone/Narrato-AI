import { render, screen, within } from "@testing-library/react";
import type { AnchorHTMLAttributes, ReactNode } from "react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { StudioSwitcher } from "@/components/shell/studio-switcher";
import type { AppOrganization } from "@/lib/workspace-context";

const { routerMock, switchOrganizationActionMock } = vi.hoisted(() => ({
  routerMock: { push: vi.fn(), refresh: vi.fn() },
  switchOrganizationActionMock: vi.fn(),
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...props
  }: {
    href: string;
    children: ReactNode;
  } & Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href">) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => routerMock,
}));

vi.mock("motion/react", () => ({
  AnimatePresence: ({ children }: { children: ReactNode }) => children,
  motion: {
    div: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  },
}));

vi.mock("@/app/(workspace)/actions", () => ({
  switchOrganizationAction: switchOrganizationActionMock,
}));

function organization(
  id: string,
  name: string,
  role: string,
): AppOrganization {
  return {
    id,
    name,
    slug: id,
    organization_type: "independent_studio",
    role,
    role_name: role,
    has_logo: false,
    workspaces: [],
    permissions: [],
  } as AppOrganization;
}

describe("StudioSwitcher", () => {
  it("shows role labels, studio choices, and the create-studio destination", async () => {
    const user = userEvent.setup();
    const current = organization("studio-1", "Northstar Studio", "owner");
    render(
      <StudioSwitcher
        current={current}
        organizations={[
          current,
          organization("studio-2", "Meridian Works", "viewer"),
        ]}
      />,
    );

    expect(screen.getByText("Owner")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Northstar Studio/ }));
    const listbox = screen.getByRole("listbox", { name: "Switch studio" });
    expect(within(listbox).getByRole("option", { name: /Owner/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(within(listbox).getByRole("option", { name: /Viewer/ })).toBeInTheDocument();
    expect(
      within(listbox.parentElement as HTMLElement).getByRole("link", {
        name: "Found a new studio",
      }),
    ).toHaveAttribute("href", "/organization/new");
  });
});
