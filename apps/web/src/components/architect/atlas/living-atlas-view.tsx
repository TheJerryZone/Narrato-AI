"use client";

import { Eye, EyeOff, Image as ImageIcon, Layers, Map as MapIcon, Plus } from "lucide-react";
import { useMemo, useState } from "react";
import {
  architectFetch,
  type AssetRead,
  type AtlasMapDetail,
  type AtlasMapRead,
  type EntityRead,
} from "@/components/architect/architect-client";
import { AtlasCanvas } from "@/components/architect/atlas/atlas-canvas";
import type { Point } from "@/components/architect/atlas/atlas-types";

export function LivingAtlasView({
  universeId,
  entities,
  maps,
  activeMap,
  assets,
  editable,
  onSelectEntity,
  onRefresh,
  onChangeMap,
}: {
  universeId: string;
  entities: EntityRead[];
  maps: AtlasMapRead[];
  activeMap: AtlasMapDetail | null;
  assets: AssetRead[];
  editable: boolean;
  onSelectEntity: (entityId: string) => void;
  onRefresh: () => Promise<void>;
  onChangeMap: (mapId: string) => Promise<void>;
}) {
  const [hiddenLayers, setHiddenLayers] = useState<Set<string>>(new Set());
  const [selectedFeatureId, setSelectedFeatureId] = useState<string | null>(null);
  const [pendingPoint, setPendingPoint] = useState<Point | null>(null);
  const [pendingPolygon, setPendingPolygon] = useState<Point[] | null>(null);
  const [placeName, setPlaceName] = useState("");
  const [placeType, setPlaceType] = useState<"location" | "region" | "continent" | "civilization">("location");
  const [selectedLayerId, setSelectedLayerId] = useState<string>("");
  const [mapName, setMapName] = useState("");
  const [worldId, setWorldId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const worlds = useMemo(
    () => entities.filter((e) => e.entity_type === "world"),
    [entities],
  );
  const mapAssets = useMemo(
    () => assets.filter((a) => a.kind === "map_illustration"),
    [assets],
  );
  const defaultLayerId =
    selectedLayerId || activeMap?.layers[0]?.id || "";

  const handleCreateMap = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetWorld = worldId || worlds[0]?.id;
    if (!targetWorld) return;
    setBusy(true);
    setError(null);
    try {
      const created = await architectFetch<AtlasMapDetail>(
        `universes/${universeId}/atlas/maps`,
        {
          method: "POST",
          body: JSON.stringify({
            world_entity_id: targetWorld,
            name: mapName.trim() || "Primary World Chart",
            width: 1000,
            height: 1000,
            unit_label: "league",
          }),
        },
      );
      setMapName("");
      await onRefresh();
      await onChangeMap(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create map");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmPlace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeMap || !pendingPoint || !placeName.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await architectFetch<EntityRead>(
        `universes/${universeId}/entities`,
        {
          method: "POST",
          body: JSON.stringify({
            entity_type: placeType,
            name: placeName.trim(),
            parent_id:
              placeType === "civilization" ? activeMap.world_entity_id : activeMap.world_entity_id,
          }),
        },
      );
      await architectFetch(
        `universes/${universeId}/atlas/maps/${activeMap.id}/features/${created.id}`,
        {
          method: "PUT",
          body: JSON.stringify({
            layer_id: defaultLayerId,
            geometry_type: "point",
            coordinates: [
              Number(pendingPoint[0].toFixed(2)),
              Number(pendingPoint[1].toFixed(2)),
            ],
          }),
        },
      );
      setPendingPoint(null);
      setPlaceName("");
      await onRefresh();
      await onChangeMap(activeMap.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not place feature");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmTerritory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeMap || !pendingPolygon || !placeName.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await architectFetch<EntityRead>(
        `universes/${universeId}/entities`,
        {
          method: "POST",
          body: JSON.stringify({
            entity_type: placeType === "location" ? "region" : placeType,
            name: placeName.trim(),
            parent_id: activeMap.world_entity_id,
          }),
        },
      );
      await architectFetch(
        `universes/${universeId}/atlas/maps/${activeMap.id}/features/${created.id}`,
        {
          method: "PUT",
          body: JSON.stringify({
            layer_id: defaultLayerId,
            geometry_type: "polygon",
            coordinates: pendingPolygon.map(([x, y]) => [
              Number(x.toFixed(2)),
              Number(y.toFixed(2)),
            ]),
          }),
        },
      );
      setPendingPolygon(null);
      setPlaceName("");
      await onRefresh();
      await onChangeMap(activeMap.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not draw territory");
    } finally {
      setBusy(false);
    }
  };

  const handleRoute = async (sourceId: string, targetId: string) => {
    if (!activeMap) return;
    setError(null);
    try {
      await architectFetch(`universes/${universeId}/relationships`, {
        method: "POST",
        body: JSON.stringify({
          source_entity_id: sourceId,
          target_entity_id: targetId,
          relationship_type: "route",
          label: "Route",
        }),
      });
      await onRefresh();
      await onChangeMap(activeMap.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not connect route");
    }
  };

  const handleMoveFeature = async (entityId: string, point: Point) => {
    if (!activeMap) return;
    const existing = activeMap.features.find((f) => f.entity_id === entityId);
    if (!existing) return;
    try {
      await architectFetch(
        `universes/${universeId}/atlas/maps/${activeMap.id}/features/${entityId}`,
        {
          method: "PUT",
          body: JSON.stringify({
            layer_id: existing.layer_id,
            geometry_type: "point",
            coordinates: [Number(point[0].toFixed(2)), Number(point[1].toFixed(2))],
          }),
        },
      );
      await onChangeMap(activeMap.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not move marker");
    }
  };

  const handleBackgroundChange = async (assetId: string) => {
    if (!activeMap) return;
    setBusy(true);
    setError(null);
    try {
      await architectFetch(`universes/${universeId}/atlas/maps/${activeMap.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          expected_version: activeMap.version,
          set_background: true,
          background_asset_id: assetId || null,
        }),
      });
      await onChangeMap(activeMap.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update background");
    } finally {
      setBusy(false);
    }
  };

  if (worlds.length === 0) {
    return (
      <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/50 p-10 text-center">
        <MapIcon size={28} className="mx-auto text-electric-400" />
        <h3 className="mt-3 font-display text-2xl text-silver-50">
          Found a World to unlock the Living Atlas
        </h3>
        <p className="mx-auto mt-2 max-w-md text-xs text-silver-400">
          Each Living Atlas chart is anchored to a World entity with its own coordinate system, regional layers, and trade routes. Create a World in the World Forge first.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      {error && (
        <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {maps.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => onChangeMap(m.id)}
              className={`rounded-xl border px-3 py-1.5 text-xs transition ${
                activeMap?.id === m.id
                  ? "border-electric-400/50 bg-electric-500/15 text-silver-50"
                  : "border-white/10 bg-white/[0.03] text-silver-400 hover:text-silver-100"
              }`}
            >
              {m.name}
            </button>
          ))}
        </div>

        {editable && worlds.length > maps.length && (
          <form onSubmit={handleCreateMap} className="flex flex-wrap items-center gap-2">
            <select
              value={worldId || worlds[0]?.id}
              onChange={(e) => setWorldId(e.target.value)}
              className="rounded-xl border border-white/10 bg-ink-900 px-3 py-1.5 text-xs text-silver-100"
            >
              {worlds.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
            <input
              value={mapName}
              onChange={(e) => setMapName(e.target.value)}
              placeholder="Chart title..."
              className="rounded-xl border border-white/10 bg-ink-900 px-3 py-1.5 text-xs text-silver-100 placeholder:text-silver-500"
            />
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-3 py-1.5 text-xs font-medium text-ink-950 transition hover:bg-electric-400 disabled:opacity-50"
            >
              <Plus size={14} /> New chart
            </button>
          </form>
        )}
      </div>

      {activeMap ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_270px]">
          <div className="h-[580px]">
            <AtlasCanvas
              map={{
                width: activeMap.width,
                height: activeMap.height,
                unitLabel: activeMap.unit_label,
                backgroundUrl: activeMap.background_asset_id
                  ? `/api/architect/universes/${universeId}/assets/${activeMap.background_asset_id}/content`
                  : null,
              }}
              layers={activeMap.layers.map((l) => ({
                id: l.id,
                name: l.name,
                kind: l.kind,
                color: l.color,
                visible: !hiddenLayers.has(l.id),
              }))}
              features={activeMap.features.map((f) => ({
                entityId: f.entity_id,
                layerId: f.layer_id,
                geometryType: f.geometry_type,
                coordinates: f.coordinates as Point | Point[],
                name: f.label_override || f.entity_name,
                entityType: f.entity_type,
                summary: f.entity_summary,
                canonStatus: f.canon_status,
              }))}
              routes={activeMap.routes.map((r) => ({
                id: r.relationship_id,
                sourceEntityId: r.source_entity_id,
                targetEntityId: r.target_entity_id,
                label: r.label,
              }))}
              selectedEntityId={selectedFeatureId}
              editable={editable}
              onSelect={(id) => {
                setSelectedFeatureId(id);
                if (id) onSelectEntity(id);
              }}
              onPlace={(pt) => {
                setPendingPolygon(null);
                setPendingPoint(pt);
              }}
              onTerritory={(pts) => {
                setPendingPoint(null);
                setPendingPolygon(pts);
              }}
              onRoute={handleRoute}
              onMoveFeature={handleMoveFeature}
            />
          </div>

          <aside className="flex flex-col gap-4 rounded-[26px] border border-white/[0.07] bg-ink-900/60 p-4">
            <div>
              <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.2em] text-silver-400 uppercase">
                <Layers size={12} /> Layers
              </p>
              <div className="mt-2.5 flex flex-col gap-1.5">
                {activeMap.layers.map((layer) => {
                  const visible = !hiddenLayers.has(layer.id);
                  return (
                    <div
                      key={layer.id}
                      className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-3 py-2 text-xs"
                    >
                      <button
                        type="button"
                        onClick={() => setSelectedLayerId(layer.id)}
                        className="flex items-center gap-2 text-left text-silver-200"
                      >
                        <span
                          className="size-2.5 rounded-full"
                          style={{ backgroundColor: layer.color }}
                        />
                        <span>{layer.name}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setHiddenLayers((prev) => {
                            const next = new Set(prev);
                            if (next.has(layer.id)) next.delete(layer.id);
                            else next.add(layer.id);
                            return next;
                          })
                        }
                        aria-label={visible ? `Hide ${layer.name}` : `Show ${layer.name}`}
                        className="text-silver-400 hover:text-silver-100"
                      >
                        {visible ? <Eye size={14} /> : <EyeOff size={14} />}
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>

            {editable && (
              <div className="border-t border-white/[0.06] pt-3">
                <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.2em] text-silver-400 uppercase">
                  <ImageIcon size={12} /> Reference map overlay
                </p>
                <select
                  value={activeMap.background_asset_id ?? ""}
                  onChange={(e) => handleBackgroundChange(e.target.value)}
                  disabled={busy}
                  className="mt-2 w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-200"
                >
                  <option value="">Procedural relief (default)</option>
                  {mapAssets.map((asset) => (
                    <option key={asset.id} value={asset.id}>
                      {asset.title}
                    </option>
                  ))}
                </select>
                <p className="mt-1.5 text-[11px] text-silver-500">
                  Visual reference only — structured geography always lives in your database.
                </p>
              </div>
            )}

            {pendingPoint && (
              <form
                onSubmit={handleConfirmPlace}
                className="rounded-2xl border border-electric-400/30 bg-electric-500/10 p-3"
              >
                <p className="font-mono text-[10px] text-electric-300 uppercase">
                  Place at ({pendingPoint[0].toFixed(0)}, {pendingPoint[1].toFixed(0)})
                </p>
                <input
                  autoFocus
                  value={placeName}
                  onChange={(e) => setPlaceName(e.target.value)}
                  placeholder="Location name..."
                  className="mt-2 w-full rounded-lg border border-white/10 bg-ink-950 px-2.5 py-1.5 text-xs text-silver-100"
                />
                <select
                  value={placeType}
                  onChange={(e) =>
                    setPlaceType(e.target.value as typeof placeType)
                  }
                  className="mt-2 w-full rounded-lg border border-white/10 bg-ink-950 px-2.5 py-1.5 text-xs text-silver-100"
                >
                  <option value="location">Location (city, landmark...)</option>
                  <option value="region">Region</option>
                  <option value="continent">Continent</option>
                </select>
                <div className="mt-2.5 flex gap-2">
                  <button
                    type="submit"
                    disabled={busy}
                    className="flex-1 rounded-lg bg-electric-500 px-3 py-1.5 text-xs font-medium text-ink-950"
                  >
                    Place
                  </button>
                  <button
                    type="button"
                    onClick={() => setPendingPoint(null)}
                    className="rounded-lg border border-white/10 px-2.5 py-1.5 text-xs text-silver-300"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}

            {pendingPolygon && (
              <form
                onSubmit={handleConfirmTerritory}
                className="rounded-2xl border border-amber-400/30 bg-amber-500/10 p-3"
              >
                <p className="font-mono text-[10px] text-amber-300 uppercase">
                  Save territory ({pendingPolygon.length} vertices)
                </p>
                <input
                  autoFocus
                  value={placeName}
                  onChange={(e) => setPlaceName(e.target.value)}
                  placeholder="Territory / region name..."
                  className="mt-2 w-full rounded-lg border border-white/10 bg-ink-950 px-2.5 py-1.5 text-xs text-silver-100"
                />
                <select
                  value={placeType}
                  onChange={(e) =>
                    setPlaceType(e.target.value as typeof placeType)
                  }
                  className="mt-2 w-full rounded-lg border border-white/10 bg-ink-950 px-2.5 py-1.5 text-xs text-silver-100"
                >
                  <option value="region">Region</option>
                  <option value="continent">Continent</option>
                  <option value="civilization">Civilization territory</option>
                </select>
                <div className="mt-2.5 flex gap-2">
                  <button
                    type="submit"
                    disabled={busy}
                    className="flex-1 rounded-lg bg-amber-400 px-3 py-1.5 text-xs font-medium text-ink-950"
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={() => setPendingPolygon(null)}
                    className="rounded-lg border border-white/10 px-2.5 py-1.5 text-xs text-silver-300"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}

            <div className="mt-auto border-t border-white/[0.06] pt-3 text-[11px] text-silver-500">
              {activeMap.features.length} mapped features · {activeMap.routes.length} routes
            </div>
          </aside>
        </div>
      ) : (
        <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/50 p-10 text-center">
          <p className="font-display text-xl text-silver-200">
            Create your first Living Atlas chart above
          </p>
          <p className="mt-1 text-xs text-silver-400">
            Select a World and give the chart a name to begin mapping continents, territories, cities, and routes.
          </p>
        </div>
      )}
    </div>
  );
}
