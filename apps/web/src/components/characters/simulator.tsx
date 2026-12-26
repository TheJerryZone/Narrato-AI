"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { AIStatusResponse, EntityRead } from "@/components/architect/architect-client";
import type { CharacterCard, InteractionRead } from "@/components/characters/characters-client";
import { ConfirmButton, Empty, Fields, send, useTask } from "@/components/characters/kit";
import type { Values } from "@/components/characters/characters-client";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

const INKS = ["#ffd58a", "#8fb4ff", "#5cd1c2", "#f09369", "#c299ff", "#8fd97b"];

function PlayedScene({ universeId, scene, names, canEdit, canApprove }: { universeId: string; scene: InteractionRead; names: Map<string, string>; canEdit: boolean; canApprove: boolean }) {
  const router = useRouter();
  const task = useTask();
  const [subtext, setSubtext] = useState(false);
  const base = `universes/${universeId}/interactions/${scene.id}`;
  return (
    <article className="border-t border-white/10 pt-8">
      <h3 className="max-w-3xl break-words font-display text-2xl leading-snug text-silver-50">{scene.scenario}</h3>
      <p className={`mt-1 text-sm ${scene.approved ? "text-success" : "text-violet-400"}`}>{scene.approved ? "Approved" : "A rehearsal by AI. Nothing here is canon."}</p>
      <div className="mt-7 max-w-2xl space-y-6">
        {scene.transcript.map((l, i) => (
          <div key={i}>
            <p className="text-sm" style={{ color: INKS[Math.max(0, scene.participants.indexOf(l.speaker_id)) % INKS.length] }}>{names.get(l.speaker_id) ?? "Someone no longer in the cast"}</p>
            {l.action && <p className="text-sm italic leading-6 text-silver-400">{l.action}</p>}
            <p className="break-words text-lg leading-8 text-silver-50">{l.line}</p>
            {subtext && l.subtext && <p className="border-l border-dashed border-electric-300 pl-3 text-sm leading-6 text-silver-400">{l.subtext}</p>}
          </div>
        ))}
      </div>
      {scene.outcome && <p className="mt-7 max-w-prose text-sm leading-6 text-silver-200"><span className="text-silver-500">Where it leaves them: </span>{scene.outcome}</p>}
      <div className="mt-4 flex flex-wrap items-center gap-5">
        <button type="button" aria-pressed={subtext} className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => setSubtext(!subtext)}>{subtext ? "Hide" : "Show"} what they really mean</button>
        {canApprove && <button type="button" disabled={task.busy} className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => task.run(async () => { await send(`${base}/approval`, "POST", { expected_version: scene.version, approved: !scene.approved }); router.refresh(); })}>{scene.approved ? "Withdraw approval" : "Approve the scene"}</button>}
        {canEdit && <ConfirmButton label="Delete" question="Delete this scene?" onConfirm={async () => { await send(base, "DELETE"); router.refresh(); }} />}
      </div>
      {task.error && <Alert variant="error">{task.error}</Alert>}
    </article>
  );
}

export function Simulator({ universeId, cast, entities, scenes, ai, can }: { universeId: string; cast: CharacterCard[]; entities: EntityRead[]; scenes: InteractionRead[]; ai: AIStatusResponse; can: { create: boolean; edit: boolean; approve: boolean } }) {
  const router = useRouter();
  const [who, setWho] = useState<string[]>([]);
  const [setup, setSetup] = useState<Values>({});
  const [knowledge, setKnowledge] = useState<Record<string, string>>({});
  const task = useTask();
  const names = new Map(cast.map((c) => [c.id, c.name]));
  const scenario = String(setup.scenario ?? "").trim();
  const play = () => task.run(async () => {
    const text = (key: string) => String(setup[key] ?? "").trim() || null;
    await send(`universes/${universeId}/interactions`, "POST", {
      participant_ids: who, scenario, location_entity_id: text("location_entity_id"), emotional_context: text("emotional_context"), relationship_status: text("relationship_status"), timeline: text("timeline"),
      knowledge: Object.fromEntries(who.filter((id) => knowledge[id]?.trim()).map((id) => [id, knowledge[id].trim()])),
    });
    router.refresh();
  });
  return (
    <div>
      {!ai.available ? <p className="text-sm text-silver-400">Playing scenes needs an AI provider, and none is connected to this server.</p> : can.create && (
        <form className="max-w-3xl space-y-8" onSubmit={(e) => { e.preventDefault(); void play(); }}>
          <fieldset>
            <legend className="text-sm text-silver-400">Who is in the scene? Choose two to six.</legend>
            <div className="mt-3 flex flex-wrap gap-x-7">{cast.map((c) => <label key={c.id} className="flex min-h-11 items-center gap-2.5 font-display text-xl text-silver-200 has-checked:text-amber-300"><input type="checkbox" className="size-4 accent-amber-400" checked={who.includes(c.id)} disabled={!who.includes(c.id) && who.length >= 6} onChange={(e) => setWho((all) => e.target.checked ? [...all, c.id] : all.filter((id) => id !== c.id))} />{c.name}</label>)}</div>
          </fieldset>
          <Fields values={setup} onChange={setSetup} fields={[
            { key: "scenario", label: "What happens", kind: "long", required: true, wide: true },
            { key: "location_entity_id", label: "Where", kind: "select", options: entities.filter((e) => ["world", "continent", "region", "location"].includes(e.entity_type)).map((e) => ({ value: e.id, label: e.name })) },
            { key: "timeline", label: "When", kind: "text" },
            { key: "emotional_context", label: "Mood going in", kind: "text" },
            { key: "relationship_status", label: "How things stand between them", kind: "text" },
          ]} />
          {who.length > 0 && <div className="grid gap-5 sm:grid-cols-2">{who.map((id) => <label key={id} className="block text-sm text-silver-400">What {names.get(id)} knows<Textarea className="mt-2 min-h-20" maxLength={2000} rows={2} value={knowledge[id] ?? ""} onChange={(e) => setKnowledge({ ...knowledge, [id]: e.target.value })} /></label>)}</div>}
          <Button type="submit" disabled={task.busy || who.length < 2 || scenario.length < 3}>{task.busy ? "Playing the scene…" : "Play the scene"}</Button>
          {task.error && <Alert variant="error">{task.error}</Alert>}
        </form>
      )}
      <div className="mt-14 space-y-14">{scenes.map((s) => <PlayedScene key={s.id} universeId={universeId} scene={s} names={names} canEdit={can.edit} canApprove={can.approve} />)}</div>
      {!scenes.length && <Empty>No scenes played yet.</Empty>}
    </div>
  );
}
