"use client";

import { useEffect, useState } from "react";
import { architectFetch, ENTITY_TYPE_META, type RelationshipRead, type RelationshipTypeRead } from "@/components/architect/architect-client";
import type { FieldSpec, Values } from "@/components/characters/characters-client";
import { ConfirmButton, RecordForm, send, useStudio } from "@/components/characters/kit";
import { Button } from "@/components/ui/button";

let typeCache: RelationshipTypeRead[] | null = null;
export function useRelationshipTypes() {
  const [types, setTypes] = useState<RelationshipTypeRead[]>(typeCache ?? []);
  useEffect(() => {
    if (typeCache) return;
    let live = true;
    architectFetch<RelationshipTypeRead[]>("relationship-types").then((loaded) => { typeCache = loaded; if (live) setTypes(loaded); }).catch(() => {});
    return () => { live = false; };
  }, []);
  return types;
}

export function relationLabel(relation: RelationshipRead, viewerId: string, types: RelationshipTypeRead[]): string {
  if (relation.label) return relation.label;
  const spec = types.find((t) => t.key === relation.relationship_type);
  if (!spec) return relation.relationship_type.replaceAll("_", " ");
  return relation.is_directional && relation.target.id === viewerId ? (spec.inverse_label ?? spec.label) : spec.label;
}

export function WorldTies() {
  const { dossier, entities, universeId, can, refresh } = useStudio();
  const types = useRelationshipTypes();
  const [target, setTarget] = useState("");
  const [adding, setAdding] = useState(false);
  const me = dossier.entity.id;
  const others = entities.filter((e) => e.entity_type !== "character");
  const targetType = others.find((e) => e.id === target)?.entity_type;
  const usable = types.filter((t) => targetType && (!t.source_types || t.source_types.includes("character")) && (!t.target_types || t.target_types.includes(targetType)));
  const fields: FieldSpec[] = [
    { key: "relationship_type", label: "How they are tied", kind: "select", required: true, options: usable.map((t) => ({ value: t.key, label: t.label })) },
    { key: "label", label: "In your own words", kind: "text" },
    { key: "description", label: "Details", kind: "long", wide: true },
  ];
  const add = async (values: Values) => {
    await send(`universes/${universeId}/relationships`, "POST", { ...values, source_entity_id: me, target_entity_id: target });
    await refresh();
    setAdding(false);
    setTarget("");
  };
  return (
    <div>
      <p className="max-w-prose text-sm leading-6 text-silver-400">Where they come from, whom they serve, what they speak, which laws bind them. These point at records in the Universe Architect.</p>
      <ul className="mt-6 divide-y divide-white/10">
        {dossier.ties.map((tie) => {
          const other = tie.source.id === me ? tie.target : tie.source;
          return (
            <li key={tie.id} className="flex flex-wrap items-baseline justify-between gap-3 py-4">
              <div className="min-w-0">
                <p className="text-sm text-silver-400">{relationLabel(tie, me, types)}</p>
                <p className="break-words font-display text-xl text-silver-50">{other.name}</p>
                <p className="text-xs text-silver-500">{ENTITY_TYPE_META[other.entity_type].label}</p>
                {tie.description && <p className="mt-1 max-w-prose text-sm text-silver-400">{tie.description}</p>}
              </div>
              {can.edit && <ConfirmButton label="Remove" question="Remove this tie?" onConfirm={async () => { await send(`universes/${universeId}/relationships/${tie.id}`, "DELETE"); await refresh(); }} />}
            </li>
          );
        })}
      </ul>
      {!dossier.ties.length && <p className="text-sm text-silver-400">Not tied to anything in the world yet.</p>}
      {can.create && !adding && others.length > 0 && <Button className="mt-6" size="sm" variant="secondary" onClick={() => setAdding(true)}>Tie to the world</Button>}
      {adding && (
        <div className="mt-6 space-y-6">
          <label className="block text-sm text-silver-400">Record
            <select value={target} onChange={(e) => setTarget(e.target.value)} className="mt-2 min-h-11 w-full rounded-xl border border-white/10 bg-ink-900 px-3.5 text-sm text-silver-50">
              <option value="">Choose a record</option>
              {others.map((e) => <option key={e.id} value={e.id}>{e.name} ({ENTITY_TYPE_META[e.entity_type].label})</option>)}
            </select>
          </label>
          {target ? <RecordForm key={target} fields={fields} initial={{ relationship_type: usable[0]?.key }} submitLabel="Add tie" onSubmit={add} onCancel={() => setAdding(false)} /> : <Button size="sm" variant="ghost" onClick={() => setAdding(false)}>Cancel</Button>}
        </div>
      )}
      {!others.length && <p className="mt-4 text-sm text-silver-400">Create worlds, civilizations or languages in the World Forge first.</p>}
    </div>
  );
}
