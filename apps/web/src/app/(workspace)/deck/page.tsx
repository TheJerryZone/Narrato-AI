import type { Metadata } from "next";
import { ActivityStream } from "@/components/deck/activity-stream";
import { FirstUniverse } from "@/components/deck/first-universe";
import { StudioIdentity } from "@/components/deck/studio-identity";
import { SystemsStrip } from "@/components/deck/systems-strip";
import { UniverseObservatory } from "@/components/deck/universe-observatory";
import { EmailVerificationNotice } from "@/components/deck/email-verification-notice";
import {
  getInvitations,
  getMembers,
  getOrganizationActivity,
  getUniverses,
} from "@/lib/api/data";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export const metadata: Metadata = { title: "Command Deck" };

export default async function CommandDeckPage() {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;
  const { organization, workspace } = context;
  const canInvite = hasPermission(context, "members.invite");

  const [universePage, activity, members, invitations] = await Promise.all([
    getUniverses(workspace.id, 8),
    hasPermission(context, "audit.read") ? getOrganizationActivity(organization.id, 12) : null,
    hasPermission(context, "members.read") ? getMembers(organization.id) : null,
    canInvite ? getInvitations(organization.id, "pending") : null,
  ]);

  return (
    <div className="page-shell space-y-10">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="font-mono text-[10px] tracking-[0.34em] text-silver-500 uppercase">
            Command Deck · {workspace.name}
          </p>
          <h1 className="display-heading mt-3 text-5xl text-silver-50 sm:text-6xl">{organization.name}</h1>
        </div>
        <p className="max-w-sm text-sm leading-6 text-silver-400 sm:text-right">
          {context.user.display_name}, here is the state of your studio&apos;s universes and crew.
        </p>
      </header>

      {!context.user.email_verified && <EmailVerificationNotice email={context.user.email} />}

      {universePage.total === 0 ? (
        <FirstUniverse canCreate={hasPermission(context, "universes.create")} studioName={organization.name} />
      ) : (
        <UniverseObservatory
          universes={universePage.items}
          total={universePage.total}
          canCreate={hasPermission(context, "universes.create")}
        />
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="min-w-0">
          {activity ? (
            <ActivityStream items={activity.items} />
          ) : (
            <section className="deck-panel rounded-[28px] p-6 text-sm text-silver-500">
              Studio activity is visible to editors, directors and administrators.
            </section>
          )}
        </div>
        <div className="min-w-0">
          <StudioIdentity
            organization={organization}
            workspace={workspace}
            members={members}
            pendingInvitations={invitations ? invitations.length : null}
            canInvite={canInvite}
          />
        </div>
      </div>

      <SystemsStrip />
    </div>
  );
}
