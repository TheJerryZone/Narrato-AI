import Image from "next/image";
import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import {
  activeLook,
  cast,
  locations,
  move,
  panel,
  replace,
  scene,
  uid,
  type Desk,
  type Panel,
  type Scene,
  type Task,
  type Schema,
} from "./board";
import {
  Choices,
  Field,
  ImageSelect,
  NumberField,
  Picture,
  Refs,
  Select,
  Upload,
} from "./fields";

function ShotSelect({ d }: { d: Desk }) {
  return (
    <Select
      label="Panel"
      value={d.panel?.id}
      set={d.pick}
      items={d.board.panels.map((p, i) => ({
        id: p.id,
        name: `${i + 1} · ${p.title}`,
      }))}
    />
  );
}
function sourceOptions(d: Desk) {
  return d.script.map((x) => ({
    id: x.id!,
    name: `${x.title} · ${x.kind} · ${d.studio.approved_sections.includes(null) || d.studio.approved_sections.includes(x.id!) ? "approved" : "draft"}`,
  }));
}
const details = {
  title: "Panel title",
  description: "Visual description",
  angle: "Camera angle",
  distance: "Camera distance",
  environment: "Environment",
  background: "Background",
  lighting: "Lighting",
  emotion: "Emotional intention",
  transition: "Next transition",
  pacing: "Rhythm",
  arrangement: "Layout & dialogue placement",
  dialogue: "Dialogue",
  effects: "Sound effects",
  narration: "Narration",
  instructions: "Generation instructions",
};
const suggestions: Partial<Record<keyof typeof details, string[]>> = {
  angle: [
    "Eye level",
    "Low angle",
    "High angle",
    "Bird’s-eye view",
    "Over-the-shoulder",
    "Dutch angle",
  ],
  distance: [
    "Extreme close-up",
    "Close-up",
    "Medium shot",
    "Wide shot",
    "Establishing shot",
  ],
  pacing: ["Quiet beat", "Action", "Reveal", "Hold", "Cliffhanger"],
  transition: ["Cut", "Match cut", "Fade", "Page turn", "Dissolve"],
};

