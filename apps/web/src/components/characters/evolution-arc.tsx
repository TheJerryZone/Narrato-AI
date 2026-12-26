"use client";

import { useState } from "react";
import { Develop } from "@/components/characters/assistant";
import { humanize, options, type ArcRead, type FieldSpec, type StateRead, type Values } from "@/components/characters/characters-client";
import { ConfirmButton, Empty, pick, RecordForm, Scene, send, useCharacterPath, useStudio } from "@/components/characters/kit";
import { Button } from "@/components/ui/button";

const ARC_KINDS = [{ value: "heros_journey", label: "Hero’s journey" }, ...options("redemption", "corruption", "tragedy", "revenge", "coming_of_age", "transformation", "breakdown"), { value: "custom", label: "Your own structure" }];
const STATE_KINDS = [...options("origin", "beginning", "turning_point"), { value: "internal_change", label: "Inner change" }, { value: "external_change", label: "Outer change" }, { value: "moral_change", label: "Moral change" }, { value: "relationship_change", label: "Relationship change" }, ...options("decision"), { value: "final", label: "Final state" }];

/** Text facts that differ between the profile saved with a state and the current one. */
export function profileChanges(then: Values, now: Values): { label: string; before: string; after: string }[] {
  const flat = (value: unknown): string => Array.isArray(value) ? value.join(", ") : value && typeof value === "object" ? String((value as Values).level ?? "") : String(value ?? "");
  const rows: { label: string; before: string; after: string }[] = [];
  for (const section of ["identity", "personality", "dimensions", "psychology", "purpose", "appearance", "voice"]) {
    const a = (then[section] ?? {}) as Values;
    const b = (now[section] ?? {}) as Values;
    for (const key of new Set([...Object.keys(a), ...Object.keys(b)])) {
      if (flat(a[key]) !== flat(b[key])) rows.push({ label: humanize(key), before: flat(a[key]), after: flat(b[key]) });
    }
  }
  return rows;
}

function Then({ state }: { state: StateRead }) {
  const { dossier } = useStudio();
  const rows = profileChanges(state.profile_snapshot as Values, dossier.profile as unknown as Values);
  if (!rows.length) return <p className="mt-3 text-sm text-silver-400">Their profile has not changed since this was recorded.</p>;
  return (
    <dl className="mt-4 divide-y divide-white/10 border-y border-white/10 text-sm">
      {rows.map((r) => <div key={r.label} className="grid gap-1 py-3 sm:grid-cols-[9rem_1fr_1fr] sm:gap-5"><dt className="text-silver-500">{r.label}</dt><dd className="break-words text-silver-400"><span className="sr-only">Then: </span>{r.before || "Not set"}</dd><dd className="break-words text-silver-50"><span className="sr-only">Now: </span>{r.after || "Not set"}</dd></div>)}
    </dl>
  );
}

