import { notFound } from "next/navigation";
import { SoundStudio } from "@/components/sound/studio";
import type { Studio } from "@/components/sound/mix";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { storyWorld } from "@/lib/api/stories";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export default async function SoundProject({
  params,
}: {
  params: Promise<{ universeId: string; projectId: string }>;
}) {
  const { universeId: universe_id, projectId: pid } = await params;
  const world = await storyWorld(universe_id);
  const context = await getWorkspaceContext();
  if (context.status !== "ready") notFound();
  const api = getApiClient(),
    options = { params: { path: { universe_id } } };
  const found = await api.GET("/api/v1/universes/{universe_id}/sound/{pid}", {
    params: { path: { universe_id, pid } },
  });
  if (found.response.status === 404) notFound();
  const initial = unwrapApiResponse(found);
  const { story_id, source_id } = initial.project;
  const [assets, effects, reels, story] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}/assets", options),
    api.GET("/api/v1/universes/{universe_id}/sound/effects", options),
    api.GET("/api/v1/universes/{universe_id}/motion", options),
    story_id && source_id
      ? api.GET(
          "/api/v1/universes/{universe_id}/stories/{story_id}/versions/{version_id}",
          { params: { path: { universe_id, story_id, version_id: source_id } } },
        )
      : null,
  ]);
  return (
    <SoundStudio
      key={pid}
      world={world}
      initial={initial as Studio}
      files={unwrapApiResponse(assets)}
      effects={unwrapApiResponse(effects)}
      reels={unwrapApiResponse(reels)}
      script={story ? unwrapApiResponse(story).items : []}
      upload={hasPermission(context, "assets.upload")}
    />
  );
}
