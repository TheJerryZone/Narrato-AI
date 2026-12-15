"use client";

import { ArrowUpRight, Plus } from "lucide-react";
import Link from "next/link";
import { motion } from "motion/react";
import type { UniverseRead } from "@narrato/contracts";
import { UniverseArt } from "@/components/universes/universe-art";
import { GENRE_LABELS, UNIVERSE_TYPE_OPTIONS, languageLabel } from "@/lib/universe-options";

export function UniverseObservatory({
  universes,
  total,
  canCreate,
}: {
  universes: UniverseRead[];
  total: number;
  canCreate: boolean;
}) {
  return (
    <section aria-labelledby="observatory-title" className="relative">
      <div className="flex items-end justify-between gap-4">
        <div>
          <p className="font-mono text-[10px] tracking-[0.34em] text-electric-300 uppercase">Universe Observatory</p>
          <h2 id="observatory-title" className="display-heading mt-2 text-3xl text-silver-50 sm:text-4xl">
            {total === 1 ? "1 universe in orbit" : `${total} universes in orbit`}
          </h2>
        </div>
        <div className="flex items-center gap-2">
          {total > universes.length && (
            <Link href="/universes" className="hidden rounded-full border border-white/10 px-4 py-2 text-xs text-silver-200 transition hover:border-white/30 sm:inline-flex">
              View all
            </Link>
          )}
          {canCreate && (
            <Link href="/universes/new" className="inline-flex items-center gap-2 rounded-full bg-silver-50 px-4 py-2 text-xs font-semibold text-ink-950 transition hover:bg-white">
              <Plus size={14} aria-hidden="true" />
              New universe
            </Link>
          )}
        </div>
      </div>
      <ul className="observatory-track mt-6 flex snap-x snap-mandatory gap-4 overflow-x-auto pb-4 [perspective:1600px] [scrollbar-width:thin]">
        {universes.map((universe, index) => (
          <motion.li
            key={universe.id}
            className="w-[78vw] shrink-0 snap-start sm:w-[340px]"
            initial={{ opacity: 0, y: 30, rotateY: -12 }}
            animate={{ opacity: 1, y: 0, rotateY: 0 }}
            transition={{ delay: 0.08 * index, duration: 0.7, ease: [0.2, 0.7, 0.2, 1] }}
          >
            <Link
              href={`/universes/${universe.id}`}
              className="universe-portal group relative block h-[420px] overflow-hidden rounded-[28px] border border-white/[0.08] bg-ink-900"
            >
              <motion.div layoutId={`universe-art-${universe.id}`} className="absolute inset-0">
                <UniverseArt
                  seed={universe.id}
                  genre={universe.genre}
                  className="size-full scale-105 transition-transform duration-[1200ms] ease-out group-hover:scale-110"
                />
              </motion.div>
              <div aria-hidden="true" className="absolute inset-0 bg-gradient-to-t from-ink-950 via-ink-950/40 to-transparent" />
              <div className="absolute inset-x-0 top-0 flex items-center justify-between p-5">
                <span className="rounded-full border border-white/15 bg-ink-950/40 px-3 py-1 font-mono text-[9px] tracking-[0.2em] text-silver-200 uppercase backdrop-blur">
                  {GENRE_LABELS[universe.genre]}
                </span>
                <span className="grid size-9 place-items-center rounded-full border border-white/15 bg-ink-950/40 text-silver-200 opacity-0 backdrop-blur transition group-hover:opacity-100 group-focus-visible:opacity-100">
                  <ArrowUpRight size={15} aria-hidden="true" />
                </span>
              </div>
              <div className="absolute inset-x-0 bottom-0 p-6">
                <p className="font-mono text-[10px] tracking-[0.2em] text-silver-400 uppercase">
                  {UNIVERSE_TYPE_OPTIONS[universe.universe_type].label} · {languageLabel(universe.primary_language)}
                </p>
                <h3 className="display-heading mt-2 text-[34px] leading-none text-silver-50">{universe.name}</h3>
                <div className="grid grid-rows-[0fr] transition-[grid-template-rows] duration-500 ease-out group-hover:grid-rows-[1fr] group-focus-visible:grid-rows-[1fr]">
                  <div className="overflow-hidden">
                    <p className="mt-3 line-clamp-3 text-sm leading-6 text-silver-200/80">
                      {universe.description || "No description recorded yet."}
                    </p>
                    <p className="mt-4 text-xs font-medium text-[color:var(--env)]">Enter the archive →</p>
                  </div>
                </div>
              </div>
            </Link>
          </motion.li>
        ))}
      </ul>
    </section>
  );
}
