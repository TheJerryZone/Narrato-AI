import { render, screen } from "@testing-library/react";
import type { AnchorHTMLAttributes, ReactNode } from "react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ControlDeck } from "@/components/shell/control-deck";

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    onClick,
    ...props
  }: {
    href: string;
    children: ReactNode;
  } & Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href">) => (
    <a
      href={href}
      {...props}
      onClick={(event) => {
        event.preventDefault();
        onClick?.(event);
      }}
    >
      {children}
    </a>
  ),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => "/deck",
}));

vi.mock("motion/react", () => ({
  AnimatePresence: ({ children }: { children: ReactNode }) => children,
  motion: {
    div: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  },
}));

describe("ControlDeck", () => {
  it("renders a close control that calls onClose", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<ControlDeck open onClose={onClose} />);

    await user.click(screen.getByRole("button", { name: "Close control deck" }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("filters systems, closes with Escape, and closes after navigation", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const { rerender } = render(<ControlDeck open onClose={onClose} />);
    const filter = screen.getByRole("textbox", { name: /Filter systems/ });

    await user.type(filter, "simulation");
    expect(screen.getByRole("link", { name: /Simulation Lab/ })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Character Intelligence/ })).toBeNull();

    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);

    onClose.mockClear();
    rerender(<ControlDeck open onClose={onClose} />);
    await user.clear(screen.getByRole("textbox", { name: /Filter systems/ }));
    await user.click(screen.getByRole("link", { name: /Command Center/ }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
