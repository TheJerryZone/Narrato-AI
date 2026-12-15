import { ArrowRight, Plus } from "lucide-react";
import { GettingStarted } from "@/components/dashboard/getting-started";
import { ActivityTimeline } from "@/components/dashboard/activity-timeline";
import { ModuleOverviewCard } from "@/components/dashboard/module-overview-card";
import { RecentUniverses } from "@/components/dashboard/recent-universes";
import { WorkspaceOverview } from "@/components/dashboard/workspace-overview";
import { Button } from "@/components/ui/button";
import { Surface } from "@/components/ui/surface";
import { getActivity, getUniverses } from "@/lib/api/data";
import { navigationItems } from "@/config/navigation";
import { getWorkspaceContext } from "@/lib/workspace-context";

export default async function HomePage() {
  const context = await getWorkspaceContext();
  if (context.status !== "ready") return null;

  const [universePage, activityResponse] = await Promise.all([
    getUniverses(context.workspace.id, 4),
    getActivity(context.workspace.id, 8),
  ]);
  const firstName = context.user.display_name.split(/\s+/)[0];
  const characters = navigationItems.find((item) => item.id === "characters");
  const storyStudio = navigationItems.find((item) => item.id === "story-studio");

  return (
    <div className="page-shell">
      <div className="grid gap-6 xl:grid-cols-12">
        <Surface className="relative overflow-hidden p-6 sm:p-9 xl:col-span-12">
          <div
            className="pointer-events-none absolute -right-24 -top-28 size-80 rounded-full bg-electric-500/[0.07] blur-3xl"
            aria-hidden="true"
          />
          <div className="relative">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-electric-300">
              {context.workspace.name} · {context.organization.name}
            </p>
            <h1 className="display-heading mt-4 text-4xl text-silver-50 sm:text-5xl">
              Welcome back, {firstName}
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-silver-400 sm:text-base">
              Build and steward your story universes from a single command center.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Button href="/universes/new">
                <Plus size={16} aria-hidden="true" />
                Create universe
              </Button>
              <Button href="/universes" variant="secondary">
                View universes
                <ArrowRight size={15} aria-hidden="true" />
              </Button>
            </div>
          </div>
        </Surface>

        <section className="xl:col-span-8" aria-label="Recent universes">
          <RecentUniverses universes={universePage.items} />
        </section>
        <section className="xl:col-span-4" aria-label="Getting started">
          <GettingStarted universeTotal={universePage.total} />
        </section>

        <section className="xl:col-span-8" aria-label="Recent activity">
          <ActivityTimeline items={activityResponse.items} />
        </section>
        <section className="xl:col-span-4" aria-label="Workspace activity">
          <WorkspaceOverview
            context={context}
            universeTotal={universePage.total}
            latestActivity={activityResponse.items[0]}
          />
        </section>

        {characters && storyStudio && (
          <>
            <section className="xl:col-span-6" aria-label="Character activity">
              <ModuleOverviewCard module={characters} />
            </section>
            <section className="xl:col-span-6" aria-label="Story production">
              <ModuleOverviewCard module={storyStudio} />
            </section>
          </>
        )}
      </div>
    </div>
  );
}
