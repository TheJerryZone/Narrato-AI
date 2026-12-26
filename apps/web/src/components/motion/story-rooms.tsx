"use client";
import { useState } from "react";
import { ArrowDown, ArrowUp, Trash2 } from "lucide-react";
import { Choices, Field, Picture, Select, StyleFields } from "../visual/fields";
import { Cast, Range, Seconds, ShotPicker, images, people, post, provider, type Desk } from "./desk";
import {
  aim,
  cameraKeys,
  cameras,
  effects,
  framings,
  relayout,
  shot,
  shotStart,
  stage,
  techniques,
  type Reel,
  type Schema,
  type Shot,
} from "./reel";

type Plan = Schema["PlanReply"];

function edited(r: Reel, id: string, delta: Partial<Shot>): Reel {
  const shots = r.shots.map((s) => (s.id === id ? { ...s, ...delta } : s));
  return "duration" in delta ? relayout(r, shots) : { ...r, shots };
}

/** Planned shots stay here until the creator picks which to add. */
function Planner({
  d,
  task,
  characters = [],
  hint,
}: {
  d: Desk;
  task: "adapt" | "action";
  characters?: string[];
  hint: string;
}) {
  const [question, ask] = useState("");
  const [count, many] = useState("6");
  const [section, choose] = useState("");
  const [page, turn] = useState("");
  const [plan, draft] = useState<Plan | null>(null);
  const [off, skip] = useState<string[]>([]);
  if (!provider(d, "planning")?.configured)
    return <p>Shot planning needs a text model on the server. You can still add shots by hand.</p>;
  const art = (s: Schema["Shot"]) =>
    d.book.panels.find((p) => p.id === s.panel_id)?.asset_id;
  const chosen = plan?.shots.filter((p) => !off.includes(p.shot.id!)) ?? [];
  const alter = (id: string, delta: Partial<Shot>) =>
    draft(
      plan && {
        ...plan,
        shots: plan.shots.map((p) =>
          p.shot.id === id ? { ...p, shot: { ...p.shot, ...delta } } : p,
        ),
      },
    );
  return (
    <div className="vp-note">
      <h3>{task === "adapt" ? "Adapt into shots" : "Choreograph a sequence"}</h3>
      {task === "adapt" && !!d.book.script.length && (
        <Select
          label="Story passage"
          empty="Whole story"
          value={section}
          set={choose}
          items={d.book.script.map((s) => ({ id: s.id!, name: s.title }))}
        />
      )}
      {task === "adapt" && !!d.book.pages.length && (
        <Select
          label="Comic page"
          empty="All panels"
          value={page}
          set={turn}
          items={d.book.pages.map((p) => ({ id: p.id, name: p.title }))}
        />
      )}
      <Field large label={hint} value={question} set={ask} />
      <Choices
        label="Shots"
        value={count}
        set={many}
        list={["2", "3", "4", "5", "6", "8", "10", "12", "16"]}
      />
      <button
        className="vp-main"
        disabled={!d.edit}
        onClick={() =>
          void d.action(async () => {
            const reply = await post<Plan>(d, "plan", {
              task,
              question,
              count: Number(count),
              characters,
              section_id: section || null,
              page_id: page || null,
            });
            draft(reply);
            skip([]);
          })
        }
      >
        Draft a plan
      </button>
      {plan && (
        <>
          <p>{plan.advice}</p>
          {plan.shots.map(({ shot: s, effects: fx }) => (
            <div key={s.id} className="ms-shot">
              <label>
                <input
                  type="checkbox"
                  checked={!off.includes(s.id!)}
                  onChange={() =>
                    skip(
                      off.includes(s.id!)
                        ? off.filter((i) => i !== s.id)
                        : [...off, s.id!],
                    )
                  }
                />
                {s.title} · {s.framing} · {s.camera} · {(s.duration ?? 3000) / 1000} s
              </label>
              <Field
                large
                label="Action"
                value={s.action ?? ""}
                set={(action) => alter(s.id!, { action })}
              />
              <Field
                label="Dialogue"
                value={s.dialogue ?? ""}
                set={(dialogue) => alter(s.id!, { dialogue })}
              />
              <small>
                {art(s) ? "Uses panel artwork" : "No artwork yet"}
                {fx.map((x) => ` · ${effects[x].label}`)}
              </small>
            </div>
          ))}
          <div className="vp-tools">
            <button
              className="vp-main"
              disabled={!chosen.length}
              onClick={() => {
                d.change(
                  chosen.reduce(
                    (r, p) =>
                      stage(r, p.shot as Shot, { asset: art(p.shot), effects: p.effects }),
                    d.reel,
                  ),
                );
                draft(null);
              }}
            >
              Add {chosen.length} shots to the timeline
            </button>
            <button onClick={() => draft(null)}>Discard plan</button>
          </div>
        </>
      )}
    </div>
  );
}

