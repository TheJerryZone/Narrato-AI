import "server-only";

import type { components, UniverseCreate } from "@narrato/contracts";
import { getApiClient, getApiRequestHeaders } from "@/lib/api/client";
import {
  apiRequest,
  apiErrorFromResponse,
  normalizeApiError,
  unwrapApiResponse,
} from "@/lib/api/errors";
import { getApiBaseUrl } from "@/lib/env";

type UniversePage = components["schemas"]["Page_UniverseRead_"];
type ActivityResponse = components["schemas"]["ActivityResponse"];
type ReadinessResponse = components["schemas"]["ReadinessResponse"];
type MeResponse = components["schemas"]["MeResponse"];
type AuthSessionResponse = components["schemas"]["AuthSessionResponse"];
type InvitationStatus = components["schemas"]["InvitationRead"]["status"];
type OrganizationCreate = components["schemas"]["OrganizationCreate"];
type OrganizationUpdate = components["schemas"]["OrganizationUpdate"];
type InvitationCreate = components["schemas"]["InvitationCreate"];
type PasswordResetRequestResponse = Record<string, unknown>;
type EmailVerificationResponse = Record<string, boolean>;
type VerificationDeliveryResponse = Record<string, string>;

export function getMe(): Promise<MeResponse> {
  return apiRequest(getApiClient().GET("/api/v1/me"));
}

export function login(
  body: components["schemas"]["LoginRequest"],
): Promise<AuthSessionResponse> {
  return apiRequest(getApiClient().POST("/api/v1/auth/login", { body }));
}

export function register(
  body: components["schemas"]["RegisterRequest"],
): Promise<AuthSessionResponse> {
  return apiRequest(getApiClient().POST("/api/v1/auth/register", { body }));
}

export function logout(): Promise<void> {
  return apiRequest(getApiClient().POST("/api/v1/auth/logout"));
}

export function requestPasswordReset(
  body: components["schemas"]["PasswordResetRequest"],
): Promise<PasswordResetRequestResponse> {
  return apiRequest(
    getApiClient().POST("/api/v1/auth/password-reset/request", { body }),
  );
}

export function resetPassword(
  body: components["schemas"]["PasswordResetConfirm"],
): Promise<void> {
  return apiRequest(
    getApiClient().POST("/api/v1/auth/password-reset/confirm", { body }),
  );
}

export function verifyEmail(
  body: components["schemas"]["TokenRequest"],
): Promise<EmailVerificationResponse> {
  return apiRequest(getApiClient().POST("/api/v1/auth/verify-email", { body }));
}

export function resendVerification(): Promise<VerificationDeliveryResponse> {
  return apiRequest(getApiClient().POST("/api/v1/auth/verify-email/resend"));
}

export function setActiveOrganization(
  organizationId: string,
): Promise<components["schemas"]["ActiveOrganizationResponse"]> {
  return apiRequest(
    getApiClient().PUT("/api/v1/me/active-organization", {
      body: { organization_id: organizationId },
    }),
  );
}

export function createOrganization(
  body: OrganizationCreate,
): Promise<components["schemas"]["OrganizationRead"]> {
  return apiRequest(getApiClient().POST("/api/v1/organizations", { body }));
}

