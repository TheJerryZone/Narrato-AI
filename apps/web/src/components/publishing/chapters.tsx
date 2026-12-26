"use client";
import Link from "next/link";
import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { Field, Select } from "../visual/fields";
import { AddContent, type Sources } from "./add-content";
import { fromLocal, json, stateOf, toLocal, type Chapter, type Desk } from "./desk";

const FORMATS: Record<string, string> = { text: "Text", pages: "Pages", video: "Video" };

function Editor({ d, c, sources }: { d: Desk; c: Chapter; sources: Sources }) {
  const path = `${d.path}/chapters/${c.id}`;
  const ready = c.versions.filter((v) => v.status === "ready");
  const [form, edit] = useState({
    title: c.title,
    number: c.number ?? "",
    part: c.part ? String(c.part) : "",
    part_title: c.part_title ?? "",
  });
  const [version, choose] = useState(ready[0]?.id ?? "");
  const [access, price] = useState<string>(c.access);
  const [at, when] = useState(toLocal(c.release_at));
  const [adding, add] = useState(false);
  const [sound, score] = useState("");
  const { edit: canEdit, approve } = d.world.can;
  const picked = ready.find((v) => v.id === version);
  const live = c.status === "published";
  const publish = () => {
    const replace = Boolean(c.live_id && c.live_id !== version);
    if (
      replace &&
      !confirm(`Replace what readers see now with version ${picked?.version}?`)
    )
      return;
    void d.run(
      () =>
        architectFetch(
          `${path}/release`,
          json("POST", {
            action: "publish",
            version_id: version,
            access,
            release_at: fromLocal(at),
            replace,
          }),
        ),
      "Chapter published",
    );
  };
  if (adding)
    return <AddContent d={d} sources={sources} chapter={c} close={() => add(false)} />;
  return (
    <div className="pb-panel">
      <fieldset disabled={d.busy || !(live ? approve : canEdit)}>
        <div className="vp-fields">
          <Field
            label="Title"
            value={form.title}
            set={(title) => edit({ ...form, title: title.slice(0, 160) })}
          />
          <Field
            label="Number"
            value={form.number}
            set={(number) => edit({ ...form, number: number.slice(0, 80) })}
          />
          <Field
            label="Volume or season number"
            value={form.part}
            set={(part) => edit({ ...form, part: part.replace(/\D/g, "").slice(0, 3) })}
          />
          <Field
            label="Volume or season title"
            value={form.part_title}
            set={(v) => edit({ ...form, part_title: v.slice(0, 80) })}
          />
        </div>
        <button
          disabled={!form.title.trim()}
          onClick={() =>
            void d.run(
              () =>
                architectFetch(path, json("PUT", { ...form, part: Number(form.part) || null })),
              "Chapter details saved",
            )
          }
        >
          Save details
        </button>
      </fieldset>

      <h3>Versions</h3>
      <ul className="pb-list">
        {c.versions.map((v) => (
          <li key={v.id}>
            <span>
              Version {v.version} · {FORMATS[v.kind]}
              {v.pages > 0 && ` · ${v.pages} pages`}
              {v.words > 0 && ` · ${v.words} words`}
              {v.audio && " · with audio"}
              {v.note && ` · ${v.note}`}
              {c.live_id === v.id && live && <b> · Readers see this</b>}
              {v.status !== "ready" && <b> · Incomplete, not usable</b>}
            </span>
            {v.status === "ready" && (
              <Link href={`/read/${d.pub.card.slug}/${c.id}?version=${v.id}`} target="_blank">
                Preview
              </Link>
            )}
          </li>
        ))}
        {!c.versions.length && <li>No content yet.</li>}
      </ul>
      {canEdit && (
        <div className="vp-tools">
          <button disabled={d.busy} onClick={() => add(true)}>
            New version
          </button>
          {picked && picked.kind !== "video" && sources.sounds.length > 0 && (
            <>
              <Select
                label={`Add audio to version ${picked.version}`}
                empty="Choose a sound project"
                value={sound}
                items={sources.sounds.map((s) => ({ id: s.id, name: s.title }))}
                set={score}
              />
              <button
                disabled={d.busy || !sound}
                onClick={() =>
                  void d.run(async () => {
                    choose(
                      await architectFetch<string>(
                        `${path}/versions/${version}/audio`,
                        json("POST", { audio_id: sound }),
                      ),
                    );
                    score("");
                  }, "A new version with audio is ready")
                }
              >
                Mix and add
              </button>
            </>
          )}
        </div>
      )}

      {approve && ready.length > 0 && (
        <fieldset disabled={d.busy}>
          <h3>Publish this chapter</h3>
          <div className="vp-fields">
            <Select
              label="Version"
              value={version}
              items={ready.map((v) => ({ id: v.id, name: `Version ${v.version}` }))}
              set={choose}
            />
            <Select
              label="Access"
              value={access}
              items={[
                { id: "free", name: "Free" },
                { id: "paid", name: "Paid (granted readers only)" },
              ]}
              set={price}
            />
            <label>
              Release time (empty means now)
              <input type="datetime-local" value={at} onChange={(e) => when(e.target.value)} />
            </label>
          </div>
          <div className="vp-tools">
            <button className="vp-main" onClick={publish}>
              {live ? "Update release" : "Publish chapter"}
            </button>
            {live && (
              <button
                onClick={() =>
                  confirm("Take this chapter away from readers?") &&
                  void d.run(
                    () => architectFetch(`${path}/release`, json("POST", { action: "unpublish" })),
                    "Chapter unpublished",
                  )
                }
              >
                Unpublish
              </button>
            )}
          </div>
        </fieldset>
      )}
      {!approve && <p>Publishing needs someone who can approve content.</p>}
      {canEdit && !c.live_id && (
        <button
          disabled={d.busy}
          onClick={() =>
            confirm(`Delete “${c.title}” and its versions?`) &&
            void d.run(() => architectFetch(path, { method: "DELETE" }), "Chapter deleted")
          }
        >
          Delete chapter
        </button>
      )}
    </div>
  );
}

