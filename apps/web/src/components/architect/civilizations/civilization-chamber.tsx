"use client";

import { Crown, Link2, Plus } from "lucide-react";
import { useMemo, useState } from "react";
import {
  architectFetch,
  type EntityRead,
  type RelationshipRead,
  type RelationshipTypeRead,
} from "@/components/architect/architect-client";

const DIPLOMATIC_TYPES = new Set([
  "alliance",
  "rivalry",
  "war",
  "trade_agreement",
  "disputed_border",
  "secret_agreement",
  "vassal_of",
  "governs",
]);

export function CivilizationChamber({
  universeId,
  entities,
  relationships,
  relationshipTypes,
  editable,
  onSelectEntity,
  onRefresh,
}: {
  universeId: string;
  entities: EntityRead[];
  relationships: RelationshipRead[];
  relationshipTypes: RelationshipTypeRead[];
  editable: boolean;
  onSelectEntity: (entityId: string) => void;
  onRefresh: () => Promise<void>;
}) {
  const civilizations = useMemo(
    () => entities.filter((e) => e.entity_type === "civilization"),
    [entities],
  );
  const cultures = useMemo(
    () => entities.filter((e) => e.entity_type === "culture"),
    [entities],
  );
  const languages = useMemo(
    () => entities.filter((e) => e.entity_type === "language"),
    [entities],
  );
  const diplomaticRels = useMemo(
    () => relationships.filter((r) => DIPLOMATIC_TYPES.has(r.relationship_type)),
    [relationships],
  );

  const [name, setName] = useState("");
  const [kind, setKind] = useState("kingdom");
  const [government, setGovernment] = useState("");
  const [economy, setEconomy] = useState("");
  const [summary, setSummary] = useState("");
  const [srcId, setSrcId] = useState("");
  const [tgtId, setTgtId] = useState("");
  const [relType, setRelType] = useState("alliance");
  const [relLabel, setRelLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreateCiv = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await architectFetch(`universes/${universeId}/entities`, {
        method: "POST",
        body: JSON.stringify({
          entity_type: "civilization",
          name: name.trim(),
          summary: summary.trim() || null,
          attributes: {
            civilization_kind: kind,
            government: government.trim() || undefined,
            economy: economy.trim() || undefined,
          },
        }),
      });
      setName("");
      setGovernment("");
      setEconomy("");
      setSummary("");
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create civilization");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateRel = async (e: React.FormEvent) => {
    e.preventDefault();
    const s = srcId || civilizations[0]?.id;
    const t = tgtId || civilizations[1]?.id;
    if (!s || !t || s === t) return;
    setBusy(true);
    setError(null);
    try {
      await architectFetch(`universes/${universeId}/relationships`, {
        method: "POST",
        body: JSON.stringify({
          source_entity_id: s,
          target_entity_id: t,
          relationship_type: relType,
          label: relLabel.trim() || null,
        }),
      });
      setRelLabel("");
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not link civilizations");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
          {civilizations.length === 0 ? (
            <div className="col-span-full rounded-[26px] border border-white/[0.07] bg-ink-900/40 p-10 text-center">
              <Crown size={24} className="mx-auto text-amber-300" />
              <p className="mt-3 font-display text-xl text-silver-100">
                No civilizations founded yet
              </p>
              <p className="mt-1 text-xs text-silver-400">
                Establish empires, kingdoms, guilds, or clans and map their alliances, rivalries, and trade treaties.
              </p>
            </div>
          ) : (
            civilizations.map((civ) => {
              const attrs = (civ.attributes ?? {}) as Record<string, string | undefined>;
              return (
                <button
                  key={civ.id}
                  type="button"
                  onClick={() => onSelectEntity(civ.id)}
                  className="rounded-2xl border border-white/[0.07] bg-ink-900/60 p-5 text-left transition hover:border-amber-400/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] tracking-[0.16em] text-amber-300 uppercase">
                      {(attrs.civilization_kind || "civilization").replaceAll("_", " ")}
                    </span>
                    <span className="rounded-full border border-white/10 px-2 py-0.5 font-mono text-[10px] uppercase text-silver-400">
                      {civ.canon_status}
                    </span>
                  </div>
                  <h4 className="mt-1.5 font-display text-xl text-silver-50">{civ.name}</h4>
                  {civ.summary && (
                    <p className="mt-1 line-clamp-2 text-xs text-silver-400">{civ.summary}</p>
                  )}
                  <dl className="mt-3 grid grid-cols-2 gap-2 border-t border-white/[0.06] pt-3 text-[11px]">
                    {attrs.government && (
                      <div>
                        <dt className="text-silver-500">Government</dt>
                        <dd className="text-silver-200">{attrs.government}</dd>
                      </div>
                    )}
                    {attrs.economy && (
                      <div>
                        <dt className="text-silver-500">Economy</dt>
                        <dd className="truncate text-silver-200">{attrs.economy}</dd>
                      </div>
                    )}
                  </dl>
                </button>
              );
            })
          )}
        </div>

        <div className="rounded-[26px] border border-white/[0.07] bg-ink-900/50 p-5">
          <p className="font-mono text-[10px] tracking-[0.2em] text-amber-300 uppercase">
            Political & Diplomatic Network ({diplomaticRels.length})
          </p>
          {diplomaticRels.length === 0 ? (
            <p className="mt-2 text-xs text-silver-500">
              No political relationships established yet.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {diplomaticRels.map((rel) => (
                <li
                  key={rel.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5 text-xs"
                >
                  <span className="text-silver-100">
                    <button
                      type="button"
                      onClick={() => onSelectEntity(rel.source.id)}
                      className="font-medium hover:text-amber-300"
                    >
                      {rel.source.name}
                    </button>
                    <span className="mx-2 rounded-md bg-amber-400/15 px-2 py-0.5 font-mono text-[10px] text-amber-200">
                      {rel.label || rel.relationship_type.replaceAll("_", " ")}
                    </span>
                    <button
                      type="button"
                      onClick={() => onSelectEntity(rel.target.id)}
                      className="font-medium hover:text-amber-300"
                    >
                      {rel.target.name}
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {(cultures.length > 0 || languages.length > 0) && (
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-2xl border border-white/[0.07] bg-ink-900/40 p-4">
              <p className="font-mono text-[10px] text-silver-400 uppercase">
                Cultures ({cultures.length})
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {cultures.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => onSelectEntity(c.id)}
                    className="rounded-lg border border-white/10 px-2.5 py-1 text-xs text-silver-200 hover:border-amber-300/40"
                  >
                    {c.name}
                  </button>
                ))}
              </div>
            </div>
            <div className="rounded-2xl border border-white/[0.07] bg-ink-900/40 p-4">
              <p className="font-mono text-[10px] text-silver-400 uppercase">
                Languages ({languages.length})
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {languages.map((l) => (
                  <button
                    key={l.id}
                    type="button"
                    onClick={() => onSelectEntity(l.id)}
                    className="rounded-lg border border-white/10 px-2.5 py-1 text-xs text-silver-200 hover:border-amber-300/40"
                  >
                    {l.name}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {editable && (
        <div className="flex flex-col gap-4">
          {error && (
            <p className="rounded-xl bg-rose-500/15 px-3 py-2 text-xs text-rose-200">
              {error}
            </p>
          )}
          <form
            onSubmit={handleCreateCiv}
            className="rounded-[26px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-3"
          >
            <p className="font-mono text-[10px] tracking-[0.2em] text-amber-300 uppercase">
              Found civilization
            </p>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Civilization name"
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            />
            <select
              value={kind}
              onChange={(e) => setKind(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            >
              {["empire", "kingdom", "republic", "federation", "theocracy", "city_state", "tribe", "clan", "guild", "other"].map(
                (k) => (
                  <option key={k} value={k}>
                    {k.replaceAll("_", " ")}
                  </option>
                ),
              )}
            </select>
            <input
              value={government}
              onChange={(e) => setGovernment(e.target.value)}
              placeholder="Government structure"
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            />
            <input
              value={economy}
              onChange={(e) => setEconomy(e.target.value)}
              placeholder="Economic foundation"
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            />
            <textarea
              rows={2}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Origin, culture, or core traits"
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            />
            <button
              type="submit"
              disabled={busy}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-amber-400 px-4 py-2 text-xs font-medium text-ink-950 transition hover:bg-amber-300"
            >
              <Plus size={14} /> Create civilization
            </button>
          </form>

          {civilizations.length >= 2 && (
            <form
              onSubmit={handleCreateRel}
              className="rounded-[26px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-3"
            >
              <p className="font-mono text-[10px] tracking-[0.2em] text-amber-300 uppercase">
                Establish diplomatic link
              </p>
              <select
                value={srcId || civilizations[0]?.id}
                onChange={(e) => setSrcId(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              >
                {civilizations.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <select
                value={relType}
                onChange={(e) => setRelType(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              >
                {relationshipTypes
                  .filter((rt) => DIPLOMATIC_TYPES.has(rt.key))
                  .map((rt) => (
                    <option key={rt.key} value={rt.key}>
                      {rt.label}
                    </option>
                  ))}
              </select>
              <select
                value={tgtId || civilizations[1]?.id}
                onChange={(e) => setTgtId(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              >
                {civilizations.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <input
                value={relLabel}
                onChange={(e) => setRelLabel(e.target.value)}
                placeholder="Treaty or rivalry name (optional)"
                className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
              />
              <button
                type="submit"
                disabled={busy}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-amber-400/40 bg-amber-400/15 px-4 py-2 text-xs font-medium text-amber-200 hover:bg-amber-400/25"
              >
                <Link2 size={14} /> Link civilizations
              </button>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
