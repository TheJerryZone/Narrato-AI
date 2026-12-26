import type { Schema, World } from "../stories/book";
export type { Schema, World };
export type Asset = Schema["AssetRead"];
export type Keyframe = Required<Schema["Keyframe"]>;
export type Clip = Required<Omit<Schema["Clip"], "keys">> & {
  keys: Keyframe[];
};
export type Track = Required<Omit<Schema["Track"], "clips">> & {
  clips: Clip[];
};
export type Shot = Required<Schema["Shot"]>;
export type Effect = Schema["PlannedShot"]["effects"][number];
export type Reel = Required<
  Omit<Schema["Reel"], "shots" | "tracks" | "camera" | "direction">
> & {
  shots: Shot[];
  tracks: Track[];
  camera: Keyframe[];
  direction: Required<Schema["ArtDirection"]>;
};
export type Studio = Omit<Schema["MotionStudio"], "reel"> & { reel: Reel };
export type Tools = Schema["MotionTools"];

export const LIMIT = 600000;
export const uid = () => crypto.randomUUID();
export const framings = [
  "Establishing shot",
  "Wide shot",
  "Medium shot",
  "Close-up",
  "Extreme close-up",
  "Over-the-shoulder",
  "Point of view",
  "Dynamic action",
];
export const cameras = [
  "Static",
  "Pan left",
  "Pan right",
  "Tilt up",
  "Tilt down",
  "Zoom in",
  "Zoom out",
  "Dolly in",
  "Dolly out",
  "Tracking",
  "Rotate",
  "Handheld",
];
export const effects: Record<Effect, { label: string; color: string }> = {
  speed_lines: { label: "Speed lines", color: "#ffffff" },
  motion_blur: { label: "Motion blur", color: "#ffffff" },
  impact: { label: "Manga impact", color: "#ffffff" },
  energy: { label: "Energy", color: "#7bdcff" },
  glow: { label: "Glow", color: "#ffd9a0" },
  smoke: { label: "Smoke", color: "#c9cbd6" },
  dust: { label: "Dust", color: "#cbb894" },
  sparks: { label: "Sparks", color: "#ffc14d" },
  lightning: { label: "Lightning", color: "#e2f0ff" },
  fire: { label: "Fire", color: "#ff7a2f" },
  rain: { label: "Rain", color: "#b9d2ea" },
  wind: { label: "Wind", color: "#eef6ff" },
  particles: { label: "Particles", color: "#fff0c4" },
  light: { label: "Dramatic light", color: "#fff2cf" },
  shake: { label: "Screen shake", color: "#ffffff" },
};
export const techniques = [
  "Motion comic",
  "Manga motion sequence",
  "Manhwa animation",
  "Animated comic panels",
  "2D anime animation",
  "Anime-inspired cinematic",
  "Character animation",
  "Illustrated story animation",
  "2.5D parallax animation",
  "Short animated film",
  "Anime opening",
  "Anime trailer",
  "Animated story episode",
  "Experimental animation",
];

export function key(at: number, delta: Partial<Keyframe> = {}): Keyframe {
  return {
    at: Math.round(at),
    x: 0,
    y: 0,
    scale: 1,
    rotation: 0,
    opacity: 1,
    ease: "in_out",
    ...delta,
  };
}
export function clip(
  title: string,
  start: number,
  length: number,
  delta: Partial<Clip> = {},
): Clip {
  return {
    id: uid(),
    title: title.slice(0, 120) || "Clip",
    shot_id: null,
    asset_id: null,
    character_id: null,
    effect: null,
    text: "",
    start: Math.round(start),
    length: Math.round(length),
    offset: 0,
    depth: 1,
    intensity: 0.5,
    volume: 1,
    color: "#ffffff",
    cutout: null,
    fade_in: 0,
    fade_out: 0,
    keys: [],
    ...delta,
  };
}
export function shot(title = "New shot", delta: Partial<Shot> = {}): Shot {
  return {
    id: uid(),
    title,
    scene: "Scene 01",
    panel_id: null,
    action: "",
    expression: "",
    environment: "",
    dialogue: "",
    framing: "Medium shot",
    camera: "Static",
    transition: "cut",
    duration: 3000,
    characters: [],
    ...delta,
  };
}
export function blank(): Reel {
  return {
    title: "",
    description: "",
    technique: "Motion comic",
    style_mode: "manga",
    direction: {
      style: "",
      palette: "",
      line: "",
      lighting: "",
      rendering: "",
      atmosphere: "",
      design: "",
      background: "",
      composition: "",
      references: [],
    },
    width: 1280,
    height: 720,
    fps: 24,
    background: "#05060a",
    shots: [],
    camera: [],
    tracks: [],
  };
}

