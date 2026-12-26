import { useState } from "react";
import type { Desk } from "./studio";
import type { Schema, Task } from "./book";
import { Field } from "./fields";

const tasks: Record<Task, string> = {
  concept: "Develop concept",
  synopsis: "Write synopsis",
  beat: "Develop beat",
  blueprint: "Plan new beats",
  plot: "Develop thread",
  connect: "Find intersections",
  scene: "Draft scene",
  chapter: "Draft chapter",
  dialogue: "Generate dialogue",
  voice: "Check voice",
  rewrite: "Rewrite",
  continue: "Continue",
  question: "Ask Story Brain",
  guardian: "Check continuity",
  alternative: "Explore what if…",
  ending: "Draft ending",
  impact: "Compare emotional impact",
};
const approaches = [
  "Literary",
  "Cinematic",
  "Minimalist",
  "Descriptive",
  "Psychological",
  "Suspenseful",
  "Humorous",
  "Dark",
  "Emotional",
  "Experimental",
];
const requests = [
  "Improve dialogue",
  "Change tone",
  "Deepen emotion",
  "Tighten pacing",
  "Introduce tension",
  "Develop suspense",
  "Strengthen motivation",
  "Explore another outcome",
  "Expand description",
  "Reduce exposition",
  "Improve transitions",
  "Generate plot alternatives",
];
const conversations = [
  "Individual",
  "Conversation",
  "Argument",
  "Interview",
  "Internal monologue",
  "Emotional confrontation",
  "Confession",
  "Negotiation",
  "Humorous exchange",
  "Dramatic speech",
];
export function Companion({
  desk: d,
  selection,
}: {
  desk: Desk;
  selection?: { selection: string; start: number };
}) {
  const [direction, set] = useState(""),
    [style, setStyle] = useState(""),
    [approach, choose] = useState("");
  const { room, book, item, world, answer } = d;
  if (!d.review) return null;
  if (!world.ai && room !== "guardian")
    return (
      <p>
        AI assistance is unavailable. Manual editing and rule-based continuity
        checks still work.
      </p>
    );
  const options: Task[] =
    room === "guardian"
      ? ["guardian"]
      : room === "brain"
        ? ["question"]
        : room === "brief"
          ? ["concept", "synopsis"]
          : room === "plot"
            ? ["plot", "connect"]
            : room === "beat"
              ? item.kind === "beat"
                ? ["beat", "blueprint"]
                : ["blueprint"]
              : room === "dialogue"
                ? ["dialogue", "voice"]
                : room === "ending"
                  ? ["ending", "impact"]
                  : room === "branches"
                    ? ["alternative"]
                    : room === "timeline"
                      ? []
                      : [
                          item.kind === "scene" ? "scene" : "chapter",
                          "continue",
                          "rewrite",
                        ];
  if (!options.length) return null;
  const drafting = room === "chapter";
  return (
    <div className="ns-section">
      <small>
        {room === "dialogue"
          ? "Voice & performance"
          : room === "guardian"
            ? "Evidence review"
            : room === "brain"
              ? "Editorial inquiry"
              : "Narrative Companion"}
      </small>
      {room === "guardian" && !world.ai ? (
        <p>Rules only · no AI provider configured.</p>
      ) : (
        <>
          <div className="ns-fields">
            {room !== "brain" && room !== "guardian" && (
              <Field
                label={
                  room === "dialogue" ? "Conversation mode" : "Writing approach"
                }
                value={style}
                onChange={setStyle}
                options={room === "dialogue" ? conversations : approaches}
              />
            )}
            {drafting && (
              <Field
                label="Editorial goal"
                value={approach}
                onChange={choose}
                options={requests}
              />
            )}
          </div>
          <Field
            large
            label={room === "brain" ? "Ask about the manuscript" : "Direction"}
            value={direction}
            onChange={set}
          />
        </>
      )}
      {drafting && selection?.selection && (
        <blockquote>
          Rewrite only: {selection.selection.slice(0, 180)}
        </blockquote>
      )}
      <div className="ns-bar">
        {options.map((task) => (
          <button
            key={task}
            className="gold"
            disabled={
              d.busy ||
              (task === "question" && !direction.trim()) ||
              (task === "dialogue" && !item.characters?.length)
            }
            onClick={() =>
              void d.write({
                task,
                direction: [approach, direction].filter(Boolean).join(" · "),
                style,
                ...(task === "rewrite" ? selection : {}),
              })
            }
          >
            {tasks[task]}
          </button>
        ))}
      </div>
      {answer && (
        <div className="ns-answer">
          <small>
            {answer.session_id ? "AI · not canon" : "Rule check"} / revision{" "}
            {book.head.version}
          </small>
          <p>{answer.text}</p>
          {answer.sources.map((x, n) => (
            <details key={n}>
              <summary>{x.title}</summary>
              <p>{x.excerpt}</p>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}

export function Comparison({
  a,
  b,
}: {
  a: Schema["Section"] | undefined;
  b: Schema["Section"] | undefined;
}) {
  const keys = Array.from(
    new Set([...Object.keys(a || {}), ...Object.keys(b || {})]),
  ) as (keyof Schema["Section"])[];
  const diff = keys.filter(
    (k) => k !== "id" && JSON.stringify(a?.[k]) !== JSON.stringify(b?.[k]),
  );
  function render(i: typeof a, k: keyof Schema["Section"]) {
    const v = i?.[k];
    return typeof v === "string" ? v : JSON.stringify(v, null, 2);
  }
  return (
    <>
      {!diff.length ? (
        <p>Identical content.</p>
      ) : (
        diff.map((k) => (
          <div key={k}>
            <small>{k.replaceAll("_", " ")}</small>
            <div className="ns-pair">
              <p>{render(a, k) || "—"}</p>
              <p>{render(b, k) || "—"}</p>
            </div>
          </div>
        ))
      )}
    </>
  );
}
export function Review({
  desk: d,
  notes,
  discussion,
}: {
  desk: Desk;
  notes: Schema["Annotation"][];
  discussion?: boolean;
}) {
  const [text, set] = useState(""),
    [proposal, propose] = useState<string | null>(null);
  const { item, book } = d;
  return (
    <section className="ns-section">
      <small>
        {discussion
          ? "Editorial desk"
          : d.room === "guardian"
            ? "Findings"
            : "Proposed revisions"}{" "}
        · {notes.length}
      </small>
      {discussion && d.review && (
        <fieldset disabled={d.busy}>
          <Field
            label="Comment or review note"
            value={text}
            onChange={set}
            large
          />
          {proposal !== null && (
            <Field
              label="Proposed replacement text"
              large
              value={proposal}
              onChange={propose}
            />
          )}
          <div className="ns-bar">
            <button
              disabled={!text.trim()}
              onClick={() => {
                void d.run({ action: "comment", item_id: item.id, note: text });
                set("");
              }}
            >
              Comment
            </button>
            {proposal === null ? (
              <button onClick={() => propose(item.body)}>Suggest edit</button>
            ) : (
              <>
                <button
                  onClick={() => {
                    void d.run({
                      action: "suggest",
                      item_id: item.id,
                      note: text,
                      item: { ...item, body: proposal },
                    });
                    propose(null);
                  }}
                >
                  Send suggestion
                </button>
                <button onClick={() => propose(null)}>Cancel</button>
              </>
            )}
            {d.approve && (
              <>
                <button
                  onClick={() =>
                    void d.run({
                      action: "approve",
                      note: text,
                      item_id: item.id,
                    })
                  }
                >
                  Approve section
                </button>
                <button
                  onClick={() => void d.run({ action: "approve", note: text })}
                >
                  Approve manuscript v{book.head.version}
                </button>
              </>
            )}
          </div>
        </fieldset>
      )}
      {notes.map((n) => {
        const target = book.items.find((i) => i.id === n.item_id);
        return (
          <article key={n.id} className="ns-note">
            <small>
              {n.type} / {n.status} · v{n.version} · {n.author} ·{" "}
              {target?.title || (!n.item_id ? "Manuscript" : "Removed")}
            </small>
            {n.area && (
              <h3>
                {n.area} · {n.severity}
              </h3>
            )}
            <p>{n.body}</p>
            {n.evidence?.map((x, i) => (
              <blockquote key={i}>
                {x.title} — {x.excerpt}
              </blockquote>
            ))}
            {n.solution && <p>Suggestion: {n.solution}</p>}
            {n.status === "pending" && (
              <>
                <small>Current / Proposed</small>
                {n.proposal?.map((p) => (
                  <Comparison
                    key={p.id}
                    a={book.items.find((i) => i.id === p.id)}
                    b={p}
                  />
                ))}
                {n.version !== book.head.version && (
                  <p>
                    Older revision. Generate or submit again before accepting.
                  </p>
                )}
              </>
            )}
            <fieldset disabled={d.busy}>
              <div className="ns-bar">
                {n.status === "pending" && d.approve && (
                  <>
                    <button
                      className="gold"
                      disabled={book.head.version !== n.version}
                      onClick={() =>
                        void d.run({ action: "accept", source_id: n.id })
                      }
                    >
                      Accept proposal
                    </button>
                    <button
                      onClick={() =>
                        void d.run({ action: "reject", source_id: n.id })
                      }
                    >
                      Reject
                    </button>
                  </>
                )}
                {d.review && n.type === "comment" && n.status === "open" && (
                  <button
                    onClick={() =>
                      void d.run({ action: "resolve", source_id: n.id })
                    }
                  >
                    Resolve thread
                  </button>
                )}
                {d.approve &&
                  n.type === "finding" &&
                  (
                    [
                      "accepted",
                      "intentional",
                      "resolved",
                      "dismissed",
                    ] as const
                  ).map((decision) => (
                    <button
                      key={decision}
                      aria-pressed={n.status === decision}
                      onClick={() =>
                        void d.run({
                          action: "finding",
                          source_id: n.id,
                          decision,
                        })
                      }
                    >
                      {decision}
                    </button>
                  ))}
              </div>
            </fieldset>
          </article>
        );
      })}
    </section>
  );
}
