"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { KINDS } from "../reading/client";
import { Field, Select } from "../visual/fields";
import { json, stateOf, useRun, type Run, type Schema } from "./desk";
import "../visual/visual.css";
import "./publishing.css";

const tabs = {
  works: "Publications",
  analytics: "Reader analytics",
  moderation: "Comments & reports",
  profile: "Creator profile",
};
export type Tab = keyof typeof tabs;
type Can = { create: boolean; approve: boolean; review: boolean };

function New({
  universes,
  universe,
  author,
  run,
  busy,
}: {
  universes: { id: string; name: string }[];
  universe: string;
  author: string;
  run: Run;
  busy: boolean;
}) {
  const router = useRouter();
  const [form, edit] = useState({
    universe: universe || universes[0]?.id || "",
    title: "",
    author,
    kind: "novel",
  });
  return (
    <fieldset className="vp-form pb-panel" disabled={busy}>
      <h2>New publication</h2>
      <div className="vp-fields">
        <Select
          label="Universe"
          value={form.universe}
          items={universes}
          set={(v) => edit({ ...form, universe: v })}
        />
        <Select
          label="Format"
          value={form.kind}
          items={Object.entries(KINDS).map(([id, name]) => ({ id, name }))}
          set={(kind) => edit({ ...form, kind })}
        />
        <Field label="Title" value={form.title} set={(v) => edit({ ...form, title: v.slice(0, 160) })} />
        <Field
          label="Author or creator"
          value={form.author}
          set={(v) => edit({ ...form, author: v.slice(0, 160) })}
        />
      </div>
      <button
        className="vp-main"
        disabled={!form.universe || !form.title.trim() || !form.author.trim()}
        onClick={() =>
          void run(async () => {
            const made = await architectFetch<Schema["PublicationCard"]>(
              `universes/${form.universe}/publications`,
              json("POST", {
                title: form.title,
                author: form.author,
                kind: form.kind,
                direction: form.kind === "manga" ? "rtl" : "ltr",
              }),
            );
            router.push(`/universes/${form.universe}/publishing/${made.id}`);
          })
        }
      >
        Create
      </button>
    </fieldset>
  );
}

