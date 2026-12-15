import { fireEvent, render, screen, within } from "@testing-library/react";
import type { AnchorHTMLAttributes, ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { MobileDock } from "@/components/shell/mobile-dock";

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
  usePathname: () => "/organization/team",
}));

describe("MobileDock", () => {
  it("marks the current studio route and opens the control deck", () => {
    const onOpenDeck = vi.fn();
    render(<MobileDock onOpenDeck={onOpenDeck} />);
    const nav = screen.getByRole("navigation", { name: "Primary" });

    expect(within(nav).getByRole("link", { name: "Studio" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    const openDeckButton = within(nav).getByRole("button", {
      name: "Open control deck",
    });
    expect(openDeckButton.querySelector("svg")).toHaveClass("pointer-events-none");
    fireEvent.click(openDeckButton);
    expect(onOpenDeck).toHaveBeenCalledOnce();
  });
});
