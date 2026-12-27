"use client";
import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { KINDS, RATINGS } from "../reading/client";
import { useUnsavedGuard } from "../use-unsaved-guard";
import { Field, Select } from "../visual/fields";
import type { Sources } from "./add-content";
import { Chapters } from "./chapters";
import {
  fromLocal,
  json,
  stateOf,
  toLocal,
  useRun,
  type Desk,
  type Publication,
  type Schema,
  type World,
} from "./desk";
import "../visual/visual.css";
import "./publishing.css";

const pairs = (x: Record<string, string>) => Object.entries(x).map(([id, name]) => ({ id, name }));
const rooms = {
  chapters: "Chapters",
  details: "Details & cover",
  release: "Release",
  readers: "Reader access",
  downloads: "Downloads",
};
type Room = keyof typeof rooms;

function Details({ d, assets }: { d: Desk; assets: Schema["AssetRead"][] }) {
  const { pub, path } = d;
  const [form, edit] = useState({
    title: pub.title,
    kind: pub.kind ?? "novel",
    description: pub.description ?? "",
    author: pub.author,
    genre: pub.genre ?? "",
    tags: (pub.tags ?? []).join(", "),
    language: pub.language ?? "English",
    age_rating: pub.age_rating ?? "all",
    direction: pub.direction ?? "ltr",
    series_id: pub.series_id ?? "",
    series_position: String(pub.series_position ?? 1),
    comments_open: pub.comments_open ?? true,
    featured: pub.featured ?? false,
  });
  const [clean, settle] = useState(() => JSON.stringify(form));
  const [cover, choose] = useState("");
  const [series, name] = useState("");
  const live = pub.card.status === "published";
  const allowed = live ? d.world.can.approve : d.world.can.edit;
  const set = (key: keyof typeof form) => (value: string) => edit({ ...form, [key]: value });
  useUnsavedGuard(
    JSON.stringify(form) !== clean,
    "Leave without saving these publication details?",
  );
  const art = assets.filter((a) => ["image/png", "image/jpeg", "image/webp"].includes(a.content_type));
  return (
    <fieldset className="vp-form" disabled={d.busy || !allowed}>
      <h2>Details</h2>
      <div className="vp-fields">
        <Field label="Title" value={form.title} set={(v) => set("title")(v.slice(0, 160))} />
        <Field label="Author or creator" value={form.author} set={(v) => set("author")(v.slice(0, 160))} />
        <Select label="Format" value={form.kind} items={pairs(KINDS)} set={set("kind")} />
        <Field label="Genre" value={form.genre} set={(v) => set("genre")(v.slice(0, 80))} />
        <Field label="Tags, separated by commas" value={form.tags} set={set("tags")} />
        <Field label="Language" value={form.language} set={(v) => set("language")(v.slice(0, 80))} />
        <Select label="Age rating" value={form.age_rating} items={pairs(RATINGS)} set={set("age_rating")} />
        <Select
          label="Page direction"
          value={form.direction}
          items={[
            { id: "ltr", name: "Left to right" },
            { id: "rtl", name: "Right to left (manga)" },
          ]}
          set={set("direction")}
        />
        <Select
          label="Series"
          empty="Not part of a series"
          value={form.series_id}
          items={pub.series.map((s) => ({ id: s.id, name: s.title }))}
          set={set("series_id")}
        />
        <Field
          label="Place in the series"
          value={form.series_position}
          set={(v) => set("series_position")(v.replace(/\D/g, "").slice(0, 4))}
        />
      </div>
      <Field
        large
        label="Description"
        value={form.description}
        set={(v) => set("description")(v.slice(0, 4000))}
      />
      <label>
        <input
          type="checkbox"
          checked={form.comments_open}
          onChange={(e) => edit({ ...form, comments_open: e.target.checked })}
        />
        Allow comments
      </label>
      <label>
        <input
          type="checkbox"
          checked={form.featured}
          onChange={(e) => edit({ ...form, featured: e.target.checked })}
        />
        Feature this on your creator page
      </label>
      <button
        className="vp-main"
        disabled={!form.title.trim() || !form.author.trim()}
        onClick={() => {
          if (live && !confirm("Readers will see these changes at once. Save them?")) return;
          void d
            .run(
              () =>
                architectFetch(
                  path,
                  json("PUT", {
                    ...form,
                    tags: form.tags.split(",").map((t) => t.trim()).filter(Boolean),
                    series_id: form.series_id || null,
                    series_position: Number(form.series_position) || 1,
                    version: pub.card.version,
                    confirm: live,
                  }),
                ),
              "Details saved",
            )
            .then((ok) => ok && settle(JSON.stringify(form)));
        }}
      >
        Save details
      </button>

      <h2>New series</h2>
      <div className="vp-tools">
        <Field label="Series title" value={series} set={(v) => name(v.slice(0, 160))} />
        <button
          disabled={!series.trim()}
          onClick={() =>
            void d.run(async () => {
              const made = await architectFetch<Schema["SeriesRead"]>(
                `universes/${d.world.id}/publications/series`,
                json("POST", { title: series }),
              );
              edit((f) => ({ ...f, series_id: made.id }));
              name("");
            }, "Series created and selected. Save details to use it.")
          }
        >
          Create series
        </button>
      </div>

      <h2>Cover</h2>
      <div className="pb-cover">
        {pub.card.has_cover ? (
          <Image
            src={`/api/architect/${path}/cover?v=${pub.card.version}`}
            alt="Current cover"
            width={180}
            height={270}
            unoptimized
          />
        ) : (
          <p>No cover yet.</p>
        )}
        <div>
          <Select
            label="Choose artwork from this universe"
            empty={art.length ? "Choose an image" : "No images in this universe"}
            value={cover}
            items={art.map((a) => ({ id: a.id, name: a.title }))}
            set={choose}
          />
          {cover && (
            <Image
              src={`/api/architect/universes/${d.world.id}/assets/${cover}/content`}
              alt="Chosen artwork"
              width={120}
              height={180}
              unoptimized
            />
          )}
          <button
            disabled={!cover}
            onClick={() => {
              if (live && !confirm("Readers will see the new cover at once. Use it?")) return;
              void d
                .run(
                  () =>
                    architectFetch(`${path}/cover?asset_id=${cover}&confirm=${live}`, json("PUT")),
                  "Cover saved",
                )
                .then((ok) => ok && choose(""));
            }}
          >
            Use as cover
          </button>
          <p>
            Upload artwork under Assets in <Link href={`/universes/${d.world.id}`}>your universe</Link>.
          </p>
        </div>
      </div>
    </fieldset>
  );
}

