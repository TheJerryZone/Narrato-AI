import { ArrowLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { CastGallery } from "@/components/characters/cast-gallery";
import { getCast } from "@/lib/api/characters";
import { ApiError } from "@/lib/api/errors";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

export const metadata: Metadata = { title: "Cast" };

export default async function CastPage({ params }: { params: Promise<{ universeId: string }> }) {
  const [{ universeId }, context] = await Promise.all([params, getWorkspaceContext()]);
  if (context.status !== "ready") return null;
  let data;
  try {
    data = await getCast(universeId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  return (
    <div className="page-shell">
      <Link href={`/universes/${universeId}`} className="inline-flex min-h-9 items-center gap-2 text-sm text-silver-400 hover:text-silver-50">
        <ArrowLeft size={14} aria-hidden="true" />
        {data.universe.name}
      </Link>
      <h1 className="display-heading mt-4 mb-8 text-6xl text-silver-50 sm:text-7xl">The cast</h1>
      <CastGallery
        universeId={universeId}
        cast={data.cast}
        suggestions={data.suggestions}
        ai={data.ai}
        canCreate={hasPermission(context, "content.create")}
        canApprove={hasPermission(context, "content.approve")}
      />
    </div>
  );
}
