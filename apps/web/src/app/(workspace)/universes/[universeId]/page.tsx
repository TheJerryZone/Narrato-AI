import { ArrowLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArchitectWorkspace } from "@/components/architect/architect-workspace";
import { ArchiveHero } from "@/components/universes/archive-hero";
import { getArchitectBootstrap } from "@/lib/api/architect";
import { getUniverse } from "@/lib/api/data";
import { ApiError } from "@/lib/api/errors";
import { getWorkspaceContext } from "@/lib/workspace-context";

export const metadata: Metadata = { title: "Universe Architect" };

export default async function UniverseArchivePage({
  params,
}: {
  params: Promise<{ universeId: string }>;
}) {
  const [{ universeId }, context] = await Promise.all([
    params,
    getWorkspaceContext(),
  ]);
  if (context.status !== "ready") return null;

  let universe;
  let bootstrap;
  try {
    [universe, bootstrap] = await Promise.all([
      getUniverse(context.workspace.id, universeId),
      getArchitectBootstrap(universeId),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }

  return (
    <div className="pb-20">
      <ArchiveHero universe={universe} />
      <div className="page-shell -mt-6 pt-0">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/universes"
            className="relative inline-flex items-center gap-2 text-xs text-silver-400 transition hover:text-silver-50"
          >
            <ArrowLeft size={14} aria-hidden="true" />
            All universes
          </Link>
          {bootstrap.detail.tagline && (
            <p className="text-xs italic text-silver-400">
              {bootstrap.detail.tagline}
            </p>
          )}
        </div>
        <ArchitectWorkspace
          initial={bootstrap}
          permissions={context.organization.permissions}
        />
      </div>
    </div>
  );
}
