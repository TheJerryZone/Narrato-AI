"use client";

import clsx from "clsx";
import { Plus, X } from "lucide-react";
import { createContext, useCallback, useContext, useId, useState, type FormEvent, type ReactNode } from "react";
import { architectFetch, ClientApiError, type AIStatusResponse, type EntityRead, type SuggestionRead } from "@/components/architect/architect-client";
import { compact, type CharacterCard, type CharacterDossier, type FieldSpec, type Values } from "@/components/characters/characters-client";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

export interface Studio {
  universeId: string;
  dossier: CharacterDossier;
  cast: CharacterCard[];
  entities: EntityRead[];
  suggestions: SuggestionRead[];
  ai: AIStatusResponse;
  can: { create: boolean; edit: boolean; approve: boolean; upload: boolean };
  refresh: () => Promise<void>;
}

const StudioContext = createContext<Studio | null>(null);
export const StudioProvider = StudioContext.Provider;

export function useStudio(): Studio {
  const studio = useContext(StudioContext);
  if (!studio) throw new Error("useStudio needs a StudioProvider");
  return studio;
}

export function useTask() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = useCallback(async (work: () => Promise<void>): Promise<boolean> => {
    setBusy(true);
    setError(null);
    try {
      await work();
      return true;
    } catch (cause) {
      setError(
        cause instanceof ClientApiError
          ? cause.code === "version_conflict"
            ? "Someone else changed this while you were editing. Copy your text, reload the page, then try again."
            : cause.message
          : "The request did not go through. Check your connection and try again.",
      );
      return false;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, run };
}

export function send<T>(path: string, method: "POST" | "PUT" | "PATCH" | "DELETE", body?: unknown): Promise<T> {
  return architectFetch<T>(path, {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function Scene({ title, intro, action, children }: { title: string; intro: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={title} className="min-w-0">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-white/10 pb-5">
        <div className="max-w-2xl">
          <h2 className="display-heading text-3xl text-silver-50 sm:text-4xl">{title}</h2>
          <p className="mt-1.5 text-sm leading-6 text-silver-400">{intro}</p>
        </div>
        {action}
      </header>
      <div className="pt-7">{children}</div>
    </section>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="max-w-lg py-8 text-sm leading-6 text-silver-400">{children}</p>;
}

function ListInput({ id, value, onChange }: { id: string; value: string[]; onChange: (next: string[]) => void }) {
  const [draft, setDraft] = useState("");
  const add = () => {
    if (!draft.trim()) return;
    onChange([...value, draft.trim()]);
    setDraft("");
  };
  return (
    <div className="space-y-1.5">
      {value.map((item, index) => (
        <div key={index} className="flex items-start gap-2 border-l border-amber-400/50 pl-3 text-sm leading-6 text-silver-200">
          <span className="min-w-0 flex-1 break-words">{item}</span>
          <button type="button" aria-label={`Remove ${item}`} className="grid size-6 shrink-0 place-items-center text-silver-500 hover:text-danger" onClick={() => onChange(value.filter((_, i) => i !== index))}>
            <X size={14} />
          </button>
        </div>
      ))}
      <div className="flex gap-2">
        <Input id={id} value={draft} maxLength={400} placeholder="Add one" onChange={(event) => setDraft(event.target.value)} onBlur={add} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); add(); } }} />
        <button type="button" aria-label="Add" onClick={add} className="grid min-h-11 w-11 shrink-0 place-items-center rounded-xl border border-white/10 text-silver-400 hover:text-silver-50">
          <Plus size={16} />
        </button>
      </div>
    </div>
  );
}

export function Fields({ fields, values, onChange }: { fields: FieldSpec[]; values: Values; onChange: (next: Values) => void }) {
  const base = useId();
  return (
    <div className="grid min-w-0 gap-x-8 gap-y-6 sm:grid-cols-2">
      {fields.map((field) => {
        const id = `${base}-${field.key}`;
        const value = values[field.key];
        const set = (next: unknown) => onChange({ ...values, [field.key]: next });
        const string = value === null || value === undefined ? "" : String(value);
        if (field.kind === "check") {
          return (
            <label key={field.key} className="flex min-h-11 items-center gap-3 text-sm text-silver-200">
              <input type="checkbox" checked={Boolean(value)} onChange={(event) => set(event.target.checked)} className="size-4 accent-amber-400" />
              {field.label}
            </label>
          );
        }
        return (
          <div key={field.key} className={clsx("min-w-0 space-y-2", field.wide && "sm:col-span-2")}>
            <label htmlFor={id} className="block text-sm text-silver-400">{field.label}</label>
            {field.kind === "long" && <Textarea id={id} rows={3} className="min-h-24" value={string} required={field.required} onChange={(event) => set(event.target.value)} />}
            {field.kind === "text" && <Input id={id} value={string} required={field.required} onChange={(event) => set(event.target.value)} />}
            {field.kind === "number" && <Input id={id} type="number" step="any" value={string} required={field.required} onChange={(event) => set(event.target.value === "" ? null : Number(event.target.value))} />}
            {field.kind === "list" && <ListInput id={id} value={(value as string[] | null) ?? []} onChange={set} />}
            {field.kind === "select" && (
              <Select id={id} value={string} required={field.required} onChange={(event) => set(event.target.value || null)}>
                {!field.required && <option value="">Not set</option>}
                {field.options?.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
              </Select>
            )}
            {field.hint && <p className="text-xs leading-5 text-silver-500">{field.hint}</p>}
          </div>
        );
      })}
    </div>
  );
}

/** Create/edit form for one stored record. */
export function RecordForm({ fields, initial, submitLabel = "Save", onSubmit, onCancel }: {
  fields: FieldSpec[];
  initial: Values;
  submitLabel?: string;
  onSubmit: (values: Values) => Promise<void>;
  onCancel?: () => void;
}) {
  const [values, setValues] = useState<Values>(initial);
  const task = useTask();
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    await task.run(() => onSubmit(compact(values)));
  };
  return (
    <form onSubmit={submit} className="space-y-6">
      <Fields fields={fields} values={values} onChange={setValues} />
      {task.error && <Alert variant="error">{task.error}</Alert>}
      <div className="flex gap-2">
        <Button type="submit" size="sm" disabled={task.busy}>{task.busy ? "Working…" : submitLabel}</Button>
        {onCancel && <Button variant="ghost" size="sm" onClick={onCancel}>Cancel</Button>}
      </div>
    </form>
  );
}

export function ConfirmButton({ label, question, onConfirm }: { label: string; question: string; onConfirm: () => Promise<void> }) {
  const [asking, setAsking] = useState(false);
  const task = useTask();
  if (!asking) {
    return <button type="button" onClick={() => setAsking(true)} className="min-h-9 text-xs text-silver-500 hover:text-danger">{label}</button>;
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-3 text-xs">
      <span className={task.error ? "text-danger" : "text-silver-200"}>{task.error ?? question}</span>
      <button type="button" disabled={task.busy} className="min-h-9 text-danger" onClick={() => task.run(onConfirm)}>{label}</button>
      <button type="button" className="min-h-9 text-silver-400" onClick={() => setAsking(false)}>Keep</button>
    </span>
  );
}

export function pick(row: object, fields: FieldSpec[]): Values {
  return Object.fromEntries(fields.map((field) => [field.key, (row as Values)[field.key]]));
}

export function useCharacterPath(): string {
  const { universeId, dossier } = useStudio();
  return `universes/${universeId}/characters/${dossier.entity.id}`;
}
