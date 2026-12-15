import { Surface } from "@/components/ui/surface";
import { Badge } from "@/components/ui/badge";
import { InvitationActions } from "@/components/organization/invitation-actions";
import { InvitationForm } from "@/components/organization/invitation-form";
import { MemberRemovalControl } from "@/components/organization/member-removal-control";
import { MemberRoleSelect } from "@/components/organization/member-role-select";
import {
  getInvitations,
  getMembers,
  getRoles,
} from "@/lib/api/data";
import { formatDate } from "@/lib/format";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export default async function OrganizationTeamPage() {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;
  const canRead = hasPermission(context, "members.read");
  const canInvite = hasPermission(context, "members.invite");
  const canManageRoles = hasPermission(context, "members.update_role");
  const canRemoveMembers = hasPermission(context, "members.remove");

  const [members, roles, pendingInvitations, expiredInvitations] =
    await Promise.all([
      canRead ? getMembers(context.organization.id) : Promise.resolve([]),
      canInvite || canManageRoles ? getRoles() : Promise.resolve([]),
      canInvite
        ? getInvitations(context.organization.id, "pending")
        : Promise.resolve([]),
      canInvite
        ? getInvitations(context.organization.id, "expired")
        : Promise.resolve([]),
    ]);

  const roleByKey = new Map(roles.map((role) => [role.key, role]));
  const actorRole = roleByKey.get(context.role);
  const actorIsOwner = actorRole?.key === "owner";
  const assignableRoles = actorRole
    ? roles.filter((role) => actorIsOwner || role.rank < actorRole.rank)
    : [];
  const ownerCount = members.filter((member) => member.role === "owner").length;

  return (
    <div className="page-shell space-y-6">
      <header className="mb-8">
        <p className="font-mono text-[10px] tracking-[0.34em] text-[color:var(--env)] uppercase">
          Studio · Team
        </p>
        <h1 className="display-heading mt-3 text-5xl text-silver-50">
          Team access
        </h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-silver-400">
          Manage the people and invitations connected to {context.organization.name}.
        </p>
      </header>

      <Surface
        title="Members"
        action={
          canRead ? (
            <Badge variant="neutral">
              {members.length} member{members.length === 1 ? "" : "s"}
            </Badge>
          ) : undefined
        }
      >
        {canRead ? (
          <ul className="divide-y divide-white/[0.06]">
            {members.map((member) => {
              const memberRole = roleByKey.get(member.role);
              const self = member.is_current_user;
              const canManageMemberRole =
                actorIsOwner ||
                (actorRole !== undefined &&
                  memberRole !== undefined &&
                  actorRole.rank > memberRole.rank);
              const canEditRole =
                canManageRoles &&
                !self &&
                memberRole !== undefined &&
                canManageMemberRole;
              const canRemove =
                canRemoveMembers &&
                !self &&
                memberRole !== undefined &&
                canManageMemberRole;
              const cannotLeave =
                self && member.role === "owner" && ownerCount <= 1;

              return (
                <li
                  key={member.user_id}
                  className="min-w-0 flex flex-col gap-4 py-4 first:pt-0 last:pb-0 lg:flex-row lg:items-center"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-silver-100">
                      {member.display_name}
                      {self && (
                        <span className="ml-2 text-xs font-normal text-silver-500">
                          You
                        </span>
                      )}
                    </p>
                    <p className="mt-1 min-w-0 text-xs text-silver-500 [overflow-wrap:anywhere]">
                      {member.email}
                    </p>
                  </div>
                  <p className="min-w-28 text-xs text-silver-500">
                    Joined {formatDate(member.joined_at)}
                  </p>
                  <div className="flex flex-wrap items-center gap-3">
                    {canEditRole ? (
                      <MemberRoleSelect
                        organizationId={context.organization.id}
                        userId={member.user_id}
                        memberName={member.display_name}
                        currentRole={member.role}
                        roles={assignableRoles}
                      />
                    ) : (
                      <Badge variant="neutral">{member.role_name}</Badge>
                    )}
                    {self ? (
                      <MemberRemovalControl
                        organizationId={context.organization.id}
                        userId={member.user_id}
                        memberName={member.display_name}
                        memberEmail={member.email}
                        self
                        disabledReason={
                          cannotLeave ? "The last owner cannot leave." : undefined
                        }
                      />
                    ) : canRemove ? (
                      <MemberRemovalControl
                        organizationId={context.organization.id}
                        userId={member.user_id}
                        memberName={member.display_name}
                        memberEmail={member.email}
                        self={false}
                      />
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="text-sm leading-6 text-silver-400">
            Your role does not have permission to view organization members.
          </p>
        )}
      </Surface>

      {canInvite && (
        <>
          <Surface title="Invite a collaborator">
            {assignableRoles.length ? (
              <InvitationForm
                organizationId={context.organization.id}
                roles={assignableRoles}
              />
            ) : (
              <p className="text-sm leading-6 text-silver-400">
                Your role cannot invite collaborators at or above its access level.
              </p>
            )}
          </Surface>
          <InvitationList
            title="Pending invitations"
            organizationId={context.organization.id}
            invitations={pendingInvitations}
            roles={roles}
            actorRoleRank={actorRole?.rank}
            actorIsOwner={actorIsOwner}
          />
          <InvitationList
            title="Expired invitations"
            organizationId={context.organization.id}
            invitations={expiredInvitations}
            roles={roles}
            actorRoleRank={actorRole?.rank}
            actorIsOwner={actorIsOwner}
          />
        </>
      )}
    </div>
  );
}

function InvitationList({
  title,
  organizationId,
  invitations,
  roles,
  actorRoleRank,
  actorIsOwner,
}: {
  title: string;
  organizationId: string;
  invitations: Awaited<ReturnType<typeof getInvitations>>;
  roles: Awaited<ReturnType<typeof getRoles>>;
  actorRoleRank: number | undefined;
  actorIsOwner: boolean;
}) {
  return (
    <Surface title={title}>
      {invitations.length ? (
        <ul className="divide-y divide-white/[0.06]">
          {invitations.map((invitation) => {
            const invitationRole = roles.find(
              (role) => role.key === invitation.role,
            );
            const canManageActions =
              actorIsOwner ||
              (actorRoleRank !== undefined &&
                invitationRole !== undefined &&
                invitationRole.rank < actorRoleRank);

            return (
              <li
                key={invitation.id}
                className="min-w-0 flex flex-col gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
              >
                <div className="min-w-0 flex-1">
                  <p className="min-w-0 text-sm font-medium text-silver-100 [overflow-wrap:anywhere]">
                    {invitation.email}
                  </p>
                  <p className="mt-1 text-xs text-silver-500">
                    {invitation.role_name} · expires{" "}
                    {formatDate(invitation.expires_at)}
                  </p>
                </div>
                <InvitationActions
                  organizationId={organizationId}
                  invitationId={invitation.id}
                  canManage={canManageActions}
                />
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="text-sm text-silver-500">There are no invitations in this list.</p>
      )}
    </Surface>
  );
}
