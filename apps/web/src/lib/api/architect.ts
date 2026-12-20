import "server-only";

import type { components } from "@narrato/contracts";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";

export type UniverseDetail = components["schemas"]["UniverseDetail"];
export type EntityRead = components["schemas"]["EntityRead"];
export type RelationshipRead = components["schemas"]["RelationshipRead"];
export type RelationshipTypeRead = components["schemas"]["RelationshipTypeRead"];
export type TimelineResponse = components["schemas"]["TimelineResponse"];
export type GraphResponse = components["schemas"]["GraphResponse"];
export type InsightsResponse = components["schemas"]["InsightsResponse"];
export type AtlasMapRead = components["schemas"]["AtlasMapRead"];
export type AtlasMapDetail = components["schemas"]["AtlasMapDetail"];
export type AssetRead = components["schemas"]["AssetRead"];
export type SuggestionRead = components["schemas"]["SuggestionRead"];
export type AIStatusResponse = components["schemas"]["AIStatusResponse"];

export interface ArchitectBootstrap {
  detail: UniverseDetail;
  entities: EntityRead[];
  relationships: RelationshipRead[];
  relationshipTypes: RelationshipTypeRead[];
  timeline: TimelineResponse;
  graph: GraphResponse;
  insights: InsightsResponse;
  maps: AtlasMapRead[];
  initialMap: AtlasMapDetail | null;
  assets: AssetRead[];
  suggestions: SuggestionRead[];
  aiStatus: AIStatusResponse;
}

export async function getArchitectBootstrap(
  universeId: string,
): Promise<ArchitectBootstrap> {
  const api = getApiClient();
  const [
    detailRes,
    entitiesRes,
    relsRes,
    relTypesRes,
    timelineRes,
    graphRes,
    insightsRes,
    mapsRes,
    assetsRes,
    sugsRes,
    aiStatusRes,
  ] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}", {
      params: { path: { universe_id: universeId } },
    }),
    api.GET("/api/v1/universes/{universe_id}/entities", {
      params: { path: { universe_id: universeId }, query: { limit: 200 } },
    }),
    api.GET("/api/v1/universes/{universe_id}/relationships", {
      params: { path: { universe_id: universeId }, query: { limit: 200 } },
    }),
    api.GET("/api/v1/relationship-types"),
    api.GET("/api/v1/universes/{universe_id}/timeline", {
      params: { path: { universe_id: universeId } },
    }),
    api.GET("/api/v1/universes/{universe_id}/graph", {
      params: { path: { universe_id: universeId } },
    }),
    api.GET("/api/v1/universes/{universe_id}/insights", {
      params: { path: { universe_id: universeId } },
    }),
    api.GET("/api/v1/universes/{universe_id}/atlas/maps", {
      params: { path: { universe_id: universeId } },
    }),
    api.GET("/api/v1/universes/{universe_id}/assets", {
      params: { path: { universe_id: universeId } },
    }),
    api.GET("/api/v1/universes/{universe_id}/ai/suggestions", {
      params: { path: { universe_id: universeId }, query: { status: "pending" } },
    }),
    api.GET("/api/v1/ai/status"),
  ]);

  const detail = unwrapApiResponse(detailRes);
  const entities = unwrapApiResponse(entitiesRes).items;
  const relationships = unwrapApiResponse(relsRes).items;
  const relationshipTypes = unwrapApiResponse(relTypesRes);
  const timeline = unwrapApiResponse(timelineRes);
  const graph = unwrapApiResponse(graphRes);
  const insights = unwrapApiResponse(insightsRes);
  const maps = unwrapApiResponse(mapsRes);
  const assets = unwrapApiResponse(assetsRes);
  const suggestions = unwrapApiResponse(sugsRes);
  const aiStatus = unwrapApiResponse(aiStatusRes);

  let initialMap: AtlasMapDetail | null = null;
  if (maps.length > 0) {
    const mapRes = await api.GET(
      "/api/v1/universes/{universe_id}/atlas/maps/{map_id}",
      {
        params: { path: { universe_id: universeId, map_id: maps[0].id } },
      },
    );
    initialMap = unwrapApiResponse(mapRes);
  }

  return {
    detail,
    entities,
    relationships,
    relationshipTypes,
    timeline,
    graph,
    insights,
    maps,
    initialMap,
    assets,
    suggestions,
    aiStatus,
  };
}
