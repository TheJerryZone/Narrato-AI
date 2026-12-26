"use client";

import { useRef, useState } from "react";
import { architectFetch, type AssetRead } from "@/components/architect/architect-client";
import { assetUrl, humanize, options, type FieldSpec, type VisualReference, type Values } from "@/components/characters/characters-client";
import { SectionSheet } from "@/components/characters/identity-forge";
import { ConfirmButton, pick, RecordForm, Scene, send, useCharacterPath, useStudio, useTask } from "@/components/characters/kit";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";

const SLOTS = [{ value: "primary", label: "Primary portrait" }, { value: "face", label: "Face" }, { value: "full_body", label: "Full body" }, ...options("outfit", "expression", "alternate")];
const DETAILS: FieldSpec[] = [
  { key: "slot", label: "What it shows", kind: "select", required: true, options: SLOTS },
  { key: "look_label", label: "Look or outfit name", kind: "text" },
  { key: "description", label: "Description", kind: "long", wide: true },
  { key: "generation_instructions", label: "Instructions for generating from it", kind: "long", wide: true },
];

function Plate({ reference }: { reference: VisualReference }) {
  const { universeId, dossier, can, refresh } = useStudio();
  const base = `${useCharacterPath()}/references/${reference.id}`;
  const [editing, setEditing] = useState(false);
  const task = useTask();
  const slot = SLOTS.find((s) => s.value === reference.slot)?.label ?? humanize(reference.slot);
  const lead = reference.slot === "primary" && reference.approved;
  if (editing) return <li className="col-span-full"><RecordForm fields={DETAILS} initial={pick(reference, DETAILS)} onCancel={() => setEditing(false)} onSubmit={async (v) => { await send(base, "PUT", { ...v, asset_id: reference.asset_id, expected_version: reference.version }); await refresh(); setEditing(false); }} /></li>;
  return (
    <li className={lead ? "col-span-2 row-span-2 min-w-0" : "min-w-0"}>
      <a href={assetUrl(universeId, reference.asset_id)} target="_blank" rel="noreferrer" className="block overflow-hidden rounded-sm bg-ink-850">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={assetUrl(universeId, reference.asset_id)} alt={reference.description ?? `${slot} of ${dossier.entity.name}`} className="aspect-[3/4] w-full object-cover" />
      </a>
      <p className="mt-2 break-words text-sm text-silver-50">{reference.look_label ?? slot}</p>
      <p className={`text-xs ${reference.approved ? "text-success" : "text-silver-500"}`}>{reference.look_label ? `${slot}. ` : ""}{reference.approved ? "Approved" : "Not approved"}{reference.origin === "ai" ? ", generated" : ""}</p>
      {reference.description && <p className="mt-1 break-words text-xs leading-5 text-silver-400">{reference.description}</p>}
      <div className="flex flex-wrap gap-x-4 text-xs">
        {can.approve && <button type="button" disabled={task.busy} className="min-h-9 text-silver-400 hover:text-silver-50" onClick={() => task.run(async () => { await send(`${base}/approval`, "POST", { expected_version: reference.version, approved: !reference.approved }); await refresh(); })}>{reference.approved ? "Withdraw" : "Approve"}</button>}
        {can.upload && <button type="button" className="min-h-9 text-silver-400 hover:text-silver-50" onClick={() => setEditing(true)}>Edit</button>}
        {can.upload && <ConfirmButton label="Remove" question="Remove it?" onConfirm={async () => { await send(base, "DELETE"); await refresh(); }} />}
      </div>
      {task.error && <Alert variant="error">{task.error}</Alert>}
    </li>
  );
}

