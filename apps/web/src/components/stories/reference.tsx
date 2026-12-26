import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { type Desk } from "./studio";
import { Comparison, Companion, Review } from "./review";
import {
  section,
  type Book,
  type Item,
  type Schema,
  manuscript,
  download,
  ordered,
} from "./book";
import { Field } from "./fields";

export function Intersections({ desk: d }: { desk: Desk }) {
  const plots = d.book.items.filter((i) => i.kind === "plot");
  return (
    <div className="ns-section">
      <small>Thread intersections</small>
      {plots.map((p, n) => {
        const ids = [
          ...(p.characters || []),
          ...(p.locations || []),
          ...(p.events || []),
        ];
        const matches = plots
          .filter((q) => q !== p)
          .map((q) => ({
            q,
            shared: [
              ...d.world.entities
                .filter(
                  (e) =>
                    ids.includes(e.id) &&
                    [
                      ...(q.characters || []),
                      ...(q.locations || []),
                      ...(q.events || []),
                    ].includes(e.id),
                )
                .map((e) => e.name),
              ...(q.parent_id === p.id || p.parent_id === q.id
                ? ["subplot"]
                : []),
              ...(q.links?.includes(p.id) || p.links?.includes(q.id)
                ? ["linked"]
                : []),
            ],
          }))
          .filter((m) => m.shared.length);
        return (
          <div className="ns-row" key={p.id}>
            <small>{n + 1}</small>
            <button onClick={() => d.open(p)}>{p.title}</button>
            <div>
              {matches.length
                ? matches.map(({ q, shared }) => (
                    <button key={q.id} onClick={() => d.open(q)}>
                      ↳ {q.title} · {shared.join(", ")}
                    </button>
                  ))
                : "No intersection"}
            </div>
          </div>
        );
      })}
    </div>
  );
}
export function Chronicle({ desk: d }: { desk: Desk }) {
  const [memories, show] = useState<Schema["MemoryRead"][]>([]),
    [error, setError] = useState("");
  const [line, setLine] = useState("*");
  const { world, book } = d;
  const entries = [
    ...book.items
      .filter(
        (i) =>
          i.kind === "scene" &&
          (line === "*" || line === (i.timeline_id || "")),
      )
      .map((i) => ({
        id: i.id,
        title: i.title,
        body: [
          i.style,
          i.time,
          i.perspective,
          book.items.find((t) => t.id === i.timeline_id)?.title,
          ...world.entities
            .filter((e) => i.events?.includes(e.id))
            .map((e) => e.name),
        ]
          .filter(Boolean)
          .join(" · "),
        moment: i.moment,
        scene: i,
      })),
    ...world.entities
      .filter((e) => e.entity_type === "historical_event")
      .map((e) => ({
        id: e.id,
        title: e.name,
        body: "Universe · " + (e.display_date || ""),
        moment: e.sort_key,
        scene: null,
      })),
    ...memories.map((m) => ({
      id: m.id,
      title: m.title,
      body: `Memory · ${m.truth_status} · ${m.content}`,
      moment: m.sort_key,
      scene: null,
    })),
  ].sort((a, b) => (a.moment ?? Infinity) - (b.moment ?? Infinity));
  return (
    <section className="ns-section">
      <small>Story time · {world.calendar}</small>
      <div className="ns-fields">
        <label>
          Track
          <select value={line} onChange={(e) => setLine(e.target.value)}>
            <option value="*">All timelines</option>
            <option value="">Main chronology</option>
            {book.items
              .filter((i) => i.kind === "timeline")
              .map((i) => (
                <option key={i.id} value={i.id}>
                  {i.title}
                </option>
              ))}
          </select>
        </label>
        <label>
          Memory overlay
          <select
            onChange={async (e) => {
              show([]);
              setError("");
              const id = e.target.value;
              if (!id) return;
              try {
                const p = await architectFetch<Schema["CharacterDossier"]>(
                  `universes/${world.id}/characters/${id}`,
                );
                show(p.memories);
              } catch (e) {
                setError((e as Error).message);
              }
            }}
          >
            <option value="">No memories</option>
            {world.entities
              .filter((e) => e.entity_type === "character")
              .map((e) => (
                <option value={e.id} key={e.id}>
                  {e.name}
                </option>
              ))}
          </select>
        </label>
      </div>
      {error && <p role="alert">{error}</p>}
      {entries.map((e) => (
        <div className="ns-row" key={e.id}>
          <small>{e.moment ?? "Undated"}</small>
          {e.scene ? (
            <button onClick={() => d.open(e.scene!)}>{e.title}</button>
          ) : (
            <h3>{e.title}</h3>
          )}
          <p>{e.body}</p>
        </div>
      ))}
    </section>
  );
}
function Choose({ desk: d }: { desk: Desk }) {
  return (
    <label>
      Section
      <select
        value={d.item.id}
        disabled={d.busy}
        onChange={(e) => d.pick(e.target.value)}
      >
        {ordered(d.book.items).map((i) => (
          <option key={i.id} value={i.id}>
            {i.title}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Alternatives({
  desk: d,
  endings = false,
}: {
  desk: Desk;
  endings?: boolean;
}) {
  const [other, set] = useState<Book | null>(null),
    [name, rename] = useState(""),
    [error, fail] = useState("");
  const { book } = d;
  const branch = book.branches.find((i) => i.id === book.branch_id)!;
  if (endings)
    return (
      <section className="ns-section">
        <small>Closing images · compare endings</small>
        <div className="ns-pair">
          {book.items
            .filter((i) => i.kind === "ending")
            .map((i) => (
              <article key={i.id}>
                <small>{i.style}</small>
                <h2>{i.title}</h2>
                <p>{i.body}</p>
                {d.edit && (
                  <button
                    disabled={d.busy}
                    onClick={() =>
                      void d.run({
                        action: "save",
                        note: "Copied ending to manuscript",
                        item: {
                          ...section("scene", i.title),
                          body: i.body,
                          links: [i.id],
                          characters: i.characters,
                          events: i.events,
                          locations: i.locations,
                        },
                      })
                    }
                  >
                    Append as final scene
                  </button>
                )}
              </article>
            ))}
        </div>
      </section>
    );
  return (
    <div className="ns-narrow">
      <div className="ns-section">
        <small>Active branch · {branch.name}</small>
        <fieldset disabled={d.busy}>
          <div className="ns-bar">
            {book.branches.map((b) => (
              <button
                key={b.id}
                aria-pressed={branch.id === b.id}
                onClick={() => {
                  set(null);
                  void d.switchBranch(b.id);
                }}
              >
                {b.name}{" "}
                {b.official ? "· Official" : b.abandoned ? "· Abandoned" : ""}
              </button>
            ))}
          </div>
          {d.edit && (
            <>
              <Field
                label="New branch · what if…"
                value={name}
                onChange={rename}
              />
              <button
                className="gold"
                disabled={!name.trim()}
                onClick={() => {
                  set(null);
                  void d.run({ action: "fork", note: name });
                  rename("");
                }}
              >
                Create branch
              </button>
            </>
          )}
          {!branch.official && d.world.can.edit && (
            <button
              onClick={() =>
                void d.run({ action: branch.abandoned ? "reopen" : "abandon" })
              }
            >
              {branch.abandoned ? "Reopen" : "Abandon"}
            </button>
          )}
          {!branch.official && d.approve && (
            <button
              onClick={() => {
                if (
                  confirm(
                    "Make this the official storyline? The previous storyline will remain available.",
                  )
                )
                  void d.run({ action: "promote" });
              }}
            >
              Promote branch
            </button>
          )}
        </fieldset>
      </div>
      <Choose desk={d} />
      {!branch.official && (
        <>
          <Companion desk={d} />
          <Review
            desk={d}
            notes={book.notes.filter((n) => n.status === "pending")}
          />
        </>
      )}
      <div className="ns-section">
        <label>
          Compare with
          <select
            value={other?.branch_id || ""}
            onChange={async (e) => {
              const id = e.target.value;
              set(null);
              fail("");
              if (id)
                try {
                  set(await architectFetch<Book>(`${d.base}?branch_id=${id}`));
                } catch (e) {
                  fail((e as Error).message);
                }
            }}
          >
            <option value="">Choose a branch</option>
            {book.branches
              .filter((b) => b.id !== branch.id)
              .map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
          </select>
        </label>
        {error && <p role="alert">{error}</p>}
        {other && (
          <>
            <small>
              {branch.name} /{" "}
              {other.branches.find((b) => b.id === other.branch_id)?.name} ·
              revision {other.head.version}
            </small>
            {other.items.map((i) => {
              const local = book.items.find((j) => j.id === i.id);
              return (
                <details key={i.id}>
                  <summary>
                    {i.title}{" "}
                    {JSON.stringify(local) !== JSON.stringify(i)
                      ? "· Changed"
                      : ""}
                  </summary>
                  <Comparison a={local} b={i} />
                  {d.edit && (
                    <button
                      disabled={d.busy}
                      onClick={() =>
                        void d.run({
                          action: "merge",
                          source_id: other.head.id,
                          item_id: i.id,
                        })
                      }
                    >
                      Merge this section into {branch.name}
                    </button>
                  )}
                </details>
              );
            })}
            {book.items
              .filter((i) => !other.items.some((j) => j.id === i.id))
              .map((i) => (
                <p key={i.id}>Only here · {i.title}</p>
              ))}
          </>
        )}
      </div>
    </div>
  );
}
export function History({ desk: d }: { desk: Desk }) {
  const [note, set] = useState(""),
    [snapshot, select] = useState<{ id: string; items: Item[] } | null>(null),
    [error, fail] = useState(""),
    [filter, show] = useState("");
  const { book, base } = d;
  async function read(id: string) {
    return (await architectFetch<{ items: Item[] }>(`${base}/versions/${id}`))
      .items;
  }
  return (
    <section className="ns-narrow">
      {d.edit && (
        <>
          <Field label="Checkpoint note" value={note} onChange={set} />
          <button
            disabled={d.busy || !note.trim()}
            onClick={() => {
              void d.run({ action: "checkpoint", note });
              set("");
            }}
          >
            Save checkpoint
          </button>
        </>
      )}
      <button
        onClick={() =>
          download(
            "revision-history.json",
            JSON.stringify(
              { history: book.history, notes: book.notes },
              null,
              2,
            ),
          )
        }
      >
        Download revision log
      </button>
      <label>
        Revision filter
        <select value={filter} onChange={(e) => show(e.target.value)}>
          <option value="">All changes</option>
          {book.items.map((i) => (
            <option key={i.id} value={i.id}>
              {i.title}
            </option>
          ))}
        </select>
      </label>
      {error && <p role="alert">{error}</p>}
      {book.history
        .filter((v) => !filter || v.changed.includes(filter))
        .map((v) => (
          <article key={v.id} className="ns-note">
            <small>
              v{v.version} · {v.author} ·{" "}
              {v.created_at.slice(0, 16).replace("T", " ")} UTC
            </small>
            <p>{v.note}</p>
            <button
              onClick={async () => {
                if (snapshot?.id === v.id) return select(null);
                try {
                  select({ id: v.id, items: await read(v.id) });
                } catch (e) {
                  fail((e as Error).message);
                }
              }}
            >
              {snapshot?.id === v.id ? "Close" : "Compare with current"}
            </button>
            {snapshot?.id === v.id && (
              <>
                <button
                  onClick={() =>
                    download(
                      `v${v.version}.json`,
                      JSON.stringify({ items: snapshot.items }),
                    )
                  }
                >
                  Download revision
                </button>
                {d.edit && (
                  <button
                    disabled={d.busy}
                    onClick={() => {
                      if (confirm("Restore this revision as a new draft?"))
                        void d.run({ action: "restore", source_id: v.id });
                    }}
                  >
                    Restore manuscript
                  </button>
                )}
                <p>Current / v{v.version}</p>
                {snapshot.items.map((i) => {
                  const current = book.items.find((j) => j.id === i.id);
                  return (
                    <details key={i.id}>
                      <summary>
                        {i.title}{" "}
                        {JSON.stringify(i) !== JSON.stringify(current)
                          ? " · Changed"
                          : ""}
                      </summary>
                      <Comparison a={current} b={i} />
                      {d.edit && (
                        <button
                          disabled={d.busy}
                          onClick={() =>
                            void d.run({
                              action: "restore",
                              source_id: v.id,
                              item_id: i.id,
                            })
                          }
                        >
                          Restore section
                        </button>
                      )}
                    </details>
                  );
                })}
                {book.items
                  .filter((i) => !snapshot.items.some((j) => j.id === i.id))
                  .map((i) => (
                    <p key={i.id}>Added since · {i.title}</p>
                  ))}
              </>
            )}
          </article>
        ))}
    </section>
  );
}
export function Preview({ desk: d }: { desk: Desk }) {
  const [id, pick] = useState("");
  const { items } = d.book;
  const chapter = items.find((i) => i.id === id),
    name = chapter?.title || items[0].title;
  return (
    <div className="ns-narrow">
      <label>
        Manuscript range
        <select value={id} onChange={(e) => pick(e.target.value)}>
          <option value="">Entire manuscript</option>
          {items
            .filter((i) => i.kind === "chapter")
            .map((i) => (
              <option key={i.id} value={i.id}>
                {i.title}
              </option>
            ))}
        </select>
      </label>
      {(["txt", "md", "fountain"] as const).map((format) => (
        <button
          key={format}
          onClick={() =>
            download(
              `${name}.${format}`,
              name + "\n\n" + manuscript(items, format, chapter),
            )
          }
        >
          {format === "md"
            ? "Markdown"
            : format === "txt"
              ? "Plain text"
              : "Fountain"}
        </button>
      ))}
      <button
        onClick={() =>
          download(items[0].title + ".json", JSON.stringify({ items }, null, 2))
        }
      >
        Full story JSON
      </button>
      <article className="ns-preview">
        <h2>{name}</h2>
        <p>{manuscript(items, "txt", chapter)}</p>
      </article>
    </div>
  );
}
