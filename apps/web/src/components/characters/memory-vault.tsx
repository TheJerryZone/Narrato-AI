"use client";

import { useState } from "react";
import { Develop } from "@/components/characters/assistant";
import { humanize, MEMORY_CATEGORIES, TRUTH, type FieldSpec, type MemoryRead, type TruthStatus, type Values } from "@/components/characters/characters-client";
import { ConfirmButton, Empty, pick, RecordForm, Scene, send, useCharacterPath, useStudio } from "@/components/characters/kit";
import { Button } from "@/components/ui/button";

function Memory({ memory, onEdit }: { memory: MemoryRead; onEdit: () => void }) {
  const { entities, can, refresh } = useStudio();
  const path = useCharacterPath();
  const [revealed, setRevealed] = useState(false);
  const truth = TRUTH[memory.truth_status];
  const hidden = memory.truth_status === "secret" && !revealed;
  const place = entities.find((e) => e.id === memory.location_entity_id)?.name;
  const event = entities.find((e) => e.id === memory.event_entity_id)?.name;
  const where = [memory.display_date, event, place].filter(Boolean).join(", ");
  return (
    <article className="pl-5 sm:pl-7" style={{ borderLeft: `${truth.line === "double" ? 4 : 2}px ${truth.line} ${truth.color}` }}>
      <p className="text-xs" style={{ color: truth.color }}>{truth.label}<span className="text-silver-500">. {humanize(memory.category)}{where && `. ${where}`}</span></p>
      <h3 className="mt-1 break-words font-display text-2xl leading-tight text-silver-50">{memory.title}</h3>
      {hidden ? (
        <button type="button" onClick={() => setRevealed(true)} className="mt-3 block w-full max-w-prose text-left">
          <span className="block h-4 w-full bg-ink-700" /><span className="mt-1.5 block h-4 w-2/3 bg-ink-700" />
          <span className="mt-2 block text-sm text-amber-400">Reveal the secret</span>
        </button>
      ) : (
        <>
          <p className={`mt-2 max-w-prose whitespace-pre-line text-base leading-7 text-silver-200 ${memory.truth_status === "false_memory" ? "line-through decoration-danger/60 decoration-1" : ""}`}>{memory.content}</p>
          {memory.actual_truth && <p className="mt-3 max-w-prose text-sm leading-6 text-silver-50"><span className="text-silver-500">What really happened: </span>{memory.actual_truth}</p>}
          {memory.emotional_impact && <p className="mt-2 max-w-prose text-sm text-silver-400"><span className="text-silver-500">What it left behind: </span>{memory.emotional_impact}</p>}
        </>
      )}
      {can.edit && <div className="mt-1 flex gap-5"><button type="button" onClick={onEdit} className="min-h-9 text-xs text-silver-400 hover:text-silver-50">Edit</button><ConfirmButton label="Delete" question="Delete this memory?" onConfirm={async () => { await send(`${path}/memories/${memory.id}`, "DELETE"); await refresh(); }} /></div>}
    </article>
  );
}

export function MemoryVault() {
  const { dossier, entities, can, refresh } = useStudio();
  const path = useCharacterPath();
  const [filter, setFilter] = useState<TruthStatus | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const choose = (test: (type: string) => boolean) => entities.filter((e) => test(e.entity_type)).map((e) => ({ value: e.id, label: e.name }));
  const fields: FieldSpec[] = [
    { key: "title", label: "Title", kind: "text", required: true },
    { key: "category", label: "Kind", kind: "select", required: true, options: MEMORY_CATEGORIES },
    { key: "content", label: "What they remember", kind: "long", required: true, wide: true },
    { key: "truth_status", label: "Is it true?", kind: "select", required: true, options: Object.entries(TRUTH).filter(([k]) => can.approve || k !== "canon").map(([value, t]) => ({ value, label: `${t.label}: ${t.detail.toLowerCase()}` })) },
    { key: "actual_truth", label: "What really happened, if different", kind: "long", wide: true },
    { key: "emotional_impact", label: "What it left behind", kind: "text" },
    { key: "display_date", label: "When", kind: "text", hint: "As your calendar writes it" },
    { key: "sort_key", label: "Order on the timeline", kind: "number" },
    { key: "event_entity_id", label: "Historical event", kind: "select", options: choose((t) => t === "historical_event") },
    { key: "location_entity_id", label: "Place", kind: "select", options: choose((t) => ["world", "continent", "region", "location"].includes(t)) },
  ];
  const save = (memory?: MemoryRead) => async (values: Values) => {
    if (memory) await send(`${path}/memories/${memory.id}`, "PUT", { ...values, expected_version: memory.version });
    else await send(`${path}/memories`, "POST", values);
    await refresh();
    setOpen(null);
  };
  const shown = dossier.memories.filter((m) => !filter || m.truth_status === filter).sort((a, b) => (a.sort_key ?? Infinity) - (b.sort_key ?? Infinity) || a.created_at.localeCompare(b.created_at));
  const present = [...new Set(dossier.memories.map((m) => m.truth_status))];
  return (
    <Scene title="Memory Vault" intro="What they remember, and whether it is true." action={can.create && <Button size="sm" onClick={() => setOpen("new")}>Add memory</Button>}>
      {open === "new" && <div className="mb-10"><RecordForm fields={fields} initial={{ category: "life_event", truth_status: "unverified" }} submitLabel="Add memory" onSubmit={save()} onCancel={() => setOpen(null)} /></div>}
      {present.length > 1 && (
        <div role="group" aria-label="Filter by truth" className="mb-8 flex flex-wrap gap-x-6">
          {[null, ...present].map((t) => <button key={t ?? "all"} type="button" aria-pressed={filter === t} onClick={() => setFilter(t)} className={`min-h-9 text-sm underline-offset-8 ${filter === t ? "text-silver-50 underline" : "text-silver-400"}`}>{t ? TRUTH[t].label : "Everything"}</button>)}
        </div>
      )}
      {shown.length === 0 && <Empty>No memories recorded. Start with the one they would never tell anyone.</Empty>}
      <div className="space-y-10">
        {shown.map((m) => open === m.id ? <RecordForm key={m.id} fields={fields} initial={pick(m, fields)} onSubmit={save(m)} onCancel={() => setOpen(null)} /> : <Memory key={m.id} memory={m} onEdit={() => setOpen(m.id)} />)}
      </div>
      <Develop task="backstory" label="Propose memories" />
    </Scene>
  );
}
