"use client";

import { useState } from "react";
import { architectFetch } from "@/components/architect/architect-client";
import { Develop } from "@/components/characters/assistant";
import { DIMENSIONS, humanize, options, SECTION_FIELDS, type FieldSpec, type ProfileVersion, type SectionKey, type Values } from "@/components/characters/characters-client";
import { ConfirmButton, pick, RecordForm, Scene, send, useCharacterPath, useStudio, useTask } from "@/components/characters/kit";
import { WorldTies } from "@/components/characters/world-ties";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function useSaveSection(section: SectionKey) {
  const { dossier, refresh } = useStudio();
  const path = useCharacterPath();
  return async (values: Values) => {
    await send(`${path}/profile`, "PATCH", { expected_version: dossier.profile.version, [section]: values });
    await refresh();
  };
}

/** Read view of a section that turns into its editor in place. */
export function SectionSheet({ section, developLabel }: { section: Exclude<SectionKey, "dimensions">; developLabel: string }) {
  const { dossier, can } = useStudio();
  const [editing, setEditing] = useState(false);
  const save = useSaveSection(section);
  const fields = SECTION_FIELDS[section];
  const values = (dossier.profile[section] ?? {}) as Values;
  const filled = fields.filter((f) => { const v = values[f.key]; return Array.isArray(v) ? v.length : v; });
  return (
    <div>
      {editing ? (
        <RecordForm key={dossier.profile.version} fields={fields} initial={pick(values, fields)} onSubmit={async (next) => { await save(next); setEditing(false); }} onCancel={() => setEditing(false)} />
      ) : (
        <>
          {filled.length === 0 && <p className="text-sm text-silver-400">Nothing written here yet.</p>}
          <dl className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
            {filled.map((f) => {
              const v = values[f.key];
              const label = f.options?.find((o) => o.value === v)?.label;
              return (
                <div key={f.key} className={f.wide ? "min-w-0 sm:col-span-2" : "min-w-0"}>
                  <dt className="text-sm text-silver-500">{f.label}</dt>
                  <dd className={`mt-1 whitespace-pre-line break-words text-silver-200 ${f.wide ? "max-w-prose text-base leading-7" : "text-sm leading-6"}`}>
                    {Array.isArray(v) ? <ul>{(v as string[]).map((x, i) => <li key={i}>{x}</li>)}</ul> : (label ?? String(v))}
                  </dd>
                </div>
              );
            })}
          </dl>
          {can.edit && <Button className="mt-7" size="sm" variant="secondary" onClick={() => setEditing(true)}>{filled.length ? "Edit" : "Write it"}</Button>}
        </>
      )}
      <Develop task="section" focus={section} label={developLabel} />
    </div>
  );
}

function Dimensions() {
  const { dossier, can } = useStudio();
  const save = useSaveSection("dimensions");
  const task = useTask();
  type Level = { level?: number | null; expression?: string | null; under_pressure?: string | null };
  const [values, setValues] = useState<Record<string, Level | null | undefined>>(() => ({ ...dossier.profile.dimensions }) as Record<string, Level | null>);
  const set = (key: string, change: Level) => setValues((all) => ({ ...all, [key]: { ...all[key], ...change } }));
  return (
    <div>
      <p className="max-w-prose text-sm leading-6 text-silver-400">A level is only a starting point. Say how it shows, and what happens to it under pressure.</p>
      <div className="mt-6 divide-y divide-white/10">
        {DIMENSIONS.map(([key, low, high]) => {
          const v = values[key];
          const level = v?.level;
          return (
            <fieldset key={key} disabled={!can.edit} className="grid gap-4 py-5 md:grid-cols-[1fr_1.4fr] md:gap-8">
              <div>
                <label htmlFor={`dim-${key}`} className="flex justify-between text-sm text-silver-50"><span>{humanize(key)}</span><span className="tabular-nums text-silver-400">{level ?? "Not set"}</span></label>
                <input id={`dim-${key}`} type="range" min={0} max={100} value={level ?? 50} onChange={(e) => set(key, { level: Number(e.target.value) })} className={`mt-3 w-full accent-amber-400 ${level == null ? "opacity-40" : ""}`} />
                <div className="flex justify-between text-xs text-silver-500"><span>{low}</span><span>{high}</span></div>
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                <Input aria-label={`${humanize(key)}: how it shows`} placeholder="How it shows" maxLength={400} value={v?.expression ?? ""} onChange={(e) => set(key, { expression: e.target.value })} />
                <Input aria-label={`${humanize(key)}: under pressure`} placeholder="Under pressure" maxLength={400} value={v?.under_pressure ?? ""} onChange={(e) => set(key, { under_pressure: e.target.value })} />
              </div>
            </fieldset>
          );
        })}
      </div>
      {task.error && <Alert variant="error">{task.error}</Alert>}
      {can.edit && <Button className="mt-5" size="sm" disabled={task.busy} onClick={() => task.run(() => save(Object.fromEntries(Object.entries(values).map(([k, v]) => [k, v ? { level: v.level ?? null, expression: v.expression?.trim() || null, under_pressure: v.under_pressure?.trim() || null } : null]))))}>{task.busy ? "Saving…" : "Save dimensions"}</Button>}
      <Develop task="section" focus="dimensions" label="Suggest dimensions" />
    </div>
  );
}