export function Forge({ d }: { d: Desk }) {
  const { reel } = d;
  const steps: [string, boolean, Parameters<Desk["go"]>[0]][] = [
    ["Story or comic source", !!(d.studio.project.story_id || d.book.panels.length), "forge"],
    ["Storyboard and shots", !!reel.shots.length, "forge"],
    ["Characters", reel.shots.some((s) => s.characters.length), "identity"],
    ["Visual style", !!reel.direction.style.trim() || reel.style_mode !== "custom", "style"],
    ["Camera and motion", !!reel.camera.length, "view"],
    ["Artwork and clips", reel.tracks.some((t) => t.clips.some((c) => c.asset_id)), "motion"],
    ["Review", d.studio.findings.length > 0 && d.studio.findings.every((f) => f.status !== "open"), "check"],
    ["Final render", d.studio.renders.some((r) => r.status === "done"), "screen"],
  ];
  function reorder(i: number, by: number) {
    const shots = [...reel.shots];
    shots.splice(i + by, 0, ...shots.splice(i, 1));
    d.change(relayout(reel, shots));
  }
  return (
    <>
      <div className="vp-tools">
        {steps.map(([name, done, room]) => (
          <button key={name} onClick={() => d.go(room)}>
            {done ? "✓" : "○"} {name}
          </button>
        ))}
      </div>
      <details>
        <summary>Project details</summary>
        <Field
          label="Title"
          value={reel.title}
          set={(title) => title.length < 121 && d.change({ ...reel, title })}
        />
        <Field
          label="Format"
          options={techniques}
          value={reel.technique}
          set={(technique) => technique.length < 121 && d.change({ ...reel, technique })}
        />
        <Field
          large
          label="Description"
          value={reel.description}
          set={(description) => d.change({ ...reel, description })}
        />
      </details>
      <h3>Shots</h3>
      {reel.shots.map((s, i) => (
        <div key={s.id} className="ms-shot" data-on={s.id === d.shot?.id || undefined}>
          <button
            onClick={() => {
              d.pick(s.id);
              d.transport.seek(shotStart(reel.shots, s.id));
            }}
          >
            {i + 1}. {s.title}
          </button>
          {d.edit && (
            <span className="vp-tools">
              <button aria-label={`Move ${s.title} earlier`} disabled={!i} onClick={() => reorder(i, -1)}>
                <ArrowUp size={13} />
              </button>
              <button
                aria-label={`Move ${s.title} later`}
                disabled={i === reel.shots.length - 1}
                onClick={() => reorder(i, 1)}
              >
                <ArrowDown size={13} />
              </button>
              <button
                aria-label={`Remove ${s.title} and its clips`}
                onClick={() => d.change(relayout(reel, reel.shots.filter((x) => x !== s)))}
              >
                <Trash2 size={13} />
              </button>
            </span>
          )}
          {s.id === d.shot?.id && (
            <>
              <Field
                label="Title"
                value={s.title}
                set={(title) => title.length < 121 && d.change(edited(reel, s.id, { title }))}
              />
              <Field
                label="Scene"
                value={s.scene}
                options={[...new Set(reel.shots.map((x) => x.scene))]}
                set={(scene) => scene.length < 121 && d.change(edited(reel, s.id, { scene }))}
              />
              <Seconds
                label="Duration"
                value={s.duration}
                min={40}
                max={120000}
                set={(duration) => d.change(edited(reel, s.id, { duration }))}
              />
              {(["action", "expression", "environment", "dialogue"] as const).map((f) => (
                <Field
                  key={f}
                  large
                  label={f[0].toUpperCase() + f.slice(1)}
                  value={s[f]}
                  set={(v) => d.change(edited(reel, s.id, { [f]: v }))}
                />
              ))}
              <Cast
                d={d}
                ids={s.characters}
                set={(characters) => d.change(edited(reel, s.id, { characters }))}
              />
            </>
          )}
        </div>
      ))}
      {d.edit && (
        <div className="vp-tools">
          <button
            onClick={() => {
              const next = shot(`Shot ${reel.shots.length + 1}`, {
                scene: reel.shots.at(-1)?.scene ?? "Scene 01",
              });
              d.change(stage(reel, next));
              d.pick(next.id);
            }}
          >
            + Add shot
          </button>
        </div>
      )}
      <Planner d={d} task="adapt" hint="Direction for the adaptation" />
    </>
  );
}

