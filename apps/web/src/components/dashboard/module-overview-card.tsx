import { ArrowUpRight } from "lucide-react";
import Link from "next/link";
import type { NavigationItem } from "@/config/navigation";
import { Badge } from "@/components/ui/badge";
import { Surface } from "@/components/ui/surface";

export function ModuleOverviewCard({ module }: { module: NavigationItem }) {
  const Icon = module.icon;

  return (
    <Surface
      className="h-full"
      title={
        <span className="flex items-center gap-2.5">
          <Icon size={15} className="text-violet-400" aria-hidden="true" />
          {module.label}
        </span>
      }
      action={<Badge variant="violet">In development</Badge>}
    >
      <p className="text-sm leading-6 text-silver-400">
        {module.label} activity will appear here when the module launches.
      </p>
      <Link
        href={module.href}
        className="mt-5 inline-flex items-center gap-1.5 text-xs font-medium text-electric-300 hover:text-electric-300/80"
      >
        View module
        <ArrowUpRight size={14} aria-hidden="true" />
      </Link>
    </Surface>
  );
}
