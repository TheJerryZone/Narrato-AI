import { render, screen, waitFor } from "@testing-library/react";
import type { AnchorHTMLAttributes, ReactNode } from "react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AuthField } from "@/components/auth/auth-field";
import { LoginForm } from "@/components/auth/login-form";
import { RegisterForm } from "@/components/auth/register-form";

const { loginActionMock, registerActionMock } = vi.hoisted(() => ({
  loginActionMock: vi.fn(),
  registerActionMock: vi.fn(),
}));

vi.mock("@/app/(auth)/actions", () => ({
  loginAction: loginActionMock,
  registerAction: registerActionMock,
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

vi.mock("motion/react", () => ({
  AnimatePresence: ({ children }: { children: ReactNode }) => children,
  motion: {
    div: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  },
}));

describe("authentication forms", () => {
  it("shows and hides a password in AuthField", async () => {
    const user = userEvent.setup();
    render(
      <AuthField
        label="Password"
        name="password"
        type="password"
        revealable
      />,
    );

    const password = screen.getByLabelText("Password");
    expect(password).toHaveAttribute("type", "password");
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(password).toHaveAttribute("type", "text");
    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(password).toHaveAttribute("type", "password");
  });

  it("retains the login email when the action returns an error", async () => {
    const user = userEvent.setup();
    loginActionMock.mockResolvedValue({
      fieldErrors: { email: "Check the email address." },
      values: { email: "writer@example.test" },
    });
    render(<LoginForm />);

    await user.type(screen.getByLabelText("Work email"), "writer@example.test");
    await user.type(screen.getByLabelText("Password"), "not-the-password");
    await user.click(screen.getByRole("button", { name: "Enter Narrato" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Check the email address.",
      );
    });
    expect(screen.getByLabelText("Work email")).toHaveValue(
      "writer@example.test",
    );
  });

  it("validates registration steps and displays server action errors", async () => {
    const user = userEvent.setup();
    registerActionMock.mockResolvedValue({
      fieldErrors: {},
      formError: "The account could not be created.",
    });
    render(<RegisterForm />);

    await user.type(screen.getByLabelText("Full name"), "Morgan Lee");
    await user.type(screen.getByLabelText("Work email"), "morgan@example.test");
    await user.type(screen.getByLabelText("Password"), "a-secure-password");
    await user.type(
      screen.getByLabelText("Confirm password"),
      "a-secure-password",
    );
    await user.click(
      screen.getByRole("button", { name: "Continue to your studio" }),
    );

    await user.type(
      screen.getByLabelText("Organization name"),
      "Northstar Studio",
    );
    await user.click(
      screen.getByRole("checkbox", {
        name: /I agree to the Narrato terms of service/,
      }),
    );
    await user.click(screen.getByRole("button", { name: "Create studio" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "The account could not be created.",
      );
    });
    expect(registerActionMock).toHaveBeenCalledOnce();
  });
});
