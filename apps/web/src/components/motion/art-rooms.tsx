"use client";
import { useState } from "react";
import Link from "next/link";
import { architectFetch } from "../architect/architect-client";
import { Choices, Field, Picture, Select } from "../visual/fields";
import { Media, Range, Seconds, ShotPicker, images, people, type Desk } from "./desk";
import { castName } from "./story-rooms";
import {
  addClip,
  clip,
  editClip,
  effects,
  findClip,
  movements,
  perform,
  regionKeys,
  regions,
  removeClip,
  shot,
  shotStart,
  stage,
  uid,
  type Effect,
  type Schema,
} from "./reel";

const recipes: Record<string, { framing: string; camera: string; fx: Effect[] }> = {
  "Slow push": { framing: "Medium shot", camera: "Zoom in", fx: [] },
  "Quiet drift": { framing: "Medium shot", camera: "Pan right", fx: ["particles"] },
  "Vertical reveal": { framing: "Close-up", camera: "Tilt up", fx: [] },
  "Impact hit": { framing: "Dynamic action", camera: "Zoom in", fx: ["impact", "shake"] },
  "Rain mood": { framing: "Wide shot", camera: "Dolly in", fx: ["rain", "light"] },
};
type Cut = { x: number; y: number; w: number; h: number };

export function Living({ d }: { d: Desk }) {
  const [recipe, cook] = useState("Slow push");
  const [art, choose] = useState("");
  const [cut, mark] = useState<Cut | null>(null);
  const [from, start] = useState<{ x: number; y: number } | null>(null);
  const [motion, move] = useState<keyof typeof regions>("sway");
  const [strength, push] = useState(0.4);
  const s = d.shot;
  const at = s ? shotStart(d.reel.shots, s.id) : 0;
  const drawn = d.book.panels.filter((p) => p.asset_id);
  const bring = (panels: typeof drawn) => {
    const r = recipes[recipe];
    d.change(
      panels.reduce(
        (reel, p) =>
          stage(
            reel,
            shot(p.title || "Panel", {
              panel_id: p.id,
              dialogue: p.dialogue,
              action: p.description,
              framing: r.framing,
              camera: r.camera,
            }),
            { asset: p.asset_id, effects: r.fx },
          ),
        d.reel,
      ),
    );
  };
  function spot(e: React.PointerEvent) {
    const box = e.currentTarget.getBoundingClientRect();
    const part = (v: number) => Math.max(0, Math.min(1, v));
    return {
      x: part((e.clientX - box.left) / box.width),
      y: part((e.clientY - box.top) / box.height),
    };
  }
  const layer = (kind: "background" | "character" | "image", depth: number) =>
    s &&
    d.change(
      addClip(
        d.reel,
        kind,
        clip(
          images(d).find((a) => a.id === art)?.title || kind,
          at,
          s.duration,
          { shot_id: s.id, asset_id: art, depth },
        ),
      ),
    );
  return (
    <>
      <Choices label="Motion recipe" value={recipe} set={cook} list={Object.keys(recipes)} />
      <h3>Comic panels</h3>
      {drawn.length ? (
        <>
          <div className="vp-tools">
            {d.book.pages
              .filter((p) => drawn.some((x) => p.panels.includes(x.id)))
              .map((p) => (
                <button
                  key={p.id}
                  disabled={!d.edit}
                  onClick={() =>
                    bring(
                      p.panels.flatMap((id) => drawn.find((x) => x.id === id) ?? []),
                    )
                  }
                >
                  Animate {p.title}
                </button>
              ))}
          </div>
          <div className="vp-grid">
            {drawn.map((p) => (
              <button key={p.id} disabled={!d.edit} onClick={() => bring([p])}>
                <Picture world={d.world} id={p.asset_id} alt={p.title} />
                Animate {p.title}
              </button>
            ))}
          </div>
        </>
      ) : (
        <p>
          {d.studio.project.visual_project_id
            ? "The connected production has no panel artwork yet."
            : "No visual production is connected. Use any artwork below."}
        </p>
      )}
      <h3>Layers and depth</h3>
      <ShotPicker d={d} />
      <Media
        d={d}
        set={(a) => a.content_type.startsWith("image/") && choose(a.id)}
      />
      <Select
        label="Artwork"
        empty="Choose artwork…"
        value={art}
        items={images(d).map((a) => ({ id: a.id, name: a.title || a.original_filename }))}
        set={(id) => {
          choose(id);
          mark(null);
        }}
      />
      {art && (
        <>
          <div className="vp-tools">
            <button disabled={!s} onClick={() => layer("background", 0.4)}>
              Add as background
            </button>
            <button disabled={!s} onClick={() => layer("image", 1)}>
              Add as midground
            </button>
            <button disabled={!s} onClick={() => layer("character", 1.5)}>
              Add as foreground
            </button>
            {!s && (
              <button
                onClick={() =>
                  d.change(
                    stage(d.reel, shot("Panel 1", recipes[recipe]), {
                      asset: art,
                      effects: recipes[recipe].fx,
                    }),
                  )
                }
              >
                Animate this artwork
              </button>
            )}
          </div>
          <p>
            Drag over the picture to lift a region, such as an eye, hair or a sleeve, onto its
            own moving layer. The original stays underneath, unchanged.
          </p>
          <div
            className="ms-lift"
            onPointerDown={(e) => {
              e.currentTarget.setPointerCapture(e.pointerId);
              start(spot(e));
              mark(null);
            }}
            onPointerMove={(e) => {
              if (!from) return;
              const p = spot(e);
              mark({
                x: Math.min(p.x, from.x),
                y: Math.min(p.y, from.y),
                w: Math.abs(p.x - from.x),
                h: Math.abs(p.y - from.y),
              });
            }}
            onPointerUp={() => start(null)}
            onPointerCancel={() => start(null)}
          >
            <Picture world={d.world} id={art} alt="Artwork to lift a region from" />
            {cut && (
              <i
                style={{
                  left: `${cut.x * 100}%`,
                  top: `${cut.y * 100}%`,
                  width: `${cut.w * 100}%`,
                  height: `${cut.h * 100}%`,
                }}
              />
            )}
          </div>
          <Select
            label="Region motion"
            value={motion}
            items={Object.entries(regions).map(([id, name]) => ({ id, name }))}
            set={(v) => move(v as keyof typeof regions)}
          />
          <Range label="Motion strength" value={strength} set={push} />
          <button
            className="vp-main"
            disabled={!s || !cut || cut.w < 0.01 || cut.h < 0.01}
            onClick={() =>
              s &&
              cut &&
              d.change(
                addClip(
                  d.reel,
                  "character",
                  clip(regions[motion], at, s.duration, {
                    shot_id: s.id,
                    asset_id: art,
                    cutout: { ...cut, feather: 0.4 },
                    keys: regionKeys(motion, s.duration, strength),
                  }),
                ),
              )
            }
          >
            Add moving region to this shot
          </button>
        </>
      )}
    </>
  );
}

