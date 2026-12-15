import { ArrowLeft, CalendarDays, Languages, UserRound } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Surface } from "@/components/ui/surface";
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

export default async function UniverseDetailPage({
  params,
}: {
  params: Promise<{ universeId: string }>;
}) {
  const [{ universeId }, context] = await Promise.all([
    params,
    getWorkspaceContext(),
  ]);
  if (context.status !== "ready") return null;

  let universe;
  try {
    universe = await getUniverse(context.workspace.id, universeId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }

  return (
    <div className="page-shell">
      <Link
        href="/universes"
        className="inline-flex items-center gap-2 text-xs font-medium text-silver-400 transition hover:text-silver-100"
      >
        <ArrowLeft size={14} aria-hidden="true" />
        My Universes
      </Link>
      <div className="mb-8 mt-7 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <div className="mb-3 flex items-center gap-2">
            <Badge variant={universe.status === "active" ? "success" : "neutral"}>
              {UNIVERSE_STATUS_LABELS[universe.status]}
            </Badge>
            <span className="font-mono text-xs text-silver-500">
              {universe.slug}
            </span>
          </div>
          <h1 className="display-heading text-5xl text-silver-50">
            {universe.name}
          </h1>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-silver-400">
            {universe.description || "No description has been added yet."}
          </p>
        </div>
      </div>
      <div className="grid gap-6 xl:grid-cols-12">
        <Surface title="Universe overview" className="xl:col-span-8">
          <div className="grid gap-5 sm:grid-cols-2">
            <MetadataItem
              label="Genre"
              value={GENRE_LABELS[universe.genre]}
            />
            <MetadataItem
              label="Universe type"
              value={UNIVERSE_TYPE_OPTIONS[universe.universe_type].label}
            />
            <MetadataItem
              label="Primary language"
              value={languageLabel(universe.primary_language)}
              icon={<Languages size={15} />}
            />
            <MetadataItem
              label="Created by"
              value={universe.created_by?.display_name ?? "Not recorded"}
              icon={<UserRound size={15} />}
            />
            <MetadataItem
              label="Created"
              value={formatDate(universe.created_at)}
              icon={<CalendarDays size={15} />}
            />
            <MetadataItem label="Slug" value={universe.slug} mono />
          </div>
        </Surface>
        <div className="xl:col-span-4">
          <Alert variant="info">
            <p className="font-medium text-silver-200">Universe Architect</p>
            <p className="mt-1">
              Structure, lore, and rules arrive in a later phase. This universe
              is saved with the foundations shown here.
            </p>
          </Alert>
        </div>
      </div>
    </div>
  );
}

function MetadataItem({
  label,
  value,
  icon,
  mono = false,
}: {
  label: string;
  value: string;
  icon?: ReactNode;
  mono?: boolean;
}) {
  return (
    <div className="min-w-0">
      <p className="text-xs text-silver-500">{label}</p>
      <p
        className={`mt-1.5 flex items-center gap-2 break-words text-sm text-silver-200 ${
          mono ? "font-mono text-xs" : ""
        }`}
      >
        {icon && (
          <span className="text-silver-500" aria-hidden="true">
            {icon}
          </span>
        )}
        {value}
      </p>
    </div>
  );
}
