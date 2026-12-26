import { Shelf } from "@/components/stories/forge";
import { storyWorld } from "@/lib/api/stories";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
export default async function Stories({
  params,
}: {
  params: Promise<{ universeId: string }>;
}) {
  const { universeId } = await params;
  const world = await storyWorld(universeId);
  const stories = unwrapApiResponse(
    await getApiClient().GET("/api/v1/universes/{universe_id}/stories", {
      params: { path: { universe_id: universeId } },
    }),
  );
  return <Shelf world={world} stories={stories} />;
}
