import { notFound, redirect } from "next/navigation";
import { ChapterReader } from "@/components/reading/chapter-reader";
import { getApiClient } from "@/lib/api/client";
import { unwrapApiResponse } from "@/lib/api/errors";
import { getSessionToken } from "@/lib/auth/session";

export default async function ChapterPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string; chapterId: string }>;
  searchParams: Promise<{ at?: string; version?: string }>;
}) {
  const { slug, chapterId: key } = await params;
  const { at, version } = await searchParams;
  const found = await getApiClient().GET("/api/v1/reading/works/{slug}/chapters/{key}", {
    params: { path: { slug, key }, query: { version } },
  });
  if (found.response.status === 403) redirect(`/read/${slug}`);
  if ([404, 422].includes(found.response.status)) notFound();
  const data = unwrapApiResponse(found);
  const asked = Number(at);
  const saved = data.chapter.progress < 0.98 ? data.chapter.progress : 0;
  return (
    <main>
      <ChapterReader
        key={`${key}-${version}-${at}`}
        slug={slug}
        data={data}
        signedIn={Boolean(await getSessionToken())}
        start={at && asked >= 0 && asked <= 1 ? asked : saved}
        version={version}
      />
    </main>
  );
}
