"use client";

import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, type SimulationNodeDatum } from "d3-force";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { architectFetch } from "@/components/architect/architect-client";
import { Develop } from "@/components/characters/assistant";
import { options, type CharacterRelation, type FieldSpec, type Values } from "@/components/characters/characters-client";
import { ConfirmButton, Empty, pick, RecordForm, Scene, send, useStudio } from "@/components/characters/kit";
import { relationLabel, useRelationshipTypes } from "@/components/characters/world-ties";
import { Button } from "@/components/ui/button";

interface Node extends SimulationNodeDatum { id: string; name: string }
const W = 720;
const H = 420;

function trustColor(trust: number | null | undefined) {
  if (trust == null) return "#727b94";
  return trust < 35 ? "#ff6b7d" : trust > 65 ? "#4fd1a5" : "#f5b454";
}

function Web({ relations, onSelect }: { relations: CharacterRelation[]; onSelect: (id: string) => void }) {
  const { universeId, dossier } = useStudio();
  const router = useRouter();
  const me = dossier.entity.id;
  const nodes = useMemo(() => {
    const people = new Map<string, Node>([[me, { id: me, name: dossier.entity.name }]]);
    for (const { relationship: r } of relations) for (const p of [r.source, r.target]) if (!people.has(p.id)) people.set(p.id, { id: p.id, name: p.name });
    const all = [...people.values()];
    const sim = forceSimulation(all)
      .force("link", forceLink<Node, { source: string | Node; target: string | Node }>(relations.map((r) => ({ source: r.relationship.source.id, target: r.relationship.target.id }))).id((d) => d.id).distance(150))
      .force("charge", forceManyBody().strength(-520)).force("center", forceCenter(W / 2, H / 2)).force("collide", forceCollide(56)).stop();
    for (let i = 0; i < 220; i++) sim.tick();
    return new Map(all.map((n) => [n.id, { ...n, x: Math.max(70, Math.min(W - 70, n.x ?? 0)), y: Math.max(36, Math.min(H - 48, n.y ?? 0)) }]));
  }, [relations, me, dossier.entity.name]);
  const xs = [...nodes.values()].map((n) => n.x);
  const ys = [...nodes.values()].map((n) => n.y);
  const width = Math.max(340, Math.max(...xs) - Math.min(...xs) + 170);
  const height = Math.max(240, Math.max(...ys) - Math.min(...ys) + 110);
  const left = (Math.max(...xs) + Math.min(...xs) - width) / 2;
  const top = (Math.max(...ys) + Math.min(...ys) - height) / 2 + 8;
  const go = (id: string) => { if (id !== me) router.push(`/universes/${universeId}/characters/${id}`); };
  return (
    <div className="-mx-4 overflow-x-auto sm:mx-0">
      <svg viewBox={`${left} ${top} ${width} ${height}`} role="group" aria-label="Relationship map" className="mx-auto max-h-[28rem] w-full" style={{ minWidth: Math.min(width, 520) }}>
        {relations.map(({ relationship: r, perspectives }) => {
          const a = nodes.get(r.source.id);
          const b = nodes.get(r.target.id);
          if (!a || !b) return null;
          const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
          const side = (id: string) => trustColor(perspectives.find((p) => p.character_id === id)?.trust);
          const mine = a.id === me || b.id === me;
          return (
            <g key={r.id} opacity={mine ? 1 : 0.35} className={mine ? "cursor-pointer" : undefined} onClick={mine ? () => onSelect(r.id) : undefined}>
              <line x1={a.x} y1={a.y} x2={mid.x} y2={mid.y} stroke={side(a.id)} strokeWidth={2} />
              <line x1={mid.x} y1={mid.y} x2={b.x} y2={b.y} stroke={side(b.id)} strokeWidth={2} />
              <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="transparent" strokeWidth={22} />
            </g>
          );
        })}
        {[...nodes.values()].map((n) => (
          <g key={n.id} transform={`translate(${n.x},${n.y})`} role={n.id === me ? undefined : "link"} tabIndex={n.id === me ? undefined : 0} aria-label={n.id === me ? undefined : `Open ${n.name}`} className={n.id === me ? undefined : "cursor-pointer"} onClick={() => go(n.id)} onKeyDown={(e) => { if (e.key === "Enter") go(n.id); }}>
            <circle r={n.id === me ? 24 : 18} fill={n.id === me ? "#f5b454" : "#1a2240"} stroke="#05070f" strokeWidth={5} />
            <text textAnchor="middle" dy="0.36em" fontSize={17} fill={n.id === me ? "#05070f" : "#d5dae6"} style={{ fontFamily: "var(--font-instrument-serif)" }}>{n.name.charAt(0)}</text>
            <text textAnchor="middle" y={n.id === me ? 43 : 37} fontSize={14} fill="#d5dae6">{n.name.length > 20 ? `${n.name.slice(0, 19)}…` : n.name}</text>
          </g>
        ))}
      </svg>
      <p className="px-4 text-xs text-silver-500 sm:px-0">Each half of a line is that person’s trust: green is high, amber is uneasy, red is low, grey is unknown.</p>
    </div>
  );
}

