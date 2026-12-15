import { ArrowUpRight, Compass } from "lucide-react";
import Link from "next/link";
import { navigationItems } from "@/config/navigation";
import { Badge } from "@/components/ui/badge";
import { Surface } from "@/components/ui/surface";

export function ModuleInDevelopment({ moduleId }: { moduleId: string }) {
  const moduleItem = navigationItems.find((item) => item.id === moduleId);

  if (!moduleItem || moduleItem.status !== "in_development") {
    throw new Error(`Unknown in-development module: ${moduleId}`);
  }

  const Icon = moduleItem.icon;

  return (
    <div className="page-shell">
      <div className="mb-8 flex items-center gap-3">
        <div className="grid size-11 place-items-center rounded-xl border border-violet-400/15 bg-violet-500/10 text-violet-400">
          <Icon size={19} aria-hidden="true" />
        </div>
        <div>
          <p className="text-xs font-medium text-silver-400">{moduleItem.group}</p>
          <h1 className="mt-1 text-xl font-semibold text-silver-50">
            {moduleItem.label}
          </h1>
        </div>
      </div>
      <Surface className="max-w-3xl p-6 sm:p-8">
        <Badge variant="violet">In development</Badge>
        <h2 className="mt-5 text-2xl font-semibold text-silver-50">
          This module is not available yet
        </h2>
        <p className="mt-3 max-w-2xl text-sm leading-6 text-silver-400">
          {moduleItem.summary} Narrato will not create or save module content until
          this workflow is available.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2">
          {moduleItem.plannedCapabilities?.map((capability) => (
            <div
              className="flex items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-3 text-sm text-silver-300"
              key={capability}
            >
              <Compass size={15} className="text-violet-400" aria-hidden="true" />
              {capability}
            </div>
          ))}
        </div>
        <Link
          href="/universes"
          className="mt-8 inline-flex items-center gap-2 text-sm font-medium text-electric-300 hover:text-electric-300/80"
        >
          View your universes
          <ArrowUpRight size={15} aria-hidden="true" />
        </Link>
      </Surface>
    </div>
  );
}
