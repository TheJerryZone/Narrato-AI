import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  createElement,
  type AnchorHTMLAttributes,
  type ReactNode,
} from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GatewayExperience } from "@/components/gateway/gateway-experience";
import { GATEWAY_SEEN_KEY } from "@/lib/auth/constants";

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...props
  }: {
    href: string;
    children: ReactNode;
  } & Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href">) =>
    createElement("a", { href, ...props }, children),
}));

vi.mock("motion/react", async () => {
  const { createElement } = await import("react");
  const component = (tag: string) =>
    ({ children }: { children: ReactNode }) => createElement(tag, null, children);
  return {
    AnimatePresence: ({ children }: { children: ReactNode }) => children,
    motion: {
      div: component("div"),
      p: component("p"),
      span: component("span"),
    },
    useReducedMotion: () => false,
  };
});

vi.mock("@/components/gateway/gateway-canvas", () => ({
  GatewayCanvas: () => <div data-testid="gateway-canvas" />,
}));

describe("GatewayExperience", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("allows the visitor to skip the intro and remembers the choice", async () => {
    const user = userEvent.setup();
    render(<GatewayExperience hasSession={false} />);

    await user.click(screen.getByRole("button", { name: "Skip intro" }));

    expect(window.localStorage.getItem(GATEWAY_SEEN_KEY)).toBe("1");
    expect(screen.queryByRole("button", { name: "Skip intro" })).toBeNull();
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute(
      "href",
      "/login",
    );
  });
});
