"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { architectFetch } from "@/components/architect/architect-client";
import { Portrait } from "@/components/characters/cast-gallery";
import { humanize, VARIANT_KINDS, type CharacterDossier, type Values } from "@/components/characters/characters-client";
import { profileChanges } from "@/components/characters/evolution-arc";
import { Empty, RecordForm, Scene, send, useCharacterPath, useStudio, useTask } from "@/components/characters/kit";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";

const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const portraitOf = (d: CharacterDossier) => d.references.find((r) => r.slot === "primary" && r.approved)?.asset_id ?? null;

function Compare({ other }: { other: CharacterDossier }) {
  const { dossier, universeId } = useStudio();
  const rows = profileChanges(dossier.profile as unknown as Values, other.profile as unknown as Values);
  const sides = [dossier, other];
  return (
    <section aria-label="Comparison" className="mt-10">
      <div className="grid grid-cols-2 gap-4 sm:gap-8">
        {sides.map((d) => <div key={d.entity.id} className="min-w-0"><Portrait universeId={universeId} assetId={portraitOf(d)} name={d.entity.name} className="aspect-[4/5] max-h-[28rem] w-full" /><p className="mt-3 break-words font-display text-2xl text-silver-50">{d.entity.name}</p><p className="text-sm text-silver-400">{count(d.memories.length, "memory", "memories")}, {count(d.relations.length, "relationship")}, {count(d.arcs.length, "arc")}</p></div>)}
      </div>
      <dl className="mt-8 divide-y divide-white/10 border-y border-white/10 text-sm leading-6">
        {rows.map((r, i) => <div key={i} className="py-4"><dt className="text-silver-500">{r.label}</dt><dd className="mt-1 grid grid-cols-2 gap-4 sm:gap-8"><span className="min-w-0 break-words text-silver-200">{r.before || "Not set"}</span><span className="min-w-0 break-words text-silver-50">{r.after || "Not set"}</span></dd></div>)}
      </dl>
      {!rows.length && <p className="text-sm text-silver-400">Their profiles are identical so far. Open the variant and change what diverged.</p>}
    </section>
  );
}

export function Multiverse() {
  const { dossier, can, universeId } = useStudio();
  const path = useCharacterPath();
  const router = useRouter();
  const [creating, setCreating] = useState(false);
  const [other, setOther] = useState<CharacterDossier | null>(null);
  const task = useTask();
  const linked = [
    ...(dossier.variant_of ? [{ id: dossier.variant_of.original_character_id, name: dossier.variant_of.original_name, note: "The original", divergence: dossier.variant_of.divergence }] : []),
    ...dossier.variants.map((v) => ({ id: v.character_id, name: v.name, note: humanize(v.kind), divergence: v.divergence })),
  ];
  return (
    <Scene title="Multiverse" intro="Other versions of the same soul. Each is its own character, so changing one never touches the original." action={can.create && <Button size="sm" onClick={() => setCreating(true)}>Create a version</Button>}>
      {creating && <div className="mb-10"><RecordForm fields={[{ key: "name", label: "Name", kind: "text", required: true }, { key: "kind", label: "Kind of version", kind: "select", required: true, options: VARIANT_KINDS }, { key: "divergence", label: "What went differently", kind: "long", wide: true }, { key: "copy_memories", label: "Bring their memories along", kind: "check" }]} initial={{ name: `${dossier.entity.name} (other)`, kind: "alternate_universe", copy_memories: true }} submitLabel="Create version" onCancel={() => setCreating(false)} onSubmit={async (v) => { const made = await send<CharacterDossier>(`${path}/variants`, "POST", v); router.push(`/universes/${universeId}/characters/${made.entity.id}`); }} /></div>}
      {!linked.length && <Empty>There is only one {dossier.entity.name}. Create a younger self, a corrupted self, or the one who made the other choice.</Empty>}
      <ul className="divide-y divide-white/10">
        {linked.map((v) => <li key={v.id} className="flex flex-wrap items-center justify-between gap-4 py-5"><div className="min-w-0"><p className="text-sm text-amber-300">{v.note}</p><Link href={`/universes/${universeId}/characters/${v.id}`} className="break-words font-display text-2xl text-silver-50 hover:text-amber-300">{v.name}</Link>{v.divergence && <p className="mt-1 max-w-prose text-sm leading-6 text-silver-400">{v.divergence}</p>}</div><Button size="sm" variant="secondary" disabled={task.busy} onClick={() => task.run(async () => setOther(await architectFetch<CharacterDossier>(`universes/${universeId}/characters/${v.id}`)))}>Compare</Button></li>)}
      </ul>
      {task.error && <Alert variant="error">{task.error}</Alert>}
      {other && <Compare other={other} />}
    </Scene>
  );
}
