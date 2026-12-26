import "server-only";
import { notFound } from "next/navigation";
import { getApiClient } from "./client";
import { ApiError, unwrapApiResponse } from "./errors";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";
import type { World } from "@/components/stories/book";

export async function storyWorld(universe_id: string): Promise<World> {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") notFound();
  const api = getApiClient(),
    path = { universe_id };
  try {
    const [universe, ai] = await Promise.all([
      api.GET("/api/v1/universes/{universe_id}", { params: { path } }),
      api.GET("/api/v1/ai/status"),
    ]);
    const u = unwrapApiResponse(universe);
    if (u.workspace_id !== context.workspace.id) notFound();
    const entities: World["entities"] = [],
      relations: World["relations"] = [];
    for (let offset = 0; ; offset += 200) {
      const page = unwrapApiResponse(
        await api.GET("/api/v1/universes/{universe_id}/entities", {
          params: { path, query: { offset, limit: 200 } },
        }),
      );
      entities.push(
        ...page.items.map(
          ({ id, name, entity_type, sort_key, display_date }) => ({
            id,
            name,
            entity_type,
            sort_key,
            display_date,
          }),
        ),
      );
      if (!page.items.length || entities.length >= page.total) break;
    }
    for (let offset = 0; ; offset += 200) {
      const page = unwrapApiResponse(
        await api.GET("/api/v1/universes/{universe_id}/relationships", {
          params: { path, query: { offset, limit: 200 } },
        }),
      );
      relations.push(
        ...page.items.map((r) => ({
          id: r.id,
          name: `${r.source.name} / ${r.target.name} · ${r.label || r.relationship_type}`,
        })),
      );
      if (!page.items.length || relations.length >= page.total) break;
    }
    return {
      id: u.id,
      name: u.name,
      calendar: u.settings?.calendar_name || "Standard reckoning",
      entities,
      relations,
      ai: unwrapApiResponse(ai).available,
      can: {
        edit: hasPermission(context, "content.edit"),
        create: hasPermission(context, "content.create"),
        review: hasPermission(context, "content.review"),
        approve: hasPermission(context, "content.approve"),
      },
    };
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}
