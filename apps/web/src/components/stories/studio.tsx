"use client";
import { createPortal } from "react-dom";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Maximize2,
  Minimize2,
  Redo2,
  Undo2,
  Save,
} from "lucide-react";
import { architectFetch } from "../architect/architect-client";
import {
  type Schema,
  type World,
  type Write,
  type Command,
  type Kind,
  type Item,
  type Book,
  section,
  ordered,
  reorder,
  download,
} from "./book";
import { Brief, Details } from "./fields";
import { Companion, Review } from "./review";
import {
  Alternatives,
  History,
  Preview,
  Chronicle,
  Intersections,
} from "./reference";
import "./studio.css";

const rooms = {
  chapter: "Writer’s Room",
  brief: "Story Forge",
  beat: "Narrative Blueprint",
  plot: "Plot Architect",
  dialogue: "Conversation Room",
  timeline: "Narrative Chronicle",
  brain: "Story Brain",
  guardian: "Narrative Guardian",
  branches: "Possibility Engine",
  ending: "Final Act",
  history: "Manuscript History",
  review: "Review",
  export: "Preview & export",
};
export type Room = keyof typeof rooms;
const primary: Partial<Record<Room, Kind>> = {
  brief: "brief",
  beat: "beat",
  chapter: "chapter",
  plot: "plot",
  timeline: "timeline",
  ending: "ending",
  dialogue: "scene",
};
const title = {
  brief: "Story",
  chapter: "Chapter",
  scene: "Scene",
  plot: "Plot",
  beat: "Beat",
  timeline: "Timeline",
  ending: "Ending",
};
export type Desk = {
  book: Book;
  world: World;
  item: Item;
  room: Room;
  base: string;
  busy: boolean;
  edit: boolean;
  approve: boolean;
  review: boolean;
  run: (c: Command, select?: string) => Promise<void>;
  open: (i: Item) => void;
  pick: (id: string) => void;
  switchBranch: (id: string) => Promise<void>;
  write: (payload: Write) => Promise<void>;
  answer: Schema["Answer"] | null;
};

