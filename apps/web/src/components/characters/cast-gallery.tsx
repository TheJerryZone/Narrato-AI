"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { AIStatusResponse, SuggestionRead } from "@/components/architect/architect-client";
import { Proposal } from "@/components/characters/assistant";
import { assetUrl, humanize, SECTION_FIELDS, type CharacterCard, type CharacterDossier, type FieldSpec, type Values } from "@/components/characters/characters-client";
import { Empty, RecordForm, send, useTask } from "@/components/characters/kit";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

const identityKeys = ["character_type", "nature", "occupation", "species_note"];
const CREATE_FIELDS: FieldSpec[] = [
  { key: "name", label: "Name", kind: "text", required: true },
  { key: "summary", label: "In one line", kind: "text" },
  ...SECTION_FIELDS.identity.filter((field) => identityKeys.includes(field.key)),
];

export function CastGallery({ universeId, cast, suggestions, ai, canCreate, canApprove }: {
  universeId: string;
  cast: CharacterCard[];
  suggestions: SuggestionRead[];
  ai: AIStatusResponse;
  canCreate: boolean;
  canApprove: boolean;
}) {
  const router = useRouter();
  const [mode, setMode] = useState<"manual" | "ai" | null>(null);
  const [search, setSearch] = useState("");
  const [idea, setIdea] = useState("");
  const task = useTask();
  const base = `universes/${universeId}`;
  const names = new Map(cast.map((c) => [c.id, c.name]));
  const shown = cast.filter((c) => `${c.name} ${c.occupation ?? ""} ${c.character_type ?? ""}`.toLowerCase().includes(search.toLowerCase()));
  const concepts = suggestions.filter((s) => s.kind === "create_entity" && (s.payload as Values).entity_type === "character");

  const create = async (values: Values) => {
    const { name, summary, ...identity } = values;
    const made = await send<CharacterDossier>(`${base}/characters`, "POST", { name, summary, identity });
    router.push(`/universes/${universeId}/characters/${made.entity.id}`);
  };
  const imagine = () =>
    task.run(async () => {
      await send(`${base}/character-concepts`, "POST", { instruction: idea.trim() });
      setIdea("");
      router.refresh();
    });

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 border-b border-white/10 pb-5">
        <div className="w-full min-w-0 sm:max-w-xs sm:flex-1"><Input type="search" aria-label="Search the cast" placeholder="Search the cast" value={search} onChange={(event) => setSearch(event.target.value)} /></div>
        {cast.length > 1 && <Button size="sm" variant="ghost" href={`/universes/${universeId}/characters/scenes`}>Play a scene</Button>}
        {canCreate && <Button size="sm" onClick={() => setMode("manual")}>New character</Button>}
        {canCreate && ai.available && <Button size="sm" variant="secondary" onClick={() => setMode("ai")}>Imagine one with AI</Button>}
      </div>
      {mode === "manual" && <div className="max-w-3xl border-b border-white/10 py-8"><RecordForm fields={CREATE_FIELDS} initial={{}} submitLabel="Create character" onSubmit={create} onCancel={() => setMode(null)} /></div>}
      {mode === "ai" && (
        <form className="max-w-3xl space-y-3 border-b border-white/10 py-8" onSubmit={(event) => { event.preventDefault(); void imagine(); }}>
          <label className="block text-sm text-silver-400">Who does this universe need?<Textarea className="mt-2 min-h-20" rows={3} minLength={3} maxLength={4000} required value={idea} onChange={(event) => setIdea(event.target.value)} /></label>
          <div className="flex gap-2"><Button type="submit" size="sm" disabled={task.busy}>{task.busy ? "Imagining…" : "Propose a character"}</Button><Button size="sm" variant="ghost" onClick={() => setMode(null)}>Cancel</Button></div>
          {task.error && <Alert variant="error">{task.error}</Alert>}
        </form>
      )}
      {concepts.length > 0 && (
        <div className="max-w-3xl space-y-8 border-b border-white/10 py-8">
          {concepts.map((s) => <Proposal key={s.id} universeId={universeId} suggestion={s} canApprove={canApprove} onDone={async (approved) => { if (approved?.result_entity_id) router.push(`/universes/${universeId}/characters/${approved.result_entity_id}`); else router.refresh(); }} />)}
        </div>
      )}
      {shown.length === 0 ? (
        <Empty>{cast.length ? "Nobody in the cast matches that search." : "No characters in this universe yet."}</Empty>
      ) : (
        <ul className="grid grid-cols-2 gap-x-4 gap-y-9 pt-8 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {shown.map((c) => (
            <li key={c.id} className="min-w-0">
              <Link href={`/universes/${universeId}/characters/${c.id}`} className="group block">
                <Portrait universeId={universeId} assetId={c.primary_asset_id} name={c.name} className="aspect-[3/4]" />
                <p className="mt-3 break-words font-display text-2xl leading-tight text-silver-50 group-hover:text-amber-300">{c.name}</p>
                <p className="mt-1 break-words text-sm text-silver-400">{c.variant_of ? `${humanize(c.variant_kind ?? "custom")} version of ${names.get(c.variant_of) ?? "another character"}` : (c.occupation ?? c.summary ?? (c.character_type ? humanize(c.character_type) : "Not described yet"))}</p>
                {c.canon_status !== "canon" && <p className="mt-1 text-xs text-silver-500">{humanize(c.canon_status)}</p>}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** An approved portrait, or the character's initial set as a plate when none exists. */
export function Portrait({ universeId, assetId, name, className = "" }: { universeId: string; assetId: string | null; name: string; className?: string }) {
  return (
    <div className={`relative overflow-hidden rounded-sm bg-ink-850 ${className}`}>
      {assetId ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={assetUrl(universeId, assetId)} alt={`Portrait of ${name}`} className="absolute inset-0 size-full object-cover" />
      ) : (
        <span aria-hidden="true" className="absolute -bottom-[0.18em] right-[0.06em] font-display text-[13rem] leading-none text-ink-600 select-none">{name.charAt(0).toUpperCase()}</span>
      )}
    </div>
  );
}
