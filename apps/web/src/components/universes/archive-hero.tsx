"use client";

import { motion } from "motion/react";
import type { UniverseRead } from "@narrato/contracts";
import { UniverseArt } from "@/components/universes/universe-art";
import { GENRE_LABELS } from "@/lib/universe-options";

export function ArchiveHero({ universe }: { universe: UniverseRead }) {
  return (
    <header className="relative h-[58svh] min-h-[420px] overflow-hidden">
      <motion.div layoutId={`universe-art-${universe.id}`} className="absolute inset-0">
        <UniverseArt seed={universe.id} genre={universe.genre} className="size-full" />
      </motion.div>
      <div aria-hidden="true" className="absolute inset-0 bg-gradient-to-t from-ink-950 via-ink-950/55 to-ink-950/10" />
      <div aria-hidden="true" className="archive-scanlines absolute inset-0" />
      <motion.div
        className="page-shell relative flex h-full flex-col justify-end pb-32"
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.15, duration: 0.7, ease: [0.2, 0.7, 0.2, 1] }}
      >
        <p className="font-mono text-[10px] tracking-[0.34em] text-amber-300 uppercase">
          The Archive · {GENRE_LABELS[universe.genre]}
        </p>
        <h1 className="display-heading mt-4 max-w-4xl text-5xl leading-[0.95] text-silver-50 sm:text-7xl">
          {universe.name}
        </h1>
        <p className="mt-5 max-w-2xl text-sm leading-7 text-silver-200/80 sm:text-base">
          {universe.description || "No description has been recorded for this universe yet."}
        </p>
      </motion.div>
    </header>
  );
}