export function StoryBoard({ d }: { d: Desk }) {
  const { board: b, panel: p, alter, change } = d;
  const [id, set] = useState("");
  const sc = b.scenes.find((x) => x.id === (p?.scene_id || id)) ?? b.scenes[0];
  const src = d.script.find((i) => i.id === sc?.section_id);
  function add(newScene: boolean) {
    const take = newScene || !sc ? scene(`Scene ${b.scenes.length + 1}`) : sc;
    const next = panel(take.id, `Shot ${b.panels.length + 1}`);
    change({
      scenes: take === sc ? b.scenes : [...b.scenes, take],
      panels: [...b.panels, next],
    });
    d.pick(next.id);
    set(take.id);
  }
  function patch(delta: Partial<Scene>) {
    change({ scenes: replace(b.scenes, { ...sc, ...delta }) });
  }
  const pos = p ? b.panels.indexOf(p) : -1;
  const locked = d.studio.approvals.some((a) => a.panel_id === p?.id);
  return (
    <>
      <div className="vp-tools">
        {d.edit && (
          <>
            <button className="vp-main" onClick={() => add(true)}>
              + Scene & first panel
            </button>
            <button disabled={!sc} onClick={() => add(false)}>
              + Panel
            </button>
          </>
        )}
        <button onClick={() => d.go("adapt")}>Adapt a script →</button>
        <button onClick={() => d.go("ask")}>Review pacing</button>
      </div>
      <div className="vp-film">
        {b.panels.map((x, i) => (
          <button
            key={x.id}
            aria-pressed={x === p}
            onClick={() => d.pick(x.id)}
            draggable={d.edit}
            onDragStart={(e) =>
              e.dataTransfer.setData("application/x-shot", x.id)
            }
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (d.edit)
                change({
                  panels: move(
                    b.panels,
                    b.panels.findIndex(
                      (k) =>
                        k.id === e.dataTransfer.getData("application/x-shot"),
                    ),
                    i,
                  ),
                });
            }}
          >
            <small>
              {String(i + 1).padStart(2, "0")} /{" "}
              {b.scenes.find((sc) => sc.id === x.scene_id)?.title}
            </small>
            <Picture world={d.world} id={x.asset_id} alt={x.distance} />
            <strong>{x.title}</strong>
            <span>
              {x.pacing || x.angle} · {x.transition}
            </span>
          </button>
        ))}
      </div>
      {!p ? (
        <div className="vp-intro">
          <h2>Start with a shot.</h2>
          <p>
            Build a scene by hand, or review a storyboard proposed from your
            source.
          </p>
        </div>
      ) : (
        <div className="vp-split">
          <section>
            <div className="vp-tools">
              <small>
                Panel {pos + 1} / {b.panels.length}
              </small>
              {d.edit && (
                <>
                  <button
                    disabled={!pos}
                    onClick={() =>
                      change({ panels: move(b.panels, pos, pos - 1) })
                    }
                  >
                    Earlier
                  </button>
                  <button
                    disabled={pos === b.panels.length - 1}
                    onClick={() =>
                      change({ panels: move(b.panels, pos, pos + 1) })
                    }
                  >
                    Later
                  </button>
                  <button
                    onClick={() => {
                      const copy = {
                        ...p,
                        id: uid(),
                        title: (p.title + " · copy").slice(0, 240),
                      };
                      change({
                        panels: [
                          ...b.panels.slice(0, pos + 1),
                          copy,
                          ...b.panels.slice(pos + 1),
                        ],
                      });
                      d.pick(copy.id);
                    }}
                  >
                    Duplicate
                  </button>
                  <button
                    disabled={locked}
                    onClick={() => {
                      if (
                        confirm(
                          "Delete this panel and its associated page layers?",
                        )
                      )
                        change({
                          panels: b.panels.filter((x) => x !== p),
                          pages: b.pages.map((pg) => ({
                            ...pg,
                            layers: pg.layers.filter(
                              (l) => l.panel_id !== p.id,
                            ),
                          })),
                        });
                    }}
                  >
                    Delete panel
                  </button>
                </>
              )}
              <button onClick={() => d.go("frame")}>Frame Generator →</button>
            </div>
            <fieldset disabled={!d.edit} className="vp-fields">
              {(Object.keys(details) as (keyof typeof details)[]).map((k) => (
                <Field
                  key={k}
                  label={details[k]}
                  value={p[k]}
                  large={[
                    "dialogue",
                    "description",
                    "narration",
                    "instructions",
                  ].includes(k)}
                  options={suggestions[k]}
                  set={(v) => alter({ [k]: v })}
                />
              ))}
            </fieldset>
          </section>
          <aside>
            <fieldset disabled={!d.edit}>
              <Select
                label="Scene assignment"
                value={sc.id}
                items={b.scenes.map((i) => ({ id: i.id, name: i.title }))}
                set={(scene_id) => alter({ scene_id })}
              />
              <Field
                label="Scene title"
                value={sc.title}
                set={(title) => patch({ title })}
              />
              <Select
                label="Source section"
                empty="Independent"
                value={sc.section_id}
                set={(v) => patch({ section_id: v || null })}
                items={sourceOptions(d)}
              />
              <Select
                label="Location"
                empty="Unspecified"
                value={sc.location_id}
                set={(v) => patch({ location_id: v || null })}
                items={locations(d.world)}
              />
              <NumberField
                label={`Timeline moment · ${d.world.calendar}`}
                value={sc.moment}
                set={(moment) => patch({ moment })}
              />
              <Field
                label="Scene action"
                value={sc.action}
                set={(action) => patch({ action })}
              />
              <Field
                label="Scene transition"
                value={sc.transition}
                set={(transition) => patch({ transition })}
              />
              {src && (
                <details>
                  <summary>Pinned script · {src.title}</summary>
                  <p>{src.body}</p>
                  <p>{src.dialogue}</p>
                </details>
              )}
              <h3>Cast & blocking</h3>
              <Select
                label="Add character"
                empty="Select cast…"
                items={cast(d.world).filter(
                  (x) => !p.cast.some((c) => c.character_id === x.id),
                )}
                set={(v) => {
                  if (v)
                    alter({
                      cast: [
                        ...p.cast,
                        {
                          character_id: v,
                          position: "",
                          expression: "",
                          gesture: "",
                          costume: "",
                        },
                      ],
                    });
                }}
              />
              {p.cast.map((c) => {
                const update = (patch: Partial<typeof c>) =>
                  alter({
                    cast: p.cast.map((i) => (i === c ? { ...c, ...patch } : i)),
                  });
                const auto = activeLook(
                  b.looks,
                  c.character_id,
                  sc.moment ?? src?.moment,
                );
                return (
                  <div className="vp-note" key={c.character_id}>
                    <h3>
                      {cast(d.world).find((x) => x.id === c.character_id)
                        ?.name || "Missing character"}
                    </h3>
                    <Select
                      label="Appearance"
                      value={c.look_id}
                      empty={`Automatic · ${auto?.label || "Standard"}`}
                      items={b.looks
                        .filter((x) => x.character_id === c.character_id)
                        .map((x) => ({ id: x.id, name: x.label }))}
                      set={(v) => update({ look_id: v || null })}
                    />
                    {(
                      ["position", "expression", "gesture", "costume"] as const
                    ).map((k) => (
                      <Field
                        key={k}
                        label={k}
                        value={c[k]}
                        set={(v) => update({ [k]: v })}
                      />
                    ))}
                    <button
                      onClick={() =>
                        alter({ cast: p.cast.filter((x) => x !== c) })
                      }
                    >
                      Remove character
                    </button>
                  </div>
                );
              })}
              {b.scenes
                .filter((x) => !b.panels.some((i) => i.scene_id === x.id))
                .map((x) => (
                  <button
                    key={x.id}
                    onClick={() =>
                      change({
                        scenes: b.scenes.filter((sc) => sc !== x),
                        vault: b.vault.map((v) =>
                          v.scene_id === x.id ? { ...v, scene_id: null } : v,
                        ),
                      })
                    }
                  >
                    Remove unused {x.title}
                  </button>
                ))}
            </fieldset>
            <button onClick={() => d.go("lock")}>Identity Lock →</button>
          </aside>
        </div>
      )}
    </>
  );
}
export function FrameGenerator({ d }: { d: Desk }) {
  const { panel: p, studio: s, world } = d;
  if (!p)
    return (
      <button onClick={() => d.go("story")}>Create a panel first →</button>
    );
  return (
    <div className="vp-split">
      <section>
        <ShotSelect d={d} />
        <FrameTools key={p.id} p={p} d={d} />
      </section>
      <aside>
        <small>Generation takes · {p.title}</small>
        {s.jobs
          .filter((x) => x.panel_id === p.id)
          .map((j) => (
            <div className="vp-note" key={j.id}>
              <small>
                {j.status} · v{j.version} · {j.provider} / {j.model}
              </small>
              {j.status === "pending" && (
                <Image
                  unoptimized
                  width={800}
                  height={600}
                  src={`/api/architect/${d.path}/frames/${j.id}`}
                  alt="Unapproved take"
                />
              )}
              {j.error && <p role="alert">{j.error}</p>}
              {j.result_id && (
                <Picture world={world} id={j.result_id} alt="Approved take" />
              )}
              <details>
                <summary>Instructions · {j.attempts} attempts</summary>
                <p>{j.prompt}</p>
                <p>Cost: {j.cost ?? "Not supplied"}</p>
              </details>
              {j.status === "pending" && world.can.approve && (
                <>
                  <button
                    disabled={d.dirty}
                    onClick={() => d.review("approve", j.id)}
                  >
                    Approve to vault
                  </button>
                  <button
                    disabled={d.dirty}
                    onClick={() => d.review("reject", j.id)}
                  >
                    Reject
                  </button>
                </>
              )}
              {j.result_id && d.edit && (
                <button
                  disabled={
                    s.approvals.some((a) => a.panel_id === p.id) ||
                    !d.assets.some((a) => a.id === j.result_id)
                  }
                  onClick={() => d.alter({ asset_id: j.result_id })}
                >
                  Place approved take
                </button>
              )}
            </div>
          ))}
        {!s.jobs.some((j) => j.panel_id === p.id) && (
          <p>No generation requests for this panel.</p>
        )}
        <p>
          Approving a take adds it to the vault. Placement is a separate edit;
          no approved artwork is replaced automatically.
        </p>
      </aside>
    </div>
  );
}
function FrameTools({ d, p }: { d: Desk; p: Panel }) {
  const { studio: s, world } = d;
  const [prompt, set] = useState(""),
    [aspect, ratio] = useState("3:2");
  const locked = s.approvals.some((a) => a.panel_id === p.id);
  function generate(mode: string) {
    void d.action(async () => {
      await architectFetch(d.path + "/frames", {
        method: "POST",
        body: JSON.stringify({
          panel_id: p.id,
          version: s.project.version,
          prompt,
          aspect,
          mode,
        }),
      });
    }, true);
  }
  return (
    <>
      <div className="vp-frame">
        <Picture
          world={world}
          id={p.asset_id}
          alt={p.description || p.distance}
        />
      </div>
      <div className="vp-tools">
        {locked && <small>Artwork approved · locked</small>}
        {world.can.approve && p.asset_id && (
          <button
            disabled={d.dirty}
            onClick={() => d.review(locked ? "unlock" : "lock", p.id)}
          >
            {locked ? "Release artwork lock" : "Approve & lock artwork"}
          </button>
        )}
        <button onClick={() => d.go("story")}>Edit composition & cast</button>
      </div>
      <fieldset disabled={!d.edit || locked}>
        <ImageSelect
          d={d}
          label="Panel artwork"
          value={p.asset_id}
          set={(asset_id) => d.alter({ asset_id })}
        />
        <Upload d={d} set={(asset_id) => d.alter({ asset_id })} />
      </fieldset>
      <fieldset disabled={!d.edit}>
        <Refs
          d={d}
          ids={p.references}
          set={(references) => d.alter({ references })}
        />
        <Field
          large
          label="Prompt · changes for this take"
          value={prompt}
          set={set}
        />
        <Choices
          label="Requested aspect"
          value={aspect}
          list={["1:1", "3:2", "2:3", "16:9", "9:16", "4:3", "3:4"]}
          set={ratio}
        />
        {s.image_model ? (
          <>
            <p>
              {s.image_model} ·{" "}
              {s.conditioning ? "Reference images supported" : "Text only"} ·{" "}
              {s.editing ? "Guided editing" : "No editing"}. Subject to provider
              quota. Consistency and aspect ratio are not guaranteed.
            </p>
            {d.dirty && (
              <p>Save this cut to generate with current instructions.</p>
            )}
            <button
              disabled={d.dirty}
              className="vp-main"
              onClick={() => generate("generate")}
            >
              Generate new take
            </button>
            {s.editing && (
              <button
                disabled={d.dirty || !p.asset_id || !prompt.trim()}
                onClick={() => generate("edit")}
              >
                Edit current artwork
              </button>
            )}
          </>
        ) : (
          <p>Image generation unavailable. Use uploaded artwork instead.</p>
        )}
      </fieldset>
    </>
  );
}