const VISIBILITY = {
  public: "Public: anyone, listed in Discover",
  unlisted: "Unlisted: anyone with the link",
  invite: "Invite only: readers you add",
  private: "Private: your team",
};

function Release({ d, profile }: { d: Desk; profile: boolean }) {
  const { pub, path } = d,
    card = pub.card;
  const [visibility, see] = useState<string>(card.status === "draft" ? "public" : card.visibility);
  const [access, price] = useState<string>(pub.access);
  const [at, when] = useState(toLocal(card.release_at));
  const [copied, copy] = useState(false);
  const live = card.status === "published";
  const ready = pub.chapters.some((c) => c.status === "published" && c.live_id);
  const send = (action: string, done: string) =>
    void d.run(
      () =>
        architectFetch(
          `${path}/release`,
          json("POST", {
            action,
            visibility,
            access,
            release_at: fromLocal(at),
            version: card.version,
          }),
        ),
      done,
    );
  return (
    <section className="vp-form">
      <h2>Release</h2>
      <p>
        This publication is <b>{stateOf(card).toLowerCase()}</b>
        {live && card.release_at && ` (${new Date(card.release_at).toLocaleString()})`}.
      </p>
      {card.blocked && (
        <p role="alert">Narrato has blocked this publication. Readers cannot open it.</p>
      )}
      {!ready && <p>Publish at least one chapter before releasing this work.</p>}
      {!profile && (
        <p>
          <Link href="/publishing?tab=profile">Set up your creator profile</Link> before releasing
          work.
        </p>
      )}
      <fieldset disabled={d.busy || !d.world.can.approve}>
        <div className="vp-fields">
          <Select label="Who can read it" value={visibility} items={pairs(VISIBILITY)} set={see} />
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
        {access === "paid" && (
          <p>
            Payments are not connected, so nobody can buy this yet. You can grant access by email
            under Reader access.
          </p>
        )}
        <div className="vp-tools">
          <button
            className="vp-main"
            disabled={!ready || (!profile && visibility !== "private")}
            onClick={() =>
              confirm(
                live
                  ? "Change how readers see this work?"
                  : `Publish “${pub.title}”? ${VISIBILITY[visibility as keyof typeof VISIBILITY]}.`,
              ) && send("publish", live ? "Release updated" : "Released")
            }
          >
            {live ? "Update release" : "Publish"}
          </button>
          {live && (
            <button
              onClick={() =>
                confirm("Take this work away from readers?") && send("unpublish", "Unpublished")
              }
            >
              Unpublish
            </button>
          )}
          {card.status === "archived" ? (
            <button onClick={() => send("reopen", "Moved back to drafts")}>Move to drafts</button>
          ) : (
            <button
              onClick={() =>
                confirm("Archive this work? Readers will no longer see it.") &&
                send("archive", "Archived")
              }
            >
              Archive
            </button>
          )}
        </div>
      </fieldset>
      {!d.world.can.approve && <p>Releasing needs someone who can approve content.</p>}
      <div className="vp-tools">
        <Link href={`/read/${card.slug}`} target="_blank">
          Open reader page
        </Link>
        {live && (
          <button
            onClick={() =>
              void navigator.clipboard
                .writeText(`${location.origin}/read/${card.slug}`)
                .then(() => copy(true))
            }
          >
            {copied ? "Link copied" : "Copy link"}
          </button>
        )}
      </div>
    </section>
  );
}

