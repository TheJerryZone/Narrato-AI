"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useCallback, useMemo, useState, type ComponentType } from "react";
import { architectFetch, type AIStatusResponse, type EntityRead, type SuggestionRead } from "@/components/architect/architect-client";
import { Interview } from "@/components/characters/assistant";
import { Portrait } from "@/components/characters/cast-gallery";
import { humanize, type CharacterCard, type CharacterDossier } from "@/components/characters/characters-client";
import { EvolutionArc } from "@/components/characters/evolution-arc";
import { IdentityForge } from "@/components/characters/identity-forge";
import { IdentityGuardian } from "@/components/characters/identity-guardian";
import { Scene, StudioProvider, type Studio } from "@/components/characters/kit";
import { MemoryVault } from "@/components/characters/memory-vault";
import { Multiverse } from "@/components/characters/multiverse";
import { RelationshipWeb } from "@/components/characters/relationship-web";
import { VisualLab } from "@/components/characters/visual-lab";
import { VoiceprintStudio } from "@/components/characters/voiceprint-studio";

function InterviewRoom() {
  return (
    <Scene title="Interview" intro="Ask about this character. Answers come from the records and say what each part rests on.">
      <Interview />
    </Scene>
  );
}

const ROOMS: { id: string; label: string; view: ComponentType }[] = [
  { id: "identity", label: "Identity Forge", view: IdentityForge },
  { id: "visual", label: "Visual Lab", view: VisualLab },
  { id: "memory", label: "Memory Vault", view: MemoryVault },
  { id: "relationships", label: "Relationship Web", view: RelationshipWeb },
  { id: "arc", label: "Evolution Arc", view: EvolutionArc },
  { id: "voice", label: "Voiceprint Studio", view: VoiceprintStudio },
  { id: "guardian", label: "Identity Guardian", view: IdentityGuardian },
  { id: "multiverse", label: "Multiverse", view: Multiverse },
  { id: "interview", label: "Interview", view: InterviewRoom },
];

export function CharacterWorkspace({ universeId, universeName, initial, permissions }: {
  universeId: string;
  universeName: string;
  initial: { dossier: CharacterDossier; cast: CharacterCard[]; entities: EntityRead[]; suggestions: SuggestionRead[]; ai: AIStatusResponse };
  permissions: string[];
}) {
  const [data, setData] = useState(initial);
  const [room, setRoom] = useState("identity");
  const characterId = initial.dossier.entity.id;
  const refresh = useCallback(async () => {
    const base = `universes/${universeId}`;
    const [dossier, cast, suggestions, ai] = await Promise.all([
      architectFetch<CharacterDossier>(`${base}/characters/${characterId}`),
      architectFetch<CharacterCard[]>(`${base}/characters`),
      architectFetch<SuggestionRead[]>(`${base}/ai/suggestions?status=pending`),
      architectFetch<AIStatusResponse>("ai/status"),
    ]);
    setData((current) => ({ ...current, dossier, cast, suggestions, ai }));
  }, [universeId, characterId]);
  const studio = useMemo<Studio>(() => ({
    universeId,
    ...data,
    can: {
      create: permissions.includes("content.create"),
      edit: permissions.includes("content.edit"),
      approve: permissions.includes("content.approve"),
      upload: permissions.includes("assets.upload"),
    },
    refresh,
  }), [universeId, data, permissions, refresh]);

  const { entity, profile, references, variant_of: variantOf } = data.dossier;
  const portrait = references.find((r) => r.slot === "primary" && r.approved)?.asset_id ?? null;
  const facts = [profile.identity?.occupation, profile.identity?.species_note, profile.identity?.age && `Age ${profile.identity.age}`, profile.identity?.nature && humanize(profile.identity.nature)].filter(Boolean);
  const View = ROOMS.find((r) => r.id === room)?.view ?? IdentityForge;

  return (
    <StudioProvider value={studio}>
      <div className="page-shell">
        <Link href={`/universes/${universeId}/characters`} className="inline-flex min-h-9 items-center gap-2 text-sm text-silver-400 hover:text-silver-50">
          <ArrowLeft size={14} aria-hidden="true" />The cast of {universeName}
        </Link>
        <header className="mt-4 grid grid-cols-[6.5rem_1fr] items-end gap-5 sm:grid-cols-[13rem_1fr] sm:gap-9">
          <Portrait universeId={universeId} assetId={portrait} name={entity.name} className="aspect-[3/4]" />
          <div className="min-w-0 pb-1">
            <h1 className="display-heading break-words text-4xl leading-[0.95] text-silver-50 sm:text-7xl">{entity.name}</h1>
            {facts.length > 0 && <p className="mt-3 text-sm text-silver-200">{facts.join(", ")}</p>}
            {entity.summary && <p className="mt-2 hidden max-w-2xl text-base leading-7 text-silver-400 sm:block">{entity.summary}</p>}
            <p className="mt-3 text-sm text-silver-500">
              {humanize(entity.canon_status)}
              {variantOf && <>. {humanize(variantOf.kind)} version of <Link className="text-amber-300 underline underline-offset-4" href={`/universes/${universeId}/characters/${variantOf.original_character_id}`}>{variantOf.original_name}</Link></>}
            </p>
          </div>
        </header>
        {entity.summary && <p className="mt-5 text-sm leading-6 text-silver-400 sm:hidden">{entity.summary}</p>}
        <div className="mt-9 grid min-w-0 gap-8 lg:grid-cols-[11rem_minmax(0,1fr)] lg:gap-14">
          <nav aria-label="Character rooms" className="-mx-4 flex gap-5 overflow-x-auto [scrollbar-width:none] border-b border-white/10 px-4 lg:mx-0 lg:flex-col lg:gap-0 lg:self-start lg:border-b-0 lg:px-0 lg:sticky lg:top-24">
            {ROOMS.map((r) => (
              <button key={r.id} type="button" aria-current={room === r.id ? "page" : undefined} onClick={(event) => { setRoom(r.id); event.currentTarget.scrollIntoView({ block: "nearest", inline: "center" }); }} className={`min-h-11 shrink-0 whitespace-nowrap border-b-2 text-left text-sm transition-colors lg:border-b-0 lg:border-l-2 lg:pl-4 ${room === r.id ? "border-amber-400 text-silver-50" : "border-transparent text-silver-400 hover:text-silver-50 lg:border-white/10"}`}>{r.label}</button>
            ))}
          </nav>
          <View key={room} />
        </div>
      </div>
    </StudioProvider>
  );
}
