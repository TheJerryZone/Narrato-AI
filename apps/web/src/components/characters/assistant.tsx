"use client";

import { Send } from "lucide-react";
import { useState, type ReactNode } from "react";
import { architectFetch, type SuggestionRead } from "@/components/architect/architect-client";
import { ANSWER_LABELS, humanize, type CharacterAnswer, type Values } from "@/components/characters/characters-client";
import { send, useCharacterPath, useStudio, useTask } from "@/components/characters/kit";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

function show(value: unknown): ReactNode {
  if (Array.isArray(value)) {
    return <ul className="space-y-1">{value.map((item, i) => <li key={i}>{show(item)}</li>)}</ul>;
  }
  if (value && typeof value === "object") {
    return Object.entries(value)
      .filter(([, v]) => v !== null && v !== undefined)
      .map(([key, v]) => <p key={key}><span className="text-silver-500">{humanize(key)}: </span>{String(v)}</p>);
  }
  return String(value);
}

function describe(suggestion: SuggestionRead): { title: string; rows: [string, unknown][] } {
  const data = suggestion.payload as Values;
  if (suggestion.kind === "update_profile") {
    const base = (data.base ?? {}) as Values;
    return {
      title: `Changes to ${String(data.section)}`,
      rows: Object.entries(data.values as Values).map(([key, value]) => [
        base[key] ? `${humanize(key)} (replaces what is there)` : humanize(key),
        value,
      ]),
    };
  }
  if (suggestion.kind === "create_memory") {
    const memory = data.memory as Values;
    return { title: String(memory.title), rows: [["Memory", memory.content], ["Marked as", humanize(String(memory.truth_status))], ["What really happened", memory.actual_truth]] };
  }
  if (suggestion.kind === "create_arc") {
    const arc = data.arc as Values;
    return { title: String(arc.title), rows: [["Premise", arc.premise], ...((data.states as Values[]) ?? []).map((s): [string, unknown] => [String(s.title), s.description])] };
  }
  if (suggestion.kind === "create_relationship") {
    const views = (data.perspectives as Values[]) ?? [];
    return {
      title: `${humanize(String(data.relationship_type))} with ${String(data.target_name ?? "another character")}`,
      rows: [["What it is", data.description], ["This side", views[0]?.feelings], ["The other side", views[1]?.feelings]],
    };
  }
  const profile = (data.profile ?? {}) as Record<string, Values>;
  return {
    title: String(data.name ?? "Proposal"),
    rows: [["In short", data.summary], ["Description", data.description], ["Motivation", profile.purpose?.central_motivation], ["Secrets", profile.personality?.secrets], ["Contradictions", profile.personality?.contradictions]],
  };
}

export function Proposal({ universeId, suggestion, canApprove, onDone }: {
  universeId: string;
  suggestion: SuggestionRead;
  canApprove: boolean;
  onDone: (approved: SuggestionRead | null) => Promise<void>;
}) {
  const task = useTask();
  const { title, rows } = describe(suggestion);
  const path = `universes/${universeId}/ai/suggestions/${suggestion.id}`;
  const decide = (body: Values | null) =>
    task.run(async () => {
      const result = await send<SuggestionRead>(`${path}/${body ? "approve" : "reject"}`, "POST", body ?? {});
      await onDone(body ? result : null);
    });
  const canCanon = suggestion.kind !== "update_profile";
  return (
    <article className="border-l border-dotted border-violet-400 pl-5">
      <p className="text-xs text-violet-400">AI proposal, not saved yet</p>
      <h3 className="mt-1 font-display text-2xl text-silver-50">{title}</h3>
      <dl className="mt-3 space-y-3 text-sm leading-6">
        {rows.filter(([, value]) => value && (!Array.isArray(value) || value.length)).map(([label, value], i) => (
          <div key={i}>
            <dt className="text-silver-500">{label}</dt>
            <dd className="break-words text-silver-200">{show(value)}</dd>
          </div>
        ))}
      </dl>
      {suggestion.rationale && <p className="mt-3 text-sm leading-6 text-silver-400">Why: {suggestion.rationale}</p>}
      {task.error && <Alert variant="error" className="mt-3">{task.error}</Alert>}
      {canApprove ? (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button size="sm" disabled={task.busy} onClick={() => decide({ canon_status: "draft" })}>{canCanon ? "Accept as draft" : "Accept"}</Button>
          {canCanon && <Button size="sm" variant="secondary" disabled={task.busy} onClick={() => decide({ canon_status: "canon" })}>Accept as canon</Button>}
          <Button size="sm" variant="ghost" disabled={task.busy} onClick={() => decide(null)}>Discard</Button>
        </div>
      ) : (
        <p className="mt-3 text-sm text-silver-400">Waiting for someone who can approve canon.</p>
      )}
    </article>
  );
}

