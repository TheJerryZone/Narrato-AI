import "server-only";

import { cache } from "react";
import type { components } from "@narrato/contracts";
import { getMe } from "@/lib/api/data";

export type AppUser = components["schemas"]["AuthUser"];
export type AppOrganization = components["schemas"]["OrganizationSummary"];
export type AppWorkspace = AppOrganization["workspaces"][number];

export interface ReadyWorkspaceContext {
  status: "ready";
  user: AppUser;
  organizations: AppOrganization[];
  organization: AppOrganization;
  workspace: AppWorkspace;
  role: string;
  authMode: string;
}

export interface NoWorkspaceContext {
  status: "no_workspace";
  user: AppUser;
  organizations: AppOrganization[];
  authMode: string;
}

export type WorkspaceContext = ReadyWorkspaceContext | NoWorkspaceContext;

export function hasPermission(context: ReadyWorkspaceContext, permission: string) {
  return context.organization.permissions.includes(permission);
}

export const getWorkspaceContext = cache(async (): Promise<WorkspaceContext> => {
  const me = await getMe();
  const organization =
    me.organizations.find((item) => item.id === me.active_organization_id) ??
    me.organizations[0];
  const workspace =
    organization?.workspaces.find((item) => item.is_default) ?? organization?.workspaces[0];

  if (!organization || !workspace) {
    return {
      status: "no_workspace",
      user: me.user,
      organizations: me.organizations,
      authMode: me.auth_mode,
    };
  }

  return {
    status: "ready",
    user: me.user,
    organizations: me.organizations,
    organization,
    workspace,
    role: organization.role,
    authMode: me.auth_mode,
  };
});
