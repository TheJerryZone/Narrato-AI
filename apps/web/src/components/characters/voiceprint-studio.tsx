"use client";

import { useState } from "react";
import type { DialogueSample } from "@/components/characters/characters-client";
import { ConfirmButton, RecordForm, Scene, send, useCharacterPath, useStudio, useTask } from "@/components/characters/kit";
import { SectionSheet } from "@/components/characters/identity-forge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

function Line({ sample }: { sample: DialogueSample }) {
  const { can, refresh } = useStudio();
  const base = `${useCharacterPath()}/dialogue-samples/${sample.id}`;
  const task = useTask();
  return (
    <li className="py-6">
      {sample.context && <p className="text-sm text-silver-500">{sample.context}</p>}
      <blockquote className="mt-1 max-w-3xl whitespace-pre-line break-words font-display text-2xl leading-snug text-silver-50">{sample.line}</blockquote>
      <div className="mt-1 flex flex-wrap items-center gap-x-5 text-xs">
        <span className={sample.approved ? "text-success" : "text-violet-400"}>{sample.approved ? "Approved line" : sample.origin === "ai" ? "Written by AI, not approved" : "Not approved"}</span>
        {can.approve && <button type="button" disabled={task.busy} className="min-h-9 text-silver-400 hover:text-silver-50" onClick={() => task.run(async () => { await send(`${base}/approval`, "POST", { expected_version: sample.version, approved: !sample.approved }); await refresh(); })}>{sample.approved ? "Withdraw approval" : "Approve"}</button>}
        {can.edit && <ConfirmButton label="Delete" question="Delete this line?" onConfirm={async () => { await send(base, "DELETE"); await refresh(); }} />}
      </div>
      {task.error && <Alert variant="error">{task.error}</Alert>}
    </li>
  );
}

export function VoiceprintStudio() {
  const { dossier, can, ai, refresh } = useStudio();
  const path = useCharacterPath();
  const [writing, setWriting] = useState(false);
  const [situation, setSituation] = useState("");
  const task = useTask();
  return (
    <Scene title="Voiceprint Studio" intro="You should know who is speaking with the names covered up.">
      <SectionSheet section="voice" developLabel="Suggest a voice" />
      <h3 className="mt-14 border-b border-white/10 pb-3 font-display text-2xl text-silver-50">In their words</h3>
      <ul className="divide-y divide-white/10">{dossier.dialogue_samples.map((s) => <Line key={s.id} sample={s} />)}</ul>
      {!dossier.dialogue_samples.length && <p className="py-6 text-sm text-silver-400">No lines yet.</p>}
      {can.create && (writing ? (
        <div className="mt-4"><RecordForm fields={[{ key: "context", label: "Situation", kind: "text", wide: true }, { key: "line", label: "What they say", kind: "long", required: true, wide: true }]} initial={{}} submitLabel="Add line" onCancel={() => setWriting(false)} onSubmit={async (v) => { await send(`${path}/dialogue-samples`, "POST", v); await refresh(); setWriting(false); }} /></div>
      ) : <Button className="mt-4" size="sm" variant="secondary" onClick={() => setWriting(true)}>Write a line</Button>)}
      {can.create && ai.available && (
        <form className="mt-8 max-w-2xl space-y-3" onSubmit={(e) => { e.preventDefault(); void task.run(async () => { await send(`${path}/dialogue`, "POST", { situation: situation.trim(), count: 3 }); setSituation(""); await refresh(); }); }}>
          <label className="block text-sm text-silver-400">Hear them in a situation<Input className="mt-2" required minLength={3} maxLength={2000} value={situation} onChange={(e) => setSituation(e.target.value)} placeholder="Refusing help from someone they love" /></label>
          <Button type="submit" size="sm" variant="secondary" disabled={task.busy}>{task.busy ? "Listening…" : "Write three lines"}</Button>
          {task.error && <Alert variant="error">{task.error}</Alert>}
        </form>
      )}
      <p className="mt-10 text-sm text-silver-500">This is a written voice only. No speech service is connected, so there is no audio.</p>
    </Scene>
  );
}