export function Assistant({ d }: { d: Desk }) {
  const adapt = d.room === "adapt",
    check = d.room === "check";
  const [question, ask] = useState(""),
    [target, set] = useState(""),
    [count, howMany] = useState(5),
    [answer, reply] = useState<Schema["DirectionReply"]>(),
    [version, mark] = useState(0);
  const { board: b, studio: s } = d;
  const allowed = d.edit || d.world.can.review;
  function run(task: Task) {
    void d.action(
      async () => {
        reply(undefined);
        const result = await architectFetch<Schema["DirectionReply"]>(
          d.path + "/direct",
          {
            method: "POST",
            body: JSON.stringify({
              version: s.project.version,
              task,
              section_id: target || null,
              count,
              question,
              panel_id: adapt ? null : d.panel?.id,
              page_id: adapt ? null : d.page?.id,
            }),
          },
        );
        reply(result);
        mark(s.project.version);
      },
      check || task === "inspect",
    );
  }
  return (
    <div className={check ? "" : "vp-split"}>
      <section>
        {adapt ? (
          <>
            <h3>{d.script[0]?.title || "Independent concept"}</h3>
            <p>
              Plans use saved direction and selected excerpts. The source
              manuscript will not change.
            </p>
            {!!d.script.length && (
              <Select
                label="Adapt from"
                empty="Entire manuscript"
                value={target}
                items={sourceOptions(d)}
                set={set}
              />
            )}
            <NumberField
              label="Target panels"
              value={count}
              min={1}
              max={16}
              set={(v) => howMany(v ?? 1)}
            />
          </>
        ) : (
          <>
            <ShotSelect d={d} />
            {!check && (
              <Select
                label="Page context"
                items={b.pages.map((p) => ({ id: p.id, name: p.title }))}
                value={d.page?.id}
                set={d.choose}
              />
            )}
          </>
        )}
        <Field
          large
          label={
            adapt ? "Direction for this adaptation" : "Direction or question"
          }
          value={question}
          set={ask}
        />
        {d.dirty && <p>Save the current cut before analysis.</p>}
        {!d.world.ai && (
          <p>
            AI unavailable. Manual storyboarding and local continuity checks
            remain available.
          </p>
        )}
        <fieldset className="vp-tools" disabled={!allowed || d.dirty}>
          {adapt ? (
            <button
              className="vp-main"
              disabled={!d.world.ai || count < 1 || count > 16}
              onClick={() => run("adapt")}
            >
              Plan storyboard
            </button>
          ) : check ? (
            <button onClick={() => run("guardian")}>
              Check production rules
            </button>
          ) : (
            Object.entries({
              ask: "Ask director",
              composition: "Three compositions",
              description: "Develop description",
              pacing: "Review pacing",
              lettering: "Check lettering",
            }).map(([key, text]) => (
              <button
                key={key}
                disabled={!d.world.ai}
                onClick={() => run(key as Task)}
              >
                {text}
              </button>
            ))
          )}
          {!adapt && (
            <button
              disabled={!s.vision || !d.panel?.asset_id}
              onClick={() => run("inspect")}
            >
              Inspect artwork
            </button>
          )}
        </fieldset>
        {!adapt && (
          <p>
            {s.vision
              ? "Inspect sends this image and available reference images for visual comparison. Other tasks read production notes and geometry only."
              : "Image analysis unavailable for this provider."}
          </p>
        )}
      </section>
      {answer ? (
        <aside>
          <small>Suggestions only · v{version}</small>
          <p>{answer.advice}</p>
          {answer.inspected?.length ? (
            <small>{answer.inspected.length} images inspected</small>
          ) : null}
          {answer.panels?.map((x, i) => (
            <div key={x.id} className="vp-note">
              <h3>
                {i + 1} / {x.title}
              </h3>
              <small>
                {x.angle} · {x.distance}
              </small>
              <p>{x.description}</p>
              <p>{x.dialogue}</p>
              <p>{x.arrangement}</p>
            </div>
          ))}
          {!!answer.panels?.length && d.edit && (
            <div className="vp-tools">
              <button
                className="vp-main"
                disabled={version !== s.project.version || d.dirty}
                onClick={() => {
                  const panels = answer.panels as Panel[];
                  d.change({
                    scenes: [...b.scenes, ...(answer.scenes as Scene[])],
                    panels: [...b.panels, ...panels],
                  });
                  d.pick(panels[0].id);
                  d.go("story");
                }}
              >
                Accept into draft
              </button>
              <button onClick={() => reply(undefined)}>Reject plan</button>
            </div>
          )}
        </aside>
      ) : (
        !check && (
          <aside>
            <small>
              Pinned source ·{" "}
              {s.project.source_id?.slice(0, 8) || "Original production"}
            </small>
            <p>
              {d.script.find((i) => i.id === target)?.body ||
                d.script[0]?.body ||
                b.description ||
                "Develop the project brief in Art Direction Lab."}
            </p>
          </aside>
        )
      )}
    </div>
  );
}
export function Guardian({ d }: { d: Desk }) {
  const [note, set] = useState("");
  return (
    <div className="vp-split">
      <section>
        <Assistant d={d} />
        <Field label="Flag visual inconsistency" value={note} set={set} />
        <button
          disabled={
            d.dirty ||
            !d.panel ||
            !note.trim() ||
            !(d.world.can.review || d.edit)
          }
          onClick={() => d.review("flag", d.panel!.id, note)}
        >
          Flag this panel
        </button>
      </section>
      <aside>
        <small>Review evidence</small>
        {d.studio.findings.map((f) => {
          const p = d.board.panels.find((x) => x.id === f.panel_id),
            page = d.board.pages.find((x) => x.id === f.page_id);
          return (
            <div className="vp-note" key={f.id}>
              <small>
                {f.status} · {f.origin} · v{f.version}
              </small>
              <h3>{p?.title || page?.title || "Earlier cut"}</h3>
              <p>{f.evidence}</p>
              <p>{f.remedy}</p>
              <div className="vp-tools">
                {p && (
                  <button
                    onClick={() => {
                      d.pick(p.id);
                      d.go("frame");
                    }}
                  >
                    Open panel
                  </button>
                )}
                {page && (
                  <button
                    onClick={() => {
                      d.choose(page.id);
                      d.go("letter");
                    }}
                  >
                    Open lettering
                  </button>
                )}
                {d.world.can.approve &&
                  (["accept", "dismiss", "correct"] as const).map((x) => (
                    <button
                      key={x}
                      disabled={d.dirty}
                      onClick={() => d.review(x, f.id)}
                    >
                      {x === "correct" ? "Mark corrected" : x}
                    </button>
                  ))}
              </div>
            </div>
          );
        })}
      </aside>
    </div>
  );
}
