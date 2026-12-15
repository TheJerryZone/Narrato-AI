import { Building2, CircleUserRound, Shield, Workflow } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Surface } from "@/components/ui/surface";
import { getReadiness } from "@/lib/api/data";
import {
  organizationRoleLabel,
  readinessCheckLabel,
  readinessStatusLabel,
} from "@/lib/display-labels";
import { getWorkspaceContext } from "@/lib/workspace-context";

export default async function SettingsPage() {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;
  const readiness = await getReadiness();

  return (
    <div className="page-shell">
      <div className="mb-8">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-electric-300">
          Workspace
        </p>
        <h1 className="display-heading mt-2 text-4xl text-silver-50">Settings</h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-silver-400">
          Read-only identity, workspace, and service information.
        </p>
      </div>
      <div className="grid gap-5 xl:grid-cols-2">
        <Surface title="Profile">
          <SettingsRow
            icon={<CircleUserRound size={17} />}
            label="Name"
            value={context.user.display_name}
          />
          <SettingsRow
            icon={<Shield size={17} />}
            label="Email"
            value={context.user.email}
          />
        </Surface>
        <Surface title="Organization">
          <SettingsRow
            icon={<Building2 size={17} />}
            label="Organization"
            value={context.organization.name}
          />
          <SettingsRow
            icon={<Shield size={17} />}
            label="Your role"
            value={organizationRoleLabel(context.role)}
          />
        </Surface>
        <Surface title="Workspace">
          <SettingsRow
            icon={<Workflow size={17} />}
            label="Workspace"
            value={context.workspace.name}
          />
          <SettingsRow
            icon={<Building2 size={17} />}
            label="Organization"
            value={context.organization.name}
          />
        </Surface>
        <Surface
          title="API readiness"
          action={
            <Badge
              variant={readiness.status === "ready" ? "success" : "amber"}
            >
              {readinessStatusLabel(readiness.status)}
            </Badge>
          }
        >
          <ul className="space-y-3">
            {Object.entries(readiness.checks).map(([name, status]) => (
              <li
                key={name}
                className="flex items-center justify-between gap-4"
              >
                <span className="text-sm capitalize text-silver-300">{name}</span>
                <Badge
                  variant={
                    status === "ok"
                      ? "success"
                      : status === "unavailable"
                        ? "amber"
                        : "neutral"
                  }
                >
                  {readinessCheckLabel(status)}
                </Badge>
              </li>
            ))}
          </ul>
        </Surface>
      </div>
      <div className="mt-5 rounded-xl border border-amber-400/15 bg-amber-500/[0.05] p-4">
        <p className="text-sm font-medium text-amber-300">
          Development identity
        </p>
        <p className="mt-1 text-sm leading-6 text-silver-400">
          {context.authMode === "development"
            ? "You are using the local development identity. Real sign-in arrives in the next phase."
            : "Development identity is disabled. Configure authentication before using protected workspace features."}
        </p>
      </div>
    </div>
  );
}

function SettingsRow({
  icon,
  label,
  value,
}: {
  icon: ReactNode;
  label: string;
  value: string;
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
    </div>
  );
}