/* Motion math. Kept in step with apps/api/app/motion/compose.py. */
export function noise(seed: number, i: number) {
  let n = (Math.imul(seed, 374761393) + Math.imul(i, 668265263)) >>> 0;
  n = Math.imul(n ^ (n >>> 13), 1274126177) >>> 0;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}
export const seedOf = (id: string) =>
  Number(BigInt("0x" + id.replaceAll("-", "")) % BigInt(1000003));
function eased(kind: Keyframe["ease"], t: number) {
  if (kind === "in") return t * t;
  if (kind === "out") return 1 - (1 - t) ** 2;
  if (kind === "in_out") return t * t * (3 - 2 * t);
  return kind === "hold" ? 0 : t;
}
export function sample(keys: Keyframe[], at: number): Keyframe {
  if (!keys.length) return key(0);
  if (at <= keys[0].at) return keys[0];
  for (let i = 1; i < keys.length; i++) {
    const a = keys[i - 1],
      b = keys[i];
    if (at >= b.at) continue;
    const t = eased(a.ease, (at - a.at) / (b.at - a.at));
    const mix = (f: "x" | "y" | "scale" | "rotation" | "opacity") =>
      a[f] + (b[f] - a[f]) * t;
    return {
      at,
      x: mix("x"),
      y: mix("y"),
      scale: mix("scale"),
      rotation: mix("rotation"),
      opacity: mix("opacity"),
      ease: a.ease,
    };
  }
  return keys[keys.length - 1];
}
export function envelope(c: Clip, at: number) {
  let level = 1;
  if (c.fade_in) level = Math.min(level, at / c.fade_in);
  if (c.fade_out) level = Math.min(level, (c.length - at) / c.fade_out);
  return Math.max(0, Math.min(1, level));
}
export function total(r: Reel) {
  const tracks = r.tracks.filter((t) => !t.hidden && t.clips.length);
  // Sound alone does not shorten the planned shots.
  const planned = tracks.every((t) => ["dialogue", "sound", "music"].includes(t.kind))
    ? r.shots.reduce((n, s) => n + s.duration, 0)
    : 0;
  return Math.max(
    planned,
    ...tracks.flatMap((t) => t.clips.map((c) => c.start + c.length)),
  );
}

/* Timeline edits. Each returns a new reel so undo can keep the old one. */
export function findClip(r: Reel, id: string | null) {
  for (const track of r.tracks) {
    const found = track.clips.find((c) => c.id === id);
    if (found) return { track, clip: found };
  }
  return null;
}
export function editClip(r: Reel, id: string, delta: Partial<Clip>): Reel {
  return {
    ...r,
    tracks: r.tracks.map((t) =>
      t.clips.some((c) => c.id === id)
        ? {
            ...t,
            clips: t.clips.map((c) => (c.id === id ? { ...c, ...delta } : c)),
          }
        : t,
    ),
  };
}
export const removeClip = (r: Reel, id: string): Reel => ({
  ...r,
  tracks: r.tracks.map((t) => ({
    ...t,
    clips: t.clips.filter((c) => c.id !== id),
  })),
});
export const isMedia = (kind: Track["kind"]) =>
  ["video", "dialogue", "sound", "music"].includes(kind);