export async function uploadOrganizationLogo(
  organizationId: string,
  file: File,
): Promise<void> {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/organizations/${encodeURIComponent(organizationId)}/logo`,
    {
      method: "PUT",
      headers: await getApiRequestHeaders(),
      body: formData,
      cache: "no-store",
    },
  );
  if (!response.ok) {
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      payload = undefined;
    }
    throw apiErrorFromResponse(payload, response);
  }
}

export function deleteOrganizationLogo(organizationId: string): Promise<void> {
  return apiRequest(
    getApiClient().DELETE(
      "/api/v1/organizations/{organization_id}/logo",
      { params: { path: { organization_id: organizationId } } },
    ),
  );
}

export function getOrganization(
  organizationId: string,
): Promise<components["schemas"]["OrganizationRead"]> {
  return apiRequest(
    getApiClient().GET("/api/v1/organizations/{organization_id}", {
      params: { path: { organization_id: organizationId } },
    }),
  );
}

export function updateOrganization(
  organizationId: string,
  body: OrganizationUpdate,
): Promise<components["schemas"]["OrganizationRead"]> {
  return apiRequest(
    getApiClient().PATCH("/api/v1/organizations/{organization_id}", {
      params: { path: { organization_id: organizationId } },
      body,
    }),
  );
}

export function getOrganizationActivity(
  organizationId: string,
  limit = 20,
): Promise<ActivityResponse> {
  return apiRequest(
    getApiClient().GET(
      "/api/v1/organizations/{organization_id}/activity",
      { params: { path: { organization_id: organizationId }, query: { limit } } },
    ),
  );
}

export function getMembers(
  organizationId: string,
): Promise<components["schemas"]["MemberRead"][]> {
  return apiRequest(
    getApiClient().GET(
      "/api/v1/organizations/{organization_id}/members",
      { params: { path: { organization_id: organizationId } } },
    ),
  );
}

export function updateMemberRole(
  organizationId: string,
  userId: string,
  role: string,
): Promise<components["schemas"]["MemberRead"]> {
  return apiRequest(
    getApiClient().PATCH(
      "/api/v1/organizations/{organization_id}/members/{user_id}",
      {
        params: { path: { organization_id: organizationId, user_id: userId } },
        body: { role },
      },
    ),
  );
}

export function removeMember(
  organizationId: string,
  userId: string,
): Promise<void> {
  return apiRequest(
    getApiClient().DELETE(
      "/api/v1/organizations/{organization_id}/members/{user_id}",
      { params: { path: { organization_id: organizationId, user_id: userId } } },
    ),
  );
}

export function getInvitations(
  organizationId: string,
  status?: InvitationStatus,
): Promise<components["schemas"]["InvitationRead"][]> {
  return apiRequest(
    getApiClient().GET(
      "/api/v1/organizations/{organization_id}/invitations",
      {
        params: {
          path: { organization_id: organizationId },
          query: status ? { status } : {},
        },
      },
    ),
  );
}

export function createInvitation(
  organizationId: string,
  body: InvitationCreate,
): Promise<components["schemas"]["InvitationCreateResponse"]> {
  return apiRequest(
    getApiClient().POST(
      "/api/v1/organizations/{organization_id}/invitations",
      { params: { path: { organization_id: organizationId } }, body },
    ),
  );
}

export function resendInvitation(
  organizationId: string,
  invitationId: string,
): Promise<components["schemas"]["InvitationCreateResponse"]> {
  return apiRequest(
    getApiClient().POST(
      "/api/v1/organizations/{organization_id}/invitations/{invitation_id}/resend",
      {
        params: {
          path: { organization_id: organizationId, invitation_id: invitationId },
        },
      },
    ),
  );
}

export function revokeInvitation(
  organizationId: string,
  invitationId: string,
): Promise<void> {
  return apiRequest(
    getApiClient().DELETE(
      "/api/v1/organizations/{organization_id}/invitations/{invitation_id}",
      {
        params: {
          path: { organization_id: organizationId, invitation_id: invitationId },
        },
      },
    ),
  );
}

export function lookupInvitation(
  token: string,
): Promise<components["schemas"]["InvitationPreview"]> {
  return apiRequest(
    getApiClient().GET("/api/v1/invitations/lookup", {
      params: { query: { token } },
    }),
  );
}

export function acceptInvitation(
  token: string,
): Promise<components["schemas"]["InvitationAcceptResponse"]> {
  return apiRequest(
    getApiClient().POST("/api/v1/invitations/accept", { body: { token } }),
  );
}

export function declineInvitation(token: string): Promise<void> {
  return apiRequest(
    getApiClient().POST("/api/v1/invitations/decline", { body: { token } }),
  );
}

export function getRoles(): Promise<components["schemas"]["RoleRead"][]> {
  return apiRequest(getApiClient().GET("/api/v1/roles"));
}

export function getSessions(): Promise<components["schemas"]["SessionRead"][]> {
  return apiRequest(getApiClient().GET("/api/v1/auth/sessions"));
}

export function revokeSession(sessionId: string): Promise<void> {
  return apiRequest(
    getApiClient().DELETE("/api/v1/auth/sessions/{session_id}", {
      params: { path: { session_id: sessionId } },
    }),
  );
}

export function getUniverses(
  workspaceId: string,
  limit = 20,
  offset = 0,
): Promise<UniversePage> {
  return apiRequest(
    getApiClient().GET("/api/v1/workspaces/{workspace_id}/universes", {
      params: {
        path: { workspace_id: workspaceId },
        query: { limit, offset },
      },
    }),
  );
}

export function getUniverse(
  workspaceId: string,
  universeId: string,
): Promise<components["schemas"]["UniverseRead"]> {
  return apiRequest(
    getApiClient().GET(
      "/api/v1/workspaces/{workspace_id}/universes/{universe_id}",
      {
        params: {
          path: {
            workspace_id: workspaceId,
            universe_id: universeId,
          },
        },
      },
    ),
  );
}

export function createUniverse(
  workspaceId: string,
  body: UniverseCreate,
): Promise<components["schemas"]["UniverseRead"]> {
  return apiRequest(
    getApiClient().POST("/api/v1/workspaces/{workspace_id}/universes", {
      params: { path: { workspace_id: workspaceId } },
      body,
    }),
  );
}

export function getActivity(
  workspaceId: string,
  limit = 20,
): Promise<ActivityResponse> {
  return apiRequest(
    getApiClient().GET(
      "/api/v1/workspaces/{workspace_id}/activity",
      {
        params: { path: { workspace_id: workspaceId }, query: { limit } },
      },
    ),
  );
}

function isReadinessResponse(value: unknown): value is ReadinessResponse {
  if (typeof value !== "object" || value === null || !("checks" in value)) {
    return false;
  }
  return typeof value.checks === "object" && value.checks !== null;
}

export async function getReadiness(): Promise<ReadinessResponse> {
  try {
    const result = await getApiClient().GET("/health/ready");
    if (result.response.status === 503 && isReadinessResponse(result.error)) {
      return result.error;
    }
    return unwrapApiResponse(result);
  } catch (error) {
    throw normalizeApiError(error);
  }
}
