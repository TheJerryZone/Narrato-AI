import { ArrowUpRight } from "lucide-react";
import Link from "next/link";
import type { UniverseRead } from "@narrato/contracts";
import { UniverseArt } from "@/components/universes/universe-art";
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
      className="universe-portal group relative block overflow-hidden rounded-3xl border border-white/[0.07] bg-ink-900"
    >
      <div className="relative h-40 overflow-hidden">
        <UniverseArt
          seed={universe.id}
          genre={universe.genre}
          className="size-full transition-transform duration-[1200ms] ease-out group-hover:scale-110"
        />
        <div aria-hidden="true" className="absolute inset-0 bg-gradient-to-t from-ink-900 to-transparent" />
        <ArrowUpRight
          size={16}
          className="absolute top-4 right-4 text-silver-200 opacity-0 transition group-hover:opacity-100"
          aria-hidden="true"
        />
      </div>
      <div className="p-5 pt-1">
        <p className="font-mono text-[9px] tracking-[0.2em] text-silver-500 uppercase">
          {GENRE_LABELS[universe.genre]} · {UNIVERSE_TYPE_OPTIONS[universe.universe_type].label}
        </p>
        <h3 className="display-heading mt-2 truncate text-2xl text-silver-50">{universe.name}</h3>
        <div className="mt-4 flex items-center justify-between text-[11px] text-silver-400">
          <span>
            {languageLabel(universe.primary_language)} · {formatRelativeTime(universe.created_at)}
          </span>
          <span className="rounded-full border border-white/10 px-2 py-0.5 text-silver-200">
            {UNIVERSE_STATUS_LABELS[universe.status]}
          </span>
        </div>
      </div>
    </Link>
  );
}