const family = {
  video: "video",
  image: "still",
  character: "still",
  background: "still",
  effect: "effect",
  dialogue: "dialogue",
  sound: "audio",
  music: "audio",
};
export function moveClip(
  r: Reel,
  id: string,
  start: number,
  trackId?: string,
): Reel {
  const hit = findClip(r, id);
  if (!hit) return r;
  const moved = {
    ...hit.clip,
    start: Math.max(0, Math.min(LIMIT - hit.clip.length, Math.round(start))),
  };
  const target = r.tracks.find((t) => t.id === trackId);
  if (
    !target ||
    target === hit.track ||
    target.locked ||
    family[target.kind] !== family[hit.track.kind]
  )
    return editClip(r, id, { start: moved.start });
  return {
    ...r,
    tracks: r.tracks.map((t) =>
      t === target
        ? { ...t, clips: [...t.clips, moved] }
        : t === hit.track
          ? { ...t, clips: t.clips.filter((c) => c.id !== id) }
          : t,
    ),
  };
}
/** Keys inside [from, to), rebased to `from`, with sampled poses at the cuts. */
export function sliceKeys(keys: Keyframe[], from: number, to: number) {
  if (!keys.length) return keys;
  const inside = keys
    .filter((k) => k.at >= from && k.at <= to)
    .map((k) => ({ ...k, at: k.at - from }));
  if (inside[0]?.at !== 0)
    inside.unshift({
      ...sample(keys, from),
      at: 0,
      ease: keys.findLast((k) => k.at < from)?.ease ?? "linear",
    });
  const end = to - from;
  if (inside[inside.length - 1].at !== end && keys.some((k) => k.at > to))
    inside.push({ ...sample(keys, to), at: end });
  return inside;
}
export function trim(
  c: Clip,
  edge: "start" | "end",
  to: number,
  media: boolean,
): Partial<Clip> {
  const stop = c.start + c.length;
  if (edge === "end") {
    const length = Math.round(
      Math.max(40, Math.min(to, LIMIT) - c.start),
    );
    return {
      length,
      ...fades(c, length),
      keys: length < c.length ? sliceKeys(c.keys, 0, length) : c.keys,
    };
  }
  const floor = media ? Math.max(0, c.start - c.offset) : 0;
  const start = Math.round(Math.max(floor, Math.min(to, stop - 40))),
    delta = start - c.start,
    length = stop - start;
  return {
    start,
    length,
    ...(media ? { offset: c.offset + delta } : {}),
    ...fades(c, length),
    keys:
      delta > 0
        ? sliceKeys(c.keys, delta, c.length)
        : c.keys.map((k) => ({ ...k, at: k.at - delta })),
  };
}
function fades(c: Clip, length: number) {
  const fade_in = Math.min(c.fade_in, length);
  return { fade_in, fade_out: Math.min(c.fade_out, length - fade_in) };
}
export function split(r: Reel, id: string, at: number): Reel {
  const hit = findClip(r, id);
  if (!hit) return r;
  const c = hit.clip,
    cut = Math.round(at - c.start);
  if (cut < 40 || cut > c.length - 40) return r;
  const left: Clip = {
    ...c,
    length: cut,
    fade_in: Math.min(c.fade_in, cut),
    fade_out: 0,
    keys: sliceKeys(c.keys, 0, cut),
  };
  const right: Clip = {
    ...c,
    id: uid(),
    start: c.start + cut,
    length: c.length - cut,
    offset: isMedia(hit.track.kind) ? c.offset + cut : c.offset,
    fade_in: 0,
    fade_out: Math.min(c.fade_out, c.length - cut),
    keys: sliceKeys(c.keys, cut, c.length),
  };
  return {
    ...r,
    tracks: r.tracks.map((t) =>
      t === hit.track
        ? { ...t, clips: t.clips.flatMap((x) => (x === c ? [left, right] : [x])) }
        : t,
    ),
  };
}
const names: Record<Track["kind"], string> = {
  video: "Video",
  image: "Artwork",
  character: "Character",
  background: "Background",
  effect: "Effects",
  dialogue: "Dialogue",
  sound: "Sound",
  music: "Music",
};
const order: Track["kind"][] = [
  "background",
  "image",
  "video",
  "character",
  "effect",
  "dialogue",
  "sound",
  "music",
];
export function newTrack(r: Reel, kind: Track["kind"]): Reel {
  const count = r.tracks.filter((t) => t.kind === kind).length;
  const track: Track = {
    id: uid(),
    title: names[kind] + (count ? ` ${count + 1}` : ""),
    kind,
    hidden: false,
    locked: false,
    clips: [],
  };
  const at = r.tracks.findIndex(
    (t) => order.indexOf(t.kind) > order.indexOf(kind),
  );
  const tracks = [...r.tracks];
  tracks.splice(at < 0 ? tracks.length : at, 0, track);
  return { ...r, tracks };
}
/** Put a clip on the first free track of its kind, adding one when needed. */
export function addClip(r: Reel, kind: Track["kind"], c: Clip): Reel {
  const free = (t: Track) =>
    t.kind === kind &&
    !t.locked &&
    !t.hidden &&
    t.clips.every(
      (x) => x.start + x.length <= c.start || x.start >= c.start + c.length,
    );
  let next = r;
  if (!next.tracks.some(free)) next = newTrack(next, kind);
  const target = next.tracks.findLast(free)!;
  return {
    ...next,
    tracks: next.tracks.map((t) =>
      t === target ? { ...t, clips: [...t.clips, c] } : t,
    ),
  };
}
export function setKey(c: Clip, k: Keyframe): Partial<Clip> {
  return {
    keys: [...c.keys.filter((x) => x.at !== k.at), k].sort(
      (a, b) => a.at - b.at,
    ),
  };
}
export function shotStart(shots: Shot[], id: string) {
  let at = 0;
  for (const s of shots) {
    if (s.id === id) break;
    at += s.duration;
  }
  return at;
}
/** Reorder, retime or remove shots, carrying their clips and camera with them. */
export function relayout(r: Reel, shots: Shot[]): Reel {
  const was = new Map(
    r.shots.map((s) => [s.id, { at: shotStart(r.shots, s.id), s }]),
  );
  const now = new Map(
    shots.map((s) => [s.id, { at: shotStart(shots, s.id), s }]),
  );
  const tracks = r.tracks.map((t) => ({
    ...t,
    clips: t.clips.flatMap((c) => {
      const old = c.shot_id ? was.get(c.shot_id) : undefined;
      if (!old) return [c];
      const to = now.get(old.s.id);
      if (!to) return [];
      const moved = {
        ...c,
        start: Math.max(0, Math.min(LIMIT - 40, c.start + to.at - old.at)),
      };
      const reaches = c.start + c.length === old.at + old.s.duration;
      return [
        reaches && old.s.duration !== to.s.duration
          ? {
              ...moved,
              ...trim(moved, "end", to.at + to.s.duration, isMedia(t.kind)),
            }
          : moved,
      ];
    }),
  }));
  const camera = shots.flatMap((s) => {
    const old = was.get(s.id),
      to = now.get(s.id)!;
    if (!old) return [];
    return r.camera
      .filter((k) => k.at >= old.at && k.at < old.at + old.s.duration)
      .map((k) => ({
        ...k,
        at:
          to.at +
          Math.min(
            s.duration - 1,
            k.at === old.at + old.s.duration - 1
              ? s.duration - 1
              : k.at - old.at,
          ),
      }));
  });
  const seen = new Set<number>();
  return {
    ...r,
    shots,
    tracks,
    camera: camera
      .sort((a, b) => a.at - b.at)
      .filter((k) => !seen.has(k.at) && seen.add(k.at)),
  };
}
const closeness: Record<string, number> = {
  "Establishing shot": 1,
  "Wide shot": 1.05,
  "Medium shot": 1.18,
  "Close-up": 1.55,
  "Extreme close-up": 2.2,
  "Over-the-shoulder": 1.35,
  "Point of view": 1.25,
  "Dynamic action": 1.4,
};
export function cameraKeys(
  framing: string,
  move: string,
  length: number,
  strength = 0.5,
): Keyframe[] {
  const scale = closeness[framing] ?? 1.18,
    end = length - 1,
    d = 0.04 + strength * 0.14,
    near = 1 + strength * 0.5;
  const tilt = framing === "Dynamic action" ? -3 : 0;
  const pair = (a: Partial<Keyframe>, b: Partial<Keyframe>) => [
    key(0, { scale, rotation: tilt, ...a }),
    key(end, { scale, rotation: tilt, ...b }),
  ];
  switch (move) {
    case "Pan left":
      return pair({ x: d }, { x: -d });
    case "Pan right":
      return pair({ x: -d }, { x: d });
    case "Tilt up":
      return pair({ y: d }, { y: -d });
    case "Tilt down":
      return pair({ y: -d }, { y: d });
    case "Zoom in":
      return pair({}, { scale: scale * near });
    case "Zoom out":
      return pair({ scale: scale * near }, {});
    case "Dolly in":
      return pair({ y: d / 3 }, { y: -d / 4, scale: scale * near });
    case "Dolly out":
      return pair({ y: -d / 4, scale: scale * near }, { y: d / 3 });
    case "Tracking":
      return pair(
        { x: -d * 1.5, ease: "linear" },
        { x: d * 1.5, scale: scale * 1.04 },
      );
    case "Rotate":
      return pair(
        { rotation: tilt - 4 - strength * 8, scale: scale * 1.08 },
        { rotation: tilt + 4 + strength * 8, scale: scale * 1.08 },
      );
    case "Handheld": {
      const count = Math.max(2, Math.min(40, Math.round(length / 350)));
      return Array.from({ length: count + 1 }, (_, i) =>
        key((end * i) / count, {
          scale,
          x: (noise(7, i) - 0.5) * d * 0.35,
          y: (noise(8, i) - 0.5) * d * 0.35,
          rotation: tilt + (noise(9, i) - 0.5) * strength * 3,
        }),
      );
    }
    default:
      return pair({}, {});
  }
}
/** Replace one shot's camera. Other shots without a move get a neutral hold. */
export function aim(r: Reel, id: string, keys: Keyframe[]): Reel {
  let camera = r.camera,
    at = 0;
  for (const s of r.shots) {
    const from = at,
      to = at + s.duration;
    const inside = (k: Keyframe) => k.at >= from && k.at < to;
    if (s.id === id)
      camera = [
        ...camera.filter((k) => !inside(k)),
        ...keys.map((k) => ({ ...k, at: k.at + from })),
      ];
    else if (!camera.some(inside))
      camera = [...camera, key(from, { ease: "hold" })];
    at = to;
  }
  return { ...r, camera: [...camera].sort((a, b) => a.at - b.at) };
}
/** Add a planned shot to the end of the sequence and stage what it needs. */
export function stage(
  r: Reel,
  s: Shot,
  options: {
    asset?: string | null;
    effects?: Effect[];
    strength?: number;
  } = {},
): Reel {
  const at = r.shots.reduce((n, x) => n + x.duration, 0);
  let next: Reel = { ...r, shots: [...r.shots, s] };
  if (options.asset)
    next = addClip(
      next,
      "image",
      clip(s.title, at, s.duration, { shot_id: s.id, asset_id: options.asset }),
    );
  if (s.dialogue.trim())
    next = addClip(
      next,
      "dialogue",
      clip(`Line · ${s.title}`, at, s.duration, {
        shot_id: s.id,
        text: s.dialogue,
        fade_in: Math.min(150, s.duration / 4),
      }),
    );
  for (const kind of options.effects ?? [])
    next = addClip(
      next,
      "effect",
      clip(effects[kind].label, at, s.duration, {
        shot_id: s.id,
        effect: kind,
        color: effects[kind].color,
        fade_out: Math.min(300, Math.floor(s.duration / 4)),
      }),
    );
  return aim(
    next,
    s.id,
    cameraKeys(s.framing, s.camera, s.duration, options.strength),
  );
}