function Upload({ onClose }: { onClose: () => void }) {
  const { universeId, dossier, refresh } = useStudio();
  const path = useCharacterPath();
  const [file, setFile] = useState<File | null>(null);
  const uploaded = useRef<{ file: File; id: string } | null>(null);
  const submit = async (values: Values) => {
    if (!file) throw new Error("No file");
    if (uploaded.current?.file !== file) {
      const body = new FormData();
      body.set("file", file);
      body.set("kind", "reference_art");
      body.set("title", `${dossier.entity.name} reference`);
      body.set("entity_id", dossier.entity.id);
      const asset = await architectFetch<AssetRead>(`universes/${universeId}/assets`, { method: "POST", body });
      uploaded.current = { file, id: asset.id };
    }
    await send(`${path}/references`, "POST", { ...values, asset_id: uploaded.current.id });
    await refresh();
    onClose();
  };
  return (
    <div className="mb-10 space-y-6">
      <label className="block text-sm text-silver-400">Image (PNG, JPEG or WebP, up to 10 MB)
        <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="mt-2 block w-full text-sm text-silver-200 file:mr-4 file:min-h-10 file:rounded-full file:border-0 file:bg-ink-700 file:px-4 file:text-silver-50" />
      </label>
      {file ? <RecordForm fields={DETAILS} initial={{ slot: dossier.references.some((r) => r.slot === "primary") ? "outfit" : "primary" }} submitLabel="Add reference" onSubmit={submit} onCancel={onClose} /> : <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>}
    </div>
  );
}

function Generate() {
  const { ai, dossier, refresh } = useStudio();
  const path = useCharacterPath();
  const [picked, setPicked] = useState<string[]>([]);
  const approved = dossier.references.filter((r) => r.approved);
  if (!ai.image_available) return <p className="text-sm leading-6 text-silver-400">No image generator is connected to this server. Written appearance and uploaded references work without one.</p>;
  return (
    <div className="space-y-6">
      {ai.image_last_error && <Alert variant="info">The image generator refused the last request: {ai.image_last_error}. You can still upload references.</Alert>}
      {approved.length > 0 ? (
        <fieldset>
          <legend className="text-sm text-silver-400">Keep the likeness of (up to 4)</legend>
          <div className="mt-2 flex flex-wrap gap-x-6">
            {approved.map((r) => <label key={r.id} className="flex min-h-11 items-center gap-2 text-sm text-silver-200"><input type="checkbox" className="size-4 accent-amber-400" disabled={!picked.includes(r.id) && picked.length >= 4} checked={picked.includes(r.id)} onChange={(e) => setPicked((all) => e.target.checked ? [...all, r.id] : all.filter((id) => id !== r.id))} />{r.look_label ?? SLOTS.find((s) => s.value === r.slot)?.label}</label>)}
          </div>
        </fieldset>
      ) : <p className="text-sm leading-6 text-silver-400">With no approved reference, the image is made from the written appearance alone and the likeness may drift.</p>}
      <RecordForm fields={[DETAILS[0], DETAILS[1], { key: "instructions", label: "What should change in this image", kind: "long", wide: true }]} initial={{ slot: approved.length ? "outfit" : "primary" }} submitLabel="Generate image" onSubmit={async (v) => { try { await send(`${path}/images`, "POST", { ...v, reference_ids: picked }); } finally { await refresh(); } }} />
    </div>
  );
}

export function VisualLab() {
  const { dossier, can } = useStudio();
  const [uploading, setUploading] = useState(false);
  const refs = [...dossier.references].sort((a, b) => Number(b.slot === "primary" && b.approved) - Number(a.slot === "primary" && a.approved));
  return (
    <Scene title="Visual Lab" intro="Approved references hold the likeness steady when the clothes, age or style change." action={can.upload && <Button size="sm" onClick={() => setUploading(true)}>Upload reference</Button>}>
      {uploading && <Upload onClose={() => setUploading(false)} />}
      {refs.length > 0 && <ul className="mb-14 grid grid-cols-2 gap-x-4 gap-y-7 md:grid-cols-3 xl:grid-cols-4">{refs.map((r) => <Plate key={r.id} reference={r} />)}</ul>}
      <h3 className="mb-6 border-b border-white/10 pb-3 font-display text-2xl text-silver-50">Written appearance</h3>
      <SectionSheet section="appearance" developLabel="Suggest an appearance" />
      {can.create && can.upload && <><h3 className="mb-6 mt-14 border-b border-white/10 pb-3 font-display text-2xl text-silver-50">Generate an image</h3><Generate /></>}
    </Scene>
  );
}