const contrasts = ["medium", "line", "color", "figures", "backgrounds", "composition", "motion", "avoid"] as const;
export function Style({ d }: { d: Desk }) {
  const { reel } = d;
  const [other, compare] = useState("");
  const now = d.tools.styles.find((s) => s.key === reel.style_mode),
    rival = d.tools.styles.find((s) => s.key === other);
  return (
    <>
      <p>
        Each tradition sends its own structured instructions to the image and video models.
        Your notes below are added on top.
      </p>
      <Select
        label="Visual tradition"
        value={reel.style_mode}
        items={d.tools.styles.map((s) => ({ id: s.key, name: s.label }))}
        set={(v) => d.change({ ...reel, style_mode: v as Reel["style_mode"] })}
      />
      <Select
        label="Compare with"
        empty="No comparison"
        value={other}
        items={d.tools.styles
          .filter((s) => s.key !== reel.style_mode)
          .map((s) => ({ id: s.key, name: s.label }))}
        set={compare}
      />
      {contrasts.map((f) =>
        now?.[f] || rival?.[f] ? (
          <div key={f} className="vp-note">
            <small>{f}</small>
            <p>{now?.[f] || "Set by your notes"}</p>
            {rival && (
              <p>
                <em>{rival.label}:</em> {rival[f] || "Set by your notes"}
              </p>
            )}
          </div>
        ) : null,
      )}
      <h3>Your direction</h3>
      <StyleFields
        value={reel.direction}
        set={(direction) => d.change({ ...reel, direction })}
      />
      <Select
        label="Add style reference"
        empty="Choose artwork…"
        items={images(d)
          .filter((a) => !reel.direction.references.includes(a.id))
          .map((a) => ({ id: a.id, name: a.title || a.original_filename }))}
        set={(id) =>
          id &&
          reel.direction.references.length < 4 &&
          d.change({
            ...reel,
            direction: {
              ...reel.direction,
              references: [...reel.direction.references, id],
            },
          })
        }
      />
      <div className="vp-grid">
        {reel.direction.references.map((id) => (
          <button
            key={id}
            aria-label="Remove style reference"
            onClick={() =>
              d.change({
                ...reel,
                direction: {
                  ...reel.direction,
                  references: reel.direction.references.filter((x) => x !== id),
                },
              })
            }
          >
            <Picture world={d.world} id={id} alt="Style reference" />
            Remove
          </button>
        ))}
      </div>
      <h3>What each tool can do</h3>
      {d.tools.providers.map((p) => (
        <div key={p.kind} className="vp-note">
          <strong>{p.kind}</strong> ·{" "}
          {!p.configured
            ? "Not connected"
            : p.last_error
              ? "Last request failed"
              : [p.provider, p.model].filter(Boolean).join(" · ")}
          {p.last_error && <p>{p.last_error}</p>}
          {p.kind === "video" && p.configured && (
            <p>
              {String(p.capabilities.min_seconds)}–{String(p.capabilities.max_seconds)} s ·
              up to {String(p.capabilities.references)} references · start frame
              {p.capabilities.end_frame ? " and end frame" : ""} · cost is not reported in
              advance. References guide the model but do not guarantee an identical
              character.
            </p>
          )}
          {p.kind === "voice" && (
            <p>No voice or lip-sync service is connected. Upload recorded audio instead.</p>
          )}
        </div>
      ))}
    </>
  );
}

