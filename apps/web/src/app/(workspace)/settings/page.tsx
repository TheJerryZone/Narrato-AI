import { Building2, CircleUserRound, MonitorSmartphone, Shield } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Surface } from "@/components/ui/surface";
import { EmailVerificationNotice } from "@/components/deck/email-verification-notice";
import { SessionRevocationButton } from "@/components/settings/session-revocation-button";
import { getSessions } from "@/lib/api/data";
import { organizationRoleLabel } from "@/lib/display-labels";
import { formatDate, formatRelativeTime } from "@/lib/format";
import { getWorkspaceContext } from "@/lib/workspace-context";

export default async function SettingsPage() {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;
  const sessions = await getSessions();

  return (
    <div className="page-shell">
      <div className="mb-8">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-electric-300">
          Account
        </p>
        <h1 className="display-heading mt-2 text-4xl text-silver-50">
          Account &amp; security
        </h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-silver-400">
          Manage your profile, verification, and active sessions.
        </p>
      </div>
      {!context.user.email_verified && (
        <div className="mb-6">
          <EmailVerificationNotice email={context.user.email} />
        </div>
      )}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
        <Surface title="Profile">
          <div className="space-y-4">
            <SettingsRow
              icon={<CircleUserRound size={17} />}
              label="Name"
              value={context.user.display_name}
            />
            <SettingsRow
              icon={<Shield size={17} />}
              label="Email"
              value={context.user.email}
              detail={
                <Badge variant={context.user.email_verified ? "success" : "amber"}>
                  {context.user.email_verified ? "Confirmed" : "Unconfirmed"}
                </Badge>
              }
            />
            <SettingsRow
              icon={<Building2 size={17} />}
              label="Current studio"
              value={context.organization.name}
              detail={
                <Badge variant="neutral">
                  {organizationRoleLabel(
                    context.role,
                    context.organization.role_name,
                  )}
                </Badge>
              }
            />
          </div>
        </Surface>
        <Surface title="Active sessions">
          <ul className="divide-y divide-white/[0.06]">
            {sessions.map((session) => (
              <li
                key={session.id}
                className="flex flex-col gap-4 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
              >
                <div className="grid size-10 shrink-0 place-items-center rounded-xl border border-white/10 bg-white/[0.035] text-silver-400">
                  <MonitorSmartphone size={17} aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-medium text-silver-100">
                      {session.user_agent || "Unknown device"}
                    </p>
                    {session.current && <Badge variant="electric">Current</Badge>}
                  </div>
                  <p className="mt-1 text-xs text-silver-500">
                    {session.ip_address ?? "IP unavailable"} · last seen{" "}
                    {formatRelativeTime(session.last_seen_at)}
                  </p>
                  <p className="mt-1 text-xs text-silver-500">
                    Started {formatDate(session.created_at)}
                    {session.remember ? " · remembered session" : ""}
                  </p>
                </div>
                <SessionRevocationButton
                  sessionId={session.id}
                  current={session.current}
                />
              </li>
            ))}
          </ul>
        </Surface>
      </div>
      <div className="mt-6 rounded-xl border border-white/[0.06] bg-white/[0.02] p-5">
        <p className="text-sm font-medium text-silver-100">Password and recovery</p>
        <p className="mt-1 text-sm leading-6 text-silver-400">
          Password changes revoke your existing sessions. Use the recovery flow to choose a new password.
        </p>
        <Link
          href="/forgot-password"
          className="mt-3 inline-flex text-sm text-electric-300 underline decoration-electric-300/40 underline-offset-4 hover:text-silver-50"
        >
          Reset password
        </Link>
      </div>
    </div>
  );
}

function SettingsRow({
  icon,
  label,
  value,
  detail,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  detail?: ReactNode;
}) {
  return (
    <div className="flex items-start gap-3 border-b border-white/[0.05] py-3 last:border-b-0 last:pb-0 first:pt-0">
      <span className="mt-0.5 text-silver-500" aria-hidden="true">
        {icon}
      </span>
      <div className="min-w-0">
        <p className="text-xs text-silver-500">{label}</p>
        <p className="mt-1 break-words text-sm text-silver-200">{value}</p>
      </div>
      {detail && <div className="ml-auto shrink-0">{detail}</div>}
    </div>
  );
}
