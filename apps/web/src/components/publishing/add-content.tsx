"use client";
import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { ordered, type Item } from "../stories/book";
import type { Board, Page } from "../visual/board";
import { Field, Select } from "../visual/fields";
import { json, type Chapter, type Desk, type Schema } from "./desk";
import { sendBoard, sendFiles } from "./pages";

export type Sources = {
  stories: Schema["Card"][];
  visuals: Schema["VisualCard"][];
  reels: Schema["ReelCard"][];
  sounds: Schema["SoundCard"][];
};
type From = "story" | "visual" | "files" | "motion";
const FROM = [
  { id: "story", name: "Story text" },
  { id: "visual", name: "Comic or webtoon pages" },
  { id: "files", name: "Uploaded page images" },
  { id: "motion", name: "Finished animation render" },
];

/** Freezes studio work as a new chapter, or as a new version of `chapter`. */
export function AddContent({
  d,
  sources,
  chapter,
  close,
}: {
  d: Desk;
  sources: Sources;
  chapter?: Chapter;
  close: () => void;
}) {
  const home = `universes/${d.world.id}`;
  const [from, setFrom] = useState<From>(
    d.pub.kind === "novel"
      ? "story"
      : ["animation", "motion_comic"].includes(d.pub.kind)
        ? "motion"
        : "visual",
  );
  const [source, choose] = useState("");
  const [title, name] = useState(chapter?.title ?? "");
  const [sections, list] = useState<Item[]>([]);
  const [board, setBoard] = useState<Board | null>(null);
  const [renders, films] = useState<Schema["RenderRead"][]>([]);
  const [picked, pick] = useState<string[]>([]);
  const [strip, setStrip] = useState(d.pub.kind === "webtoon");
  const [files, take] = useState<File[]>([]);
  const [note, write] = useState("");
  const [progress, tell] = useState("");
  const [loading, wait] = useState(false);
  const [error, fail] = useState("");

  const reset = () => {
    choose("");
    list([]);
    setBoard(null);
    films([]);
    pick([]);
  };
  async function load(id: string) {
    reset();
    choose(id);
    fail("");
    if (!id) return;
    wait(true);
    try {
      if (from === "story") {
        const book = await architectFetch<{ items: Item[] }>(`${home}/stories/${id}`);
        list(ordered(book.items).filter((i) => ["chapter", "scene"].includes(i.kind)));
      } else if (from === "visual") {
        const studio = await architectFetch<{ board: Board }>(`${home}/visual/${id}`);
        const vertical = studio.board.pages.some((p) => p.vertical === strip)
          ? strip
          : !strip;
        setStrip(vertical);
        setBoard(studio.board);
        pick(studio.board.pages.filter((p) => p.vertical === vertical).map((p) => p.id));
      } else {
        const studio = await architectFetch<Schema["MotionStudio"]>(`${home}/motion/${id}`);
        const done = studio.renders.filter(
          (r) => r.status === "done" && r.settings.kind !== "gif",
        );
        films(done);
        pick(done.slice(0, 1).map((r) => r.id));
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const pages: Page[] = board?.pages.filter((p) => p.vertical === strip) ?? [];
  const chosen = pages.filter((p) => picked.includes(p.id));
  const single = Boolean(chapter) || from === "motion";
  const flip = (id: string) =>
    pick((x) => (single && from !== "visual" ? [id] : x.includes(id) ? x.filter((y) => y !== id) : [...x, id]));
  const ready =
    from === "files"
      ? files.length > 0
      : from === "visual"
        ? chosen.length > 0
        : picked.length > 0;

  const submit = () =>
    d.run(async () => {
      if (from === "story") {
        await architectFetch(
          `${d.path}/chapters/from-story`,
          json("POST", {
            story_id: source,
            sections: sections.filter((s) => picked.includes(s.id)).map((s) => s.id),
            chapter_id: chapter?.id ?? null,
            note,
          }),
        );
      } else {
        const id =
          chapter?.id ??
          (await architectFetch<string>(`${d.path}/chapters`, json("POST", { title })));
        const path = `${d.path}/chapters/${id}`;
        const count = (n: number, of: number) => tell(`Preparing page ${n} of ${of}`);
        try {
          if (from === "visual") await sendBoard(d.world, path, source, board!, chosen, count);
          else if (from === "files") await sendFiles(path, files, strip, count);
          else
            await architectFetch(
              `${path}/video`,
              json("POST", { animation_id: source, render_id: picked[0], note }),
            );
        } catch (e) {
          // Leave nothing half-made behind when this was a new chapter.
          if (!chapter)
            await architectFetch(path, { method: "DELETE" }).catch(() => undefined);
          throw e;
        }
      }
      close();
    }, "Content added. Preview it, then publish.");

  const shelf = { story: sources.stories, visual: sources.visuals, motion: sources.reels };
  return (
    <fieldset className="vp-form pb-panel" disabled={d.busy || loading}>
      <h2>{chapter ? `New version of “${chapter.title}”` : "Add chapters"}</h2>
      <Select
        label="Take it from"
        value={from}
        items={FROM}
        set={(v) => {
          reset();
          setFrom(v as From);
        }}
      />
      {from === "files" ? (
        <label>
          Page images, in reading order by file name (JPEG, PNG or WebP, up to 10 MiB each)
          <input
            type="file"
            multiple
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) =>
              take(
                [...(e.target.files ?? [])].sort((a, b) =>
                  a.name.localeCompare(b.name, undefined, { numeric: true }),
                ),
              )
            }
          />
        </label>
      ) : (
        <Select
          label="Project"
          empty={shelf[from].length ? "Choose one" : "Nothing in this universe yet"}
          value={source}
          items={shelf[from].map((x) => ({ id: x.id, name: x.title }))}
          set={(id) => void load(id)}
        />
      )}
      {(from === "files" || from === "visual") && (
        <label>
          <input
            type="checkbox"
            checked={strip}
            onChange={(e) => {
              setStrip(e.target.checked);
              if (board)
                pick(board.pages.filter((p) => p.vertical === e.target.checked).map((p) => p.id));
            }}
          />
          Read as one vertical strip
        </label>
      )}
      {from === "story" && sections.length > 0 && (
        <fieldset className="pb-pick">
          <legend>{chapter ? "Choose one" : "Each one becomes a chapter"}</legend>
          <p>A chapter includes the text and dialogue of its scenes.</p>
          {sections.map((s) => (
            <label key={s.id} style={{ paddingLeft: s.kind === "scene" ? 24 : 0 }}>
              <input
                type={single ? "radio" : "checkbox"}
                name="section"
                checked={picked.includes(s.id)}
                onChange={() => flip(s.id)}
              />{" "}
              {s.title}
            </label>
          ))}
        </fieldset>
      )}
      {source && !loading && from === "story" && !sections.length && !error && (
        <p>This story has no chapters or scenes yet.</p>
      )}
      {board && (
        <fieldset className="pb-pick">
          <legend>Pages</legend>
          {!pages.length && <p>This project has no {strip ? "vertical" : "comic"} pages.</p>}
          {pages.map((p) => (
            <label key={p.id}>
              <input
                type="checkbox"
                checked={picked.includes(p.id)}
                onChange={() => flip(p.id)}
              />
              {p.title}
            </label>
          ))}
        </fieldset>
      )}
      {from === "motion" && source && !loading && !error && (
        <fieldset className="pb-pick">
          <legend>MP4 renders</legend>
          {!renders.length && (
            <p>No finished MP4 yet. Render one in the Motion Studio’s Screening Room.</p>
          )}
          {renders.map((r) => (
            <label key={r.id}>
              <input
                type="radio"
                name="render"
                checked={picked.includes(r.id)}
                onChange={() => flip(r.id)}
              />{" "}
              Version {r.version} · {String(r.settings.height)}p ·{" "}
              {new Date(r.created_at).toLocaleString()}
            </label>
          ))}
        </fieldset>
      )}
      {!chapter && from !== "story" && (
        <Field label="Chapter title" value={title} set={(v) => name(v.slice(0, 160))} />
      )}
      {(from === "story" || from === "motion") && (
        <Field label="Version note (optional)" value={note} set={(v) => write(v.slice(0, 200))} />
      )}
      {error && <p role="alert">{error}</p>}
      <p role="status">{d.busy ? progress : ""}</p>
      <div className="vp-tools">
        <button onClick={close}>Cancel</button>
        <button
          className="vp-main"
          disabled={!ready || (!chapter && from !== "story" && !title.trim())}
          onClick={() => void submit()}
        >
          {chapter ? "Create version" : "Add"}
        </button>
      </div>
    </fieldset>
  );
}
