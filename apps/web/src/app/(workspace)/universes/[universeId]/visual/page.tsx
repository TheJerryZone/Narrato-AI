import { Forge } from "@/components/visual/forge";
import { storyWorld } from "@/lib/api/stories";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
export default async function Shelf({
  params,
}: {
  params: Promise<{ universeId: string }>;
}) {
  const { universeId } = await params;
  const world = await storyWorld(universeId);
  const api = getApiClient(),
    options = { params: { path: { universe_id: universeId } } };
  const [projects, stories] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}/visual", options),
    api.GET("/api/v1/universes/{universe_id}/stories", options),
  ]);
  return (
    <Forge
      world={world}
      initial={unwrapApiResponse(projects)}
      stories={unwrapApiResponse(stories)}
    />
  );
}
