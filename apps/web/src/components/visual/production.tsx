"use client";
import Link from "next/link";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { Undo2, Redo2, Save, Clapperboard } from "lucide-react";
import { architectFetch } from "../architect/architect-client";
import {
  rooms,
  replace,
  saveBlob,
  type Desk,
  type Board,
  type Room,
  type World,
  type Schema,
  type Studio,
  type Asset,
  type Panel,
  type Page,
} from "./board";
import { StoryBoard, FrameGenerator, Assistant, Guardian } from "./storyboard";
import { ArtLab, Locks, Vault, History } from "./library";
import { Composer } from "./composer";
import { Publish } from "./publish";
import "./visual.css";

export function Production({
  world,
  initial,
  images,
  upload,
  script,
}: {
  world: World;
  initial: Studio;
  images: Asset[];
  upload: boolean;
  script: Schema["Section"][];
}) {
  const [studio, setStudio] = useState(initial),
    [assets, setAssets] = useState(images),
    [room, go] = useState<Room>("story");
  const [board, setBoard] = useState(initial.board as Board),
    [past, undo] = useState<Board[]>([]),
    [future, redo] = useState<Board[]>([]);
  const [shot, pick] = useState(""),
    [sheet, choose] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [note, annotate] = useState("");
  const guard = useRef(false),
    { project } = studio,
    path = `universes/${world.id}/visual/${project.id}`,
    dirty = board !== studio.board,
    edit = world.can.edit;
  const panel =
    (board.panels.find((x) => x.id === shot) as Panel | undefined) ??
    (board.panels[0] as Panel | undefined);
  const visible = board.pages.filter(
    (p) =>
      !["canvas", "strip"].includes(room) || p.vertical === (room === "strip"),
  ) as Page[];
  const page = visible.find((p) => p.id === sheet) ?? visible[0];
  const reconcile = useEffectEvent((latest: Studio, art: Asset[]) => {
    if (busy || guard.current || latest.project.version < project.version)
      return;
    setAssets(art);
    if (latest.project.version === project.version) {
      setStudio({ ...latest, board: studio.board });
    } else if (!dirty) {
      setStudio(latest);
      setBoard(latest.board as Board);
      undo([]);
      redo([]);
    } else
      fail(
        "A newer cut is available. Download your draft before discarding changes.",
      );
  });
  useEffect(() => {
    // Back navigation can reuse a cached server component from before the last save.
    const controller = new AbortController();
    const { signal } = controller;
    function sync() {
      void Promise.all([
        architectFetch<Studio>(path, { signal }),
        architectFetch<Asset[]>(`universes/${world.id}/assets`, { signal }),
      ])
        .then(([latest, art]) => {
          if (!signal.aborted) reconcile(latest, art);
        })
        .catch(() => {
          if (!signal.aborted)
            fail("Could not verify the latest saved cut. Reload to retry.");
        });
    }
    function restored(event: PageTransitionEvent) {
      if (event.persisted) sync();
    }
    sync();
    window.addEventListener("pageshow", restored);
    return () => {
      controller.abort();
      window.removeEventListener("pageshow", restored);
    };
  }, [path, world.id]);
  const running = studio.jobs.some((j) =>
    ["queued", "running"].includes(j.status),
  );
  useEffect(() => {
    if (!running || busy) return;
    let active = true;
    const timer = setInterval(() => {
      architectFetch<Studio>(path)
        .then((s) => {
          if (active) setStudio((prev) => ({ ...prev, jobs: s.jobs }));
        })
        .catch(() => {
          if (active) fail("Could not refresh generation status.");
        });
    }, 3500);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [path, running, busy]);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    function leave(e: MouseEvent) {
      if (
        e.target instanceof Element &&
        e.target.closest(
          'a[href], [aria-label="Switch studio"] [role="option"]',
        ) &&
        !e.ctrlKey &&
        !e.metaKey &&
        !confirm("Leave without saving this production draft?")
      ) {
        e.preventDefault();
        e.stopPropagation();
      }
    }
    const navigation = (window as Window & { navigation?: EventTarget })
      .navigation;
    let confirmed = false;
    const address = window.location.href;
    function traverse(e: Event) {
      const event = e as Event & {
        navigationType: string;
        destination: { sameDocument: boolean; url: string };
      };
      if (
        event.navigationType !== "traverse" ||
        !event.destination.sameDocument ||
        !event.cancelable ||
        event.destination.url === address
      )
        return;
      confirmed = confirm("Leave without saving this production draft?");
      if (!confirmed) event.preventDefault();
    }
    function fallback(e: PopStateEvent) {
      if (
        window.location.href !== address &&
        !confirmed &&
        !confirm("Leave without saving this production draft?")
      ) {
        e.stopImmediatePropagation();
        window.history.pushState(null, "", address);
      }
      confirmed = false;
    }
    navigation?.addEventListener("navigate", traverse);
    window.addEventListener("popstate", fallback, true);
    window.addEventListener("beforeunload", warn);
    document.addEventListener("click", leave, true);
    return () => {
      navigation?.removeEventListener("navigate", traverse);
      window.removeEventListener("popstate", fallback, true);
      window.removeEventListener("beforeunload", warn);
      document.removeEventListener("click", leave, true);
    };
  }, [dirty]);
  function change(delta: Partial<Board>) {
    if (!edit) return;
    undo((prev) => [...prev.slice(-59), board]);
    redo([]);
    setBoard({ ...board, ...delta });
    fail("");
  }
  function step(back: boolean) {
    if (busy || !edit) return;
    const stack = back ? past : future,
      target = stack.at(-1);
    if (!target) return;
    (back ? undo : redo)(stack.slice(0, -1));
    (back ? redo : undo)((s) => [...s, board]);
    setBoard(target);
    fail("");
  }
  async function action(fn: () => Promise<void>, refresh = false) {
    if (guard.current) return;
    guard.current = true;
    wait(true);
    fail("");
    try {
      await fn();
      if (refresh) {
        const fresh = await architectFetch<Studio>(path);
        if (fresh.project.version !== project.version)
          throw Error("Newer revision available. Reload before editing.");
        setStudio({ ...fresh, board: studio.board });
        setAssets(
          await architectFetch<Asset[]>(`universes/${world.id}/assets`),
        );
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      guard.current = false;
      wait(false);
    }
  }
  function post<T>(operation: string, data: object) {
    return architectFetch<T>(path + "/" + operation, {
      method: "POST",
      body: JSON.stringify({ version: project.version, ...data }),
    });
  }
  function save() {
    if (!dirty || !edit) return;
    void action(async () => {
      const saved = await post<Studio["project"]>("cuts", {
        board,
        note: note.trim() || `Edited ${rooms[room]}`,
      });
      const cut = {
        version: saved.version,
        note: note.trim() || `Edited ${rooms[room]}`,
        author_id: null,
        created_at: new Date().toISOString(),
      };
      setStudio((prev) => ({
        ...prev,
        project: saved,
        board,
        cuts: [cut, ...prev.cuts],
      }));
      annotate("");
    });
  }
  function review(
    actionName: Schema["VisualDecision"]["action"],
    target: string,
    text = "",
  ) {
    void action(async () => {
      await post("review", { action: actionName, target, note: text });
    }, true);
  }
  function uploadFile(file: File, apply?: (id: string) => void) {
    void action(async () => {
      if (file.size > 10 * 1024 * 1024)
        throw Error("Choose an image up to 10 MiB.");
      if (
        !["image/jpeg", "image/png", "image/webp", "image/gif"].includes(
          file.type,
        )
      )
        throw Error("Unsupported image format.");
      const decoded = await createImageBitmap(file);
      const pixels = decoded.width * decoded.height;
      decoded.close();
      if (pixels > 24000000) throw Error("Use an image under 24 megapixels.");
      const data = new FormData();
      data.set("file", file);
      data.set("kind", "reference_art");
      const asset = await architectFetch<Asset>(
        `universes/${world.id}/assets`,
        { method: "POST", body: data },
      );
      setAssets((prev) => [asset, ...prev]);
      apply?.(asset.id);
    });
  }
  const d: Desk = {
    world,
    edit,
    upload,
    studio,
    board,
    path,
    dirty,
    busy,
    script,
    assets: assets.filter((a) => a.content_type.startsWith("image/")),
    room,
    go,
    panel,
    pick,
    page,
    choose,
    change,
    alter: (patch) => {
      if (panel)
        change({
          panels: replace(board.panels as Panel[], { ...panel, ...patch }),
        });
    },
    action,
    review,
    uploadFile,
  };
  return (
    <div className="vp vp-production" data-room={room}>
      <header className="vp-header">
        <div>
          <Link href={`/universes/${world.id}/visual`}>
            ← {world.name} / Productions
          </Link>
          <h1>
            <Clapperboard size={22} /> {board.title || "Untitled"}
          </h1>
        </div>
        <div className="vp-tools">
          <small role="status">
            v{project.version} ·{" "}
            {busy
              ? "Working…"
              : !edit
                ? "Read only"
                : dirty
                  ? "Unsaved"
                  : "Saved"}
          </small>
          {edit && (
            <>
              <button
                title="Undo"
                aria-label="Undo"
                disabled={busy || !past.length}
                onClick={() => step(true)}
              >
                <Undo2 size={16} />
              </button>
              <button
                title="Redo"
                aria-label="Redo"
                disabled={busy || !future.length}
                onClick={() => step(false)}
              >
                <Redo2 size={16} />
              </button>
              <button
                className="vp-main"
                disabled={busy || !dirty}
                onClick={save}
              >
                <Save size={14} /> Save cut
              </button>
            </>
          )}
        </div>
      </header>
      <nav aria-label="Visual Production Studio">
        {(Object.keys(rooms) as Room[]).map((r, i) => (
          <button
            key={r}
            disabled={busy}
            aria-current={r === room ? "page" : undefined}
            onClick={(e) => {
              go(r);
              e.currentTarget.scrollIntoView?.({
                block: "nearest",
                inline: "nearest",
              });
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
                  saveBlob(
                    "production-draft.json",
                    new Blob([JSON.stringify(board)]),
                  )
                }
              >
                Download draft
              </button>
              <button
                disabled={busy}
                onClick={() => {
                  if (
                    confirm(
                      "Discard local edits and load the latest saved cut?",
                    )
                  ) {
                    void action(async () => {
                      const [latest, art] = await Promise.all([
                        architectFetch<Studio>(path),
                        architectFetch<Asset[]>(`universes/${world.id}/assets`),
                      ]);
                      setStudio(latest);
                      setBoard(latest.board as Board);
                      setAssets(art);
                      undo([]);
                      redo([]);
                      annotate("");
                    });
                  }
                }}
              >
                Discard local edits
              </button>
            </>
          )}
        </div>
      )}
      <div className="vp-title">
        <h2>{rooms[room]}</h2>
        <small>
          {board.format} · {board.panels.length} shots · {board.pages.length}{" "}
          sheets
        </small>
      </div>
      <fieldset disabled={busy} className="vp-work" key={room}>
        {room === "story" && <StoryBoard d={d} />}
        {room === "frame" && <FrameGenerator d={d} />}
        {room === "style" && <ArtLab d={d} />}
        {room === "lock" && <Locks d={d} />}
        {room === "vault" && <Vault d={d} />}
        {room === "history" && (
          <History d={d} note={note} annotate={annotate} />
        )}
        {room === "check" && <Guardian d={d} />}
        {(room === "adapt" || room === "ask") && <Assistant d={d} />}
        {["canvas", "strip", "letter"].includes(room) && <Composer d={d} />}
        {room === "publish" && <Publish d={d} />}
      </fieldset>
    </div>
  );
}
