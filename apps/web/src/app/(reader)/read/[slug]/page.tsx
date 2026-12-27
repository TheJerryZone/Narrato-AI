import Link from "next/link";
import { notFound } from "next/navigation";
import { dateText, KINDS, RATINGS } from "@/components/reading/client";
import { Fresh } from "@/components/reading/fresh";
import { CreatorLink, Cover, Shelf } from "@/components/reading/works";
import {
  Comments,
  FollowButton,
  MatureGate,
  WorkActions,
} from "@/components/reading/work-actions";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";

export default async function WorkPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const found = await getApiClient().GET("/api/v1/reading/works/{slug}", {
    params: { path: { slug } },
  });
  if (found.response.status === 404) notFound();
  const page = unwrapApiResponse(found);
  const { work, chapters } = page;
  const parts = [...new Set(chapters.map((c) => c.part))];
  const season = ["motion_comic", "animation"].includes(work.kind) ? "Season" : "Volume";
  const begun = chapters.some((c) => c.progress > 0);
  return (
    <main className="rd-body">
      <Fresh />
      {!page.live && (
        <p className="rd-note">Only your team can see this. It has not been released.</p>
      )}
      <div className="rd-work">
        <div>{page.gated ? null : <Cover work={work} size={480} />}</div>
        <div>
          <small>
            {[KINDS[work.kind], work.genre, work.language, RATINGS[work.age_rating]]
              .filter(Boolean)
              .join(" · ")}
          </small>
          <h1>{work.title}</h1>
          <p>By {work.author}</p>
          {page.gated ? (
            <MatureGate slug={slug} signedIn={page.signed_in} />
          ) : (
            <>
              {work.description && <p>{work.description}</p>}
              {page.resume && (
                <p>
                  <Link className="rd-main" style={{ textDecoration: "none", color: "#0b1020" }} href={`/read/${slug}/${page.resume}`}>
                    {begun ? "Continue" : "Start"}
                  </Link>
                </p>
              )}
              <WorkActions slug={slug} page={page} />
              {work.creator && (
                <div className="rd-tools">
                  <CreatorLink creator={work.creator} />
                  <FollowButton
                    handle={work.creator.handle}
                    following={page.following}
                    signedIn={page.signed_in}
                    back={`/read/${slug}`}
                  />
                </div>
              )}
              {work.tags.length > 0 && (
                <p className="rd-tags">
                  {work.tags.map((t) => (
                    <Link key={t} href={`/discover?q=${encodeURIComponent(t)}`}>
                      {t}
                    </Link>
                  ))}
                </p>
              )}
            </>
          )}
        </div>
      </div>
      {!page.gated && (
        <>
          {parts.map((part) => {
            const inside = chapters.filter((c) => c.part === part);
            const name = inside.find((c) => c.part_title)?.part_title;
            return (
              <section key={part ?? 0} className="rd-chapters">
                <h2>
                  {part ? `${season} ${part}${name ? `: ${name}` : ""}` : "Chapters"}
                </h2>
                <ul>
                  {inside.map((c) => (
                    <li key={c.id}>
                      <Link href={`/read/${slug}/${c.id}`}>
                        <strong>
                          {c.number && `${c.number}. `}
                          {c.title}
                        </strong>
                        <small>
                          {[
                            !c.live && "Not released",
                            c.locked && "Paid",
                            c.completed
                              ? "Finished"
                              : c.progress > 0 && `${Math.round(c.progress * 100)}%`,
                            c.released_at && dateText(c.released_at),
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </small>
                      </Link>
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
          {page.series && <Shelf title={`Series: ${page.series.title}`} works={page.series.works} />}
          <Comments slug={slug} open={page.comments_open} signedIn={page.signed_in} />
        </>
      )}
    </main>
  );
}
