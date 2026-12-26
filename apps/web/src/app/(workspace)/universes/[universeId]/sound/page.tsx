import { SoundShelf } from "@/components/sound/shelf";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { storyWorld } from "@/lib/api/stories";

export default async function Sound({
  params,
}: {
  params: Promise<{ universeId: string }>;
}) {
  const { universeId: universe_id } = await params;
  const world = await storyWorld(universe_id);
  const api = getApiClient(),
    options = { params: { path: { universe_id } } };
  const [projects, stories] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}/sound", options),
    api.GET("/api/v1/universes/{universe_id}/stories", options),
  ]);
  return (
    <SoundShelf
      world={world}
      initial={unwrapApiResponse(projects)}
      stories={unwrapApiResponse(stories)}
    />
  );
}