function Analytics({ home }: { home: string }) {
  const [days, span] = useState("30");
  const [data, load] = useState<Schema["Analytics"] | null>(null);
  const [error, fail] = useState("");
  useEffect(() => {
    let on = true;
    architectFetch<Schema["Analytics"]>(`${home}/analytics?days=${days}`).then(
      (x) => on && load(x),
      (e: Error) => on && fail(e.message),
    );
    return () => {
      on = false;
    };
  }, [home, days]);
  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p role="status">Loading…</p>;
  const top = Math.max(1, ...data.days.map((d) => d.views));
  const views = data.days.reduce((n, d) => n + d.views, 0);
  const joined = data.days.reduce((n, d) => n + d.followers, 0);
  return (
    <section>
      <div className="vp-title">
        <h2>Reader analytics</h2>
        <Select
          label="Period"
          value={days}
          items={[7, 30, 90, 365].map((n) => ({ id: String(n), name: `Last ${n} days` }))}
          set={span}
        />
      </div>
      <div className="pb-stats">
        <p>
          <b>{views}</b> {views === 1 ? "view" : "views"}
        </p>
        <p>
          <b>{data.followers}</b> {data.followers === 1 ? "follower" : "followers"}, {joined} new
        </p>
      </div>
      <figure className="pb-chart">
        <div role="img" aria-label={`Views per day, ${views} in total`}>
          {data.days.map((d) => (
            <span
              key={d.day}
              title={`${d.day}: ${d.views} views, ${d.readers} readers`}
              style={{ height: `${(d.views / top) * 100}%` }}
            />
          ))}
        </div>
        <figcaption>
          Views per day (UTC), {data.days[0]?.day} to {data.days.at(-1)?.day}
        </figcaption>
      </figure>
      {!data.works.length && <p>Nothing has been released yet.</p>}
      {data.works.length > 0 && (
        <div className="pb-scroll">
          <table>
            <thead>
              <tr>
                {["Work", "Views", "Readers", "Finished a chapter", "Likes", "Comments"].map((h) => (
                  <th key={h} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            {data.works.map((w) => (
              <tbody key={w.id}>
                <tr>
                  <th scope="row">{w.title}</th>
                  <td>{w.views}</td>
                  <td>{w.readers}</td>
                  <td>{w.completed}</td>
                  <td>{w.likes}</td>
                  <td>{w.comments}</td>
                </tr>
                {w.chapters.map((c) => (
                  <tr key={c.id} className="pb-sub">
                    <th scope="row">{c.title}</th>
                    <td>{c.views}</td>
                    <td>{c.readers}</td>
                    <td>{c.completed}</td>
                    <td />
                    <td />
                  </tr>
                ))}
              </tbody>
            ))}
          </table>
        </div>
      )}
      <p>
        A view counts once per reader, chapter and day. Signed-out readers are told apart by
        browser, so one person on two devices counts twice. Your own team is not counted.
      </p>
    </section>
  );
}

function Moderation({ home, run, busy }: { home: string; run: Run; busy: boolean }) {
  const [reports, setReports] = useState<Schema["ReaderReport"][]>([]);
  const [comments, setComments] = useState<Schema["CommentRead"][]>([]);
  const [state, tell] = useState("Loading…");
  const load = () =>
    Promise.all([
      architectFetch<Schema["ReaderReport"][]>(`${home}/reports`),
      architectFetch<Schema["CommentRead"][]>(`${home}/comments`),
    ]).then(
      ([r, c]) => {
        setReports(r);
        setComments(c);
        tell("");
      },
      (e: Error) => tell(e.message),
    );
  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [home]);
  const act = (path: string, done: string) =>
    void run(() => architectFetch(`${home}/${path}`, json("POST")).then(load), done);
  const toggle = (c: Schema["CommentRead"]) => (
    <button
      disabled={busy}
      onClick={() =>
        act(
          `comments/${c.id}?action=${c.hidden ? "restore" : "hide"}`,
          c.hidden ? "Comment restored" : "Comment hidden",
        )
      }
    >
      {c.hidden ? "Restore comment" : "Hide comment"}
    </button>
  );
  if (state) return <p role="status">{state}</p>;
  return (
    <section>
      <h2>Open reports</h2>
      {!reports.length && <p>No open reports.</p>}
      <ul className="pb-list">
        {reports.map((r) => (
          <li key={r.id}>
            <span>
              <b>{r.reason}</b> · {r.publication}
              {r.comment && ` · comment by ${r.comment.name}: “${r.comment.body}”`}
              {r.detail && ` · ${r.detail}`}
            </span>
            <div className="vp-tools">
              {r.comment && toggle(r.comment)}
              <button disabled={busy} onClick={() => act(`reports/${r.id}/resolve`, "Report closed")}>
                Close report
              </button>
            </div>
          </li>
        ))}
      </ul>
      <h2>Recent comments</h2>
      {!comments.length && <p>No comments yet.</p>}
      <ul className="pb-list">
        {comments.map((c) => (
          <li key={c.id}>
            <span>
              <b>{c.name}</b> · {c.body}
              {c.hidden && " · Hidden"}
            </span>
            {toggle(c)}
          </li>
        ))}
      </ul>
    </section>
  );
}

function Profile({
  home,
  initial,
  organization,
  canSave,
  run,
  busy,
}: {
  home: string;
  initial: Schema["CreatorInput"] | null;
  organization: string;
  canSave: boolean;
  run: Run;
  busy: boolean;
}) {
  const [form, edit] = useState({
    handle:
      initial?.handle ??
      organization.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 38),
    name: initial?.name ?? organization,
    bio: initial?.bio ?? "",
    links: initial?.links ?? [],
  });
  const link = (i: number, part: object) =>
    edit({ ...form, links: form.links.map((l, n) => (n === i ? { ...l, ...part } : l)) });
  return (
    <fieldset className="vp-form" disabled={busy || !canSave}>
      <h2>Creator profile</h2>
      <p>This page is public once saved. Its picture is your organization’s logo.</p>
      <div className="vp-fields">
        <Field label="Name" value={form.name} set={(v) => edit({ ...form, name: v.slice(0, 160) })} />
        <Field
          label="Web address: /creators/…"
          value={form.handle}
          set={(v) => edit({ ...form, handle: v.toLowerCase().replace(/[^a-z0-9-]/g, "").slice(0, 40) })}
        />
      </div>
      <Field
        large
        label="Biography"
        value={form.bio}
        set={(v) => edit({ ...form, bio: v.slice(0, 2000) })}
      />
      {form.links.map((l, i) => (
        <div className="vp-tools" key={i}>
          <Field label="Link name" value={l.label} set={(label) => link(i, { label })} />
          <Field label="Link address (https://…)" value={l.url} set={(url) => link(i, { url })} />
          <button
            onClick={() => edit({ ...form, links: form.links.filter((_, n) => n !== i) })}
          >
            Remove link
          </button>
        </div>
      ))}
      <div className="vp-tools">
        {form.links.length < 8 && (
          <button
            onClick={() => edit({ ...form, links: [...form.links, { label: "", url: "https://" }] })}
          >
            Add link
          </button>
        )}
        <button
          className="vp-main"
          disabled={!form.name.trim() || form.handle.length < 4}
          onClick={() =>
            void run(() => architectFetch(`${home}/profile`, json("PUT", form)), "Profile saved")
          }
        >
          Save profile
        </button>
        {initial && (
          <Link href={`/creators/${initial.handle}`} target="_blank">
            Open public page
          </Link>
        )}
      </div>
      {!canSave && <p>Changing this needs someone who can approve content.</p>}
    </fieldset>
  );
}

export function Dashboard({
  organization,
  data,
  universes,
  universe,
  start,
  can,
}: {
  organization: { id: string; name: string };
  data: Schema["Overview"];
  universes: { id: string; name: string }[];
  universe: string;
  start: Tab;
  can: Can;
}) {
  const home = `organizations/${organization.id}/publishing`;
  const [tab, open] = useState<Tab>(start in tabs ? start : "works");
  const [state, filter] = useState("");
  const [kind, format] = useState("");
  const [world, within] = useState(universe);
  const [making, make] = useState(false);
  const { busy, note, error, run } = useRun();
  const shown = data.publications.filter(
    (p) =>
      (!state || stateOf(p) === state) &&
      (!kind || p.kind === kind) &&
      (!world || p.universe_id === world),
  );
  return (
    <div className="vp pb page-shell">
      <header className="vp-header">
        <div>
          <small>Release floor / {organization.name}</small>
          <h1>Publishing</h1>
        </div>
        {can.create && !making && (
          <button
            className="vp-main"
            disabled={!universes.length}
            onClick={() => {
              open("works");
              make(true);
            }}
          >
            + New publication
          </button>
        )}
      </header>
      <nav aria-label="Publishing">
        {Object.entries(tabs)
          .filter(([k]) => k !== "moderation" || can.review)
          .map(([k, v]) => (
            <button
              key={k}
              aria-current={tab === k ? "page" : undefined}
              onClick={() => open(k as Tab)}
            >
              {v}
              {k === "moderation" && data.open_reports > 0 && ` (${data.open_reports})`}
            </button>
          ))}
      </nav>
      <p role="status">{note}</p>
      {error && <p role="alert">{error}</p>}
      {tab === "works" && (
        <>
          {making && (
            <New
              universes={universes}
              universe={world}
              author={data.profile?.name ?? organization.name}
              run={run}
              busy={busy}
            />
          )}
          <div className="pb-filters">
            <Select
              label="Status"
              empty="All"
              value={state}
              items={["Draft", "Published", "Scheduled", "Archived", "Blocked"].map((id) => ({
                id,
                name: id,
              }))}
              set={filter}
            />
            <Select
              label="Format"
              empty="All"
              value={kind}
              items={Object.entries(KINDS).map(([id, name]) => ({ id, name }))}
              set={format}
            />
            <Select label="Universe" empty="All" value={world} items={universes} set={within} />
          </div>
          {shown.map((p) => (
            <Link
              className="vp-row"
              key={p.id}
              href={`/universes/${p.universe_id}/publishing/${p.id}`}
            >
              <small>{stateOf(p)}</small>
              <h2>{p.title}</h2>
              <span>
                {KINDS[p.kind]} · {p.chapters} {p.chapters === 1 ? "chapter" : "chapters"}
                {p.status === "published" && ` · ${p.visibility}`}
              </span>
            </Link>
          ))}
          {!shown.length && (
            <p>
              {data.publications.length
                ? "Nothing matches these filters."
                : "No publications yet. Create one from finished work in your studios."}
            </p>
          )}
          {!universes.length && <Link href="/universes">Create a universe first →</Link>}
        </>
      )}
      {tab === "analytics" && <Analytics home={home} />}
      {tab === "moderation" && can.review && <Moderation home={home} run={run} busy={busy} />}
      {tab === "profile" && (
        <Profile
          home={home}
          initial={data.profile}
          organization={organization.name}
          canSave={can.approve}
          run={run}
          busy={busy}
        />
      )}
    </div>
  );
}
