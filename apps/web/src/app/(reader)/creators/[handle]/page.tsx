import { notFound } from "next/navigation";
import { CreatorLink, Shelf } from "@/components/reading/works";
import { FollowButton } from "@/components/reading/work-actions";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { getSessionToken } from "@/lib/auth/session";

export default async function CreatorPage({ params }: { params: Promise<{ handle: string }> }) {
  const { handle } = await params;
  const found = await getApiClient().GET("/api/v1/reading/creators/{handle}", {
    params: { path: { handle } },
  });
  if (found.response.status === 404) notFound();
  const page = unwrapApiResponse(found);
  return (
    <main className="rd-body">
      <CreatorLink creator={page.creator} />
      <h1>{page.creator.name}</h1>
      {page.bio && <p>{page.bio}</p>}
      <div className="rd-tools">
        <FollowButton
          handle={handle}
          following={page.following}
          signedIn={Boolean(await getSessionToken())}
          back={`/creators/${handle}`}
        />
        <span>
          {page.followers} {page.followers === 1 ? "follower" : "followers"}
        </span>
        <span className="rd-tags">
          {page.links.map((l) => (
            <a key={l.url} href={l.url} target="_blank" rel="noopener noreferrer nofollow">
              {l.label}
            </a>
          ))}
        </span>
      </div>
      {page.series.map((s) => (
        <Shelf key={s.title} title={s.title} works={s.works} />
      ))}
      <Shelf title="Published works" works={page.works} />
      {!page.works.length && <p>Nothing published yet.</p>}
    </main>
  );
}