export const movements: Record<
  Schema["MotionPreset"]["movement"],
  string
> = {
  idle: "Idle",
  walking: "Walking",
  running: "Running",
  jumping: "Jumping",
  fighting: "Fighting",
  turning: "Turning",
  talking: "Talking",
  laughing: "Laughing",
  crying: "Crying",
  shouting: "Shouting",
  reaction: "Emotional reaction",
  custom: "Custom",
};
/** Whole-drawing motion for a movement. It moves the artwork, not its limbs. */
export function perform(
  movement: keyof typeof movements,
  length: number,
  strength: number,
): Keyframe[] {
  const s = 0.3 + strength * 1.4;
  const loop = (
    period: number,
    pose: (i: number) => Partial<Keyframe>,
  ): Keyframe[] => {
    const steps = Math.max(2, Math.min(110, Math.round(length / period)));
    return Array.from({ length: steps + 1 }, (_, i) =>
      key((length * i) / steps, i === steps ? pose(0) : pose(i)),
    );
  };
  const wave = (i: number) => (i % 2 ? 1 : -1);
  switch (movement) {
    case "idle":
      return loop(1100, (i) => ({
        y: i % 2 ? -0.006 * s : 0,
        scale: i % 2 ? 1 + 0.008 * s : 1,
      }));
    case "walking":
      return loop(280, (i) => ({
        y: i % 2 ? -0.018 * s : 0,
        rotation: wave(i) * 0.9 * s,
      }));
    case "running":
      return loop(150, (i) => ({
        y: i % 2 ? -0.04 * s : 0,
        rotation: 3 * s + wave(i) * 1.3 * s,
      }));
    case "jumping":
      return [
        key(0),
        key(length * 0.2, { y: 0.03 * s, scale: 0.97, ease: "out" }),
        key(length * 0.5, { y: -0.2 * s, scale: 1.02, ease: "in" }),
        key(length * 0.82, { y: 0.025 * s, scale: 0.97 }),
        key(length),
      ];
    case "fighting":
      return [
        key(0),
        key(length * 0.35, { x: -0.05 * s, rotation: -5 * s, ease: "in" }),
        key(length * 0.5, {
          x: 0.12 * s,
          rotation: 7 * s,
          scale: 1.08,
          ease: "hold",
        }),
        key(length * 0.7, { x: 0.12 * s, rotation: 7 * s, scale: 1.08 }),
        key(length),
      ];
    case "turning":
      return [
        key(0),
        key(length * 0.5, { x: 0.02 * s, rotation: 2.5 * s, scale: 0.98 }),
        key(length, { x: 0.04 * s, scale: 1.02 }),
      ];
    case "talking":
      return loop(190, (i) => ({
        y: -0.007 * s * noise(3, i),
        rotation: (noise(4, i) - 0.5) * 1.1 * s,
      }));
    case "laughing":
      return loop(110, (i) => ({
        y: i % 2 ? -0.014 * s : 0,
        rotation: -1.2 * s,
      }));
    case "crying":
      return loop(240, (i) => ({
        y: 0.008 * s + (i % 2 ? 0.005 * s : 0),
        rotation: 1.4 * s,
      }));
    case "shouting":
      return [
        key(0),
        key(length * 0.12, { scale: 0.97, ease: "out" }),
        key(length * 0.22, { scale: 1 + 0.11 * s }),
        ...[0.35, 0.5, 0.65].map((t, i) =>
          key(length * t, {
            scale: 1 + 0.1 * s,
            x: wave(i) * 0.006 * s,
          }),
        ),
        key(length),
      ];
    case "reaction":
      return [
        key(0),
        key(length * 0.15, { y: -0.03 * s, scale: 1 + 0.05 * s, ease: "out" }),
        key(length * 0.35, { scale: 1 + 0.02 * s }),
        key(length),
      ];
    default:
      return [key(0), key(length)];
  }
}
export const regions = {
  sway: "Hair or cloth sway",
  float: "Float",
  blink: "Eye squint",
  breathe: "Breathe",
  tremble: "Tremble",
};
export function regionKeys(
  kind: keyof typeof regions,
  length: number,
  strength: number,
): Keyframe[] {
  const s = 0.3 + strength * 1.4;
  const steps = (period: number) =>
    Math.max(2, Math.min(110, Math.round(length / period)));
  const loop = (period: number, on: Partial<Keyframe>, off = {}) => {
    const n = steps(period);
    return Array.from({ length: n + 1 }, (_, i) =>
      key((length * i) / n, i % 2 && i < n ? on : off),
    );
  };
  if (kind === "sway")
    return loop(
      900,
      { rotation: 2.2 * s, x: 0.006 * s },
      { rotation: -2.2 * s, x: -0.006 * s },
    );
  if (kind === "float") return loop(1300, { y: -0.02 * s });
  if (kind === "breathe") return loop(1100, { scale: 1 + 0.02 * s });
  if (kind === "tremble") return loop(60, { x: 0.004 * s, y: 0.002 * s });
  return loop(1200, { scale: 1 - 0.05 * s, y: 0.003 * s });
}

export const clock = (ms: number) => {
  const s = Math.max(0, ms) / 1000;
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${(s % 60)
    .toFixed(2)
    .padStart(5, "0")}`;
};
