import { ArrowUpRight, MailPlus } from "lucide-react";
import Link from "next/link";
import type { components } from "@narrato/contracts";
import { initials } from "@/components/shell/initials";
import { StudioMark } from "@/components/shell/studio-mark";
import { organizationRoleLabel } from "@/lib/display-labels";
import { ORGANIZATION_TYPE_LABELS } from "@/lib/organization-options";
import type { AppOrganization, AppWorkspace } from "@/lib/workspace-context";

type Member = components["schemas"]["MemberRead"];

export function StudioIdentity({
  organization,
  workspace,
  members,
  pendingInvitations,
  canInvite,
}: {
  organization: AppOrganization;
  workspace: AppWorkspace;
  members: Member[] | null;
  pendingInvitations: number | null;
  canInvite: boolean;
}) {
  return (
    <section aria-labelledby="studio-title" className="deck-panel min-w-0 rounded-[28px] p-6">
      <div className="flex items-start gap-4">
        <StudioMark organizationId={organization.id} name={organization.name} hasLogo={organization.has_logo} size="lg" />
        <div className="min-w-0 flex-1">
          <p className="font-mono text-[10px] tracking-[0.34em] text-amber-300 uppercase">
            {ORGANIZATION_TYPE_LABELS[organization.organization_type]}
          </p>
          <h2 id="studio-title" className="mt-1 min-w-0 truncate text-xl font-medium text-silver-50">{organization.name}</h2>
          <p className="mt-0.5 min-w-0 truncate text-xs text-silver-500">
            {workspace.name} · You are{" "}
            {organizationRoleLabel(organization.role, organization.role_name)}
          </p>
        </div>
        <Link href="/organization" aria-label="Organization overview" className="grid size-9 place-items-center rounded-full border border-white/10 text-silver-400 transition hover:text-silver-50">
          <ArrowUpRight size={15} />
        </Link>
      </div>
      {members && (
        <div className="mt-6 flex min-w-0 items-center justify-between gap-4 border-t border-white/[0.06] pt-5">
          <div className="min-w-0">
            <p className="text-xs text-silver-500">Crew</p>
            <div className="mt-2 flex -space-x-2">
              {members.slice(0, 6).map((member) => (
                <span
                  key={member.user_id}
                  title={`${member.display_name} · ${member.role_name}`}
                  className="grid size-8 place-items-center rounded-full border-2 border-ink-900 bg-ink-700 text-[10px] font-semibold text-silver-200"
                >
                  {initials(member.display_name)}
                </span>
              ))}
              {members.length > 6 && (
                <span className="grid size-8 place-items-center rounded-full border-2 border-ink-900 bg-ink-800 text-[10px] text-silver-400">
                  +{members.length - 6}
                </span>
              )}
            </div>
          </div>
          <p className="min-w-0 truncate text-right text-sm text-silver-200">
            {members.length} {members.length === 1 ? "member" : "members"}
            {pendingInvitations !== null && (
              <span className="block text-xs text-silver-500">{pendingInvitations} pending invitations</span>
            )}
          </p>
        </div>
      )}
      {canInvite && (
        <Link
          href="/organization/team"
          className="mt-5 flex items-center justify-center gap-2 rounded-xl border border-white/10 py-2.5 text-sm text-silver-200 transition hover:border-amber-300/40 hover:text-silver-50"
        >
          <MailPlus size={15} aria-hidden="true" />
          Invite collaborators
        </Link>
      )}
    </section>
  );
}
