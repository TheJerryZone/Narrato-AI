import { Building2, UsersRound } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Surface } from "@/components/ui/surface";
import { OrganizationLogoPanel } from "@/components/organization/organization-logo-panel";
import { OrganizationProfileForm } from "@/components/organization/organization-profile-form";
import { getOrganization } from "@/lib/api/data";
import { organizationRoleLabel } from "@/lib/display-labels";
import {
  COUNTRY_OPTIONS,
  ORGANIZATION_TYPE_LABELS,
} from "@/lib/organization-options";
import { getSupportedTimezones } from "@/lib/timezone-options";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export default async function OrganizationPage() {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;
  const organization = await getOrganization(context.organization.id);
  const editable = hasPermission(context, "organization.update");

  return (
    <div className="page-shell">
      <header className="mb-8 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <p className="font-mono text-[10px] tracking-[0.34em] text-[color:var(--env)] uppercase">
            Studio · Organization
          </p>
          <h1 className="display-heading mt-3 text-5xl text-silver-50">
            {organization.name}
          </h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-silver-400">
            Organization profile, identity, and locale settings.
          </p>
        </div>
        <Badge variant="electric">
          {organizationRoleLabel(organization.role, context.organization.role_name)}
        </Badge>
      </header>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(280px,0.8fr)]">
        <Surface title="Studio profile">
          <OrganizationProfileForm
            organization={organization}
            editable={editable}
            countries={COUNTRY_OPTIONS}
            timezones={getSupportedTimezones()}
          />
        </Surface>
        <div className="space-y-5">
          <Surface title="Identity">
            <OrganizationLogoPanel
              organizationId={organization.id}
              organizationName={organization.name}
              hasLogo={organization.has_logo}
              updatedAt={organization.updated_at}
              editable={editable}
            />
          </Surface>
          <Surface title="Studio overview">
            <div className="space-y-4">
              <div className="flex items-center gap-3 text-sm text-silver-300">
                <Building2 size={16} className="text-silver-500" aria-hidden="true" />
                <span>{ORGANIZATION_TYPE_LABELS[organization.organization_type]}</span>
              </div>
              <div className="flex items-center gap-3 text-sm text-silver-300">
                <UsersRound size={16} className="text-silver-500" aria-hidden="true" />
                <span>
                  {organization.member_count} member
                  {organization.member_count === 1 ? "" : "s"}
                </span>
              </div>
              {organization.pending_invitation_count !== null && (
                <p className="text-xs text-silver-500">
                  {organization.pending_invitation_count} pending invitation
                  {organization.pending_invitation_count === 1 ? "" : "s"}
                </p>
              )}
            </div>
          </Surface>
        </div>
      </div>
    </div>
  );
}