function Arc({ arc }: { arc: ArcRead }) {
  const { entities, can, refresh } = useStudio();
  const path = useCharacterPath();
  const [open, setOpen] = useState<string | null>(null);
  const [comparing, setComparing] = useState<string | null>(null);
  const states = [...arc.states].sort((a, b) => a.position - b.position);
  const fields: FieldSpec[] = [
    { key: "title", label: "What happens", kind: "text", required: true },
    { key: "kind", label: "Kind of moment", kind: "select", required: true, options: STATE_KINDS },
    { key: "description", label: "Description", kind: "long", wide: true },
    { key: "inner_state", label: "Who they are inside", kind: "long", wide: true },
    { key: "outer_state", label: "What others see", kind: "long", wide: true },
    { key: "story_label", label: "Story", kind: "text" },
    { key: "chapter_label", label: "Chapter", kind: "text" },
    { key: "event_entity_id", label: "Historical event", kind: "select", options: entities.filter((e) => e.entity_type === "historical_event").map((e) => ({ value: e.id, label: e.name })) },
    { key: "sort_key", label: "Time on the timeline", kind: "number" },
    { key: "position", label: "Place in the arc", kind: "number", required: true },
  ];
  const done = async () => { await refresh(); setOpen(null); };
  return (
    <article>
      {open === "arc" ? <ArcForm arc={arc} onClose={() => setOpen(null)} /> : (
        <>
          <p className="text-sm text-amber-300">{arc.kind === "custom" ? arc.custom_kind : ARC_KINDS.find((k) => k.value === arc.kind)?.label}<span className="text-silver-500">, {arc.canon_status}</span></p>
          <h3 className="mt-1 break-words font-display text-3xl text-silver-50">{arc.title}</h3>
          {arc.premise && <p className="mt-2 max-w-prose text-base leading-7 text-silver-400">{arc.premise}</p>}
          {can.edit && <div className="flex gap-5"><button type="button" className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => setOpen("arc")}>Edit arc</button><ConfirmButton label="Delete arc" question="Delete the arc and its moments?" onConfirm={async () => { await send(`${path}/arcs/${arc.id}`, "DELETE"); await done(); }} /></div>}
        </>
      )}
      <ol className="mt-7 border-l border-white/15">
        {states.map((s) => (
          <li key={s.id} className="relative pb-9 pl-6 sm:pl-9">
            <span aria-hidden="true" className={`absolute -left-[5px] top-2 size-[9px] rotate-45 ${["turning_point", "decision", "final"].includes(s.kind) ? "bg-amber-400" : "bg-silver-500"}`} />
            {open === s.id ? <RecordForm fields={fields} initial={pick(s, fields)} onCancel={() => setOpen(null)} onSubmit={async (v) => { await send(`${path}/states/${s.id}`, "PUT", { ...v, arc_id: arc.id, expected_version: s.version }); await done(); }} /> : (
              <>
                <p className="text-xs text-silver-500">{[STATE_KINDS.find((k) => k.value === s.kind)?.label, s.story_label, s.chapter_label, entities.find((e) => e.id === s.event_entity_id)?.name].filter(Boolean).join(", ")}</p>
                <h4 className="mt-0.5 break-words font-display text-2xl text-silver-50">{s.title}</h4>
                {s.description && <p className="mt-1 max-w-prose text-sm leading-6 text-silver-200">{s.description}</p>}
                {s.inner_state && <p className="mt-2 max-w-prose text-sm leading-6 text-silver-400"><span className="text-silver-500">Inside: </span>{s.inner_state}</p>}
                {s.outer_state && <p className="mt-1 max-w-prose text-sm leading-6 text-silver-400"><span className="text-silver-500">Outside: </span>{s.outer_state}</p>}
                <div className="flex flex-wrap gap-x-5"><button type="button" aria-expanded={comparing === s.id} className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => setComparing(comparing === s.id ? null : s.id)}>Compare with now</button>
                  {can.edit && <><button type="button" className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => setOpen(s.id)}>Edit</button><ConfirmButton label="Delete" question="Delete this moment?" onConfirm={async () => { await send(`${path}/states/${s.id}`, "DELETE"); await done(); }} /></>}</div>
                {comparing === s.id && <Then state={s} />}
              </>
            )}
          </li>
        ))}
        {can.create && <li className="pl-6 sm:pl-9">{open === "new" ? <RecordForm fields={fields} initial={{ kind: states.length ? "turning_point" : "beginning", position: (states.at(-1)?.position ?? -1) + 1 }} submitLabel="Add moment" onCancel={() => setOpen(null)} onSubmit={async (v) => { await send(`${path}/states`, "POST", { ...v, arc_id: arc.id }); await done(); }} /> : <Button size="sm" variant="secondary" onClick={() => setOpen("new")}>Add a moment</Button>}</li>}
      </ol>
    </article>
  );
}

function ArcForm({ arc, onClose }: { arc?: ArcRead; onClose: () => void }) {
  const { can, refresh } = useStudio();
  const path = useCharacterPath();
  const fields: FieldSpec[] = [
    { key: "title", label: "Title", kind: "text", required: true },
    { key: "kind", label: "Shape", kind: "select", required: true, options: ARC_KINDS },
    { key: "custom_kind", label: "Name of your own structure", kind: "text", hint: "Only needed for your own structure" },
    { key: "canon_status", label: "Status", kind: "select", required: true, options: options("draft", "canon", "retconned").filter((o) => can.approve || o.value !== "canon") },
    { key: "premise", label: "Premise", kind: "long", wide: true },
  ];
  return <RecordForm fields={fields} initial={arc ? pick(arc, fields) : { kind: "transformation", canon_status: "draft" }} submitLabel={arc ? "Save" : "Start arc"} onCancel={onClose} onSubmit={async (v) => { if (arc) await send(`${path}/arcs/${arc.id}`, "PUT", { ...v, expected_version: arc.version }); else await send(`${path}/arcs`, "POST", v); await refresh(); onClose(); }} />;
}

export function EvolutionArc() {
  const { dossier, can } = useStudio();
  const [adding, setAdding] = useState(false);
  return (
    <Scene title="Evolution Arc" intro="How they change. Each moment keeps a copy of who they were, so you can compare." action={can.create && <Button size="sm" onClick={() => setAdding(true)}>Start an arc</Button>}>
      {adding && <div className="mb-10"><ArcForm onClose={() => setAdding(false)} /></div>}
      {!dossier.arcs.length && !adding && <Empty>No arc yet. Decide where they begin and where they end, then find the moment that turns them.</Empty>}
      <div className="space-y-16">{dossier.arcs.map((a) => <Arc key={a.id} arc={a} />)}</div>
      <Develop task="arc" label="Propose an arc" />
    </Scene>
  );
}