const views = [
  "front",
  "side",
  "three_quarter",
  "back",
  "expression",
  "action",
  "outfit",
  "transformation",
] as const;
type Profile = Schema["MotionProfileRead"];
export function Identity({ d }: { d: Desk }) {
  const [who, meet] = useState(people(d)[0]?.id ?? "");
  const saved = d.studio.profiles.find((p) => p.character_id === who);
  if (!who) return <p>Add a character to this universe first.</p>;
  return (
    <>
      <Select label="Character" value={who} items={people(d)} set={meet} />
      <Sheet key={who + JSON.stringify(saved)} d={d} who={who} saved={saved} />
    </>
  );
}
function Sheet({ d, who, saved }: { d: Desk; who: string; saved?: Profile }) {
  const [sheet, set] = useState(saved?.model_sheet ?? { notes: "", views: [] });
  const [view, turn] = useState<string>("front");
  const refs = d.tools.references.filter((r) => r.character_id === who);
  const listed = sheet.views ?? [];
  const missing = views.slice(0, 4).filter((v) => !listed.some((x) => x.view === v));
  return (
    <>
      {!refs.length ? (
        <p>
          No approved references yet.{" "}
          <Link href={`/universes/${d.world.id}/characters/${who}`}>
            Approve artwork in the Visual Lab
          </Link>
        </p>
      ) : (
        <>
          <p>
            {missing.length
              ? `Missing turnaround views: ${missing.join(", ").replace("_", "-")}.`
              : "All four turnaround views are set."}
          </p>
          <Choices label="File next reference under" value={view} list={[...views]} set={turn} />
          <div className="vp-grid">
            {refs.map((r) => (
              <button
                key={r.id}
                disabled={!d.edit}
                onClick={() =>
                  set({
                    ...sheet,
                    views: [
                      ...listed.filter(
                        (v) => !(v.view === view && v.reference_id === r.id),
                      ),
                      {
                        view: view as (typeof views)[number],
                        label: r.look_label || view.replace("_", "-"),
                        reference_id: r.id,
                      },
                    ],
                  })
                }
              >
                <Picture world={d.world} id={r.asset_id} alt={r.look_label || r.slot} />
                Add as {view.replace("_", "-")}
              </button>
            ))}
          </div>
        </>
      )}
      <h3>Model sheet</h3>
      <div className="vp-grid">
        {listed.map((v, i) => (
          <div key={v.view + v.reference_id}>
            <Picture
              world={d.world}
              id={refs.find((r) => r.id === v.reference_id)?.asset_id}
              alt={v.label}
            />
            <small>{v.view.replace("_", "-")}</small>
            <button
              disabled={!d.edit}
              onClick={() => set({ ...sheet, views: listed.filter((_, n) => n !== i) })}
            >
              Remove
            </button>
          </div>
        ))}
      </div>
      <Field
        large
        label="Movement notes: posture, gait, habits"
        value={sheet.notes ?? ""}
        set={(notes) => set({ ...sheet, notes })}
      />
      <button
        className="vp-main"
        disabled={!d.edit}
        onClick={() =>
          void d.action(
            () => keep(d, who, saved, { model_sheet: sheet }),
            true,
          )
        }
      >
        Save motion identity
      </button>
      {!!saved?.motions?.length && (
        <>
          <h3>Saved motions</h3>
          <p>{saved.motions.map((m) => m.title).join(", ")}</p>
        </>
      )}
      <p>
        Approved references are sent with generation requests. The Motion Guardian then compares
        clips against them; it cannot promise a perfect match.
      </p>
    </>
  );
}
async function keep(d: Desk, who: string, saved: Profile | undefined, delta: object) {
  const { id, ...rest } = saved ?? {
    id: "",
    character_id: who,
    title: castName(d, who).slice(0, 120),
  };
  const root = `universes/${d.world.id}/motion/profiles`;
  await architectFetch(id ? `${root}/${id}` : root, {
    method: id ? "PUT" : "POST",
    body: JSON.stringify({ ...rest, ...delta }),
  });
}