type Row = { id: string; version: number };
export function Records({ path, noun, fields, rows, title, body }: { path: string; noun: string; fields: FieldSpec[]; rows: Row[]; title: (row: Row) => string; body: (row: Row) => string }) {
  const { can, refresh } = useStudio();
  const base = useCharacterPath();
  const [open, setOpen] = useState<string | null>(null);
  const done = async () => { await refresh(); setOpen(null); };
  return (
    <div className="space-y-5">
      {rows.map((row) => open === row.id ? (
        <RecordForm key={row.id} fields={fields} initial={pick(row, fields)} onCancel={() => setOpen(null)} onSubmit={async (v) => { await send(`${base}/${path}/${row.id}`, "PUT", { ...v, expected_version: row.version }); await done(); }} />
      ) : (
        <article key={row.id} className="border-t border-white/10 pt-4">
          <h4 className="font-display text-xl text-silver-50">{title(row)}</h4>
          {body(row) && <p className="mt-1 max-w-prose whitespace-pre-line text-sm leading-6 text-silver-400">{body(row)}</p>}
          {can.edit && <div className="mt-1 flex gap-5"><button type="button" className="min-h-9 text-xs text-silver-400 hover:text-silver-50" onClick={() => setOpen(row.id)}>Edit</button><ConfirmButton label="Delete" question={`Delete this ${noun}?`} onConfirm={async () => { await send(`${base}/${path}/${row.id}`, "DELETE"); await done(); }} /></div>}
        </article>
      ))}
      {open === "new" ? <RecordForm fields={fields} initial={{ status: fields.find((f) => f.key === "status")?.options?.[0].value }} submitLabel={`Add ${noun}`} onCancel={() => setOpen(null)} onSubmit={async (v) => { await send(`${base}/${path}`, "POST", v); await done(); }} /> : can.create && <Button size="sm" variant="secondary" onClick={() => setOpen("new")}>Add {noun}</Button>}
    </div>
  );
}