const VIEW_FIELDS: FieldSpec[] = [
  { key: "perceived_as", label: "They see the other as", kind: "text" },
  { key: "trust", label: "Trust, 0 to 100", kind: "number" },
  { key: "feelings", label: "Feelings", kind: "long", wide: true },
  { key: "hidden_truth", label: "What they are hiding", kind: "long", wide: true },
];
const EVENT_FIELDS: FieldSpec[] = [
  { key: "title", label: "What happened", kind: "text", required: true },
  { key: "status_after", label: "Where it left them", kind: "text" },
  { key: "description", label: "Details", kind: "long", wide: true },
  { key: "display_date", label: "When", kind: "text" },
  { key: "sort_key", label: "Time on the timeline", kind: "number" },
  { key: "is_secret", label: "Others do not know about this", kind: "check" },
];

function Side({ relation, person, other }: { relation: CharacterRelation; person: { id: string; name: string }; other: string }) {
  const { universeId, can, refresh } = useStudio();
  const [editing, setEditing] = useState(false);
  const view = relation.perspectives.find((p) => p.character_id === person.id);
  if (editing) return <RecordForm fields={VIEW_FIELDS} initial={view ? pick(view, VIEW_FIELDS) : {}} onCancel={() => setEditing(false)} onSubmit={async (v) => { await send(`universes/${universeId}/character-relations/${relation.relationship.id}/perspectives/${person.id}`, "PUT", { ...v, expected_version: view?.version ?? 0 }); await refresh(); setEditing(false); }} />;
  return (
    <div className="min-w-0">
      <h4 className="text-sm text-silver-500">{person.name} sees {other} as</h4>
      <p className="mt-1 break-words font-display text-2xl text-silver-50">{view?.perceived_as ?? "Not written"}</p>
      {view?.trust != null && <p className="mt-1 text-sm" style={{ color: trustColor(view.trust) }}>Trust {view.trust} of 100</p>}
      {view?.feelings && <p className="mt-2 text-sm leading-6 text-silver-200">{view.feelings}</p>}
      {view?.hidden_truth && <p className="mt-2 border-l-4 border-double border-amber-400 pl-3 text-sm leading-6 text-silver-200"><span className="text-amber-400">Hiding: </span>{view.hidden_truth}</p>}
      {can.edit && <button type="button" className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => setEditing(true)}>{view ? "Edit this side" : "Write this side"}</button>}
    </div>
  );
}

