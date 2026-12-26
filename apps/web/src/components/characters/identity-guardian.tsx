"use client";

import { useEffect, useState } from "react";
import { architectFetch } from "@/components/architect/architect-client";
import { humanize, type FindingRead, type ReportRead } from "@/components/characters/characters-client";
import { Empty, Scene, send, useCharacterPath, useStudio, useTask } from "@/components/characters/kit";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

const SEVERITY = { high: ["Serious", "text-danger"], medium: ["Worth a look", "text-amber-400"], low: ["Minor", "text-silver-400"] } as const;
const RESOLVED = { accepted: "Accepted as a problem", dismissed: "Dismissed", intentional: "Intentional, part of the story", open: "" };

function Finding({ finding, onResolved }: { finding: FindingRead; onResolved: () => Promise<void> }) {
  const { can, refresh } = useStudio();
  const path = useCharacterPath();
  const [note, setNote] = useState("");
  const task = useTask();
  const [label, tone] = SEVERITY[finding.severity];
  const change = finding.proposed_change as { section: string; field: string; value: string; previous: string | null } | null;
  const resolve = (status: string, apply = false) => task.run(async () => {
    await send(`${path}/findings/${finding.id}/resolve`, "POST", { status, note: note.trim() || null, apply_change: apply });
    if (apply) await refresh();
    await onResolved();
  });
  if (finding.status !== "open") return <li className="py-4 text-sm text-silver-500"><p className="max-w-prose">{finding.summary}</p><p className="text-silver-400">{RESOLVED[finding.status]}{finding.resolution_note && `: ${finding.resolution_note}`}</p></li>;
  return (
    <li className="py-7">
      <p className={`text-sm ${tone}`}>{label}<span className="text-silver-500">, {humanize(finding.area).toLowerCase()}</span></p>
      <h3 className="mt-1 max-w-3xl break-words font-display text-2xl leading-snug text-silver-50">{finding.summary}</h3>
      {finding.evidence.length > 0 && <div className="mt-3 text-sm leading-6 text-silver-400"><p className="text-silver-500">Evidence</p><ul>{finding.evidence.map((e, i) => { const item = e as Record<string, string>; return <li key={i}>{item.quote ? `“${item.quote}”` : item.name}</li>; })}</ul></div>}
      {finding.explanations.length > 0 && <div className="mt-3 text-sm leading-6 text-silver-400"><p className="text-silver-500">It may be fine if</p><ul>{finding.explanations.map((e, i) => <li key={i}>{e}</li>)}</ul></div>}
      {finding.correction && <p className="mt-3 max-w-prose text-sm leading-6 text-silver-200"><span className="text-silver-500">Suggested fix: </span>{finding.correction}</p>}
      {change && <p className="mt-3 max-w-prose text-sm leading-6 text-silver-200"><span className="text-silver-500">{humanize(change.field)}: </span><del className="text-silver-500">{change.previous ?? "not set"}</del> <ins className="no-underline">{change.value}</ins></p>}
      {can.edit && <><Input aria-label="Note" className="mt-4 max-w-md" maxLength={500} placeholder="Note for the record (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
        <div className="mt-3 flex flex-wrap gap-2">{change && can.approve && <Button size="sm" disabled={task.busy} onClick={() => resolve("accepted", true)}>Apply the fix</Button>}<Button size="sm" variant="secondary" disabled={task.busy} onClick={() => resolve("intentional")}>It is intentional</Button><Button size="sm" variant="ghost" disabled={task.busy} onClick={() => resolve("accepted")}>I will fix it myself</Button><Button size="sm" variant="ghost" disabled={task.busy} onClick={() => resolve("dismissed")}>Dismiss</Button></div></>}
      {task.error && <Alert variant="error" className="mt-3">{task.error}</Alert>}
    </li>
  );
}

export function IdentityGuardian() {
  const { can, ai, dossier } = useStudio();
  const path = useCharacterPath();
  const [reports, setReports] = useState<ReportRead[] | null>(null);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const task = useTask();
  const { run } = task;
  useEffect(() => { void run(async () => setReports(await architectFetch<ReportRead[]>(`${path}/consistency-reports`))); }, [path, run]);
  const reload = async () => setReports(await architectFetch<ReportRead[]>(`${path}/consistency-reports`));
  const check = () => run(async () => {
    await send(`${path}/consistency-reports`, "POST", { source_title: title.trim() || null, source_text: text.trim() || null });
    await reload();
  });
  return (
    <Scene title="Identity Guardian" intro="Looks for places where the character contradicts themselves. It never changes anything on its own.">
      {can.create && (
        <div className="max-w-3xl space-y-3">
          {ai.available ? (
            <><Textarea aria-label="Scene or chapter text" rows={5} maxLength={20000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste a scene to test against the records, or leave empty to check the records alone." />
              {text && <Input aria-label="Name of this text" maxLength={200} placeholder="Name of this text, for example Chapter 4" value={title} onChange={(e) => setTitle(e.target.value)} />}</>
          ) : <p className="text-sm text-silver-400">AI review is off, so only rule-based checks of the stored records will run.</p>}
          <Button size="sm" disabled={task.busy} onClick={check}>{task.busy ? "Checking…" : "Check consistency"}</Button>
        </div>
      )}
      {task.error && <Alert variant="error" className="mt-4">{task.error}</Alert>}
      {reports?.length === 0 && <Empty>{dossier.entity.name} has not been checked yet.</Empty>}
      {reports?.map((report) => (
        <section key={report.id} className="mt-12">
          <h3 className="border-b border-white/10 pb-2 text-sm text-silver-400">{report.source_title ?? "Stored records"}, {new Date(report.created_at).toLocaleString()}{!report.ai_checked && ". Rule-based checks only"}{report.profile_version !== dossier.profile.version && ". The profile has changed since"}</h3>
          {report.findings.length ? <ul className="divide-y divide-white/10">{report.findings.map((f) => <Finding key={f.id} finding={f} onResolved={reload} />)}</ul> : <p className="py-5 text-sm text-silver-200">No contradictions found.</p>}
        </section>
      ))}
    </Scene>
  );
}
