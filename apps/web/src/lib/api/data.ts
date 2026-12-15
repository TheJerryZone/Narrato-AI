import "server-only";

import type { components, UniverseCreate } from "@narrato/contracts";
import { getApiClient } from "@/lib/api/client";
import {
  apiRequest,
  normalizeApiError,
  unwrapApiResponse,
} from "@/lib/api/errors";

type UniversePage = components["schemas"]["Page_UniverseRead_"];
type ActivityResponse = components["schemas"]["ActivityResponse"];
type ReadinessResponse = components["schemas"]["ReadinessResponse"];
type MeResponse = components["schemas"]["MeResponse"];

export function getMe(): Promise<MeResponse> {
  return apiRequest(getApiClient().GET("/api/v1/me"));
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
