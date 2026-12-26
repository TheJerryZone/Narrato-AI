"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { ordered, type Item, type Schema, type World } from "../stories/book";
import { Field, Select } from "../visual/fields";
import "../visual/visual.css";
import "../motion/motion.css";
import "./sound.css";

export function SoundShelf({
  world,
  initial,
  stories,
}: {
  world: World;
  initial: Schema["SoundCard"][];
  stories: Schema["Card"][];
}) {
  const router = useRouter(),
    base = `/universes/${world.id}/sound`;
  const [open, show] = useState(false);
  const [title, name] = useState("");
  const [story, tell] = useState("");
  const [scenes, list] = useState<Item[]>([]);
  const [scene, pick] = useState("");
  const [narration, narrate] = useState(true);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const choose = (id: string) =>
    void run(async () => {
      tell(id);
      pick("");
      list([]);
      if (!id) return;
      const book = await architectFetch<{ items: Item[] }>(
        `universes/${world.id}/stories/${id}`,
      );
      list(ordered(book.items).filter((i) => ["chapter", "scene"].includes(i.kind)));
    });
  return (
    <div className="vp ms ss page-shell">
      <Link href={`/universes/${world.id}`}>← {world.name}</Link>
      <header className="vp-intro">
        <small>Sound production / {world.name}</small>
        <h1>{open ? "New sound project" : "Sound Studio"}</h1>
        <p>
          {open
            ? "Start from a scene to bring in its dialogue."
            : "Voice your characters, then add effects and music."}
        </p>
        {!open && world.can.create && (
          <button className="vp-main" onClick={() => show(true)}>
            + New sound project
          </button>
        )}
      </header>
      {error && <p role="alert">{error}</p>}
      {open ? (
        <fieldset className="vp-form" disabled={busy}>
          <Field label="Title" value={title} set={(v) => v.length < 121 && name(v)} />
          <Select
            label="Story"
            empty="None"
            value={story}
            items={stories.map((s) => ({ id: s.id, name: s.title }))}
            set={choose}
          />
          {story && (
            <>
              <Select
                label="Chapter or scene"
                empty="Choose later"
                value={scene}
                items={scenes.map((s) => ({
                  id: s.id,
                  name: `${s.kind === "scene" ? "— " : ""}${s.title}`,
                }))}
                set={pick}
              />
              <label>
                <input
                  type="checkbox"
                  checked={narration}
                  onChange={(e) => narrate(e.target.checked)}
                />{" "}
                Include narration
              </label>
            </>
          )}
          <div className="vp-tools">
            <button onClick={() => show(false)}>Back</button>
            <button
              className="vp-main"
              disabled={!title.trim()}
              onClick={() =>
                void run(async () => {
                  const made = await architectFetch<Schema["SoundCard"]>(base, {
                    method: "POST",
                    body: JSON.stringify({
                      title,
                      story_id: story || null,
                      section_id: scene || null,
                      narration,
                    }),
                  });
                  router.push(`${base}/${made.id}`);
                })
              }
            >
              Create project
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
                      void run(async () => {
                        await architectFetch(`${base}/${p.id}/review`, {
                          method: "POST",
                          body: JSON.stringify({ action: "reopen" }),
                        });
                        router.push(`${base}/${p.id}`);
                      })
                    }
                  >
                    Reopen
                  </button>
                )}
              </div>
            ) : (
              <Link key={p.id} className="vp-row" href={`${base}/${p.id}`}>
                <small>v{p.version}</small>
                <h2>{p.title}</h2>
                <span>Open →</span>
              </Link>
            ),
          )}
          {!initial.length && <p>No sound projects in this universe yet.</p>}
        </>
      )}
    </div>
  );
}