const categories = [
  "Combat",
  "Martial arts",
  "Sword fight",
  "Supernatural battle",
  "Superhero movement",
  "High-speed movement",
  "Chase",
  "Explosion",
  "Impact moment",
  "Transformation",
];
const beats: [string, string, string, number, Schema["PlannedShot"]["effects"], string][] = [
  ["Stand-off", "Wide shot", "Dolly in", 2200, ["dust"], "Both sides hold position; weight shifts forward."],
  ["Wind-up", "Close-up", "Tracking", 900, ["speed_lines"], "The attacker coils away from the target."],
  ["Impact", "Dynamic action", "Zoom in", 700, ["impact", "shake"], "Contact at the centre of frame. Hold the key pose."],
  ["Aftermath", "Wide shot", "Dolly out", 2000, ["dust", "particles"], "The struck side is thrown along the same screen direction."],
];
export function Impact({ d }: { d: Desk }) {
  const [kind, choose] = useState(categories[0]);
  const [cast, gather] = useState<string[]>([]);
  return (
    <>
      <Choices label="Sequence type" value={kind} set={choose} list={categories} />
      <Cast d={d} ids={cast} set={gather} />
      {d.edit && (
        <button
          onClick={() =>
            d.change(
              beats.reduce(
                (r, [title, framing, camera, duration, fx, action]) =>
                  stage(
                    r,
                    shot(title, {
                      framing,
                      camera,
                      duration,
                      action,
                      scene: kind,
                      characters: cast,
                      transition: title === "Impact" ? "flash" : "cut",
                    }),
                    { effects: fx, strength: 0.8 },
                  ),
                d.reel,
              ),
            )
          }
        >
          Add a four-beat {kind.toLowerCase()} template
        </button>
      )}
      <Planner
        key={kind}
        d={d}
        task="action"
        characters={cast}
        hint={`What happens in this ${kind.toLowerCase()}?`}
      />
    </>
  );
}

export function Viewfinder({ d }: { d: Desk }) {
  const [strength, push] = useState(0.5);
  const [ideas, suggest] = useState<Plan | null>(null);
  const s = d.shot;
  if (!s) return <ShotPicker d={d} />;
  const start = shotStart(d.reel.shots, s.id);
  function shoot(delta: Partial<Shot>, power = strength) {
    const next = { ...s!, ...delta };
    d.change(
      aim(
        edited(d.reel, s!.id, delta),
        s!.id,
        cameraKeys(next.framing, next.camera, next.duration, power),
      ),
    );
  }
  return (
    <>
      <ShotPicker d={d} />
      <button
        className="vp-main"
        onClick={() => d.transport.play(start, start + s.duration)}
      >
        Preview this shot
      </button>
      <Choices
        label="Framing"
        value={s.framing}
        list={[...new Set([...framings, s.framing])]}
        set={(framing) => shoot({ framing })}
      />
      <Choices
        label="Camera move"
        value={s.camera}
        list={[...new Set([...cameras, s.camera])]}
        set={(camera) => shoot({ camera })}
      />
      <Range
        label="Move strength"
        value={strength}
        set={(v) => {
          push(v);
          shoot({}, v);
        }}
      />
      <Seconds
        label="Duration"
        value={s.duration}
        min={40}
        max={120000}
        set={(duration) => d.change(edited(d.reel, s.id, { duration }))}
      />
      <Choices
        label="Transition into this shot"
        value={s.transition}
        list={["cut", "fade", "flash", "wipe"]}
        set={(v) =>
          d.change(edited(d.reel, s.id, { transition: v as Shot["transition"] }))
        }
      />
      <p>
        Framing crops the artwork you have. A true over-the-shoulder or point-of-view angle
        needs a drawing made from that angle.
      </p>
      {provider(d, "planning")?.configured && (
        <button
          disabled={d.dirty || !d.edit}
          onClick={() =>
            void d.action(async () =>
              suggest(await post<Plan>(d, "plan", { task: "camera", shot_id: s.id, count: 3 })),
            )
          }
        >
          {d.dirty ? "Save to ask for camera ideas" : "Suggest camera treatments"}
        </button>
      )}
      {ideas?.shots.map(({ shot: x }) => (
        <div key={x.id} className="ms-shot">
          <strong>
            {x.framing} · {x.camera}
          </strong>
          <p>{x.action}</p>
          <button onClick={() => shoot({ framing: x.framing!, camera: x.camera! })}>
            Use this camera
          </button>
        </div>
      ))}
    </>
  );
}
export const castName = (d: Desk, id: string) =>
  people(d).find((p) => p.id === id)?.name ?? "Unavailable character";
