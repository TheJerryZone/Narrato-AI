import { notFound } from "next/navigation";
import { Production } from "@/components/visual/production";
import { storyWorld } from "@/lib/api/stories";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";
export default async function Visual({
  params,
}: {
  params: Promise<{ universeId: string; projectId: string }>;
}) {
  const { universeId: universe_id, projectId: pid } = await params;
  const world = await storyWorld(universe_id);
  const c = await getWorkspaceContext();
  if (c.status !== "ready") notFound();
  const api = getApiClient();
  const res = await api.GET("/api/v1/universes/{universe_id}/visual/{pid}", {
    params: { path: { universe_id, pid } },
  });
  if (res.response.status === 404) notFound();
  const initial = unwrapApiResponse(res);
  const { source_id, story_id } = initial.project;
  const script =
    source_id && story_id
      ? unwrapApiResponse(
          await api.GET(
            "/api/v1/universes/{universe_id}/stories/{story_id}/versions/{version_id}",
            {
              params: {
                path: { universe_id, story_id, version_id: source_id },
              },
            },
          ),
        ).items
      : [];
  const assets = unwrapApiResponse(
    await api.GET("/api/v1/universes/{universe_id}/assets", {
      params: { path: { universe_id } },
    }),
  );
  return (
    <Production
      key={pid}
      world={world}
      upload={hasPermission(c, "assets.upload")}
      initial={initial}
      images={assets}
      script={script}
    />
  );
}
