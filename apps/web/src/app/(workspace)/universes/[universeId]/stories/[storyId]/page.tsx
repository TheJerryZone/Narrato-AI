import { notFound } from "next/navigation";
import { Studio } from "@/components/stories/studio";
import { storyWorld } from "@/lib/api/stories";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
export default async function Story({
  params,
}: {
  params: Promise<{ universeId: string; storyId: string }>;
}) {
  const { universeId, storyId } = await params;
  const world = await storyWorld(universeId);
  const res = await getApiClient().GET(
    "/api/v1/universes/{universe_id}/stories/{story_id}",
    { params: { path: { universe_id: universeId, story_id: storyId } } },
  );
  if (res.response.status === 404) notFound();
  return (
    <Studio
      key={storyId}
      world={world}
      initial={unwrapApiResponse(res)}
      storyId={storyId}
    />
  );
}
