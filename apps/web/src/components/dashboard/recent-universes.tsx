import { ArrowRight } from "lucide-react";
import Link from "next/link";
import type { UniverseRead } from "@narrato/contracts";
import { EmptyState } from "@/components/ui/empty-state";
import { Surface } from "@/components/ui/surface";
import { UniverseCard } from "@/components/dashboard/universe-card";

export function RecentUniverses({
  universes,
}: {
  universes: UniverseRead[];
}) {
  return (
    <Surface
      title="Recent universes"
      action={
        <Link
          href="/universes"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-electric-300 hover:text-electric-300/80"
        >
          View all
          <ArrowRight size={14} aria-hidden="true" />
        </Link>
      }
      className="h-full"
    >
      {universes.length ? (
        <div className="grid gap-3 sm:grid-cols-2">
          {universes.map((universe) => (
            <UniverseCard key={universe.id} universe={universe} />
          ))}
        </div>
      ) : (
        <EmptyState
          title="No universes yet"
          description="Create a universe to begin documenting its world, stories, and creative decisions."
          href="/universes/new"
          actionLabel="Create your first universe"
        />
      )}
    </Surface>
  );
}