export function Perform({ d }: { d: Desk }) {
  const [who, meet] = useState(people(d)[0]?.id ?? "");
  const [act, set] = useState<Schema["MotionPreset"]>({
    title: "Idle",
    movement: "idle",
    start_pose: "",
    end_pose: "",
    expression: "",
    body: "",
    intensity: 0.5,
    duration: 2000,
  });
  const alter = (delta: Partial<typeof act>) => set({ ...act, ...delta });
  const hit = findClip(d.reel, d.clip);
  const usable =
    hit &&
    !hit.track.locked &&
    ["character", "image", "video", "background"].includes(hit.track.kind);
  const saved = d.studio.profiles.find((p) => p.character_id === who);
  const line = [
    movements[act.movement],
    act.start_pose && `starting from ${act.start_pose}`,
    act.body,
    act.end_pose && `ending in ${act.end_pose}`,
    act.expression && `expression: ${act.expression}`,
  ]
    .filter(Boolean)
    .join(", ");
  return (
    <>
      <Select label="Character" value={who} items={people(d)} set={meet} empty="None" />
      {!!saved?.motions?.length && (
        <div className="vp-tools">
          {saved.motions.map((m) => (
            <button key={m.id} onClick={() => set(m)}>
              {m.title}
            </button>
          ))}
        </div>
      )}
      <Select
        label="Movement"
        value={act.movement}
        items={Object.entries(movements).map(([id, name]) => ({ id, name }))}
        set={(v) =>
          alter({
            movement: v as typeof act.movement,
            title: movements[v as keyof typeof movements],
          })
        }
      />
      <Field label="Start pose" value={act.start_pose ?? ""} set={(start_pose) => alter({ start_pose })} />
      <Field label="End pose" value={act.end_pose ?? ""} set={(end_pose) => alter({ end_pose })} />
      <Field label="Expression" value={act.expression ?? ""} set={(expression) => alter({ expression })} />
      <Field large label="Body movement" value={act.body ?? ""} set={(body) => alter({ body })} />
      <Range label="Intensity" value={act.intensity ?? 0.5} set={(intensity) => alter({ intensity })} />
      <Seconds
        label="Duration"
        value={act.duration ?? 2000}
        min={400}
        max={120000}
        set={(duration) => alter({ duration })}
      />
      <h3>Use it</h3>
      <p>
        Applying it moves the whole drawing. Limbs, mouths and faces only change through
        image-to-video, or by swapping in another drawing.
      </p>
      <div className="vp-tools">
        <button
          className="vp-main"
          disabled={!usable || !d.edit}
          onClick={() => {
            if (!hit) return;
            const length = Math.min(act.duration ?? 2000, hit.clip.length);
            d.change(
              editClip(d.reel, hit.clip.id, {
                keys: perform(act.movement, length, act.intensity ?? 0.5),
                ...(who ? { character_id: who } : {}),
              }),
            );
            d.transport.play(hit.clip.start, hit.clip.start + length);
          }}
        >
          {usable ? `Apply to ${hit.clip.title}` : "Select an artwork clip first"}
        </button>
        <button
          onClick={() => {
            d.prepare({
              kind: "video",
              prompt: `${who ? castName(d, who) + ": " : ""}${line}`,
              seconds: Math.max(3, Math.round((act.duration ?? 2000) / 1000)),
              intensity: act.intensity,
              start_id: hit?.track.kind === "video" ? null : hit?.clip.asset_id,
            });
            d.go("motion");
          }}
        >
          Set up image-to-video
        </button>
        <button
          disabled={!who || !d.edit}
          onClick={() =>
            void d.action(
              () =>
                keep(d, who, saved, {
                  motions: [
                    ...(saved?.motions ?? []).filter((m) => m.title !== act.title),
                    { ...act, id: act.id ?? uid() },
                  ],
                }),
              true,
            )
          }
        >
          Save to character
        </button>
      </div>
      <Field
        label="Saved name"
        value={act.title}
        set={(title) => title && title.length < 121 && alter({ title, id: undefined })}
      />
    </>
  );
}

