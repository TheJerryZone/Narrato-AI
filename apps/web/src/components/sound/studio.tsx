"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { Redo2, Repeat, Save, Undo2 } from "lucide-react";
import { architectFetch } from "../architect/architect-client";
import { Range, Seconds } from "../motion/desk";
import { Player, Transport } from "../motion/player";
import { editClip, findClip, trim, type Asset, type Clip, type Reel, type Schema, type World } from "../motion/reel";
import { Timeline } from "../motion/timeline";
import { useUnsavedGuard } from "../use-unsaved-guard";
import { saveBlob } from "../visual/board";
import { rooms, send, type Desk, type Room } from "./desk";
import { Dialogue } from "./dialogue";
import { kinds, loop, toReel, working, type Effect, type Studio } from "./mix";
import { Animation, Library, Output, Voices } from "./rooms";
import "../visual/visual.css";
import "../motion/motion.css";
import "./sound.css";

export function SoundStudio({
  world,
  initial,
  files,
  effects: known,
  reels,
  script,
  upload,
}: {
  world: World;
  initial: Studio;
  files: Asset[];
  effects: Effect[];
  reels: Schema["ReelCard"][];
  script: Schema["Section"][];
  upload: boolean;
}) {
  const router = useRouter();
  const [studio, setStudio] = useState(initial);
  const [assets, setAssets] = useState(files);
  const [effects, setEffects] = useState(known);
  const [reel, setReel] = useState(() => toReel(initial.mix));
  const [clean, settle] = useState(reel);
  const [past, undo] = useState<Reel[]>([]);
  const [future, redo] = useState<Reel[]>([]);
  const [room, go] = useState<Room>("dialogue");
  const [clip, select] = useState<string | null>(null);
  const [drafts, draft] = useState<string[]>([]);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const [transport] = useState(() => new Transport());
  const guard = useRef(false);
  const { project } = studio;
  const root = `universes/${world.id}`,
    path = `${root}/sound/${project.id}`;
  const dirty = reel !== clean,
    edit = world.can.edit;
  const types = useMemo(() => new Map(assets.map((a) => [a.id, a.content_type])), [assets]);
  useUnsavedGuard(dirty || !!drafts.length, "Leave without saving your sound changes?");

  const load = () =>
    Promise.all([
      architectFetch<Studio>(path),
      architectFetch<Asset[]>(`${root}/assets`),
      architectFetch<Effect[]>(`${root}/sound/effects`),
    ]);
  function reset(latest: Studio) {
    const next = toReel(latest.mix);
    setStudio(latest);
    setReel(next);
    settle(next);
    undo([]);
    redo([]);
  }
  function adopt([latest, art, kit]: Awaited<ReturnType<typeof load>>) {
    if (latest.project.version < project.version) return;
    setAssets(art);
    setEffects(kit);
    if (latest.project.version === project.version) setStudio(latest);
    else if (!dirty) reset(latest);
    else {
      // Keep the old version so saving reports the conflict.
      setStudio({ ...latest, project, mix: studio.mix, cuts: studio.cuts });
      fail("Someone saved a newer timeline. Download your draft before discarding changes.");
    }
  }
  const refresh = useEffectEvent(async () => {
    const latest = await load();
    if (!guard.current) adopt(latest);
  });
  useEffect(() => {
    // Back navigation can reuse a page cached before the last save.
    const sync = () => void refresh().catch(() => fail("Could not check for newer changes."));
    const restored = (e: PageTransitionEvent) => {
      if (e.persisted) sync();
    };
    sync();
    window.addEventListener("pageshow", restored);
    return () => window.removeEventListener("pageshow", restored);
  }, [path]);
  const waiting =
    studio.lines.some((l) => l.recordings.some(working)) || studio.previews.some(working);
  useEffect(() => {
    if (!waiting || busy) return;
    const timer = setInterval(() => void refresh().catch(() => {}), 2500);
    return () => clearInterval(timer);
  }, [waiting, busy]);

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
    if (guard.current) return false;
    guard.current = true;
    wait(true);
    fail("");
    try {
      await fn();
      if (again) adopt(await load());
      return true;
    } catch (e) {
      fail((e as Error).message);
      return false;
    } finally {
      guard.current = false;
      wait(false);
    }
  }
  const touched = useCallback(
    (id: string, on: boolean) =>
      draft((prev) =>
        prev.includes(id) === on ? prev : on ? [...prev, id] : prev.filter((x) => x !== id),
      ),
    [],
  );
  const save = () =>
    void action(async () => {
      const saved = await send<Studio["project"]>(`${path}/cuts`, {
        version: project.version,
        mix: { tracks: reel.tracks },
        note: `Edited in ${rooms[room]}`,
      });
      const latest = await architectFetch<Studio>(path);
      setStudio({ ...latest, project: { ...latest.project, version: saved.version } });
      settle(reel);
    });
  const d: Desk = {
    world,
    edit,
    upload,
    dirty,
    drafts,
    studio,
    reel,
    assets,
    effects,
    reels,
    script,
    root,
    path,
    transport,
    go,
    select,
    change,
    action,
    touched,
  };
  const hit = findClip(reel, clip);
  const set = (delta: Partial<Clip>) => clip && change(editClip(reel, clip, delta));
  return (
    <div className="vp ms ss vp-production" aria-busy={busy}>
      <Link href={`/universes/${world.id}/sound`}>← Sound Studio</Link>
      <header className="vp-header">
        <div>
          <small>
            Sound production · v{project.version}
            {dirty && " · unsaved"}
          </small>
          <h1>{project.title}</h1>
        </div>
        <div className="vp-tools">
          {edit && (
            <>
              <button aria-label="Undo" disabled={busy || !past.length} onClick={() => step(true)}>
                <Undo2 size={16} />
              </button>
              <button aria-label="Redo" disabled={busy || !future.length} onClick={() => step(false)}>
                <Redo2 size={16} />
              </button>
              <button className="vp-main" disabled={busy || !dirty} onClick={save}>
                <Save size={14} /> Save timeline
              </button>
            </>
          )}
          {world.can.approve && (
            <button
              disabled={busy || dirty || !!drafts.length}
              onClick={() => {
                if (confirm("Archive this sound project? You can reopen it later."))
                  void action(async () => {
                    await send(`${path}/review`, { action: "archive" });
                    router.push(`/universes/${world.id}/sound`);
                  });
              }}
            >
              Archive
            </button>
          )}
        </div>
      </header>
      <nav aria-label="Sound Studio rooms">
        {(Object.keys(rooms) as Room[]).map((r, i) => (
          <button
            key={r}
            aria-current={r === room ? "page" : undefined}
            onClick={() => {
              if (!drafts.length || confirm("Leave this room and lose unsaved line edits?")) go(r);
            }}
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
                  saveBlob("sound-draft.json", new Blob([JSON.stringify(reel.tracks)]))
                }
              >
                Download draft
              </button>
              <button
                disabled={busy}
                onClick={() => {
                  if (confirm("Discard your changes and load the latest saved version?"))
                    void action(async () => reset(await architectFetch<Studio>(path)));
                }}
              >
                Discard changes
              </button>
            </>
          )}
        </div>
      )}
      <section className="ss-room" key={room} aria-label={rooms[room]}>
        <h2>{rooms[room]}</h2>
        <fieldset disabled={busy}>
          {room === "dialogue" && <Dialogue d={d} />}
          {room === "voices" && <Voices d={d} />}
          {room === "effects" && <Library d={d} kind="sound" />}
          {room === "music" && <Library d={d} kind="music" />}
          {room === "animation" && <Animation d={d} />}
          {room === "output" && <Output d={d} />}
        </fieldset>
      </section>
      <Player reel={reel} universe={world.id} types={types} transport={transport} audioOnly />
      <Timeline
        reel={reel}
        change={change}
        edit={edit && !busy}
        transport={transport}
        selected={clip}
        select={select}
        kinds={kinds}
        name="Audio timeline"
      />
      {hit && (
        <fieldset
          className="ms-inspect"
          disabled={!edit || busy || hit.track.locked}
          aria-label="Clip settings"
        >
          <small className="wide">{hit.clip.title}</small>
          <Seconds
            label="Start"
            value={hit.clip.start}
            max={600000 - hit.clip.length}
            set={(start) => set({ start })}
          />
          <Seconds
            label="Length"
            value={hit.clip.length}
            min={40}
            set={(n) => set(trim(hit.clip, "end", hit.clip.start + n, true))}
          />
          <Seconds
            label="Start inside file"
            value={hit.clip.offset}
            max={3600000}
            set={(offset) => set({ offset })}
          />
          <Seconds
            label="Fade in"
            value={hit.clip.fade_in}
            max={Math.min(10000, hit.clip.length - hit.clip.fade_out)}
            set={(fade_in) => set({ fade_in })}
          />
          <Seconds
            label="Fade out"
            value={hit.clip.fade_out}
            max={Math.min(10000, hit.clip.length - hit.clip.fade_in)}
            set={(fade_out) => set({ fade_out })}
          />
          <Range label="Volume" value={hit.clip.volume} set={(volume) => set({ volume })} />
          {hit.track.kind !== "dialogue" && (
            <div className="vp-tools">
              <button onClick={() => change(loop(reel, hit.clip.id))}>
                <Repeat size={14} /> Loop to end of scene
              </button>
            </div>
          )}
        </fieldset>
      )}
    </div>
  );
}
