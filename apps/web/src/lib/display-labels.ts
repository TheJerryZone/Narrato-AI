import type { components } from "@narrato/contracts";

type OrganizationRole = "owner" | "admin" | "member" | "viewer";
type ReadinessStatus = "ready" | "not_ready";
type ReadinessCheckStatus =
  components["schemas"]["ReadinessResponse"]["checks"][string];

export const ORGANIZATION_ROLE_LABELS = {
  owner: "Owner",
  admin: "Admin",
  member: "Member",
  viewer: "Viewer",
} satisfies Record<OrganizationRole, string>;

export const READINESS_STATUS_LABELS = {
  ready: "Ready",
  not_ready: "Not ready",
} satisfies Record<ReadinessStatus, string>;

export const READINESS_CHECK_LABELS = {
  ok: "OK",
  not_configured: "Not configured",
  unavailable: "Unavailable",
} satisfies Record<ReadinessCheckStatus, string>;

export function organizationRoleLabel(role: string, fallback = role): string {
  return ORGANIZATION_ROLE_LABELS[role as OrganizationRole] ?? fallback;
}

export function readinessStatusLabel(status: string): string {
  return READINESS_STATUS_LABELS[status as ReadinessStatus] ?? status;
}

export function readinessCheckLabel(status: ReadinessCheckStatus): string {
  return READINESS_CHECK_LABELS[status];
}