export function Effects({ d }: { d: Desk }) {
  const s = d.shot;
  const layers = d.reel.tracks.flatMap((t) =>
    t.kind === "effect" ? t.clips.map((c) => ({ c, t })) : [],
  );
  return (
    <>
      <p>
        Each effect is its own clip on the timeline. It starts at the playhead and lasts two
        seconds, or covers the selected shot.
      </p>
      <ShotPicker d={d} />
      <div className="vp-grid">
        {(Object.keys(effects) as Effect[]).map((kind) => (
          <div key={kind} className="ms-shot">
            <strong style={{ color: effects[kind].color }}>{effects[kind].label}</strong>
            <div className="vp-tools">
              <button
                disabled={!d.edit}
                aria-label={`Add ${effects[kind].label} at the playhead`}
                onClick={() => {
                  const c = clip(
                    effects[kind].label,
                    Math.min(d.transport.time, 598000),
                    2000,
                    { effect: kind, color: effects[kind].color, fade_out: 300 },
                  );
                  d.change(addClip(d.reel, "effect", c));
                  d.select(c.id);
                }}
              >
                Playhead
              </button>
              <button
                disabled={!d.edit || !s}
                aria-label={`Add ${effects[kind].label} to the shot`}
                onClick={() => {
                  if (!s) return;
                  const c = clip(
                    effects[kind].label,
                    shotStart(d.reel.shots, s.id),
                    s.duration,
                    { shot_id: s.id, effect: kind, color: effects[kind].color },
                  );
                  d.change(addClip(d.reel, "effect", c));
                  d.select(c.id);
                }}
              >
                Shot
              </button>
            </div>
          </div>
        ))}
      </div>
      <h3>Effect layers</h3>
      {layers.map(({ c, t }) => (
        <div key={c.id} className="vp-tools">
          <button
            aria-pressed={c.id === d.clip}
            onClick={() => {
              d.select(c.id);
              d.transport.seek(c.start + Math.min(150, c.length / 2));
            }}
          >
            {c.title} · {(c.start / 1000).toFixed(1)} s
          </button>
          <button
            disabled={!d.edit || t.locked}
            onClick={() => d.change(removeClip(d.reel, c.id))}
          >
            Remove
          </button>
        </div>
      ))}
      {!layers.length && <p>No effects yet.</p>}
    </>
  );
}

