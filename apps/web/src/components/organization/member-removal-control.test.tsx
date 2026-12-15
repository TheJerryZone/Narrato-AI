import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { MemberRemovalControl } from "@/components/organization/member-removal-control";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ refresh: vi.fn() }),
}));

vi.mock("@/app/(workspace)/organization/team-actions", () => ({
  removeMemberAction: vi.fn(),
}));

describe("MemberRemovalControl", () => {
  it("focuses the safe action and traps Escape in the confirmation dialog", async () => {
    const user = userEvent.setup();
    render(
      <MemberRemovalControl
        organizationId="studio-1"
        userId="member-1"
        memberName="Morgan Lee"
        memberEmail="morgan@example.test"
        self={false}
      />,
    );

    const trigger = screen.getByRole("button", { name: "Remove" });
    await user.click(trigger);
    const dialog = screen.getByRole("alertdialog", {
      name: "Remove Morgan Lee?",
    });
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();

    await user.keyboard("{Escape}");
    expect(dialog).not.toBeInTheDocument();
    await waitFor(() => expect(trigger).toHaveFocus());
  });

  it("explains when removal is not permitted", () => {
    render(
      <MemberRemovalControl
        organizationId="studio-1"
        userId="member-1"
        memberName="Morgan Lee"
        memberEmail="morgan@example.test"
        self={false}
        disabledReason="The last owner cannot be removed."
      />,
    );

    expect(
      screen.getByText("The last owner cannot be removed."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove" })).toBeNull();
  });
});
