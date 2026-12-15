import { ArrowRight } from "lucide-react";
import Link from "next/link";

export function FirstUniverse({ canCreate, studioName }: { canCreate: boolean; studioName: string }) {
  return (
    <section
      aria-labelledby="first-universe-title"
      className="first-universe relative isolate overflow-hidden rounded-[32px] border border-white/[0.08] px-6 py-14 sm:px-12 sm:py-20"
    >
      <div aria-hidden="true" className="first-universe-orbits absolute inset-0 -z-10" />
      <p className="font-mono text-[10px] tracking-[0.34em] text-electric-300 uppercase">Universe Observatory · Offline</p>
      <h2 id="first-universe-title" className="display-heading mt-4 max-w-2xl text-4xl leading-[1.05] text-silver-50 sm:text-6xl">
        The observatory is dark. Nothing has been born here yet.
      </h2>
      <p className="mt-5 max-w-xl text-sm leading-7 text-silver-400 sm:text-base">
        Every franchise {studioName} will steward starts as a single universe: a name, a genre and a
        language. Characters, stories and canon will orbit it as the studio grows.
      </p>
      {canCreate ? (
        <Link
          href="/universes/new"
          className="gateway-cta group mt-9 inline-flex h-12 items-center gap-3 rounded-full px-7 text-sm font-semibold text-ink-950"
        >
          Found your first universe
          <ArrowRight size={16} aria-hidden="true" className="transition-transform group-hover:translate-x-0.5" />
        </Link>
      ) : (
        <p className="mt-9 text-sm text-silver-500">
          Your role can view universes. A writer, editor or director can found the first one.
        </p>
      )}
    </section>
  );
}