function Relation({ relation, selected }: { relation: CharacterRelation; selected: boolean }) {
  const { universeId, dossier, can, refresh } = useStudio();
  const types = useRelationshipTypes();
  const [open, setOpen] = useState<string | null>(null);
  const r = relation.relationship;
  const me = dossier.entity.id;
  const other = r.source.id === me ? r.target : r.source;
  const base = `universes/${universeId}/character-relations/${r.id}/events`;
  const events = [...relation.events].sort((a, b) => (a.sort_key ?? Infinity) - (b.sort_key ?? Infinity) || a.created_at.localeCompare(b.created_at));
  const done = async () => { await refresh(); setOpen(null); };
  return (
    <article id={`relation-${r.id}`} className={`scroll-mt-24 border-t pt-6 ${selected ? "border-amber-400" : "border-white/10"}`}>
      <p className="text-sm text-amber-300">{relationLabel(r, me, types)}</p>
      <h3 className="break-words font-display text-3xl text-silver-50"><Link href={`/universes/${universeId}/characters/${other.id}`} className="hover:text-amber-300">{other.name}</Link></h3>
      {r.description && <p className="mt-2 max-w-prose text-sm leading-6 text-silver-400">{r.description}</p>}
      <div className="mt-6 grid gap-8 md:grid-cols-2">
        <Side relation={relation} person={{ id: me, name: dossier.entity.name }} other={other.name} />
        <Side relation={relation} person={other} other={dossier.entity.name} />
      </div>
      {events.length > 0 && <h4 className="mt-7 text-sm text-silver-500">History</h4>}
      <ol className="mt-2 space-y-4">
        {events.map((e) => <li key={e.id}>{open === e.id ? <RecordForm fields={EVENT_FIELDS} initial={pick(e, EVENT_FIELDS)} onCancel={() => setOpen(null)} onSubmit={async (v) => { await send(`${base}/${e.id}`, "PUT", { ...v, expected_version: e.version }); await done(); }} /> : (
          <div className="text-sm leading-6"><p className="text-silver-50">{e.title}{e.is_secret && <span className="text-amber-400"> (secret)</span>}{e.display_date && <span className="text-silver-500">, {e.display_date}</span>}</p>{e.description && <p className="max-w-prose text-silver-400">{e.description}</p>}{e.status_after && <p className="text-silver-400">After: {e.status_after}</p>}
            {can.edit && <div className="flex gap-5"><button type="button" className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => setOpen(e.id)}>Edit</button><ConfirmButton label="Delete" question="Delete this from their history?" onConfirm={async () => { await send(`${base}/${e.id}`, "DELETE"); await done(); }} /></div>}</div>
        )}</li>)}
      </ol>
      {open === "new" ? <div className="mt-5"><RecordForm fields={EVENT_FIELDS} initial={{ is_secret: false }} submitLabel="Add to history" onCancel={() => setOpen(null)} onSubmit={async (v) => { await send(base, "POST", v); await done(); }} /></div> : (
        <div className="mt-4 flex flex-wrap items-center gap-5">{can.create && <Button size="sm" variant="secondary" onClick={() => setOpen("new")}>Add to their history</Button>}{can.edit && <ConfirmButton label="Remove relationship" question="Remove it, with its history?" onConfirm={async () => { await send(`universes/${universeId}/relationships/${r.id}`, "DELETE"); await done(); }} />}</div>
      )}
    </article>
  );
}

export function RelationshipWeb() {
  const { universeId, dossier, cast, can, refresh } = useStudio();
  const types = useRelationshipTypes();
  const [all, setAll] = useState<CharacterRelation[]>(dossier.relations);
  const [selected, setSelected] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  useEffect(() => {
    let live = true;
    architectFetch<CharacterRelation[]>(`universes/${universeId}/character-relations`).then((rows) => { if (live) setAll(rows); }).catch(() => { if (live) setAll(dossier.relations); });
    return () => { live = false; };
  }, [universeId, dossier]);
  const me = dossier.entity.id;
  const others = cast.filter((c) => c.id !== me).map((c) => ({ value: c.id, label: c.name }));
  const kinds = types.filter((t) => (!t.source_types || t.source_types.includes("character")) && t.target_types?.includes("character")).map((t) => ({ value: t.key, label: t.label })).concat({ value: "custom", label: "Your own kind" });
  const fields: FieldSpec[] = [
    { key: "target_entity_id", label: "With", kind: "select", required: true, options: others },
    { key: "relationship_type", label: "Kind", kind: "select", required: true, options: kinds },
    { key: "label", label: "Name it", kind: "text", hint: "Needed for your own kind, for example Secret lovers" },
    { key: "canon_status", label: "Status", kind: "select", required: true, options: options("draft", "canon").filter((o) => can.approve || o.value !== "canon") },
    { key: "description", label: "What is between them", kind: "long", wide: true },
  ];
  const choose = (id: string) => { setSelected(id); document.getElementById(`relation-${id}`)?.scrollIntoView({ behavior: "smooth" }); };
  return (
    <Scene title="Relationship Web" intro="Two people rarely describe the same relationship. Each side is kept separately." action={can.create && others.length > 0 && <Button size="sm" onClick={() => setAdding(true)}>Connect someone</Button>}>
      {adding && <div className="mb-10"><RecordForm fields={fields} initial={{ target_entity_id: others[0]?.value, relationship_type: "friendship", canon_status: "draft" }} submitLabel="Connect" onCancel={() => setAdding(false)} onSubmit={async (v: Values) => { await send(`universes/${universeId}/relationships`, "POST", { ...v, source_entity_id: me }); await refresh(); setAdding(false); }} /></div>}
      {dossier.relations.length === 0 ? <Empty>{others.length ? `${dossier.entity.name} is not connected to anyone yet.` : "Add another character to the cast before connecting them."}</Empty> : (
        <><Web relations={all} onSelect={choose} /><div className="mt-10 space-y-12">{dossier.relations.map((r) => <Relation key={r.relationship.id} relation={r} selected={selected === r.relationship.id} />)}</div></>
      )}
      {others.length > 0 && <Develop task="relationships" label="Propose relationships" />}
    </Scene>
  );
}
