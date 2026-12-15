import "server-only";

import { cache } from "react";
import type { components } from "@narrato/contracts";
import { getMe } from "@/lib/api/data";

export interface ReadyWorkspaceContext {
  status: "ready";
  user: components["schemas"]["UserSummary"];
  organization: components["schemas"]["OrganizationSummary"];
  workspace: components["schemas"]["WorkspaceSummary"];
  role: string;
  authMode: string;
}

export interface NoWorkspaceContext {
  status: "no_workspace";
  user: components["schemas"]["UserSummary"];
  authMode: string;
}

export type WorkspaceContext = ReadyWorkspaceContext | NoWorkspaceContext;

export const getWorkspaceContext = cache(
  async (): Promise<WorkspaceContext> => {
    const me = await getMe();
    const organization = me.organizations[0];
    const workspace = organization?.workspaces[0];

    if (!organization || !workspace) {
      return {
        status: "no_workspace",
        user: me.user,
        authMode: me.auth_mode,
      };
    }

    return {
      status: "ready",
      user: me.user,
      organization,
      workspace,
      role: organization.role,
      authMode: me.auth_mode,
    };
  },
);
