import {
  addClip,
  blank,
  clip,
  editClip,
  findClip,
  LIMIT,
  total,
  uid,
  type Clip,
  type Reel,
  type Schema,
  type Track,
} from "../motion/reel";

export type Line = Schema["LineRead"];
export type Take = Schema["RecordingRead"];
export type Effect = Schema["EffectRead"];
export type SoundClip = Clip & { line_id?: string | null };
export type Studio = Omit<Schema["SoundStudio"], "mix"> & {
  mix: { tracks: Track[] };
};
export const kinds: Track["kind"][] = ["dialogue", "sound", "music"];
const titles: Partial<Record<Track["kind"], string>> = {
  dialogue: "Dialogue",
  sound: "Sound effects",
  music: "Background music",
};

/** The Motion timeline edits a reel, so a mix is one with only audio tracks. */
export function toReel(mix: { tracks: Track[] }): Reel {
  const missing = kinds.filter((k) => !mix.tracks.some((t) => t.kind === k));
  return {
    ...blank(),
    tracks: [
      ...mix.tracks,
      ...missing.map((kind) => ({
        id: uid(),
        title: titles[kind]!,
        kind,
        hidden: false,
        locked: false,
        clips: [],
      })),
    ].sort((a, b) => kinds.indexOf(a.kind) - kinds.indexOf(b.kind)),
  };
}
export const approved = (l: Line) =>
  l.recordings.find((r) => r.id === l.recording_id && r.asset_id);
export const working = (r: Take) => ["queued", "running"].includes(r.status);
export const onTimeline = (r: Reel, line: string) =>
  r.tracks
    .flatMap((t) => t.clips as SoundClip[])
    .filter((c) => c.line_id === line)
    .sort((a, b) => a.start - b.start)[0];

/** Add a line after the last one, or swap its clip to the approved take. */
export function placeLine(r: Reel, l: Line): Reel {
  const take = approved(l);
  if (!take?.asset_id || !take.duration_ms) return r;
  const held = onTimeline(r, l.id);
  if (held?.asset_id === take.asset_id) return r;
  const fresh = {
    asset_id: take.asset_id,
    length: take.duration_ms,
    text: take.text,
    character_id: take.character_id,
  };
  if (held) {
    if (r.tracks.some((t) => t.locked && t.clips.some((c) => (c as SoundClip).line_id === l.id)))
      return r;
    // A split line has several clips; the new take replaces them all.
    const rest = r.tracks.map((t) => ({
      ...t,
      clips: t.clips.filter((c) => c.id === held.id || (c as SoundClip).line_id !== l.id),
    }));
    return editClip({ ...r, tracks: rest }, held.id, {
      ...fresh,
      offset: 0,
      fade_in: 0,
      fade_out: 0,
    });
  }
  const spoken = r.tracks
    .filter((t) => t.kind === "dialogue")
    .flatMap((t) => t.clips.map((c) => c.start + c.length));
  const at = spoken.length ? Math.max(...spoken) + 300 : 0;
  if (at + take.duration_ms > LIMIT) return r;
  const made: SoundClip = {
    ...clip(`${l.speaker || "Narrator"} · ${take.text}`, at, take.duration_ms, fresh),
    line_id: l.id,
  };
  return addClip(r, "dialogue", made);
}
/** Repeat a clip back to back until the rest of the scene ends. */
export function loop(r: Reel, id: string): Reel {
  const hit = findClip(r, id);
  if (!hit) return r;
  const { clip: c, track } = hit;
  const until = total({
    ...r,
    tracks: r.tracks.map((t) =>
      t === track ? { ...t, clips: t.clips.filter((x) => x.id !== id) } : t,
    ),
  });
  const next = Math.min(
    until,
    ...track.clips.filter((x) => x.start > c.start).map((x) => x.start),
  );
  const copies: Clip[] = [];
  for (let at = c.start + c.length; at < next - 40; at += c.length) {
    if (copies.length > 100) break;
    const length = Math.min(c.length, next - at);
    copies.push({
      ...c,
      id: uid(),
      start: at,
      length,
      fade_in: 0,
      fade_out: Math.min(c.fade_out, length),
    });
  }
  if (!copies.length) return r;
  return {
    ...r,
    tracks: r.tracks.map((t) =>
      t === track
        ? {
            ...t,
            clips: [
              ...t.clips.map((x) => (x.id === id ? { ...x, fade_out: 0 } : x)),
              ...copies,
            ],
          }
        : t,
    ),
  };
}
/** Read the real length so clips never run past their file. */
export async function measure(url: string) {
  // Browsers only know the length of a complete local copy.
  const response = await fetch(url);
  if (!response.ok) throw Error("That audio file could not be loaded.");
  const local = URL.createObjectURL(await response.blob());
  const node = new Audio(local);
  return new Promise<number>((done, reject) => {
    node.onloadedmetadata = () =>
      Number.isFinite(node.duration)
        ? done(Math.floor(node.duration * 1000))
        : reject(Error("This browser cannot read the length of that audio file."));
    node.onerror = () =>
      reject(Error("This browser cannot read that audio file."));
  }).finally(() => URL.revokeObjectURL(local));
}
