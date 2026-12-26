"use client";
import { useEffect, useState } from "react";
import { ordered, type Item } from "../stories/book";
import { Field, Select } from "../visual/fields";
import { audioUrl, people, send, type Desk } from "./desk";
import { approved, onTimeline, placeLine, working, type Line, type Take } from "./mix";

const NARRATOR = "narrator";

export function Dialogue({ d }: { d: Desk }) {
  const [section, pick] = useState(d.studio.project.section_id ?? "");
  const [narration, narrate] = useState(true);
  const [note, tell] = useState("");
  const { lines, speech, profiles } = d.studio;
  const parts = ordered(d.script as Item[]).filter((s) =>
    ["chapter", "scene"].includes(s.kind),
  );
  const voiced = (l: Line) =>
    (l.narrator || l.character_id) &&
    profiles.some((p) => (p.character_id ?? null) === (l.character_id ?? null));
  const waiting = lines.filter(
    (l) =>
      voiced(l) &&
      !d.drafts.includes(l.id) &&
      !l.recordings.some((r) => working(r) || ["pending", "approved"].includes(r.status)),
  );
  const ready = lines.filter((l) => {
    const take = approved(l);
    return take && onTimeline(d.reel, l.id)?.asset_id !== take.asset_id;
  });
  return (
    <>
      {!speech.configured && (
        <p role="status">
          Voice generation is not set up. Add GEMINI_API_KEY and set
          AI_DEFAULT_PROVIDER=gemini on the API server. You can still edit lines and
          import recordings.
        </p>
      )}
      {speech.last_error && (
        <p role="status">The voice provider’s last answer: {speech.last_error}</p>
      )}
      {d.studio.project.story_id && d.edit && (
        <div className="ss-grid">
          <Select
            label="Chapter or scene"
            empty="Choose…"
            value={section}
            items={parts.map((s) => ({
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
          <div className="vp-tools">
            <button
              disabled={!section}
              onClick={() =>
                void d.action(async () => {
                  const count = await send<number>(`${d.path}/import`, {
                    section_id: section,
                    narration,
                  });
                  tell(
                    count
                      ? `${count} line${count > 1 ? "s" : ""} imported.`
                      : "No new lines found there.",
                  );
                }, true)
              }
            >
              Import dialogue
            </button>
          </div>
        </div>
      )}
      {note && <p role="status">{note}</p>}
      {d.edit && (
        <div className="vp-tools">
          <button
            disabled={!waiting.length || !speech.configured}
            onClick={() =>
              void d.action(async () => {
                await send(`${d.path}/speak`, {
                  lines: waiting.slice(0, 60).map((l) => l.id),
                });
              }, true)
            }
          >
            Record {waiting.length} remaining
          </button>
          <button
            className="vp-main"
            disabled={!ready.length}
            onClick={() => d.change(ready.reduce(placeLine, d.reel))}
          >
            Place {ready.length} approved on timeline
          </button>
          <button
            onClick={() =>
              void d.action(async () => {
                await send(`${d.path}/lines`, {
                  narrator: true,
                  speaker: "Narrator",
                  text: "New line",
                });
              }, true)
            }
          >
            Add line
          </button>
        </div>
      )}
      {lines.map((l, i) => (
        <LineRow key={`${l.id}:${l.revision}`} d={d} l={l} i={i} voiced={!!voiced(l)} />
      ))}
      {!lines.length && <p>No lines yet. Import a scene or add a line.</p>}
    </>
  );
}

function LineRow({ d, l, i, voiced }: { d: Desk; l: Line; i: number; voiced: boolean }) {
  const [text, write] = useState(l.text);
  const [delivery, act] = useState(l.delivery ?? "");
  const [who, cast] = useState(l.narrator ? NARRATOR : (l.character_id ?? ""));
  const was = l.narrator ? NARRATOR : (l.character_id ?? "");
  const dirty = text !== l.text || delivery !== (l.delivery ?? "") || who !== was;
  const { touched } = d;
  useEffect(() => {
    touched(l.id, dirty);
    return () => touched(l.id, false);
  }, [touched, l.id, dirty]);
  const busy = l.recordings.some(working);
  const everyone = people(d.world);
  const move = (by: number) =>
    void d.action(async () => {
      const ids = d.studio.lines.map((x) => x.id);
      ids.splice(i + by, 0, ...ids.splice(i, 1));
      await send(`${d.path}/order`, { lines: ids });
    }, true);
  return (
    <article className="ss-line" aria-label={`Line ${i + 1}`}>
      <div>
        <Select
          label="Speaker"
          empty={l.speaker && !was ? `${l.speaker} (not matched)` : "Choose speaker…"}
          value={who}
          items={[{ id: NARRATOR, name: "Narrator" }, ...everyone]}
          set={cast}
        />
        <Field
          label="Delivery"
          value={delivery}
          set={(v) => v.length < 201 && act(v)}
          options={["calm", "whispering", "angry", "excited", "sad", "frightened", "warm"]}
        />
      </div>
      <div>
        <Field large label="Line" value={text} set={(v) => v.length < 3001 && write(v)} />
        {d.edit && (
          <div className="vp-tools">
            {dirty && (
              <button
                className="vp-main"
                disabled={!text.trim()}
                onClick={() =>
                  void d.action(async () => {
                    await send(
                      `${d.path}/lines/${l.id}`,
                      {
                        revision: l.revision,
                        text,
                        delivery,
                        narrator: who === NARRATOR,
                        character_id: who && who !== NARRATOR ? who : null,
                        speaker:
                          who === NARRATOR
                            ? "Narrator"
                            : (everyone.find((c) => c.id === who)?.name ?? l.speaker),
                      },
                      "PUT",
                    );
                  }, true)
                }
              >
                Save line
              </button>
            )}
            <button
              disabled={dirty || busy || !voiced || !d.studio.speech.configured}
              onClick={() =>
                void d.action(async () => {
                  await send(`${d.path}/speak`, { lines: [l.id] });
                }, true)
              }
            >
              {l.recordings.length ? "Record again" : "Record"}
            </button>
            {!voiced && !dirty && who && (
              <button onClick={() => d.go("voices")}>Choose a voice</button>
            )}
            <button aria-label="Move line up" disabled={!i || dirty} onClick={() => move(-1)}>
              ↑
            </button>
            <button
              aria-label="Move line down"
              disabled={i === d.studio.lines.length - 1 || dirty}
              onClick={() => move(1)}
            >
              ↓
            </button>
            <button
              onClick={() => {
                if (confirm("Delete this line? Approved recordings stay in the library."))
                  void d.action(async () => {
                    await send(`${d.path}/lines/${l.id}`, {}, "DELETE");
                  }, true);
              }}
            >
              Delete
            </button>
          </div>
        )}
      </div>
      <div>
        {l.recordings.slice(0, 4).map((r) => (
          <TakeRow key={r.id} d={d} l={l} r={r} />
        ))}
        {!l.recordings.length && <p>Not recorded yet.</p>}
      </div>
    </article>
  );
}

const states: Record<string, string> = {
  queued: "Waiting",
  running: "Recording…",
  pending: "Needs review",
  approved: "Approved earlier",
  rejected: "Rejected",
  failed: "Failed",
};
function TakeRow({ d, l, r }: { d: Desk; l: Line; r: Take }) {
  const current = r.id === l.recording_id;
  const decide = (approve: boolean) =>
    void d.action(async () => {
      await send(`${d.path}/recordings/${r.id}/review`, { approve });
    }, true);
  const playable = r.status === "pending" || (r.status === "approved" && r.asset_id);
  return (
    <div>
      <small>
        {current ? "Approved" : (states[r.status] ?? r.status)}
        {r.duration_ms ? ` · ${(r.duration_ms / 1000).toFixed(1)} s` : ""}
        {r.text !== l.text && " · older wording"}
      </small>
      {playable && (
        <audio
          controls
          preload="none"
          src={audioUrl(d, r.id)}
          aria-label={`Recording of ${r.text.slice(0, 60)}`}
        />
      )}
      {r.error && ["queued", "failed"].includes(r.status) && <p>{r.error}</p>}
      {d.world.can.approve && playable && !current && (
        <div className="vp-tools">
          <button onClick={() => decide(true)}>
            {r.status === "pending" ? "Approve" : "Use this one"}
          </button>
          {r.status === "pending" && <button onClick={() => decide(false)}>Reject</button>}
        </div>
      )}
    </div>
  );
}
