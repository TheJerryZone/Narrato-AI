import { notFound } from "next/navigation";
import { Builder } from "@/components/publishing/builder";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { storyWorld } from "@/lib/api/stories";
import { getWorkspaceContext } from "@/lib/workspace-context";

export const metadata = { title: "Publication" };

export default async function PublicationPage({
  params,
}: {
  params: Promise<{ universeId: string; pubId: string }>;
}) {
  const { universeId: universe_id, pubId: pid } = await params;
  const world = await storyWorld(universe_id);
  const c = await getWorkspaceContext();
  if (c.status !== "ready") notFound();
  const api = getApiClient(),
    options = { params: { path: { universe_id } } };
  const found = await api.GET("/api/v1/universes/{universe_id}/publications/{pid}", {
    params: { path: { universe_id, pid } },
  });
  if (found.response.status === 404) notFound();
  const [stories, visuals, reels, sounds, assets, studio] = await Promise.all([
    api.GET("/api/v1/universes/{universe_id}/stories", options),
    api.GET("/api/v1/universes/{universe_id}/visual", options),
    api.GET("/api/v1/universes/{universe_id}/motion", options),
    api.GET("/api/v1/universes/{universe_id}/sound", options),
    api.GET("/api/v1/universes/{universe_id}/assets", options),
    api.GET("/api/v1/organizations/{organization_id}/publishing", {
      params: { path: { organization_id: c.organization.id } },
    }),
  ]);
  return (
    <Builder
      key={pid}
      world={world}
      pub={unwrapApiResponse(found)}
      sources={{
        stories: unwrapApiResponse(stories),
        visuals: unwrapApiResponse(visuals).filter((x) => !x.archived_at),
        reels: unwrapApiResponse(reels).filter((x) => !x.archived_at),
        sounds: unwrapApiResponse(sounds).filter((x) => !x.archived_at),
      }}
      assets={unwrapApiResponse(assets)}
      profile={Boolean(unwrapApiResponse(studio).profile)}
    />
  );
}
