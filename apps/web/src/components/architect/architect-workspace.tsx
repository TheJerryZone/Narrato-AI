"use client";

import {
  AlertTriangle,
  Clock,
  Compass,
  Crown,
  FolderArchive,
  Hammer,
  Map as MapIcon,
  Network,
  Scale,
  Sparkles,
  UsersRound,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";
import {
  architectFetch,
  ENTITY_TYPE_META,
  type AssetRead,
  type AtlasMapDetail,
  type AtlasMapRead,
  type EntityRead,
  type GraphResponse,
  type InsightsResponse,
  type RelationshipRead,
  type SuggestionRead,
  type TimelineResponse,
  type UniverseDetail,
} from "@/components/architect/architect-client";
import { AssetsTransferView } from "@/components/architect/assets/assets-transfer-view";
import { LivingAtlasView } from "@/components/architect/atlas/living-atlas-view";
import { ChronicleView } from "@/components/architect/chronicle/chronicle-view";
import { CivilizationChamber } from "@/components/architect/civilizations/civilization-chamber";
import { WorldForge } from "@/components/architect/forge/world-forge";
import { UniverseGraph } from "@/components/architect/graph/universe-graph";
import { IntelligencePanel } from "@/components/architect/intelligence/intelligence-panel";
import { LawsEngine } from "@/components/architect/laws/laws-engine";
import type { ArchitectBootstrap } from "@/lib/api/architect";

type EnvTab =
  | "observatory"
  | "forge"
  | "atlas"
  | "chronicle"
  | "civilizations"
  | "laws"
  | "graph"
  | "assets";

const TABS: Array<{ id: EnvTab; label: string; icon: typeof Compass }> = [
  { id: "observatory", label: "Observatory", icon: Compass },
  { id: "forge", label: "World Forge", icon: Hammer },
  { id: "atlas", label: "Living Atlas", icon: MapIcon },
  { id: "chronicle", label: "Chronicle", icon: Clock },
  { id: "civilizations", label: "Civilizations", icon: Crown },
  { id: "laws", label: "Laws Engine", icon: Scale },
  { id: "graph", label: "Universe Graph", icon: Network },
  { id: "assets", label: "Assets & Transfer", icon: FolderArchive },
];

export function ArchitectWorkspace({
  initial,
  permissions,
}: {
  initial: ArchitectBootstrap;
  permissions: string[];
}) {
  const [tab, setTab] = useState<EnvTab>("observatory");
  const [detail, setDetail] = useState<UniverseDetail>(initial.detail);
  const [entities, setEntities] = useState<EntityRead[]>(initial.entities);
  const [relationships, setRelationships] = useState<RelationshipRead[]>(
    initial.relationships,
  );
  const [timeline, setTimeline] = useState<TimelineResponse>(initial.timeline);
  const [graph, setGraph] = useState<GraphResponse>(initial.graph);
  const [insights, setInsights] = useState<InsightsResponse>(initial.insights);
  const [maps, setMaps] = useState<AtlasMapRead[]>(initial.maps);
  const [activeMap, setActiveMap] = useState<AtlasMapDetail | null>(
    initial.initialMap,
  );
  const [assets, setAssets] = useState<AssetRead[]>(initial.assets);
  const [suggestions, setSuggestions] = useState<SuggestionRead[]>(
    initial.suggestions,
  );
  const [selectedEntityId, setSelectedEntityId] = useState<string | null>(null);
  const [aiOpen, setAiOpen] = useState(false);

  const permSet = new Set(permissions);
  const editable = permSet.has("content.edit");
  const canCreate = permSet.has("content.create");
  const canApprove = permSet.has("content.approve");
  const canUpload = permSet.has("assets.upload");

  const universeId = detail.id;

  const refresh = useCallback(async () => {
    const [d, e, r, tl, g, ins, ms, as, sugs] = await Promise.all([
      architectFetch<UniverseDetail>(`universes/${universeId}`),
      architectFetch<{ items: EntityRead[] }>(`universes/${universeId}/entities?limit=200`),
      architectFetch<{ items: RelationshipRead[] }>(`universes/${universeId}/relationships?limit=200`),
      architectFetch<TimelineResponse>(`universes/${universeId}/timeline`),
      architectFetch<GraphResponse>(`universes/${universeId}/graph`),
      architectFetch<InsightsResponse>(`universes/${universeId}/insights`),
      architectFetch<AtlasMapRead[]>(`universes/${universeId}/atlas/maps`),
      architectFetch<AssetRead[]>(`universes/${universeId}/assets`),
      architectFetch<SuggestionRead[]>(`universes/${universeId}/ai/suggestions?status=pending`),
    ]);
    setDetail(d);
    setEntities(e.items);
    setRelationships(r.items);
    setTimeline(tl);
    setGraph(g);
    setInsights(ins);
    setMaps(ms);
    setAssets(as);
    setSuggestions(sugs);
  }, [universeId]);

  const loadMap = useCallback(
    async (mapId: string) => {
      const m = await architectFetch<AtlasMapDetail>(
        `universes/${universeId}/atlas/maps/${mapId}`,
      );
      setActiveMap(m);
    },
    [universeId],
  );

  const openEntityInForge = (entityId: string) => {
    setSelectedEntityId(entityId);
    setTab("forge");
  };

  const pendingCount = suggestions.filter((s) => s.status === "pending").length;

  return (
    <div className="space-y-6">
      {/* Environment Switcher Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/[0.07] bg-ink-900/70 p-2 backdrop-blur-xl">
        <nav aria-label="Universe Architect environments" className="flex flex-wrap gap-1">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium transition ${
                tab === id
                  ? "bg-electric-500/20 text-silver-50 shadow-sm"
                  : "text-silver-400 hover:bg-white/[0.04] hover:text-silver-100"
              }`}
            >
              <Icon size={14} aria-hidden="true" />
              {label}
            </button>
          ))}
          <Link
            href={`/universes/${universeId}/characters`}
            className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium text-silver-400 transition hover:bg-white/[0.04] hover:text-silver-50"
          >
            <UsersRound size={14} aria-hidden="true" />
            Characters
          </Link>
          <Link href={`/universes/${universeId}/stories`} className="rounded-xl px-3 py-2 text-xs font-medium whitespace-nowrap text-amber-300 hover:bg-white/5">Narrative Studio</Link>
          <Link href={`/universes/${universeId}/visual`} className="rounded-xl px-3 py-2 text-xs font-medium whitespace-nowrap text-orange-300 hover:bg-white/5">Visual Production Studio</Link>
          <Link href={`/universes/${universeId}/motion`} className="rounded-xl px-3 py-2 text-xs font-medium whitespace-nowrap text-cyan-300 hover:bg-white/5">Motion Studio</Link>
          <Link href={`/universes/${universeId}/sound`} className="rounded-xl px-3 py-2 text-xs font-medium whitespace-nowrap text-cyan-300 hover:bg-white/5">Sound Studio</Link>
          <Link href={`/publishing?universe=${universeId}`} className="rounded-xl px-3 py-2 text-xs font-medium whitespace-nowrap text-emerald-300 hover:bg-white/5">Publishing</Link>
        </nav>

        <button
          type="button"
          onClick={() => setAiOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-electric-400/40 bg-electric-500/15 px-3.5 py-2 text-xs font-medium text-electric-100 transition hover:bg-electric-500/25"
        >
          <Sparkles size={14} />
          Universe Intelligence
          {pendingCount > 0 && (
            <span className="ml-1 rounded-full bg-amber-400 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-ink-950">
              {pendingCount}
            </span>
          )}
        </button>
      </div>

      {/* Environment Viewport */}
      {tab === "observatory" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Total entities", value: entities.length, target: "forge" as EnvTab },
              { label: "Relationships", value: relationships.length, target: "graph" as EnvTab },
              { label: "Timeline events", value: timeline.events.length, target: "chronicle" as EnvTab },
              { label: "Living Atlas charts", value: maps.length, target: "atlas" as EnvTab },
            ].map((stat) => (
              <button
                key={stat.label}
                type="button"
                onClick={() => setTab(stat.target)}
                className="rounded-[22px] border border-white/[0.07] bg-ink-900/60 p-5 text-left transition hover:border-electric-400/40"
              >
                <p className="font-mono text-[10px] tracking-[0.18em] text-silver-400 uppercase">
                  {stat.label}
                </p>
                <p className="mt-2 font-display text-3xl text-silver-50">{stat.value}</p>
              </button>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
            <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/50 p-6">
              <p className="font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
                World Architecture Breakdown
              </p>
              {Object.keys(detail.entity_counts).length === 0 ? (
                <p className="mt-3 text-xs text-silver-400">
                  Your universe is ready to be shaped. Enter the World Forge to create your first World, Civilization, or Law — or open Universe Intelligence to generate a starting world seed.
                </p>
              ) : (
                <div className="mt-4 flex flex-wrap gap-2">
                  {Object.entries(detail.entity_counts).map(([type, count]) => {
                    const meta = ENTITY_TYPE_META[type as keyof typeof ENTITY_TYPE_META];
                    return (
                      <button
                        key={type}
                        type="button"
                        onClick={() => setTab("forge")}
                        className="inline-flex items-center gap-2 rounded-xl border border-white/[0.07] bg-white/[0.03] px-3 py-2 text-xs text-silver-200 hover:border-white/20"
                      >
                        <span
                          className="size-2 rounded-full"
                          style={{ backgroundColor: meta?.color ?? "#8fb4ff" }}
                        />
                        <span>{meta?.plural ?? type}</span>
                        <span className="font-mono text-silver-400">{count}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/50 p-6">
              <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.2em] text-amber-300 uppercase">
                <AlertTriangle size={12} /> Structural Insights
              </p>
              <dl className="mt-4 space-y-2.5 text-xs">
                <div className="flex items-center justify-between">
                  <dt className="text-silver-400">Isolated entities (no links)</dt>
                  <dd className="font-mono text-silver-100">
                    {insights.counts.isolated_entities ?? 0}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-silver-400">Regions without recorded history</dt>
                  <dd className="font-mono text-silver-100">
                    {insights.counts.regions_without_history ?? 0}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-silver-400">Events outside parent period</dt>
                  <dd className="font-mono text-silver-100">
                    {insights.counts.events_outside_period ?? 0}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-silver-400">Rules missing law statement</dt>
                  <dd className="font-mono text-silver-100">
                    {insights.counts.rules_without_scope ?? 0}
                  </dd>
                </div>
              </dl>
            </div>
          </div>
        </div>
      )}

      {tab === "forge" && (
        <WorldForge
          universe={detail}
          entities={entities}
          selectedEntityId={selectedEntityId}
          editable={editable}
          canApprove={canApprove}
          onSelectEntity={setSelectedEntityId}
          onRefresh={refresh}
        />
      )}

      {tab === "atlas" && (
        <LivingAtlasView
          universeId={universeId}
          entities={entities}
          maps={maps}
          activeMap={activeMap}
          assets={assets}
          editable={editable}
          onSelectEntity={openEntityInForge}
          onRefresh={refresh}
          onChangeMap={loadMap}
        />
      )}

      {tab === "chronicle" && (
        <ChronicleView
          universeId={universeId}
          timeline={timeline}
          editable={editable}
          onSelectEntity={openEntityInForge}
          onRefresh={refresh}
        />
      )}

      {tab === "civilizations" && (
        <CivilizationChamber
          universeId={universeId}
          entities={entities}
          relationships={relationships}
          relationshipTypes={initial.relationshipTypes}
          editable={editable}
          onSelectEntity={openEntityInForge}
          onRefresh={refresh}
        />
      )}

      {tab === "laws" && (
        <LawsEngine
          universeId={universeId}
          entities={entities}
          editable={editable}
          onSelectEntity={openEntityInForge}
          onRefresh={refresh}
        />
      )}

      {tab === "graph" && (
        <UniverseGraph
          graph={graph}
          selectedId={selectedEntityId}
          onSelect={openEntityInForge}
        />
      )}

      {tab === "assets" && (
        <AssetsTransferView
          universeId={universeId}
          workspaceId={detail.workspace_id}
          assets={assets}
          entities={entities}
          canUpload={canUpload}
          onRefresh={refresh}
        />
      )}

      <IntelligencePanel
        open={aiOpen}
        onClose={() => setAiOpen(false)}
        universeId={universeId}
        aiStatus={initial.aiStatus}
        suggestions={suggestions}
        canCreate={canCreate}
        canApprove={canApprove}
        onSelectEntity={openEntityInForge}
        onRefresh={refresh}
      />
    </div>
  );
}
