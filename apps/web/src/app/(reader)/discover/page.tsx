import Link from "next/link";
import { KINDS } from "@/components/reading/client";
import { CreatorLink, Shelf } from "@/components/reading/works";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";

export const metadata = { title: "Discover" };

export default async function Discover({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; genre?: string; kind?: string }>;
}) {
  const { q = "", genre = "", kind = "" } = await searchParams;
  const api = getApiClient();
  const chosen = Object.keys(KINDS).find((k) => k === kind) as keyof typeof KINDS | undefined;
  const searching = Boolean(q || genre || chosen);
  const found = unwrapApiResponse(await api.GET("/api/v1/reading/discover"));
  const results = searching
    ? unwrapApiResponse(
        await api.GET("/api/v1/reading/search", {
          params: { query: { q, genre, kind: chosen } },
        }),
      )
    : [];
  return (
    <main className="rd-body">
      <h1>Discover</h1>
      <form className="rd-search" role="search">
        <input name="q" defaultValue={q} aria-label="Search" placeholder="Title, author or tag" />
        <select name="kind" defaultValue={chosen ?? ""} aria-label="Format">
          <option value="">Every format</option>
          {Object.entries(KINDS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        {genre && <input type="hidden" name="genre" value={genre} />}
        <button>Search</button>
      </form>
      {searching ? (
        <>
          <Link href="/discover">← Everything</Link>
          {results.length ? (
            <Shelf title={genre || "Results"} works={results} />
          ) : (
            <p>Nothing matches that search.</p>
          )}
        </>
      ) : (
        <>
          <Shelf title="Recommended for you" works={found.recommended} />
          <Shelf title="Most read this week" works={found.trending} />
          <Shelf title="Creators’ picks" works={found.featured} />
          <Shelf title="Recently published" works={found.recent} />
          {!found.recent.length && <p>Nothing has been published yet.</p>}
          {found.genres.length > 0 && (
            <section>
              <h2>Genres</h2>
              <div className="rd-tags">
                {found.genres.map((g) => (
                  <Link key={g.name} href={`/discover?genre=${encodeURIComponent(g.name)}`}>
                    {g.name} · {g.works}
                  </Link>
                ))}
              </div>
            </section>
          )}
          {found.creators.length > 0 && (
            <section>
              <h2>Creators</h2>
              <div className="rd-people">
                {found.creators.map((c) => (
                  <CreatorLink key={c.handle} creator={c} />
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </main>
  );
}
