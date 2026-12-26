"use client";
import { useRef, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Eye,
  EyeOff,
  Lock,
  Minus,
  Plus,
  Scissors,
  Trash2,
  Unlock,
} from "lucide-react";
import { useTransport, type Transport } from "./player";
import {
  clock,
  editClip,
  findClip,
  isMedia,
  moveClip,
  newTrack,
  removeClip,
  shotStart,
  split,
  total,
  trim,
  type Clip,
  type Reel,
  type Track,
} from "./reel";

type Drag = {
  id: string;
  mode: "move" | "start" | "end";
  from: number;
  at: number;
  track: string;
  moved: boolean;
};
const every: Track["kind"][] = [
  "video",
  "image",
  "character",
  "background",
  "effect",
  "dialogue",
  "sound",
  "music",
];

export function Timeline({
  reel,
  change,
  edit,
  transport,
  selected,
  select,
  kinds = every,
  name = "Motion timeline",
}: {
  reel: Reel;
  change: (r: Reel) => void;
  edit: boolean;
  transport: Transport;
  selected: string | null;
  select: (id: string | null) => void;
  kinds?: Track["kind"][];
  name?: string;
}) {
  const [zoom, scale] = useState(60);
  const [drag, hold] = useState<Drag | null>(null);
  const [kind, choose] = useState<Track["kind"]>(kinds === every ? "image" : kinds[0]);
  const lanes = useRef<HTMLDivElement>(null);
  const { time } = useTransport(transport);
  const end = total(reel);
  const width = Math.max(600, ((end + 4000) / 1000) * zoom);
  const px = (ms: number) => (ms / 1000) * zoom;
  const hit = findClip(reel, selected);
  const open = edit && hit && !hit.track.locked;
  // Drag shows a working copy; the edit is recorded once, on release.
  const shown = drag?.moved ? applied(reel, drag, edges(drag.id)) : reel;

  function edges(skip: string) {
    const points = [0, transport.time];
    for (const s of reel.shots) {
      const at = shotStart(reel.shots, s.id);
      points.push(at, at + s.duration);
    }
    for (const t of reel.tracks)
      for (const c of t.clips) if (c.id !== skip) points.push(c.start, c.start + c.length);
    return { points, reach: (7 / zoom) * 1000 };
  }
  function seek(e: React.PointerEvent) {
    const box = lanes.current!.getBoundingClientRect();
    transport.pause();
    transport.seek(((e.clientX - box.left) / zoom) * 1000);
  }
  function grab(e: React.PointerEvent, c: Clip, t: Track) {
    e.stopPropagation();
    select(c.id);
    if (!edit || t.locked || e.button) return;
    const role = (e.target as HTMLElement).dataset.edge as "start" | "end" | undefined;
    lanes.current!.setPointerCapture(e.pointerId);
    hold({ id: c.id, mode: role ?? "move", from: e.clientX, at: 0, track: t.id, moved: false });
  }
  function pull(e: React.PointerEvent) {
    if (!drag) return;
    const by = e.clientX - drag.from;
    const lane = document
      .elementsFromPoint(e.clientX, e.clientY)
      .map((n) => (n as HTMLElement).dataset?.lane)
      .find(Boolean);
    hold({
      ...drag,
      at: (by / zoom) * 1000,
      track: lane ?? drag.track,
      moved: drag.moved || Math.abs(by) > 3 || (!!lane && lane !== drag.track),
    });
  }
  function drop() {
    if (drag?.moved) change(applied(reel, drag, edges(drag.id)));
    hold(null);
  }
  function keyboard(e: React.KeyboardEvent, c: Clip) {
    if (!open) return;
    const step = Math.round((e.shiftKey ? 10 : 1) * (1000 / reel.fps));
    if (e.key === "ArrowLeft") change(moveClip(reel, c.id, c.start - step));
    else if (e.key === "ArrowRight") change(moveClip(reel, c.id, c.start + step));
    else if (e.key === "Delete" || e.key === "Backspace") {
      change(removeClip(reel, c.id));
      select(null);
    } else if (e.key.toLowerCase() === "s" && !e.ctrlKey && !e.metaKey)
      change(split(reel, c.id, transport.time));
    else return;
    e.preventDefault();
  }
  const track = (id: string, delta: Partial<Track>) =>
    change({
      ...reel,
      tracks: reel.tracks.map((t) => (t.id === id ? { ...t, ...delta } : t)),
    });
  function shift(index: number, by: number) {
    const tracks = [...reel.tracks];
    tracks.splice(index + by, 0, ...tracks.splice(index, 1));
    change({ ...reel, tracks });
  }
  const tick = zoom > 90 ? 1000 : zoom > 35 ? 2000 : zoom > 14 ? 5000 : 15000;
  const cuttable =
    open && time > hit.clip.start + 40 && time < hit.clip.start + hit.clip.length - 40;
  return (
    <section className="ms-timeline" aria-label={name}>
      <div className="ms-bar">
        <small>{name}</small>
        <button disabled={!cuttable} onClick={() => change(split(reel, selected!, time))}>
          <Scissors size={14} /> Split
        </button>
        <button
          disabled={!open}
          onClick={() => {
            change(removeClip(reel, selected!));
            select(null);
          }}
        >
          <Trash2 size={14} /> Delete clip
        </button>
        <span className="ms-gap" />
        {edit && (
          <>
            <select
              aria-label="New track type"
              value={kind}
              onChange={(e) => choose(e.target.value as Track["kind"])}
            >
              {kinds.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            <button onClick={() => change(newTrack(reel, kind))}>
              <Plus size={14} /> Track
            </button>
          </>
        )}
        <button aria-label="Zoom out" onClick={() => scale(Math.max(6, zoom / 1.5))}>
          <Minus size={14} />
        </button>
        <button aria-label="Zoom in" onClick={() => scale(Math.min(300, zoom * 1.5))}>
          <Plus size={14} />
        </button>
      </div>
      <div className="ms-scroll">
        <div className="ms-heads">
          <div className="ms-ruler">
            <small>{reel.shots.length ? "Shots" : "Time"}</small>
          </div>
          {reel.tracks.map((t, i) => (
            <div key={t.id} className="ms-head" data-kind={t.kind}>
              <input
                aria-label={`${t.title} name`}
                key={t.title}
                defaultValue={t.title}
                readOnly={!edit}
                maxLength={120}
                onBlur={(e) => {
                  const title = e.target.value.trim();
                  if (title && title !== t.title) track(t.id, { title });
                }}
              />
              {edit && (
                <span>
                  <button
                    aria-label={`${t.hidden ? "Show" : "Hide"} ${t.title}`}
                    aria-pressed={t.hidden}
                    onClick={() => track(t.id, { hidden: !t.hidden })}
                  >
                    {t.hidden ? <EyeOff size={13} /> : <Eye size={13} />}
                  </button>
                  <button
                    aria-label={`${t.locked ? "Unlock" : "Lock"} ${t.title}`}
                    aria-pressed={t.locked}
                    onClick={() => track(t.id, { locked: !t.locked })}
                  >
                    {t.locked ? <Lock size={13} /> : <Unlock size={13} />}
                  </button>
                  <button
                    aria-label={`Move ${t.title} up`}
                    disabled={!i}
                    onClick={() => shift(i, -1)}
                  >
                    <ChevronUp size={13} />
                  </button>
                  <button
                    aria-label={`Move ${t.title} down`}
                    disabled={i === reel.tracks.length - 1}
                    onClick={() => shift(i, 1)}
                  >
                    <ChevronDown size={13} />
                  </button>
                  {!t.clips.length && (
                    <button
                      aria-label={`Remove ${t.title}`}
                      onClick={() =>
                        change({ ...reel, tracks: reel.tracks.filter((x) => x !== t) })
                      }
                    >
                      <Trash2 size={13} />
                    </button>
                  )}
                </span>
              )}
            </div>
          ))}
        </div>
        <div className="ms-pan">
          <div
            className="ms-lanes"
            ref={lanes}
            style={{ width }}
            onPointerMove={pull}
            onPointerUp={drop}
            onPointerCancel={() => hold(null)}
          >
            <div
              className="ms-ruler"
              onPointerDown={(e) => {
                e.currentTarget.setPointerCapture(e.pointerId);
                seek(e);
              }}
              onPointerMove={(e) => {
                if (e.currentTarget.hasPointerCapture(e.pointerId)) seek(e);
              }}
            >
              {Array.from({ length: Math.ceil(((width / zoom) * 1000) / tick) }, (_, i) => (
                <i key={i} style={{ left: px(i * tick) }}>
                  {clock(i * tick).slice(0, 5)}
                </i>
              ))}
              {reel.shots.map((s, i) => (
                <b
                  key={s.id}
                  style={{ left: px(shotStart(reel.shots, s.id)), width: px(s.duration) }}
                >
                  {i + 1}. {s.title}
                </b>
              ))}
            </div>
            {shown.tracks.map((t) => (
              <div
                key={t.id}
                className="ms-lane"
                data-lane={t.id}
                data-kind={t.kind}
                data-off={t.hidden || undefined}
                onPointerDown={() => select(null)}
              >
                {t.clips.map((c) => (
                  <div
                    key={c.id}
                    role="button"
                    tabIndex={0}
                    aria-pressed={c.id === selected}
                    aria-label={`${c.title}, ${clock(c.start)} to ${clock(c.start + c.length)}`}
                    className="ms-clip"
                    data-locked={t.locked || undefined}
                    style={{ left: px(c.start), width: Math.max(8, px(c.length)) }}
                    onPointerDown={(e) => grab(e, c, t)}
                    onFocus={() => {
                      if (!drag) select(c.id);
                    }}
                    onKeyDown={(e) => keyboard(e, c)}
                  >
                    <span data-edge="start" />
                    <em>{c.title}</em>
                    {c.keys.map((k) => (
                      <u key={k.at} style={{ left: px(k.at) }} />
                    ))}
                    <span data-edge="end" />
                  </div>
                ))}
              </div>
            ))}
            <div className="ms-playhead" style={{ left: px(time) }} />
          </div>
        </div>
      </div>
      {!reel.tracks.length && (
        <p>The timeline is empty. Bring in shots, artwork or sound to begin.</p>
      )}
    </section>
  );
}
function applied(
  reel: Reel,
  drag: Drag,
  { points, reach }: { points: number[]; reach: number },
) {
  const hit = findClip(reel, drag.id);
  if (!hit) return reel;
  const c = hit.clip;
  const snap = (v: number) => {
    const near = points.reduce((a, b) => (Math.abs(b - v) < Math.abs(a - v) ? b : a), Infinity);
    return Math.abs(near - v) <= reach ? near : v;
  };
  if (drag.mode === "move") {
    const to = c.start + drag.at,
      a = snap(to),
      b = snap(to + c.length) - c.length;
    return moveClip(reel, c.id, a !== to ? a : b, drag.track);
  }
  const edge = snap((drag.mode === "start" ? c.start : c.start + c.length) + drag.at);
  return editClip(reel, c.id, trim(c, drag.mode, edge, isMedia(hit.track.kind)));
}