export function Sound({ d }: { d: Desk }) {
  const [file, choose] = useState("");
  const [kind, use] = useState("music");
  const [text, say] = useState("");
  const [who, meet] = useState("");
  const audio = d.assets.filter((a) => a.content_type.startsWith("audio/"));
  const cues = d.reel.tracks
    .filter((t) => t.kind === "dialogue")
    .flatMap((t) => t.clips)
    .sort((a, b) => a.start - b.start);
  /** Read the real length so the clip never outruns its recording. */
  async function length(id: string) {
    const node = new Audio(
      `/api/architect/universes/${d.world.id}/assets/${id}/content`,
    );
    return new Promise<number>((done, reject) => {
      node.onloadedmetadata = () =>
        done(Number.isFinite(node.duration) ? node.duration * 1000 : 5000);
      node.onerror = () => reject(Error("This browser cannot read that audio file."));
    });
  }
  return (
    <>
      <Media d={d} set={(a) => a.content_type.startsWith("audio/") && choose(a.id)} />
      <Select
        label="Audio file"
        empty="Choose audio…"
        value={file}
        items={audio.map((a) => ({ id: a.id, name: a.title || a.original_filename }))}
        set={choose}
      />
      <Select
        label="Place it as"
        value={kind}
        set={use}
        items={[
          { id: "music", name: "Music" },
          { id: "sound", name: "Sound effect or ambience" },
          { id: "dialogue", name: "Dialogue or narration recording" },
        ]}
      />
      <button
        className="vp-main"
        disabled={!file || !d.edit}
        onClick={() =>
          void d.action(async () => {
            const at = Math.min(d.transport.time, 599000);
            const c = clip(
              audio.find((a) => a.id === file)?.title || "Audio",
              at,
              Math.max(40, Math.min(600000 - at, await length(file))),
              { asset_id: file, character_id: who || null },
            );
            d.change(addClip(d.reel, kind as "music" | "sound" | "dialogue", c));
            d.select(c.id);
          })
        }
      >
        Add at playhead
      </button>
      <h3>Captions</h3>
      <Select label="Speaker" empty="Narration" value={who} items={people(d)} set={meet} />
      <Field large label="Line" value={text} set={say} />
      <button
        disabled={!text.trim() || !d.edit}
        onClick={() => {
          const at = Math.min(d.transport.time, 590000);
          const c = clip(
            who ? castName(d, who) : "Narration",
            at,
            Math.max(1200, Math.min(8000, text.length * 65)),
            { text, character_id: who || null, fade_in: 150, fade_out: 150 },
          );
          d.change(addClip(d.reel, "dialogue", c));
          say("");
          d.select(c.id);
        }}
      >
        Add caption at playhead
      </button>
      <h3>Cue sheet</h3>
      <p>
        Speaker, line and timing are saved for a future voice or lip-sync service. None is
        connected, so nothing here generates speech or mouth shapes.
      </p>
      {cues.map((c) => (
        <button
          key={c.id}
          onClick={() => {
            d.select(c.id);
            d.transport.seek(c.start);
          }}
        >
          {(c.start / 1000).toFixed(2)}–{((c.start + c.length) / 1000).toFixed(2)} s ·{" "}
          {c.character_id ? castName(d, c.character_id) : c.title}: {c.text || "recording"}
        </button>
      ))}
    </>
  );
}
