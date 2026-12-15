import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const {
  getInvitationsMock,
  getMembersMock,
  getRolesMock,
  getWorkspaceContextMock,
  hasPermissionMock,
} = vi.hoisted(() => ({
  getInvitationsMock: vi.fn(),
  getMembersMock: vi.fn(),
  getRolesMock: vi.fn(),
  getWorkspaceContextMock: vi.fn(),
  hasPermissionMock: vi.fn(),
}));

vi.mock("@/lib/api/data", () => ({
  getInvitations: getInvitationsMock,
  getMembers: getMembersMock,
  getRoles: getRolesMock,
}));
vi.mock("@/lib/workspace-context", () => ({
  getWorkspaceContext: getWorkspaceContextMock,
  hasPermission: hasPermissionMock,
}));
vi.mock("@/app/(workspace)/organization/team-actions", () => ({
  createInvitationAction: vi.fn(),
  removeMemberAction: vi.fn(),
  resendOrganizationInvitationAction: vi.fn(),
  revokeOrganizationInvitationAction: vi.fn(),
  updateMemberRoleAction: vi.fn(),
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ refresh: vi.fn() }),
}));

import OrganizationTeamPage from "./page";

const roles = [
  { key: "owner", name: "Owner", rank: 100 },
  { key: "administrator", name: "Administrator", rank: 80 },
  { key: "writer", name: "Writer", rank: 40 },
  { key: "viewer", name: "Viewer", rank: 20 },
];

function member(
  role: string,
  displayName: string,
  email: string,
  isCurrentUser: boolean,
) {
  return {
    user_id: displayName.toLowerCase().replaceAll(" ", "-"),
    display_name: displayName,
    email,
    role,
    role_name: roles.find((item) => item.key === role)?.name ?? role,
    joined_at: "2026-01-01T00:00:00Z",
    is_current_user: isCurrentUser,
  };
}

async function renderTeamPage(actorRole: "owner" | "administrator") {
  const permissions = [
    "members.read",
    "members.invite",
    "members.update_role",
    "members.remove",
  ];
  getWorkspaceContextMock.mockResolvedValue({
    status: "ready",
    role: actorRole,
    organization: {
      id: "studio-1",
      name: "Meridian Studio",
      permissions,
    },
  });
  getMembersMock.mockResolvedValue([
    member(actorRole, "Morgan Actor", "morgan@example.test", true),
    member("owner", "Avery Owner", "avery@example.test", false),
  ]);
  getRolesMock.mockResolvedValue(roles);
  getInvitationsMock.mockResolvedValue([]);
  hasPermissionMock.mockImplementation(
    (
      context: { organization: { permissions: string[] } },
      permission: string,
    ) => context.organization.permissions.includes(permission),
  );

  render(await OrganizationTeamPage());
}

describe("organization team role controls", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("lets an owner assign roles and remove another owner", async () => {
    await renderTeamPage("owner");

    const roleSelect = screen.getByRole("combobox", {
      name: "Role for Avery Owner",
    });
    expect(
      within(roleSelect).getByRole("option", { name: "Owner" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove" })).toBeInTheDocument();
  });

  it("keeps an administrator below another owner", async () => {
    await renderTeamPage("administrator");

    expect(
      screen.queryByRole("combobox", { name: "Role for Avery Owner" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Remove" }),
    ).not.toBeInTheDocument();
    const inviteRole = screen.getByRole("combobox", { name: "Role" });
    expect(
      within(inviteRole).queryByRole("option", { name: "Owner" }),
    ).not.toBeInTheDocument();
  });
});