function Readers({ d }: { d: Desk }) {
  const [email, write] = useState("");
  const [source, give] = useState("invite");
  return (
    <section className="vp-form">
      <h2>Reader access</h2>
      <p>
        Readers sign in with this email address, once it is confirmed. An invitation opens
        invite-only work. Full access also opens paid chapters. Narrato does not send them an email.
      </p>
      <fieldset disabled={d.busy || !d.world.can.approve}>
        <div className="vp-fields">
          <label>
            Email
            <input type="email" value={email} onChange={(e) => write(e.target.value)} />
          </label>
          <Select
            label="Gives"
            value={source}
            items={[
              { id: "invite", name: "Invitation" },
              { id: "grant", name: "Full access, including paid chapters" },
            ]}
            set={give}
          />
        </div>
        <button
          className="vp-main"
          disabled={!email.includes("@")}
          onClick={() =>
            void d
              .run(
                () => architectFetch(`${d.path}/invites`, json("POST", { email: email.trim(), source })),
                "Access given",
              )
              .then((ok) => ok && write(""))
          }
        >
          Add reader
        </button>
        <ul className="pb-list">
          {d.pub.invites.map((i) => (
            <li key={i.id}>
              <span>
                {i.email} · {i.source === "grant" ? "Full access" : "Invitation"}
              </span>
              <button
                onClick={() =>
                  void d.run(
                    () => architectFetch(`${d.path}/invites/${i.id}`, { method: "DELETE" }),
                    "Access removed",
                  )
                }
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      </fieldset>
    </section>
  );
}

function Downloads({ d }: { d: Desk }) {
  const [chapter, choose] = useState("");
  const inside = d.pub.chapters.filter((c) => !chapter || c.id === chapter);
  const current = inside.flatMap((c) => {
    const v = c.live_id
      ? c.versions.find((x) => x.id === c.live_id)
      : c.versions.find((x) => x.status === "ready");
    return v ? [v] : [];
  });
  const has = (kind: string) => current.some((v) => v.kind === kind);
  const kinds = [
    { id: "epub", name: "EPUB", on: has("text") },
    { id: "pdf", name: "PDF", on: has("pages") },
    { id: "cbz", name: "CBZ", on: has("pages") },
    { id: "zip", name: "Image ZIP", on: has("pages") },
    { id: "mp4", name: "MP4", on: Boolean(chapter) && has("video") },
    { id: "mp3", name: "MP3", on: Boolean(chapter) && current.some((v) => v.audio) },
  ];
  return (
    <section className="vp-form">
      <h2>Downloads</h2>
      <p>Each file uses the released version, or the newest one if a chapter was never released.</p>
      <Select
        label="Chapters"
        empty="Whole publication"
        value={chapter}
        items={d.pub.chapters.map((c) => ({ id: c.id, name: c.title }))}
        set={choose}
      />
      <div className="vp-tools">
        {kinds
          .filter((k) => k.on)
          .map((k) => (
            <button
              key={k.id}
              disabled={d.busy}
              onClick={() =>
                void d.run(async () => {
                  const query = `kind=${k.id}${chapter ? `&chapter_id=${chapter}` : ""}`;
                  const res = await fetch(`/api/architect/${d.path}/export?${query}`);
                  if (!res.ok)
                    throw Error(
                      (await res.json().catch(() => null))?.error?.message ?? "Download failed",
                    );
                  const a = document.createElement("a");
                  a.href = URL.createObjectURL(await res.blob());
                  a.download = `${d.pub.card.slug.replace(/-[^-]+$/, "")}.${k.id}`;
                  a.click();
                  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
                }, `${k.name} downloaded`)
              }
            >
              {k.name}
            </button>
          ))}
      </div>
      {!kinds.some((k) => k.on) && <p>Add content first.</p>}
      {!chapter && (has("video") || current.some((v) => v.audio)) && (
        <p>Choose one chapter to download its MP4 or MP3.</p>
      )}
    </section>
  );
}

export function Builder({
  world,
  pub,
  sources,
  assets,
  profile,
}: {
  world: World;
  pub: Publication;
  sources: Sources;
  assets: Schema["AssetRead"][];
  profile: boolean;
}) {
  const [room, enter] = useState<Room>("chapters");
  const { busy, note, error, run } = useRun();
  const d: Desk = {
    world,
    pub,
    busy,
    run,
    path: `universes/${world.id}/publications/${pub.card.id}`,
  };
  return (
    <div className="vp pb page-shell">
      <Link href="/publishing">← Publishing</Link>
      <header className="vp-header">
        <div>
          <small>
            {KINDS[pub.kind ?? "novel"]} / {world.name} / {stateOf(pub.card)}
          </small>
          <h1>{pub.title}</h1>
        </div>
      </header>
      <nav aria-label="Publication">
        {Object.entries(rooms).map(([k, v]) => (
          <button
            key={k}
            aria-current={room === k ? "page" : undefined}
            onClick={() => enter(k as Room)}
          >
            {v}
          </button>
        ))}
      </nav>
      <p role="status">{busy ? "Working…" : note}</p>
      {error && <p role="alert">{error}</p>}
      {room === "chapters" && <Chapters d={d} sources={sources} />}
      <div hidden={room !== "details"}>
        <Details d={d} assets={assets} />
      </div>
      {room === "release" && <Release key={pub.card.version} d={d} profile={profile} />}
      {room === "readers" && <Readers d={d} />}
      {room === "downloads" && <Downloads d={d} />}
    </div>
  );
}
