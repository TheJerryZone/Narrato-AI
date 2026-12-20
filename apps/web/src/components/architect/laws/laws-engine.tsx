"use client";

import { Cpu, Plus, Scale, Sparkles } from "lucide-react";
import { useMemo, useState } from "react";
import {
  architectFetch,
  type EntityRead,
} from "@/components/architect/architect-client";

export function LawsEngine({
  universeId,
  entities,
  editable,
  onSelectEntity,
  onRefresh,
}: {
  universeId: string;
  entities: EntityRead[];
  editable: boolean;
  onSelectEntity: (entityId: string) => void;
  onRefresh: () => Promise<void>;
}) {
  const rules = useMemo(() => entities.filter((e) => e.entity_type === "rule"), [entities]);
  const magicSystems = useMemo(
    () => entities.filter((e) => e.entity_type === "magic_system"),
    [entities],
  );
  const techSystems = useMemo(
    () => entities.filter((e) => e.entity_type === "technology_system"),
    [entities],
  );

  const [kind, setKind] = useState<"rule" | "magic_system" | "technology_system">("rule");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("physical");
  const [statement, setStatement] = useState("");
  const [costs, setCosts] = useState("");
  const [limitations, setLimitations] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const attributes =
        kind === "rule"
          ? {
              rule_category: category,
              statement: statement.trim() || undefined,
              violation_consequences: costs.trim() || undefined,
            }
          : kind === "magic_system"
            ? {
                source_of_power: statement.trim() || undefined,
                costs: costs.trim() || undefined,
                limitations: limitations.trim() || undefined,
              }
            : {
                available_technology: statement.trim() || undefined,
                energy_sources: costs.trim() || undefined,
                limitations: limitations.trim() || undefined,
              };
      await architectFetch(`universes/${universeId}/entities`, {
        method: "POST",
        body: JSON.stringify({
          entity_type: kind,
          name: name.trim(),
          summary: statement.trim().slice(0, 480) || null,
          attributes,
        }),
      });
      setName("");
      setStatement("");
      setCosts("");
      setLimitations("");
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save law");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
      <div className="space-y-6">
        <section>
          <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
            <Scale size={12} /> Laws & Axioms ({rules.length})
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {rules.length === 0 ? (
              <p className="col-span-full rounded-2xl border border-white/[0.06] bg-ink-900/40 p-5 text-xs text-silver-500">
                No fundamental laws recorded yet.
              </p>
            ) : (
              rules.map((r) => {
                const attrs = (r.attributes ?? {}) as Record<string, string | undefined>;
                return (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() => onSelectEntity(r.id)}
                    className="rounded-2xl border border-white/[0.07] bg-ink-900/60 p-4 text-left transition hover:border-electric-400/40"
                  >
                    <span className="font-mono text-[10px] uppercase text-electric-300">
                      {(attrs.rule_category || "custom").replaceAll("_", " ")}
                    </span>
                    <h4 className="mt-1 font-display text-lg text-silver-50">{r.name}</h4>
                    <p className="mt-1 line-clamp-3 text-xs text-silver-400">
                      {attrs.statement || r.summary || "No statement defined yet."}
                    </p>
                  </button>
                );
              })
            )}
          </div>
        </section>

        <section>
          <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.2em] text-violet-300 uppercase">
            <Sparkles size={12} /> Magic Systems ({magicSystems.length})
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {magicSystems.map((m) => {
              const attrs = (m.attributes ?? {}) as Record<string, string | undefined>;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => onSelectEntity(m.id)}
                  className="rounded-2xl border border-white/[0.07] bg-ink-900/60 p-4 text-left transition hover:border-violet-400/40"
                >
                  <h4 className="font-display text-lg text-silver-50">{m.name}</h4>
                  {attrs.source_of_power && (
                    <p className="mt-1 text-xs text-silver-300">
                      <span className="text-silver-500">Source:</span> {attrs.source_of_power}
                    </p>
                  )}
                  {attrs.costs && (
                    <p className="mt-1 text-xs text-silver-400">
                      <span className="text-silver-500">Cost:</span> {attrs.costs}
                    </p>
                  )}
                </button>
              );
            })}
            {magicSystems.length === 0 && (
              <p className="col-span-full rounded-2xl border border-white/[0.06] bg-ink-900/40 p-5 text-xs text-silver-500">
                No magic or supernatural systems defined yet.
              </p>
            )}
          </div>
        </section>

        <section>
          <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.2em] text-sky-300 uppercase">
            <Cpu size={12} /> Technology Systems ({techSystems.length})
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {techSystems.map((t) => {
              const attrs = (t.attributes ?? {}) as Record<string, string | undefined>;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => onSelectEntity(t.id)}
                  className="rounded-2xl border border-white/[0.07] bg-ink-900/60 p-4 text-left transition hover:border-sky-400/40"
                >
                  <h4 className="font-display text-lg text-silver-50">{t.name}</h4>
                  {attrs.available_technology && (
                    <p className="mt-1 text-xs text-silver-300">{attrs.available_technology}</p>
                  )}
                  {attrs.limitations && (
                    <p className="mt-1 text-xs text-silver-400">
                      <span className="text-silver-500">Limit:</span> {attrs.limitations}
                    </p>
                  )}
                </button>
              );
            })}
            {techSystems.length === 0 && (
              <p className="col-span-full rounded-2xl border border-white/[0.06] bg-ink-900/40 p-5 text-xs text-silver-500">
                No technology systems defined yet.
              </p>
            )}
          </div>
        </section>
      </div>

      {editable && (
        <form
          onSubmit={handleCreate}
          className="h-fit rounded-[26px] border border-white/[0.07] bg-ink-900/60 p-5 space-y-3"
        >
          <p className="font-mono text-[10px] tracking-[0.2em] text-electric-300 uppercase">
            Establish law or system
          </p>
          {error && (
            <p className="rounded-lg bg-rose-500/15 px-3 py-2 text-xs text-rose-200">{error}</p>
          )}
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value as typeof kind)}
            className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
          >
            <option value="rule">World Rule / Axiom</option>
            <option value="magic_system">Magic System</option>
            <option value="technology_system">Technology System</option>
          </select>
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Name of law or system"
            className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
          />
          {kind === "rule" && (
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            >
              {[
                "physical",
                "magic",
                "technology",
                "supernatural",
                "social",
                "political",
                "economic",
                "temporal",
                "dimensional",
                "life_death",
                "reality",
                "custom",
              ].map((cat) => (
                <option key={cat} value={cat}>
                  {cat.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          )}
          <textarea
            rows={3}
            value={statement}
            onChange={(e) => setStatement(e.target.value)}
            placeholder={
              kind === "rule"
                ? "The law itself..."
                : kind === "magic_system"
                  ? "Source of power..."
                  : "Available technology..."
            }
            className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
          />
          <input
            value={costs}
            onChange={(e) => setCosts(e.target.value)}
            placeholder={
              kind === "rule"
                ? "Consequences of violation"
                : kind === "magic_system"
                  ? "Costs / price of use"
                  : "Energy sources"
            }
            className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
          />
          {kind !== "rule" && (
            <input
              value={limitations}
              onChange={(e) => setLimitations(e.target.value)}
              placeholder="Limitations & restrictions"
              className="w-full rounded-xl border border-white/10 bg-ink-950 px-3 py-2 text-xs text-silver-100"
            />
          )}
          <button
            type="submit"
            disabled={busy}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-electric-500 px-4 py-2 text-xs font-medium text-ink-950 hover:bg-electric-400"
          >
            <Plus size={14} /> Establish law
          </button>
        </form>
      )}
    </div>
  );
}
