"use client";

import { History, Plus, RotateCcw, Save, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import {
  ALL_ENTITY_TYPES,
  architectFetch,
  ENTITY_TYPE_META,
  WORLD_CONFIG_OPTIONS,
  type EntityRead,
  type EntityType,
  type UniverseDetail,
  type VersionRead,
} from "@/components/architect/architect-client";

function EntityEditorPanel({
  universeId,
  entity,
  editable,
  canApprove,
  onClose,
  onRefresh,
  onError,
}: {
  universeId: string;
  entity: EntityRead;
  editable: boolean;
  canApprove: boolean;
  onClose: () => void;
  onRefresh: () => Promise<void>;
  onError: (msg: string | null) => void;
}) {
  const [editName, setEditName] = useState(entity.name);
  const [editSummary, setEditSummary] = useState(entity.summary ?? "");
  const [editDescription, setEditDescription] = useState(entity.description ?? "");
  const [editCanon, setEditCanon] = useState<"draft" | "canon" | "retconned">(
    entity.canon_status,
  );
  const [versions, setVersions] = useState<VersionRead[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    architectFetch<VersionRead[]>(
      `universes/${universeId}/entities/${entity.id}/versions`,
    )
      .then((rows) => {
        if (!cancelled) setVersions(rows);
      })
      .catch(() => {
        if (!cancelled) setVersions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [entity.id, entity.version, universeId]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    onError(null);
    try {
      await architectFetch(`universes/${universeId}/entities/${entity.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          expected_version: entity.version,
          name: editName.trim(),
          summary: editSummary.trim() || null,
          description: editDescription.trim() || null,
          canon_status: editCanon,
        }),
      });
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not update entity");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    setBusy(true);
    onError(null);
    try {
      await architectFetch(
        `universes/${universeId}/entities/${entity.id}?cascade=true`,
        { method: "DELETE" },
      );
      onClose();
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not delete entity");
    } finally {
      setBusy(false);
    }
  };

  const handleRevert = async (version: number) => {
    setBusy(true);
    onError(null);
    try {
      await architectFetch(
        `universes/${universeId}/entities/${entity.id}/versions/${version}/revert`,
        { method: "POST" },
      );
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not revert version");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="rounded-[24px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-4">
      <div className="flex items-center justify-between">
        <span className="font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
          {ENTITY_TYPE_META[entity.entity_type].label} · v{entity.version} · {entity.origin}
        </span>
        <button
          type="button"
          onClick={onClose}
          className="text-xs text-silver-400 hover:text-silver-100"
        >
          Foundation settings
        </button>
      </div>
      <form onSubmit={handleSave} className="space-y-3">
        <input
          disabled={!editable}
          value={editName}
          onChange={(e) => setEditName(e.target.value)}
          className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 font-display text-lg text-silver-50"
        />
        <input
          disabled={!editable}
          value={editSummary}
          onChange={(e) => setEditSummary(e.target.value)}
          placeholder="Summary..."
          className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
        />
        <textarea
          disabled={!editable}
          rows={5}
          value={editDescription}
          onChange={(e) => setEditDescription(e.target.value)}
          placeholder="Detailed lore, notes, and canonical record..."
          className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <select
            disabled={!editable || !canApprove}
            value={editCanon}
            onChange={(e) =>
              setEditCanon(e.target.value as "draft" | "canon" | "retconned")
            }
            className="rounded-xl border border-white/10 bg-ink-950 px-3 py-1.5 text-xs text-silver-100 disabled:opacity-60"
          >
            <option value="draft">Draft</option>
            <option value="canon">Official Canon</option>
            <option value="retconned">Retconned</option>
          </select>
          {editable && (
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-3.5 py-1.5 text-xs font-medium text-ink-950"
              >
                <Save size={13} /> Save
              </button>
              <button
                type="button"
                onClick={handleDelete}
                disabled={busy}
                className="inline-flex items-center gap-1 rounded-xl border border-rose-400/30 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-200 hover:bg-rose-500/20"
              >
                <Trash2 size={13} /> Delete
              </button>
            </div>
          )}
        </div>
      </form>

      <div className="border-t border-white/[0.06] pt-3">
        <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.18em] text-silver-400 uppercase">
          <History size={12} /> Version history ({versions.length})
        </p>
        <ul className="mt-2 max-h-40 space-y-1.5 overflow-y-auto text-[11px]">
          {versions.map((v) => (
            <li
              key={v.id}
              className="flex items-center justify-between rounded-lg bg-white/[0.02] px-2.5 py-1.5 text-silver-300"
            >
              <span>
                v{v.version} · {v.operation} ({v.source})
              </span>
              {editable && v.version !== entity.version && (
                <button
                  type="button"
                  onClick={() => handleRevert(v.version)}
                  className="inline-flex items-center gap-1 text-electric-300 hover:text-electric-200"
                >
                  <RotateCcw size={11} /> Revert
                </button>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export function WorldForge({
  universe,
  entities,
  selectedEntityId,
  editable,
  canApprove,
  onSelectEntity,
  onRefresh,
}: {
  universe: UniverseDetail;
  entities: EntityRead[];
  selectedEntityId: string | null;
  editable: boolean;
  canApprove: boolean;
  onSelectEntity: (id: string | null) => void;
  onRefresh: () => Promise<void>;
}) {
  const [filterType, setFilterType] = useState<string>("all");
  const [newType, setNewType] = useState<EntityType>("world");
  const [newName, setNewName] = useState("");
  const [newParent, setNewParent] = useState("");
  const [newSummary, setNewSummary] = useState("");
  const [newSortKey, setNewSortKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const [coreConcept, setCoreConcept] = useState(universe.settings.core_concept ?? "");
  const [worldConfig, setWorldConfig] = useState(universe.settings.world_configuration ?? "");
  const [centralConflict, setCentralConflict] = useState(universe.settings.central_conflict ?? "");
  const [definingRules, setDefiningRules] = useState(universe.settings.defining_rules ?? "");
  const [calendarName, setCalendarName] = useState(universe.settings.calendar_name);
  const [timeUnit, setTimeUnit] = useState(universe.settings.time_unit_label);
  const [epochLabel, setEpochLabel] = useState(universe.settings.epoch_label ?? "");

  const selected = entities.find((e) => e.id === selectedEntityId) ?? null;
  const filtered =
    filterType === "all"
      ? entities
      : entities.filter((e) => e.entity_type === filterType);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setSavedNotice(null);
    try {
      await architectFetch(`universes/${universe.id}/settings`, {
        method: "PUT",
        body: JSON.stringify({
          expected_version: universe.settings.version,
          core_concept: coreConcept || null,
          world_configuration: worldConfig || null,
          central_conflict: centralConflict || null,
          defining_rules: definingRules || null,
          calendar_name: calendarName || "Standard reckoning",
          time_unit_label: timeUnit || "year",
          epoch_label: epochLabel || null,
        }),
      });
      setSavedNotice("Universe foundation saved.");
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save settings");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateEntity = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await architectFetch<EntityRead>(
        `universes/${universe.id}/entities`,
        {
          method: "POST",
          body: JSON.stringify({
            entity_type: newType,
            name: newName.trim(),
            parent_id: newParent || null,
            summary: newSummary.trim() || null,
            sort_key:
              newType === "historical_event" || newType === "historical_period"
                ? Number(newSortKey) || 0
                : null,
          }),
        },
      );
      setNewName("");
      setNewSummary("");
      setNewSortKey("");
      await onRefresh();
      onSelectEntity(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create entity");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {error}
        </div>
      )}
      {savedNotice && (
        <div className="rounded-xl border border-emerald-400/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
          {savedNotice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
        <div className="min-w-0 space-y-4">
          {editable && (
            <form
              onSubmit={handleCreateEntity}
              className="rounded-[24px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-3"
            >
              <p className="font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
                Forge a world entity
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                <select
                  value={newType}
                  onChange={(e) => setNewType(e.target.value as EntityType)}
                  className="w-full min-w-0 max-w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
                >
                  {ALL_ENTITY_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {ENTITY_TYPE_META[t].label}
                    </option>
                  ))}
                </select>
                <input
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="Entity name..."
                  className="w-full min-w-0 rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
                />
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                <select
                  value={newParent}
                  onChange={(e) => setNewParent(e.target.value)}
                  className="w-full min-w-0 max-w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
                >
                  <option value="">No parent (root)</option>
                  {entities.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.name} ({ENTITY_TYPE_META[e.entity_type].label})
                    </option>
                  ))}
                </select>
                {(newType === "historical_event" || newType === "historical_period") && (
                  <input
                    type="number"
                    step="any"
                    value={newSortKey}
                    onChange={(e) => setNewSortKey(e.target.value)}
                    placeholder="Chronology sort number"
                    className="w-full min-w-0 rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
                  />
                )}
              </div>
              <input
                value={newSummary}
                onChange={(e) => setNewSummary(e.target.value)}
                placeholder="One-line summary..."
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-4 py-2 text-xs font-medium text-ink-950 hover:bg-electric-400"
              >
                <Plus size={14} /> Create {ENTITY_TYPE_META[newType].label}
              </button>
            </form>
          )}

          <div className="rounded-[24px] border border-white/[0.07] bg-ink-900/50 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-mono text-[10px] tracking-[0.2em] text-silver-400 uppercase">
                Universe Records ({filtered.length})
              </p>
              <select
                value={filterType}
                onChange={(e) => setFilterType(e.target.value)}
                className="rounded-lg border border-white/10 bg-ink-950 px-2.5 py-1 text-[11px] text-silver-200"
              >
                <option value="all">All types</option>
                {ALL_ENTITY_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {ENTITY_TYPE_META[t].plural}
                  </option>
                ))}
              </select>
            </div>
            <div className="mt-3 max-h-[420px] space-y-1.5 overflow-y-auto pr-1">
              {filtered.length === 0 ? (
                <p className="py-6 text-center text-xs text-silver-500">
                  No records match this filter yet.
                </p>
              ) : (
                filtered.map((entity) => {
                  const meta = ENTITY_TYPE_META[entity.entity_type];
                  const isSel = entity.id === selectedEntityId;
                  return (
                    <button
                      key={entity.id}
                      type="button"
                      onClick={() => onSelectEntity(entity.id)}
                      className={`flex w-full items-center justify-between gap-3 rounded-xl border px-3 py-2.5 text-left text-xs transition ${
                        isSel
                          ? "border-electric-400/50 bg-electric-500/15 text-silver-50"
                          : "border-white/[0.05] bg-white/[0.02] text-silver-200 hover:border-white/15"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span
                            className="size-2 shrink-0 rounded-full"
                            style={{ backgroundColor: meta.color }}
                          />
                          <span className="truncate font-medium">{entity.name}</span>
                        </div>
                        {entity.summary && (
                          <p className="mt-0.5 truncate pl-4 text-[11px] text-silver-500">
                            {entity.summary}
                          </p>
                        )}
                      </div>
                      <span className="shrink-0 font-mono text-[10px] text-silver-500 uppercase">
                        {meta.label} · v{entity.version}
                      </span>
                    </button>
                  );
                })
              )}
            </div>
          </div>
        </div>

        <div className="min-w-0 space-y-4">
          {selected ? (
            <EntityEditorPanel
              key={`${selected.id}-${selected.version}`}
              universeId={universe.id}
              entity={selected}
              editable={editable}
              canApprove={canApprove}
              onClose={() => onSelectEntity(null)}
              onRefresh={onRefresh}
              onError={setError}
            />
          ) : (
            <form
              onSubmit={handleSaveSettings}
              className="rounded-[24px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-3"
            >
              <p className="font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
                Creative Foundation & Calendar (v{universe.settings.version})
              </p>
              <select
                disabled={!editable}
                value={worldConfig}
                onChange={(e) => setWorldConfig(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              >
                <option value="">World configuration...</option>
                {WORLD_CONFIG_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              <textarea
                disabled={!editable}
                rows={2}
                value={coreConcept}
                onChange={(e) => setCoreConcept(e.target.value)}
                placeholder="Core concept — what defines this universe?"
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
              <textarea
                disabled={!editable}
                rows={2}
                value={centralConflict}
                onChange={(e) => setCentralConflict(e.target.value)}
                placeholder="Central conflict..."
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
              <textarea
                disabled={!editable}
                rows={2}
                value={definingRules}
                onChange={(e) => setDefiningRules(e.target.value)}
                placeholder="Defining rules..."
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
              <div className="grid grid-cols-3 gap-2">
                <input
                  disabled={!editable}
                  value={calendarName}
                  onChange={(e) => setCalendarName(e.target.value)}
                  placeholder="Calendar name"
                  className="rounded-xl border border-white/10 bg-ink-950 px-2.5 py-2 text-xs text-silver-100"
                />
                <input
                  disabled={!editable}
                  value={timeUnit}
                  onChange={(e) => setTimeUnit(e.target.value)}
                  placeholder="Time unit"
                  className="rounded-xl border border-white/10 bg-ink-950 px-2.5 py-2 text-xs text-silver-100"
                />
                <input
                  disabled={!editable}
                  value={epochLabel}
                  onChange={(e) => setEpochLabel(e.target.value)}
                  placeholder="Epoch label"
                  className="rounded-xl border border-white/10 bg-ink-950 px-2.5 py-2 text-xs text-silver-100"
                />
              </div>
              {editable && (
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-electric-500 px-4 py-2 text-xs font-medium text-ink-950 hover:bg-electric-400"
                >
                  <Save size={14} /> Save foundation
                </button>
              )}
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
