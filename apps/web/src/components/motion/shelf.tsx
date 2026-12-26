"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { Choices, Field, Select } from "../visual/fields";
import { blank, techniques, type Reel, type Schema, type World } from "./reel";
import "../visual/visual.css";
import "./motion.css";

export function Shelf({
  world,
  initial,
  stories,
  productions,
}: {
  world: World;
  initial: Schema["ReelCard"][];
  stories: Schema["Card"][];
  productions: Schema["VisualCard"][];
}) {
  const router = useRouter(),
    base = `/universes/${world.id}/motion`;
  const [open, show] = useState(false);
  const [reel, set] = useState(blank);
  const [story, tell] = useState("");
  const [visual, connect] = useState("");
  const [shape, frame] = useState("16:9 landscape");
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  async function run(fn: () => Promise<string>) {
    wait(true);
    fail("");
    try {
      router.push(`${base}/${await fn()}`);
    } catch (e) {
      fail((e as Error).message);
      wait(false);
    }
  }
  const start = () =>
    run(async () => {
      const [width, height] = shape.startsWith("9:16") ? [720, 1280] : [1280, 720];
      const made = await architectFetch<Schema["ReelCard"]>(base, {
        method: "POST",
        body: JSON.stringify({
          reel: { ...reel, width, height },
          story_id: story || null,
          visual_project_id: visual || null,
        }),
      });
      return made.id;
    });
  return (
    <div className="vp ms page-shell">
      <Link href={`/universes/${world.id}`}>← {world.name}</Link>
      <header className="vp-intro">
        <small>Motion production / {world.name}</small>
        <h1>{open ? "New animation" : "Motion Studio"}</h1>
        <p>
          {open
            ? "Start from a story, a comic production, or a blank timeline."
            : "Bring finished panels and characters into motion."}
        </p>
        {!open && world.can.create && (
          <button className="vp-main" onClick={() => show(true)}>
            + New animation
          </button>
        )}
      </header>
      {error && <p role="alert">{error}</p>}
      {open ? (
        <fieldset className="vp-form" disabled={busy}>
          <Field
            label="Title"
            value={reel.title}
            set={(title) => title.length < 121 && set({ ...reel, title })}
          />
          <Field
            label="Format"
            options={techniques}
            value={reel.technique}
            set={(technique) => technique.length < 121 && set({ ...reel, technique })}
          />
          <Select
            label="Visual tradition"
            value={reel.style_mode}
            items={[
              { id: "manga", name: "Japanese manga" },
              { id: "color_manga", name: "Full-colour manga" },
              { id: "manhwa", name: "Korean manhwa" },
              { id: "manhua", name: "Chinese manhua" },
              { id: "anime", name: "Anime" },
              { id: "western", name: "Western comics" },
              { id: "custom", name: "Custom" },
            ]}
            set={(v) => set({ ...reel, style_mode: v as Reel["style_mode"] })}
          />
          <Choices
            label="Frame shape"
            value={shape}
            list={["16:9 landscape", "9:16 vertical"]}
            set={frame}
          />
          <Select
            label="Comic production to animate"
            empty="None"
            value={visual}
            items={productions
              .filter((p) => !p.archived_at)
              .map((p) => ({ id: p.id, name: p.title }))}
            set={(id) => {
              connect(id);
              if (productions.find((p) => p.id === id)?.story_id) tell("");
            }}
          />
          {!productions.find((p) => p.id === visual)?.story_id && (
            <Select
              label="Source story"
              empty="None"
              value={story}
              items={stories.map((s) => ({ id: s.id, name: s.title }))}
              set={tell}
            />
          )}
          <Field
            large
            label="Description"
            value={reel.description}
            set={(description) => set({ ...reel, description })}
          />
          <div className="vp-tools">
            <button onClick={() => show(false)}>Back</button>
            <button
              className="vp-main"
              disabled={!reel.title.trim() || !reel.technique.trim()}
              onClick={start}
            >
              Create animation
            </button>
          </div>
        </fieldset>
      ) : (
        <>
          {initial.map((p) =>
            p.archived_at ? (
              <div key={p.id} className="vp-row">
                <span>{p.title} · Archived</span>
                {world.can.approve && (
                  <button
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        await architectFetch(`${base}/${p.id}/review`, {
                          method: "POST",
                          body: JSON.stringify({ version: p.version, action: "reopen" }),
                        });
                        return p.id;
                      })
                    }
                  >
                    Reopen
                  </button>
                )}
              </div>
            ) : (
              <Link key={p.id} className="vp-row" href={`${base}/${p.id}`}>
                <small>
                  {p.technique} · v{p.version}
                </small>
                <h2>{p.title}</h2>
                <span>Open →</span>
              </Link>
            ),
          )}
          {!initial.length && <p>No animations in this universe yet.</p>}
        </>
      )}
    </div>
  );
}
