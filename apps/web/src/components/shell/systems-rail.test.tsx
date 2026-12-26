import { render, screen, within } from "@testing-library/react";
import type { AnchorHTMLAttributes, ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { SystemsRail } from "@/components/shell/systems-rail";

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
  usePathname: () => "/universes/abc",
}));

vi.mock("motion/react", () => ({
  motion: {
    span: ({ children }: { children: ReactNode }) => <span>{children}</span>,
  },
}));

describe("SystemsRail", () => {
  it("marks the active section and exposes all development markers", () => {
    render(<SystemsRail />);
    const nav = screen.getByRole("navigation", { name: "Systems" });

    expect(
      within(nav).getByRole("link", { name: /My Universes/ }),
    ).toHaveAttribute("aria-current", "page");
    expect(within(nav).getAllByLabelText("In development")).toHaveLength(6);
  });
});
