import { notFound } from "next/navigation";
import { MotionStudio } from "@/components/motion/studio";
import type { Book } from "@/components/motion/desk";
import type { Studio } from "@/components/motion/reel";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { storyWorld } from "@/lib/api/stories";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export default async function Motion({
  params,
}: {
  params: Promise<{ universeId: string; projectId: string }>;
}) {
  const { universeId: universe_id, projectId: pid } = await params;
  const world = await storyWorld(universe_id);
  const context = await getWorkspaceContext();
  if (context.status !== "ready") notFound();
  const api = getApiClient(),
    path = { universe_id };
  const found = await api.GET("/api/v1/universes/{universe_id}/motion/{pid}", {
    params: { path: { universe_id, pid } },
  });
  if (found.response.status === 404) notFound();
  const initial = unwrapApiResponse(found);
  const { story_id, source_id, visual_project_id } = initial.project;
  const [assets, tools, story, visual] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}/assets", { params: { path } }),
    api.GET("/api/v1/universes/{universe_id}/motion/tools", { params: { path } }),
    story_id && source_id
      ? api.GET(
          "/api/v1/universes/{universe_id}/stories/{story_id}/versions/{version_id}",
          { params: { path: { universe_id, story_id, version_id: source_id } } },
        )
      : null,
    visual_project_id
      ? api.GET("/api/v1/universes/{universe_id}/visual/{pid}", {
          params: { path: { universe_id, pid: visual_project_id } },
        })
      : null,
  ]);
  const board = visual?.data?.board;
  const book: Book = {
    script: story ? unwrapApiResponse(story).items : [],
    panels: (board?.panels ?? []).map((p) => ({
      id: p.id!,
      title: p.title,
      description: p.description ?? "",
      dialogue: p.dialogue ?? "",
      asset_id: p.asset_id ?? null,
    })),
    pages: (board?.pages ?? []).map((p, i) => ({
      id: p.id!,
      title: p.title || `Page ${i + 1}`,
      panels: (p.layers ?? []).flatMap((l) => l.panel_id ?? []),
    })),
  };
  return (
    <MotionStudio
      key={pid}
      world={world}
      initial={initial as Studio}
      files={unwrapApiResponse(assets)}
      tools={unwrapApiResponse(tools)}
      upload={hasPermission(context, "assets.upload")}
      book={book}
    />
  );
}
