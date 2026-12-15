import { ArrowLeft, ArrowRight, Plus } from "lucide-react";
import Link from "next/link";
import { UniverseCard } from "@/components/dashboard/universe-card";
import { EmptyState } from "@/components/ui/empty-state";
import { Button } from "@/components/ui/button";
import { getUniverses } from "@/lib/api/data";
import { getWorkspaceContext, hasPermission } from "@/lib/workspace-context";

const PAGE_SIZE = 20;

export default async function UniversesPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;
  const canCreate = hasPermission(context, "universes.create");
  const query = await searchParams;
  const requestedPage = Number(query.page ?? "1");
  const page =
    Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  const universes = await getUniverses(
    context.workspace.id,
    PAGE_SIZE,
    (page - 1) * PAGE_SIZE,
  );
  const hasPrevious = page > 1;
  const hasNext = universes.offset + universes.items.length < universes.total;

  return (
    <div className="page-shell">
      <div className="mb-8 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <p className="font-mono text-[10px] tracking-[0.34em] text-[color:var(--env)] uppercase">
            The Archive · {context.workspace.name}
          </p>
          <h1 className="display-heading mt-3 text-5xl text-silver-50">
            My Universes
          </h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-silver-400">
            A home for the worlds, stories, and creative decisions your team stewards.
          </p>
        </div>
        {canCreate && (
          <Button href="/universes/new">
            <Plus size={16} aria-hidden="true" />
            Create universe
          </Button>
        )}
      </div>

      {universes.items.length ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {universes.items.map((universe) => (
              <UniverseCard key={universe.id} universe={universe} />
            ))}
          </div>
          {(hasPrevious || hasNext) && (
            <nav
              className="mt-8 flex items-center justify-between border-t border-white/[0.06] pt-5"
              aria-label="Universe pages"
            >
              {hasPrevious ? (
                <Link
                  className="inline-flex items-center gap-2 text-sm text-silver-300 hover:text-silver-50"
                  href={`/universes?page=${page - 1}`}
                >
                  <ArrowLeft size={15} aria-hidden="true" />
                  Previous
                </Link>
              ) : (
                <span />
              )}
              <p className="text-xs text-silver-500">
                Showing {universes.offset + 1}–
                {universes.offset + universes.items.length} of {universes.total}
              </p>
              {hasNext ? (
                <Link
                  className="inline-flex items-center gap-2 text-sm text-silver-300 hover:text-silver-50"
                  href={`/universes?page=${page + 1}`}
                >
                  Next
                  <ArrowRight size={15} aria-hidden="true" />
                </Link>
              ) : (
                <span />
              )}
            </nav>
          )}
        </>
      ) : (
        <div className="surface rounded-[14px] px-6 py-16">
          <EmptyState
            title="No universes yet"
            description={
              canCreate
                ? "Create your first universe to start documenting a world and its creative foundations."
                : "No universes have been created in this workspace yet. Ask an owner or administrator to create one."
            }
            href={canCreate ? "/universes/new" : undefined}
            actionLabel={canCreate ? "Create a universe" : undefined}
          />
        </div>
      )}
    </div>
  );
}
