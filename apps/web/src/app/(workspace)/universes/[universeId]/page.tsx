import { ArrowLeft, BookMarked, Clock, Network, ScrollText, UsersRound } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArchiveHero } from "@/components/universes/archive-hero";
import { ApiError } from "@/lib/api/errors";
import { getUniverse } from "@/lib/api/data";
import { formatDate } from "@/lib/format";
import {
  GENRE_LABELS,
  languageLabel,
  UNIVERSE_STATUS_LABELS,
  UNIVERSE_TYPE_OPTIONS,
} from "@/lib/universe-options";
import { getWorkspaceContext } from "@/lib/workspace-context";

export const metadata: Metadata = { title: "The Archive" };

const SHELVES = [
  { title: "Characters", icon: UsersRound, detail: "Profiles, motives and relationships." },
  { title: "Stories", icon: ScrollText, detail: "Arcs, chapters and drafts." },
  { title: "Timeline", icon: Clock, detail: "Events in canonical order." },
  { title: "Canon records", icon: BookMarked, detail: "Rules, lore and established facts." },
  { title: "Relationships", icon: Network, detail: "How people, places and factions connect." },
];

export default async function UniverseArchivePage({
  params,
}: {
  params: Promise<{ universeId: string }>;
}) {
  const [{ universeId }, context] = await Promise.all([params, getWorkspaceContext()]);
  if (context.status !== "ready") return null;

  let universe;
  try {
    universe = await getUniverse(context.workspace.id, universeId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }

  const record = [
    { label: "Record", value: universe.slug, mono: true },
    { label: "Status", value: UNIVERSE_STATUS_LABELS[universe.status] },
    { label: "Genre", value: GENRE_LABELS[universe.genre] },
    { label: "Universe type", value: UNIVERSE_TYPE_OPTIONS[universe.universe_type].label },
    { label: "Primary language", value: languageLabel(universe.primary_language) },
    { label: "Founded", value: formatDate(universe.created_at) },
    { label: "Founded by", value: universe.created_by?.display_name ?? "Not recorded" },
    { label: "Studio", value: context.organization.name },
  ];

  return (
    <div className="pb-16">
      <ArchiveHero universe={universe} />
      <div className="page-shell -mt-24 pt-0">
        <Link
          href="/universes"
          className="relative inline-flex items-center gap-2 text-xs text-silver-400 transition hover:text-silver-50"
        >
          <ArrowLeft size={14} aria-hidden="true" />
          All universes
        </Link>
        <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_340px]">
          <section aria-labelledby="shelves-title">
            <h2 id="shelves-title" className="font-mono text-[10px] tracking-[0.34em] text-amber-300 uppercase">
              Archive shelves
            </h2>
            <ul className="mt-5 divide-y divide-white/[0.06] border-y border-white/[0.06]">
              {SHELVES.map(({ title, icon: Icon, detail }, index) => (
                <li key={title} className="flex items-center gap-5 py-5">
                  <span className="w-8 font-mono text-xs text-silver-500">{String(index + 1).padStart(2, "0")}</span>
                  <Icon size={18} strokeWidth={1.5} className="text-amber-300/80" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <p className="text-[15px] text-silver-50">{title}</p>
                    <p className="text-xs text-silver-500">{detail}</p>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] tracking-[0.14em] text-silver-500 uppercase">
                    0 records
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-5 max-w-xl text-xs leading-6 text-silver-500">
              Shelves fill as the Universe Architect and creative modules come online. Nothing is shown
              here until it has been recorded.
            </p>
          </section>
          <aside aria-labelledby="record-title" className="deck-panel h-fit rounded-[28px] p-6">
            <h2 id="record-title" className="font-mono text-[10px] tracking-[0.34em] text-silver-400 uppercase">
              Universe record
            </h2>
            <dl className="mt-5 space-y-4">
              {record.map((item) => (
                <div key={item.label} className="flex items-baseline justify-between gap-4 border-b border-white/[0.05] pb-3 last:border-0">
                  <dt className="text-xs text-silver-500">{item.label}</dt>
                  <dd className={`truncate text-right text-sm text-silver-50 ${item.mono ? "font-mono text-xs" : ""}`}>
                    {item.value}
                  </dd>
                </div>
              ))}
            </dl>
          </aside>
        </div>
      </div>
    </div>
  );
}
