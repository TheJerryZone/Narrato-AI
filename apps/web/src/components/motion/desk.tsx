import { architectFetch } from "../architect/architect-client";
import type { Transport } from "./player";
import type { Asset, Reel, Schema, Shot, Studio, Tools, World } from "./reel";

export const rooms = {
  forge: "Animation Forge",
  style: "Anime Visual Intelligence",
  identity: "Character Motion Identity",
  living: "Living Panels",
  motion: "Frame-to-Motion",
  perform: "Performance Lab",
  impact: "Impact Chamber",
  view: "Director’s Viewfinder",
  effects: "Effects Lab",
  sound: "Sound & Dialogue",
  check: "Motion Guardian",
  screen: "Screening Room",
  history: "History",
};
export type Room = keyof typeof rooms;
export type Panel = {
  id: string;
  title: string;
  description: string;
  dialogue: string;
  asset_id: string | null;
};
export type Book = {
  panels: Panel[];
  pages: { id: string; title: string; panels: string[] }[];
  script: Schema["Section"][];
};
export type Desk = {
  world: World;
  edit: boolean;
  upload: boolean;
  busy: boolean;
  dirty: boolean;
  studio: Studio;
  reel: Reel;
  tools: Tools;
  book: Book;
  assets: Asset[];
  path: string;
  go: (room: Room) => void;
  shot: Shot | undefined;
  pick: (id: string) => void;
  clip: string | null;
  select: (id: string | null) => void;
  change: (reel: Reel) => void;
  action: (fn: () => Promise<void>, refresh?: boolean) => Promise<void>;
  uploadFile: (file: File, apply?: (asset: Asset) => void) => void;
  transport: Transport;
  draft: Partial<Schema["GenerationInput"]>;
  prepare: (draft: Partial<Schema["GenerationInput"]>) => void;
};
export function post<T>(d: Desk, operation: string, data: object = {}) {
  return architectFetch<T>(`${d.path}/${operation}`, {
    method: "POST",
    body: JSON.stringify({ version: d.studio.project.version, ...data }),
  });
}
export const images = (d: Desk) =>
  d.assets.filter((a) => a.content_type.startsWith("image/"));
export const people = (d: Desk) =>
  d.world.entities.filter((e) => e.entity_type === "character");
export const provider = (d: Desk, kind: string) =>
  d.tools.providers.find((p) => p.kind === kind);

export function Range({
  label,
  value,
  set,
  min = 0,
  max = 1,
  step = 0.05,
}: {
  label: string;
  value: number;
  set: (v: number) => void;
  min?: number;
  max?: number;
  step?: number;
}) {
  return (
    <label>
      {label} · {Math.round(value * 100) / 100}
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => set(Number(e.target.value))}
      />
    </label>
  );
}
export function Seconds({
  label,
  value,
  set,
  min = 0,
  max = 600000,
}: {
  label: string;
  value: number;
  set: (ms: number) => void;
  min?: number;
  max?: number;
}) {
  // Commit on blur so half-typed numbers never reach the timeline.
  return (
    <label>
      {label} (s)
      <input
        key={value}
        type="number"
        step="0.1"
        min={min / 1000}
        max={max / 1000}
        defaultValue={value / 1000}
        onBlur={(e) => {
          const ms = Math.round(Number(e.target.value) * 1000);
          if (e.target.value && Number.isFinite(ms) && ms !== value)
            set(Math.max(min, Math.min(max, ms)));
          else e.target.value = String(value / 1000);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.currentTarget.blur();
        }}
      />
    </label>
  );
}
export function ShotPicker({ d }: { d: Desk }) {
  return d.reel.shots.length ? (
    <label>
      Shot
      <select value={d.shot?.id ?? ""} onChange={(e) => d.pick(e.target.value)}>
        {d.reel.shots.map((s, i) => (
          <option key={s.id} value={s.id}>
            {i + 1}. {s.title}
          </option>
        ))}
      </select>
    </label>
  ) : (
    <p>
      No shots yet.{" "}
      <button onClick={() => d.go("forge")}>Open the Animation Forge</button>
    </p>
  );
}
export function Cast({
  d,
  ids,
  set,
}: {
  d: Desk;
  ids: string[];
  set: (ids: string[]) => void;
}) {
  const all = people(d);
  return all.length ? (
    <div className="vp-tools" role="group" aria-label="Characters">
      {all.map((c) => (
        <button
          key={c.id}
          aria-pressed={ids.includes(c.id)}
          onClick={() =>
            set(ids.includes(c.id) ? ids.filter((i) => i !== c.id) : [...ids, c.id])
          }
        >
          {c.name}
        </button>
      ))}
    </div>
  ) : (
    <p>This universe has no characters yet.</p>
  );
}
export function Media({ d, set }: { d: Desk; set?: (a: Asset) => void }) {
  return d.upload && d.edit ? (
    <label>
      Upload artwork (10 MiB), or video and audio (60 MiB)
      <input
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif,video/mp4,video/webm,audio/mpeg,audio/wav,audio/ogg"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) d.uploadFile(file, set);
          e.target.value = "";
        }}
      />
    </label>
  ) : null;
}
