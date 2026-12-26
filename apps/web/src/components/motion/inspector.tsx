"use client";
import { Choices, Field, Select } from "../visual/fields";
import { Range, Seconds, images, people, type Desk } from "./desk";
import { useTransport } from "./player";
import {
  editClip,
  findClip,
  isMedia,
  key,
  sample,
  setKey,
  trim,
  type Clip,
  type Keyframe,
} from "./reel";

export function Inspector({ d }: { d: Desk }) {
  const { time } = useTransport(d.transport);
  const hit = findClip(d.reel, d.clip);
  if (!hit) return null;
  const { clip: c, track: t } = hit;
  const set = (delta: Partial<Clip>) => d.change(editClip(d.reel, c.id, delta));
  const at = Math.round(Math.max(0, Math.min(c.length, time - c.start)));
  const pose = sample(c.keys, at),
    here = c.keys.find((k) => k.at === at);
  // A pose change edits the key under the playhead, or adds one there.
  const move = (delta: Partial<Keyframe>) =>
    set(setKey(c, { ...pose, ...delta, at }));
  const visual = !["dialogue", "sound", "music"].includes(t.kind);
  const audio = ["dialogue", "sound", "music"].includes(t.kind);
  return (
    <fieldset
      className="ms-inspect"
      disabled={!d.edit || t.locked || d.busy}
      aria-label="Clip settings"
    >
      <small className="wide">
        Clip · {t.title}
        {t.locked && " · locked"}
      </small>
      <Field
        label="Title"
        value={c.title}
        set={(title) => title.length < 121 && set({ title })}
      />
      <Seconds
        label="Start"
        value={c.start}
        max={600000 - c.length}
        set={(start) => set({ start })}
      />
      <Seconds
        label="Length"
        value={c.length}
        min={40}
        set={(n) => set(trim(c, "end", c.start + n, isMedia(t.kind)))}
      />
      {isMedia(t.kind) && c.asset_id && (
        <Seconds
          label="Start inside file"
          value={c.offset}
          max={3600000}
          set={(offset) => set({ offset })}
        />
      )}
      <Seconds
        label="Fade in"
        value={c.fade_in}
        max={Math.min(10000, c.length - c.fade_out)}
        set={(fade_in) => set({ fade_in })}
      />
      <Seconds
        label="Fade out"
        value={c.fade_out}
        max={Math.min(10000, c.length - c.fade_in)}
        set={(fade_out) => set({ fade_out })}
      />
      <Select
        label="Shot"
        empty="Not tied to a shot"
        value={c.shot_id}
        items={d.reel.shots.map((s) => ({ id: s.id, name: s.title }))}
        set={(id) => set({ shot_id: id || null })}
      />
      {["image", "character", "background"].includes(t.kind) && (
        <Select
          label="Artwork"
          value={c.asset_id}
          items={images(d).map((a) => ({
            id: a.id,
            name: a.title || a.original_filename,
          }))}
          set={(asset_id) => set({ asset_id })}
        />
      )}
      {["character", "dialogue", "video", "image"].includes(t.kind) && (
        <Select
          label="Character"
          empty="None"
          value={c.character_id}
          items={people(d)}
          set={(id) => set({ character_id: id || null })}
        />
      )}
      {t.kind !== "effect" && visual && (
        <Range
          label="Depth (0 far, 2 near)"
          max={2}
          value={c.depth}
          set={(depth) => set({ depth })}
        />
      )}
      {t.kind === "effect" && (
        <Range
          label="Intensity"
          value={c.intensity}
          set={(intensity) => set({ intensity })}
        />
      )}
      {audio && (
        <Range
          label="Volume"
          max={2}
          value={c.volume}
          set={(volume) => set({ volume })}
        />
      )}
      {["effect", "dialogue"].includes(t.kind) && (
        <label>
          Colour
          <input
            type="color"
            value={c.color}
            onChange={(e) => set({ color: e.target.value })}
          />
        </label>
      )}
      {t.kind === "dialogue" && (
        <div className="wide">
          <Field large label="Caption" value={c.text} set={(text) => set({ text })} />
        </div>
      )}
      {visual && (
        <>
          <small className="wide">
            {here ? "Keyframe" : "Pose"} at {(at / 1000).toFixed(2)} s · {c.keys.length}{" "}
            keyframes
          </small>
          <Range label="X" min={-1} step={0.005} value={pose.x} set={(x) => move({ x })} />
          <Range label="Y" min={-1} step={0.005} value={pose.y} set={(y) => move({ y })} />
          <Range
            label="Scale"
            min={0.05}
            max={4}
            step={0.01}
            value={pose.scale}
            set={(scale) => move({ scale })}
          />
          <Range
            label="Rotation"
            min={-180}
            max={180}
            step={0.5}
            value={pose.rotation}
            set={(rotation) => move({ rotation })}
          />
          <Range
            label="Opacity"
            value={pose.opacity}
            set={(opacity) => move({ opacity })}
          />
          <Choices
            label="Easing after this key"
            value={pose.ease}
            list={["linear", "in", "out", "in_out", "hold"]}
            set={(v) => move({ ease: v as Keyframe["ease"] })}
          />
          <div className="wide vp-tools">
            <button disabled={!!here} onClick={() => move({})}>
              Add keyframe
            </button>
            <button
              disabled={!here}
              onClick={() => set({ keys: c.keys.filter((k) => k !== here) })}
            >
              Remove keyframe
            </button>
            <button disabled={!c.keys.length} onClick={() => set({ keys: [] })}>
              Clear motion
            </button>
            {c.keys.map((k) => (
              <button
                key={k.at}
                aria-pressed={k === here}
                onClick={() => d.transport.seek(c.start + k.at)}
              >
                {(k.at / 1000).toFixed(2)}
              </button>
            ))}
            {!c.keys.length && (
              <button onClick={() => set({ keys: [key(0), key(c.length)] })}>
                Add start and end keys
              </button>
            )}
          </div>
        </>
      )}
    </fieldset>
  );
}