/** Asks the AI to develop something, and shows matching proposals awaiting review. */
export function Develop({ task: kind, focus, label }: { task: "section" | "backstory" | "relationships" | "arc"; focus?: string; label: string }) {
  const studio = useStudio();
  const path = useCharacterPath();
  const [instruction, setInstruction] = useState("");
  const task = useTask();
  const wanted = { section: "update_profile", backstory: "create_memory", relationships: "create_relationship", arc: "create_arc" }[kind];
  const pending = studio.suggestions.filter((s) => {
    const data = s.payload as Values;
    return s.kind === wanted && data.character_id === studio.dossier.entity.id && (kind !== "section" || data.section === focus);
  });
  const ask = () =>
    task.run(async () => {
      await send(`${path}/develop`, "POST", { task: kind, focus: focus ?? null, instruction: instruction.trim() || null });
      setInstruction("");
      await studio.refresh();
    });
  if (!studio.can.create && !pending.length) return null;
  return (
    <aside className="mt-10 space-y-6 border-t border-white/10 pt-6">
      {studio.can.create && (studio.ai.available ? (
        <div>
          <label className="block text-sm text-silver-400">
            Direction for the AI (optional)
            <Textarea rows={2} maxLength={4000} className="mt-2 min-h-16" value={instruction} onChange={(event) => setInstruction(event.target.value)} />
          </label>
          <Button className="mt-3" size="sm" variant="secondary" disabled={task.busy} onClick={ask}>{task.busy ? "Writing…" : label}</Button>
          {task.error && <Alert variant="error" className="mt-3">{task.error}</Alert>}
        </div>
      ) : (
        <p className="text-sm text-silver-400">AI help is off on this server. Everything here can still be written by hand.</p>
      ))}
      {pending.map((s) => <Proposal key={s.id} universeId={studio.universeId} suggestion={s} canApprove={studio.can.approve} onDone={() => studio.refresh()} />)}
    </aside>
  );
}

const PROMPTS = ["What secrets are they hiding?", "What would make them lose control?", "How would they react to betrayal?", "Is their development believable?"];

export function Interview() {
  const studio = useStudio();
  const path = useCharacterPath();
  const [question, setQuestion] = useState("");
  const [answers, setAnswers] = useState<{ question: string; answer: CharacterAnswer }[]>([]);
  const task = useTask();
  const ask = (text: string) =>
    task.run(async () => {
      const answer = await architectFetch<CharacterAnswer>(`${path}/ask`, { method: "POST", body: JSON.stringify({ question: text }) });
      setAnswers((all) => [{ question: text, answer }, ...all]);
      setQuestion("");
    });
  if (!studio.ai.available) return <p className="text-sm text-silver-400">AI answers are off on this server.</p>;
  if (!studio.can.create) return <p className="text-sm text-silver-400">Your role can read this character but not question the AI.</p>;
  return (
    <div className="max-w-3xl">
      <form onSubmit={(event) => { event.preventDefault(); if (question.trim().length > 2) void ask(question.trim()); }} className="space-y-3">
        <Textarea aria-label={`Question about ${studio.dossier.entity.name}`} rows={3} className="min-h-20" maxLength={4000} value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Would she forgive him? Paste a line of dialogue to test it." />
        <Button type="submit" size="sm" disabled={task.busy || question.trim().length < 3}><Send size={14} />{task.busy ? "Reading the file…" : "Ask"}</Button>
      </form>
      <div className="mt-4 flex flex-wrap gap-x-5 gap-y-1">
        {PROMPTS.map((prompt) => <button key={prompt} type="button" disabled={task.busy} onClick={() => ask(prompt)} className="min-h-9 text-left text-sm text-silver-400 underline decoration-white/20 underline-offset-4 hover:text-silver-50">{prompt}</button>)}
      </div>
      {task.error && <Alert variant="error" className="mt-4">{task.error}</Alert>}
      <div className="mt-8 space-y-10" aria-live="polite">
        {answers.map(({ question: asked, answer }) => (
          <article key={answer.generation_id}>
            <h3 className="font-display text-2xl text-silver-50">{asked}</h3>
            {answer.parts.map((part, index) => (
              <div key={index} className="mt-4 grid gap-1 sm:grid-cols-[9rem_1fr] sm:gap-5">
                <p className={part.kind === "ai_suggestion" ? "text-sm text-violet-400" : part.kind === "secret" ? "text-sm text-amber-400" : "text-sm text-silver-500"}>{ANSWER_LABELS[part.kind] ?? part.kind}</p>
                <div className="text-sm leading-7 text-silver-200">
                  <p>{part.text}</p>
                  {part.references.length > 0 && <p className="text-xs text-silver-500">From {part.references.map((r) => r.name).join(", ")}</p>}
                </div>
              </div>
            ))}
          </article>
        ))}
      </div>
    </div>
  );
}
