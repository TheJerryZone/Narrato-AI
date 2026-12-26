"use client";
import Link from "next/link";
import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { Film, Redo2, Save, Undo2 } from "lucide-react";
import { architectFetch } from "../architect/architect-client";
import { useUnsavedGuard } from "../use-unsaved-guard";
import { saveBlob } from "../visual/board";
import { Effects, Identity, Living, Perform, Sound } from "./art-rooms";
import { post, rooms, type Book, type Desk, type Room } from "./desk";
import { Inspector } from "./inspector";
import { Guardian, History, Motion, Screening } from "./output-rooms";
import { Player, Transport } from "./player";
import type { Asset, Reel, Studio, Tools, World } from "./reel";
import { Forge, Impact, Style, Viewfinder } from "./story-rooms";
import { Timeline } from "./timeline";
import "../visual/visual.css";
import "./motion.css";

export function MotionStudio({
  world,
  initial,
  files,
  upload,
  tools: known,
  book,
}: {
  world: World;
  initial: Studio;
  files: Asset[];
  upload: boolean;
  tools: Tools;
  book: Book;
}) {
  const [studio, setStudio] = useState(initial);
  const [assets, setAssets] = useState(files);
  const [tools, setTools] = useState(known);
  const [reel, setReel] = useState(initial.reel);
  const [past, undo] = useState<Reel[]>([]);
  const [future, redo] = useState<Reel[]>([]);
  const [room, go] = useState<Room>("forge");
  const [shotId, pick] = useState("");
  const [clip, select] = useState<string | null>(null);
  const [draft, prepare] = useState<Desk["draft"]>({});
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const [note, annotate] = useState("");
  const [transport] = useState(() => new Transport());
  const guard = useRef(false);
  const { project } = studio;
  const root = `universes/${world.id}`,
    path = `${root}/motion/${project.id}`;
  const dirty = reel !== studio.reel,
    edit = world.can.edit;
  const types = useMemo(
    () => new Map(assets.map((a) => [a.id, a.content_type])),
    [assets],
  );
  useUnsavedGuard(dirty, "Leave without saving this animation draft?");

  const load = () =>
    Promise.all([
      architectFetch<Studio>(path),
      architectFetch<Asset[]>(`${root}/assets`),
      architectFetch<Tools>(`${root}/motion/tools`),
    ]);
  function adopt(latest: Studio, keep: boolean) {
    if (keep) setStudio({ ...latest, reel: studio.reel });
    else {
      setStudio(latest);
      setReel(latest.reel);
      undo([]);
      redo([]);
    }
  }
  const reconcile = useEffectEvent(
    ([latest, art, kit]: Awaited<ReturnType<typeof load>>) => {
      if (guard.current || latest.project.version < project.version) return;
      setAssets(art);
      setTools(kit);
      if (latest.project.version === project.version) adopt(latest, true);
      else if (!dirty) adopt(latest, false);
      else
        fail("Someone saved a newer version. Download your draft before discarding changes.");
    },
  );
  const refresh = useEffectEvent(() => load().then(reconcile));
  useEffect(() => {
    // Back navigation can reuse a page cached before the last save.
    let live = true;
    const sync = () =>
      void refresh().catch(() => {
        if (live) fail("Could not check for a newer version. Reload to retry.");
      });
    const restored = (e: PageTransitionEvent) => {
      if (e.persisted) sync();
    };
    sync();
    window.addEventListener("pageshow", restored);
    return () => {
      live = false;
      window.removeEventListener("pageshow", restored);
    };
  }, [path]);
  const working = [...studio.generations, ...studio.renders].some((j) =>
    ["queued", "running"].includes(j.status),
  );
  useEffect(() => {
    if (!working || busy) return;
    const timer = setInterval(() => void refresh().catch(() => {}), 2500);
    return () => clearInterval(timer);
  }, [working, busy]);

  function change(next: Reel) {
    if (!edit || next === reel) return;
    undo((prev) => [...prev.slice(-59), reel]);
    redo([]);
    setReel(next);
  }
  function step(back: boolean) {
    const target = (back ? past : future).at(-1);
    if (busy || !target) return;
    (back ? undo : redo)((s) => s.slice(0, -1));
    (back ? redo : undo)((s) => [...s, reel]);
    setReel(target);
  }
  async function action(fn: () => Promise<void>, again = false) {
    if (guard.current) return;
    guard.current = true;
    wait(true);
    fail("");
    try {
      await fn();
      if (again) {
        const [latest, art, kit] = await load();
        if (latest.project.version !== project.version)
          throw Error("Someone saved a newer version. Reload before editing.");
        adopt(latest, true);
        setAssets(art);
        setTools(kit);
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      guard.current = false;
      wait(false);
    }
  }
  const save = () =>
    void action(async () => {
      const text = note.trim() || `Edited in ${rooms[room]}`;
      const saved = await post<Studio["project"]>(d, "cuts", { reel, note: text });
      setStudio((prev) => ({
        ...prev,
        project: saved,
        reel,
        cuts: [
          {
            version: saved.version,
            note: text,
            author_id: null,
            created_at: new Date().toISOString(),
          },
          ...prev.cuts,
        ],
      }));
      annotate("");
    });
  function uploadFile(file: File, apply?: (asset: Asset) => void) {
    let made: Asset | undefined;
    void action(async () => {
      const still = file.type.startsWith("image/");
      if (file.size > (still ? 10 : 60) * 1024 * 1024)
        throw Error(`Choose a file up to ${still ? 10 : 60} MiB.`);
      const data = new FormData();
      data.set("file", file);
      data.set("kind", still ? "reference_art" : "other");
      made = await architectFetch<Asset>(`${root}/assets`, {
        method: "POST",
        body: data,
      });
      setAssets((prev) => [made!, ...prev]);
    }).then(() => made && apply?.(made));
  }
  const d: Desk = {
    world,
    edit,
    upload,
    busy,
    dirty,
    studio,
    reel,
    tools,
    book,
    assets,
    path,
    go,
    shot: reel.shots.find((s) => s.id === shotId) ?? reel.shots[0],
    pick,
    clip,
    select,
    change,
    action,
    uploadFile,
    transport,
    draft,
    prepare,
  };
  return (
    <div
      className="vp vp-production ms"
      onKeyDown={(e) => {
        const typing =
          e.target instanceof Element &&
          e.target.closest("input:not([type=range]), textarea, select");
        if (!(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== "z" || typing) return;
        e.preventDefault();
        step(!e.shiftKey);
      }}
    >
      <header className="vp-header">
        <div>
          <Link href={`/universes/${world.id}/motion`}>← {world.name} / Motion Studio</Link>
          <h1>
            <Film size={22} /> {reel.title || "Untitled"}
          </h1>
        </div>
        <div className="vp-tools">
          <small role="status">
            v{project.version} ·{" "}
            {busy ? "Working…" : !edit ? "Read only" : dirty ? "Unsaved" : "Saved"}
          </small>
          {edit && (
            <>
              <button aria-label="Undo" disabled={busy || !past.length} onClick={() => step(true)}>
                <Undo2 size={16} />
              </button>
              <button aria-label="Redo" disabled={busy || !future.length} onClick={() => step(false)}>
                <Redo2 size={16} />
              </button>
              <button className="vp-main" disabled={busy || !dirty} onClick={save}>
                <Save size={14} /> Save
              </button>
            </>
          )}
        </div>
      </header>
      <nav aria-label="Motion Studio rooms">
        {(Object.keys(rooms) as Room[]).map((r, i) => (
          <button
            key={r}
            aria-current={r === room ? "page" : undefined}
            onClick={() => go(r)}
          >
            <span>{String(i + 1).padStart(2, "0")}</span>
            {rooms[r]}
          </button>
        ))}
      </nav>
      {error && (
        <div role="alert">
          {error}{" "}
          {dirty && (
            <>
              <button
                onClick={() =>
                  saveBlob("animation-draft.json", new Blob([JSON.stringify(reel)]))
                }
              >
                Download draft
              </button>
              <button
                disabled={busy}
                onClick={() => {
                  if (confirm("Discard your changes and load the latest saved version?"))
                    void action(async () => {
                      const [latest, art, kit] = await load();
                      adopt(latest, false);
                      setAssets(art);
                      setTools(kit);
                    });
                }}
              >
                Discard changes
              </button>
            </>
          )}
        </div>
      )}
      <div className="ms-desk">
        <Player reel={reel} universe={world.id} types={types} transport={transport} />
        <aside className="ms-room" key={room}>
          <h2>{rooms[room]}</h2>
          <fieldset disabled={busy}>
            {room === "forge" && <Forge d={d} />}
            {room === "style" && <Style d={d} />}
            {room === "identity" && <Identity d={d} />}
            {room === "living" && <Living d={d} />}
            {room === "motion" && <Motion key={JSON.stringify(draft)} d={d} />}
            {room === "perform" && <Perform d={d} />}
            {room === "impact" && <Impact d={d} />}
            {room === "view" && <Viewfinder d={d} />}
            {room === "effects" && <Effects d={d} />}
            {room === "sound" && <Sound d={d} />}
            {room === "check" && <Guardian d={d} />}
            {room === "screen" && <Screening d={d} />}
            {room === "history" && <History d={d} note={note} annotate={annotate} />}
          </fieldset>
        </aside>
      </div>
      <Timeline
        reel={reel}
        change={change}
        edit={edit && !busy}
        transport={transport}
        selected={clip}
        select={select}
      />
      <Inspector d={d} />
    </div>
  );
}