export function Studio({
  world,
  initial,
  storyId,
}: {
  world: World;
  initial: Schema["Studio"];
  storyId: string;
}) {
  const base = `universes/${world.id}/stories/${storyId}`;
  const [book, setBook] = useState(initial as Book),
    [room, setRoom] = useState<Room>("chapter");
  const [chosen, choose] = useState(
    book.items.find((i) => ["chapter", "scene"].includes(i.kind))?.id ||
      book.items[0].id,
  );
  const [draft, setDraft] = useState<Item | null>(null),
    [past, setPast] = useState<Item[]>([]),
    [future, setFuture] = useState<Item[]>([]);
  const [error, fail] = useState(""),
    [busy, setBusy] = useState(false),
    [saving, setSaving] = useState(false),
    [focus, setFocus] = useState(false);
  const [answer, setAnswer] = useState<Schema["Answer"] | null>(null),
    [selection, select] = useState({ selection: "", start: 0 });
  const lock = useRef(false);
  const branch = book.branches.find((b) => b.id === book.branch_id)!;
  const edit = world.can.edit && !branch.abandoned,
    approve = world.can.approve && !branch.abandoned,
    review = (world.can.review || edit) && !branch.abandoned;
  const saved = book.items.find((i) => i.id === chosen) || book.items[0];
  const item = draft || saved;
  const kind = primary[room];
  const visible = ordered(book.items).filter(
    (i) => i.kind === kind || (room === "chapter" && i.kind === "scene"),
  );
  const active = visible.some((i) => i.id === item.id);
  const pending = book.notes.filter((n) => n.status === "pending");
  const disabled = busy || saving || !!draft;
  const target = {
    branch_id: book.branch_id,
    expected_version: book.head.version,
  };
  function reset(id: string) {
    choose(id);
    setDraft(null);
    setPast([]);
    setFuture([]);
    select({ selection: "", start: 0 });
    setAnswer(null);
    fail("");
  }
  function navigate(next: Room, i?: Item) {
    if (disabled) return;
    setRoom(next);
    reset(
      i?.id ||
        book.items.find(
          (j) =>
            j.kind === primary[next] ||
            (next === "chapter" && j.kind === "scene"),
        )?.id ||
        item.id,
    );
  }
  function open(i: Item) {
    navigate(i.kind === "scene" ? "chapter" : i.kind, i);
  }
  function update(next: Item) {
    setPast((p) => [...p.slice(-49), item]);
    setFuture([]);
    setDraft(next);
    select({ selection: "", start: 0 });
    fail("");
  }
  const save = useCallback(async () => {
    if (!draft || lock.current) return;
    lock.current = true;
    setSaving(true);
    fail("");
    try {
      const stamp = await architectFetch<Schema["Stamp"]>(base + "/changes", {
        method: "POST",
        body: JSON.stringify({
          action: "save",
          item: draft,
          branch_id: book.branch_id,
          expected_version: book.head.version,
        }),
      });
      const head = stamp.revision;
      if (!head)
        throw Error("The save was not confirmed. Reload before continuing.");
      setBook({
        ...book,
        head,
        history: [head, ...book.history],
        branches: book.branches.map((b) =>
          b.id === stamp.branch_id ? { ...b, version: stamp.version } : b,
        ),
        items: book.items.map((i) =>
          i.id === draft.id ? { ...draft, title: draft.title.trim() } : i,
        ),
      });
      setDraft((d) => (d === draft ? null : d));
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock.current = false;
      setSaving(false);
    }
  }, [base, draft, book]);
  useEffect(() => {
    if (!draft || saving || error) return;
    const timer = setTimeout(() => void save(), 1300);
    return () => clearTimeout(timer);
  }, [draft, saving, error, save]);
  useEffect(() => {
    if (!draft) return;
    function warn(e: BeforeUnloadEvent) {
      e.preventDefault();
      e.returnValue = true;
    }
    function guard(e: MouseEvent) {
      if (!(e.target instanceof Element) || e.button !== 0) return;
      const link = e.target.closest("a[href]");
      if (
        link &&
        (e.metaKey ||
          e.ctrlKey ||
          e.shiftKey ||
          link.hasAttribute("download") ||
          link.getAttribute("target") === "_blank")
      )
        return;
      if (
        !link &&
        !e.target.closest('[aria-label="Switch studio"] [role="option"]')
      )
        return;
      if (!window.confirm("Leave and discard unsaved manuscript changes?")) {
        e.preventDefault();
        e.stopPropagation();
      }
    }
    document.addEventListener("click", guard, true);
    window.addEventListener("beforeunload", warn);
    return () => {
      document.removeEventListener("click", guard, true);
      window.removeEventListener("beforeunload", warn);
    };
  }, [draft]);
  async function transact(fn: () => Promise<void>) {
    if (busy || saving || draft) return;
    setBusy(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function load(id: string, next?: string) {
    const fresh = await architectFetch<Book>(`${base}?branch_id=${id}`);
    setBook(fresh);
    reset(
      fresh.items.find((i) => i.id === (next || chosen))?.id ||
        fresh.items[0].id,
    );
  }
  function switchBranch(id: string) {
    return transact(() => load(id));
  }
  function run(c: Command, next?: string) {
    return transact(async () => {
      const stamp = await architectFetch<Schema["Stamp"]>(base + "/changes", {
        method: "POST",
        body: JSON.stringify({ ...c, ...target }),
      });
      await load(stamp.branch_id, next);
    });
  }
  function write(payload: Write) {
    return transact(async () => {
      const reply = await architectFetch<Schema["Answer"]>(base + "/writing", {
        method: "POST",
        body: JSON.stringify({ ...payload, ...target, item_id: item.id }),
      });
      await load(book.branch_id);
      setAnswer(reply);
    });
  }
  const desk: Desk = {
    book,
    world,
    item,
    base,
    room,
    busy: disabled,
    edit,
    approve,
    review,
    run,
    open,
    pick: reset,
    switchBranch,
    write,
    answer,
  };
  function add(k: Kind) {
    const next = section(
      k,
      `${title[k]} ${book.items.filter((i) => i.kind === k).length + 1}`,
    );
    if (k === "scene")
      next.parent_id =
        item.kind === "chapter"
          ? item.id
          : item.kind === "scene"
            ? item.parent_id
            : null;
    void run(
      { action: "save", item: next, note: `Added ${next.title}` },
      next.id,
    );
  }
  function move(i: Item, dir: number) {
    const order = reorder(book.items, i, dir);
    if (order) void run({ action: "order", order, note: `Moved ${i.title}` });
  }
  const proposals = pending.filter((n) => n.item_id === item.id);
  const studio = (
    <div
      className={`ns ${focus ? "ns-focus" : "page-shell"}`}
      data-room={room}
    >
      {!focus && (
        <>
          <header className="ns-bar">
            <Link href={`/${base.split("/").slice(0, 3).join("/")}`}>
              ← {world.name} / Studio
            </Link>
            <small>
              {branch.name} ·{" "}
              {branch.abandoned
                ? "Abandoned"
                : branch.official
                  ? "Official storyline"
                  : "Alternative"}{" "}
              · v{book.head.version}
            </small>
            <button disabled={disabled} onClick={() => navigate("review")}>
              Review · {pending.length}
            </button>
          </header>
          <h2>{book.items[0].title}</h2>
          <nav aria-label="Narrative Studio">
            {(Object.keys(rooms) as Room[]).map((r) => (
              <button
                key={r}
                disabled={disabled}
                aria-current={room === r ? "page" : undefined}
                onClick={() => navigate(r)}
              >
                {rooms[r]}
              </button>
            ))}
          </nav>
        </>
      )}
      {error && (
        <p role="alert">
          {error}{" "}
          {draft && (
            <>
              <button
                onClick={() =>
                  download("unsaved-section.json", JSON.stringify(draft))
                }
              >
                Download unsaved draft
              </button>
              <button disabled={saving} onClick={() => reset(chosen)}>
                Discard unsaved changes
              </button>
            </>
          )}
        </p>
      )}
      <div className="ns-bar">
        {!focus && <h1>{rooms[room]}</h1>}
        <span role="status">
          {busy
            ? "Working…"
            : saving
              ? "Saving…"
              : draft
                ? "Unsaved changes"
                : edit
                  ? "Saved"
                  : "Read only"}
        </span>
      </div>
      <div key={room} className="ns-enter">
        {kind && (
          <div className={room !== "brief" && !focus ? "ns-desk" : ""}>
            {!focus && room !== "brief" && (
              <aside>
                {edit && (
                  <div className="ns-bar">
                    <button disabled={disabled} onClick={() => add(kind)}>
                      + {title[kind]}
                    </button>
                    {room === "chapter" && (
                      <button
                        className="gold"
                        disabled={disabled}
                        onClick={() => add("scene")}
                      >
                        + Scene
                      </button>
                    )}
                  </div>
                )}
                {visible.map((i) => (
                  <div
                    key={i.id}
                    className="ns-index"
                    style={{ paddingLeft: i.parent_id ? "14px" : 0 }}
                  >
                    <button
                      disabled={disabled}
                      aria-pressed={i.id === item.id}
                      onClick={() => reset(i.id)}
                    >
                      <small>{i.style || i.kind}</small>
                      {i.title}
                    </button>
                    {edit &&
                      room !== "dialogue" &&
                      [-1, 1].map((dir) => (
                        <button
                          key={dir}
                          disabled={disabled || !reorder(book.items, i, dir)}
                          aria-label={`Move ${i.title} ${dir === 1 ? "down" : "up"}`}
                          onClick={() => move(i, dir)}
                        >
                          {dir === 1 ? (
                            <ArrowDown size={14} />
                          ) : (
                            <ArrowUp size={14} />
                          )}
                        </button>
                      ))}
                  </div>
                ))}
                {room === "beat" && (
                  <p>
                    {book.items[0].settings?.structure} · Change structure in
                    Story Forge.
                  </p>
                )}
              </aside>
            )}
            <article>
              {active ? (
                <>
                  <div className="ns-bar ns-tools">
                    {edit && (
                      <>
                        <button
                          disabled={!past.length || busy}
                          onClick={() => {
                            setFuture([item, ...future]);
                            setDraft(past[past.length - 1]);
                            setPast(past.slice(0, -1));
                            fail("");
                          }}
                        >
                          <Undo2 size={15} /> Undo
                        </button>
                        <button
                          disabled={!future.length || busy}
                          onClick={() => {
                            setPast([...past, item]);
                            setDraft(future[0]);
                            setFuture(future.slice(1));
                            fail("");
                          }}
                        >
                          <Redo2 size={15} /> Redo
                        </button>
                        <button
                          className="gold"
                          disabled={!draft || busy || saving}
                          onClick={() => void save()}
                        >
                          <Save size={14} /> Save
                        </button>
                      </>
                    )}
                    {room === "chapter" && (
                      <button onClick={() => setFocus(!focus)}>
                        {focus ? (
                          <Minimize2 size={14} />
                        ) : (
                          <Maximize2 size={14} />
                        )}{" "}
                        {focus ? "Exit focus" : "Focus"}
                      </button>
                    )}
                    {!focus && edit && item.kind !== "brief" && (
                      <button
                        disabled={disabled}
                        onClick={() => {
                          if (
                            confirm(
                              `Remove ${item.title}? You can restore it from history.`,
                            )
                          )
                            void run({ action: "remove", item_id: item.id });
                        }}
                      >
                        Remove
                      </button>
                    )}
                  </div>
                  <fieldset disabled={!edit || busy}>
                    {room === "brief" ? (
                      <Brief
                        item={item}
                        items={book.items}
                        world={world}
                        update={update}
                      />
                    ) : (
                      <>
                        <input
                          className="ns-title"
                          aria-label="Title"
                          value={item.title}
                          onChange={(e) =>
                            update({ ...item, title: e.target.value })
                          }
                        />
                        {room === "dialogue" ? (
                          <>
                            <small>
                              {world.entities
                                .filter((x) => item.characters?.includes(x.id))
                                .map((x) => x.name)
                                .join(" / ") || "Add speakers in Scene details"}
                            </small>
                            <textarea
                              className="ns-paper"
                              aria-label="Dialogue"
                              value={item.dialogue}
                              onChange={(e) =>
                                update({ ...item, dialogue: e.target.value })
                              }
                            />
                          </>
                        ) : (
                          <textarea
                            className="ns-paper"
                            aria-label="Manuscript"
                            placeholder="Begin here…"
                            value={item.body}
                            onSelect={(e) => {
                              const t = e.currentTarget;
                              select({
                                selection: t.value.slice(
                                  t.selectionStart,
                                  t.selectionEnd,
                                ),
                                start: Array.from(
                                  t.value.slice(0, t.selectionStart),
                                ).length,
                              });
                            }}
                            onChange={(e) =>
                              update({ ...item, body: e.target.value })
                            }
                          />
                        )}
                        {!focus && (
                          <details
                            open={room !== "chapter" && room !== "dialogue"}
                          >
                            <summary>
                              {title[item.kind]} details & connections
                            </summary>
                            <Details
                              item={item}
                              items={book.items}
                              world={world}
                              update={update}
                            />
                          </details>
                        )}
                      </>
                    )}
                  </fieldset>
                </>
              ) : (
                <p>
                  {visible.length
                    ? "Choose a section to begin."
                    : `No ${title[kind].toLowerCase()}s yet.`}
                </p>
              )}
              {!focus && (
                <>
                  {(active || room === "beat") && (
                    <Companion desk={desk} selection={selection} />
                  )}
                  {proposals.length > 0 && (
                    <Review desk={desk} notes={proposals} />
                  )}
                </>
              )}
            </article>
          </div>
        )}
        {room === "timeline" && <Chronicle desk={desk} />}
        {room === "plot" && <Intersections desk={desk} />}
        {room === "ending" && <Alternatives desk={desk} endings />}
        {room === "branches" && <Alternatives desk={desk} />}
        {room === "history" && <History desk={desk} />}
        {room === "export" && <Preview desk={desk} />}
        {["brain", "guardian", "review"].includes(room) && (
          <div className="ns-narrow">
            <label>
              Focus
              <select
                disabled={disabled}
                value={item.id}
                onChange={(e) => reset(e.target.value)}
              >
                {book.items.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.kind} · {i.title}
                  </option>
                ))}
              </select>
            </label>
            {room !== "review" && <Companion desk={desk} />}
            {room !== "brain" && (
              <Review
                key={`${book.branch_id}:${book.head.id}:${item.id}`}
                desk={desk}
                notes={book.notes.filter((n) =>
                  room === "guardian"
                    ? n.type === "finding"
                    : n.type !== "finding",
                )}
                discussion={room === "review"}
              />
            )}
          </div>
        )}
      </div>
    </div>
  );
  return focus ? createPortal(studio, document.body) : studio;
}
