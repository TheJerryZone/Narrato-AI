import { Shelf } from "@/components/motion/shelf";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { storyWorld } from "@/lib/api/stories";

export default async function MotionShelf({
  params,
}: {
  params: Promise<{ universeId: string }>;
}) {
  const { universeId: universe_id } = await params;
  const world = await storyWorld(universe_id);
  const api = getApiClient(),
    options = { params: { path: { universe_id } } };
  const [reels, stories, productions] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}/motion", options),
    api.GET("/api/v1/universes/{universe_id}/stories", options),
    api.GET("/api/v1/universes/{universe_id}/visual", options),
  ]);
  return (
    <Shelf
      world={world}
      initial={unwrapApiResponse(reels)}
      stories={unwrapApiResponse(stories)}
      productions={unwrapApiResponse(productions)}
    />
  );
}