function GoalsAndAbilities() {
  const { dossier, entities } = useStudio();
  const systems = entities.filter((e) => e.entity_type === "magic_system" || e.entity_type === "technology_system").map((e) => ({ value: e.id, label: e.name }));
  const join = (...parts: unknown[]) => parts.filter(Boolean).join("\n");
  return (
    <div className="grid gap-12 xl:grid-cols-2">
      <div><h3 className="mb-5 text-base text-silver-50">Goals</h3><Records path="goals" noun="goal" rows={dossier.goals} title={(r) => (r as unknown as { title: string }).title} body={(r) => { const g = r as unknown as Record<string, string>; return join(humanize(g.status), g.motivation, g.stakes && `At stake: ${g.stakes}`); }} fields={[{ key: "title", label: "Goal", kind: "text", required: true }, { key: "status", label: "Status", kind: "select", required: true, options: options("active", "achieved", "abandoned", "failed") }, { key: "motivation", label: "Why they want it", kind: "long", wide: true }, { key: "stakes", label: "What is at stake", kind: "long", wide: true }]} /></div>
      <div><h3 className="mb-5 text-base text-silver-50">Abilities</h3><Records path="abilities" noun="ability" rows={dossier.abilities} title={(r) => (r as unknown as { name: string }).name} body={(r) => { const a = r as unknown as Record<string, string>; return join({ has: "Can do this", cannot: "Cannot do this", latent: "Not awakened yet", lost: "Lost" }[a.status], a.description, a.limits && `Limits: ${a.limits}`); }} fields={[{ key: "name", label: "Ability", kind: "text", required: true }, { key: "status", label: "Status", kind: "select", required: true, options: [{ value: "has", label: "Can do this" }, { value: "cannot", label: "Cannot do this" }, { value: "latent", label: "Not awakened yet" }, { value: "lost", label: "Lost" }] }, { key: "system_entity_id", label: "Magic or technology system", kind: "select", options: systems }, { key: "description", label: "What it does", kind: "long", wide: true }, { key: "limits", label: "Limits and cost", kind: "long", wide: true }]} /></div>
    </div>
  );
}

function History() {
  const { dossier, can, refresh } = useStudio();
  const path = useCharacterPath();
  const [versions, setVersions] = useState<ProfileVersion[] | null>(null);
  const task = useTask();
  const load = async () => setVersions(await architectFetch<ProfileVersion[]>(`${path}/versions`));
  if (!versions) return <div><p className="mb-4 text-sm text-silver-400">Every saved profile is kept, and any of them can be restored.</p><Button size="sm" variant="secondary" disabled={task.busy} onClick={() => task.run(load)}>Show versions</Button>{task.error && <Alert variant="error" className="mt-3">{task.error}</Alert>}</div>;
  return (
    <ol className="divide-y divide-white/10">
      {versions.map((v) => (
        <li key={v.version} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
          <span className="text-silver-200">Version {v.version}<span className="text-silver-500">, {new Date(v.created_at).toLocaleString()}. {v.operation === "revert" ? "Restored" : (v.changed_sections ?? []).map(humanize).join(", ") || "Created"}{v.source === "ai_suggestion" ? ", from an approved AI proposal" : ""}</span></span>
          {can.edit && v.version !== dossier.profile.version && <ConfirmButton label="Restore" question="Replace the current profile?" onConfirm={async () => { await send(`${path}/versions/${v.version}/revert`, "POST"); await refresh(); await load(); }} />}
        </li>
      ))}
    </ol>
  );
}

const SHEETS = ["Identity", "Personality", "Dimensions", "Psychology", "Purpose", "Goals and abilities", "World ties", "History"] as const;

export function IdentityForge() {
  const [sheet, setSheet] = useState<(typeof SHEETS)[number]>("Identity");
  const { dossier } = useStudio();
  return (
    <Scene title="Identity Forge" intro="Who they are, what they want, and what they will not admit.">
      <div role="group" aria-label="Identity sections" className="mb-8 flex flex-wrap gap-x-6 gap-y-1">
        {SHEETS.map((s) => <button key={s} type="button" aria-pressed={s === sheet} onClick={() => setSheet(s)} className={`min-h-9 text-sm underline-offset-8 ${s === sheet ? "text-amber-300 underline" : "text-silver-400 hover:text-silver-50"}`}>{s}</button>)}
      </div>
      {sheet === "Identity" && <SectionSheet section="identity" developLabel="Suggest identity details" />}
      {sheet === "Personality" && <SectionSheet section="personality" developLabel="Suggest personality" />}
      {sheet === "Dimensions" && <Dimensions key={dossier.profile.version} />}
      {sheet === "Psychology" && <SectionSheet section="psychology" developLabel="Suggest psychology" />}
      {sheet === "Purpose" && <SectionSheet section="purpose" developLabel="Suggest purpose" />}
      {sheet === "Goals and abilities" && <GoalsAndAbilities />}
      {sheet === "World ties" && <WorldTies />}
      {sheet === "History" && <History />}
    </Scene>
  );
}