export function Chapters({ d, sources }: { d: Desk; sources: Sources }) {
  const [open, show] = useState("");
  const [adding, add] = useState(!d.pub.chapters.length && d.world.can.edit);
  const chapters = d.pub.chapters;
  const waiting = chapters.filter(
    (c) => c.status !== "published" && c.versions.some((v) => v.status === "ready"),
  );
  const move = (i: number, by: number) => {
    const ids = chapters.map((c) => c.id);
    [ids[i], ids[i + by]] = [ids[i + by], ids[i]];
    void d.run(() => architectFetch(`${d.path}/chapters/order`, json("PUT", { chapters: ids })));
  };
  const sortable = d.pub.card.status === "published" ? d.world.can.approve : d.world.can.edit;
  return (
    <section>
      <div className="vp-title">
        <h2>Chapters</h2>
        <div className="vp-tools">
          {d.world.can.approve && waiting.length > 0 && (
            <button
              disabled={d.busy}
              onClick={() =>
                void d.run(async () => {
                  for (const c of waiting)
                    await architectFetch(
                      `${d.path}/chapters/${c.id}/release`,
                      json("POST", {
                        action: "publish",
                        version_id: c.versions.find((v) => v.status === "ready")!.id,
                        access: c.access,
                        // It was live before and has a newer version now.
                        replace: true,
                      }),
                    );
                }, `${waiting.length} published`)
              }
            >
              Publish {waiting.length} waiting
            </button>
          )}
          {d.world.can.edit && !adding && (
            <button className="vp-main" onClick={() => add(true)}>
              + Add chapters
            </button>
          )}
        </div>
      </div>
      {adding && <AddContent d={d} sources={sources} close={() => add(false)} />}
      <ol className="pb-chapters">
        {chapters.map((c, i) => (
          <li key={c.id}>
            <div className="pb-line">
              <button
                aria-expanded={open === c.id}
                onClick={() => show(open === c.id ? "" : c.id)}
              >
                {c.part ? `${c.part} / ` : ""}
                {c.number && `${c.number}. `}
                {c.title}
              </button>
              <small>
                {stateOf(c)}
                {c.access === "paid" && " · Paid"}
              </small>
              <span>
                <button
                  aria-label={`Move ${c.title} up`}
                  disabled={d.busy || !i || !sortable}
                  onClick={() => move(i, -1)}
                >
                  ↑
                </button>
                <button
                  aria-label={`Move ${c.title} down`}
                  disabled={d.busy || i === chapters.length - 1 || !sortable}
                  onClick={() => move(i, 1)}
                >
                  ↓
                </button>
              </span>
            </div>
            {open === c.id && (
              <Editor key={`${c.versions[0]?.id}`} d={d} c={c} sources={sources} />
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
