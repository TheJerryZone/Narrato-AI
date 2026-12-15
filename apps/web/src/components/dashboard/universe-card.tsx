import { ArrowUpRight, Clock3, Languages } from "lucide-react";
import Link from "next/link";
import type { UniverseRead } from "@narrato/contracts";
import { Badge } from "@/components/ui/badge";
import {
  GENRE_LABELS,
  languageLabel,
  UNIVERSE_STATUS_LABELS,
  UNIVERSE_TYPE_OPTIONS,
} from "@/lib/universe-options";
import { formatRelativeTime } from "@/lib/format";

export function UniverseCard({ universe }: { universe: UniverseRead }) {
  return (
    <Link
      href={`/universes/${universe.id}`}
      className="group block rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 transition hover:border-electric-300/20 hover:bg-white/[0.04]"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate text-sm font-semibold text-silver-50">
            {universe.name}
          </h3>
          <p className="mt-1 truncate text-xs text-silver-400">
            {GENRE_LABELS[universe.genre]} ·{" "}
            {UNIVERSE_TYPE_OPTIONS[universe.universe_type].label}
          </p>
        </div>
        <ArrowUpRight
          size={15}
          className="mt-0.5 shrink-0 text-silver-500 transition group-hover:text-electric-300"
          aria-hidden="true"
        />
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 text-[11px] text-silver-400">
        <span className="inline-flex items-center gap-1.5">
          <Languages size={13} aria-hidden="true" />
          {languageLabel(universe.primary_language)}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <Clock3 size={13} aria-hidden="true" />
          {formatRelativeTime(universe.created_at)}
        </span>
      </div>
      <div className="mt-4">
        <Badge variant={universe.status === "active" ? "success" : "neutral"}>
          {UNIVERSE_STATUS_LABELS[universe.status]}
        </Badge>
      </div>
    </Link>
  );
}
