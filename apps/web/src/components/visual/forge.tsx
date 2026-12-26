"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { board, type Schema, type World } from "./board";
import { ProjectFields, Select, StyleFields } from "./fields";
import "./visual.css";
export function Forge({
  world,
  initial,
  stories,
}: {
  world: World;
  initial: Schema["VisualCard"][];
  stories: Schema["Card"][];
}) {
  const router = useRouter(),
    base = `/universes/${world.id}/visual`;
  const [open, show] = useState(false),
    [b, set] = useState(board),
    [story, select] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  async function start() {
    wait(true);
    fail("");
    try {
      const project = await architectFetch<Schema["VisualCard"]>(base, {
        method: "POST",
        body: JSON.stringify({ board: b, story_id: story || null }),
      });
      router.push(base + "/" + project.id);
    } catch (e) {
      fail((e as Error).message);
      wait(false);
    }
  }
  async function reopen(p: Schema["VisualCard"]) {
    wait(true);
    try {
      await architectFetch(`${base}/${p.id}/review`, {
        method: "POST",
        body: JSON.stringify({ version: p.version, action: "reopen" }),
      });
      router.push(base + "/" + p.id);
    } catch (e) {
      fail((e as Error).message);
      wait(false);
    }
  }
  return (
    <div className="vp page-shell">
      <Link href="/studio-workspace">← Change universe</Link>
      <header className="vp-intro">
        <small>Visual production / {world.name}</small>
        <h1>{open ? "The Visual Forge" : "Productions"}</h1>
        <p>
          {open
            ? "Choose a manuscript or begin independently. Format and art direction can be entirely your own."
            : "Direct a sequence from first shot to final lettering."}
        </p>
        {!open && world.can.create && (
          <button className="vp-main" onClick={() => show(true)}>
            + New visual project
          </button>
        )}
      </header>
      {open ? (
        <fieldset className="vp-form" disabled={busy}>
          <h2>01 / Project identity</h2>
          <Select
            label="Source story"
            empty="Independent production"
            value={story}
            set={select}
            items={stories.map((x) => ({ id: x.id, name: x.title }))}
          />
          {story && (
            <p>
              Uses a fixed copy of the current official revision by reference.
              The original manuscript stays untouched.
            </p>
          )}
          <ProjectFields b={b} update={(delta) => set({ ...b, ...delta })} />
          <h2>02 / Art direction</h2>
          <StyleFields
            value={b.direction}
            set={(direction) => set({ ...b, direction })}
          />
          <div className="vp-tools">
            <button onClick={() => show(false)}>Back</button>
            <button
              className="vp-main"
              disabled={
                ![b.title, b.format, b.language, b.layout].every((x) =>
                  x.trim(),
                )
              }
              onClick={start}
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
                  <button disabled={busy} onClick={() => reopen(p)}>
                    Reopen
                  </button>
                )}
              </div>
            ) : (
              <Link key={p.id} className="vp-row" href={base + "/" + p.id}>
                <small>
                  {p.format} · v{p.version}
                </small>
                <h2>{p.title}</h2>
                <span>Open →</span>
              </Link>
            ),
          )}
          {!initial.length && <p>No productions in this universe yet.</p>}
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
