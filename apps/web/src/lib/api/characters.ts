import "server-only";

import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";

export async function getCast(universeId: string) {
  const api = getApiClient();
  const params = { path: { universe_id: universeId } };
  const [universe, cast, suggestions, ai] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}", { params }),
    api.GET("/api/v1/universes/{universe_id}/characters", { params }),
    api.GET("/api/v1/universes/{universe_id}/ai/suggestions", {
      params: { ...params, query: { status: "pending" } },
    }),
    api.GET("/api/v1/ai/status"),
  ]);
  return {
    universe: unwrapApiResponse(universe),
    cast: unwrapApiResponse(cast),
    suggestions: unwrapApiResponse(suggestions),
    ai: unwrapApiResponse(ai),
  };
}

export async function getWorldEntities(universeId: string) {
  return unwrapApiResponse(
    await getApiClient().GET("/api/v1/universes/{universe_id}/entities", {
      params: { path: { universe_id: universeId }, query: { limit: 200 } },
    }),
  ).items;
}

export async function getScenes(universeId: string) {
  return unwrapApiResponse(
    await getApiClient().GET("/api/v1/universes/{universe_id}/interactions", {
      params: { path: { universe_id: universeId } },
    }),
  );
}

export async function getDossier(universeId: string, characterId: string) {
  return unwrapApiResponse(
    await getApiClient().GET(
      "/api/v1/universes/{universe_id}/characters/{character_id}",
      { params: { path: { universe_id: universeId, character_id: characterId } } },
    ),
  );
}
