"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { readingFetch, type Schema } from "./client";
import { CreatorLink, Cover } from "./works";

type Item = Schema["LibraryItem"];

function Row({ item, action }: { item: Item; action?: React.ReactNode }) {
  const to = `/read/${item.work.slug}${item.chapter_id ? `/${item.chapter_id}` : ""}`;
  return (
    <li>
      <Link href={item.bookmark_id && item.chapter_id ? `${to}?at=${item.position}` : to}>
        <Cover work={item.work} size={64} />
        <span>
          <strong>{item.work.title}</strong>
          {item.chapter && <small>{item.chapter}</small>}
          {item.chapter_id && (
            <small>{item.completed ? "Finished" : `${Math.round(item.position * 100)}%`}</small>
          )}
        </span>
      </Link>
      {action}
    </li>
  );
}

export function Library({ data }: { data: Schema["Library"] }) {
  const router = useRouter();
  const [reader, edit] = useState(data.reader);
  const [note, say] = useState("");
  const run = async (fn: () => Promise<void>, done = "") => {
    try {
      await fn();
      say(done);
      router.refresh();
    } catch (e) {
      say((e as Error).message);
    }
  };
  const seen = new Set<string>();
  const latest = data.history.filter(
    (h) => !h.completed && !seen.has(h.work.slug) && seen.add(h.work.slug),
  );
  return (
    <>
      <h1>Library</h1>
      <p role="status">{note}</p>
      <section className="rd-list">
        <h2>Continue reading</h2>
        {!latest.length && (
          <p>
            Nothing in progress. <Link href="/discover">Find something to read</Link>
          </p>
        )}
        <ul>
          {latest.map((h) => (
            <Row key={h.work.slug} item={h} />
          ))}
        </ul>
      </section>
      <section className="rd-list">
        <h2>Bookmarks</h2>
        {!data.bookmarks.length && <p>No bookmarks yet.</p>}
        <ul>
          {data.bookmarks.map((b) => (
            <Row
              key={b.bookmark_id}
              item={b}
              action={
                <button
                  aria-label={`Remove bookmark in ${b.work.title}`}
                  onClick={() =>
                    void run(() => readingFetch(`library/bookmarks/${b.bookmark_id}`, "DELETE"))
                  }
                >
                  Remove
                </button>
              }
            />
          ))}
        </ul>
      </section>
      <section className="rd-list">
        <h2>Following</h2>
        {!data.following.length && <p>You are not following anyone yet.</p>}
        <div className="rd-people">
          {data.following.map((c) => (
            <CreatorLink key={c.handle} creator={c} />
          ))}
        </div>
      </section>
      <section className="rd-list">
        <h2>History</h2>
        {!data.history.length && <p>No reading history.</p>}
        <ul>
          {data.history.map((h) => (
            <Row key={h.chapter_id} item={h} />
          ))}
        </ul>
        <p>Chapters a creator has withdrawn are kept but not listed. Clearing removes them too.</p>
        <div className="rd-tools">
          <button
            onClick={() =>
              confirm("Clear your reading history and saved places?") &&
              void run(() => readingFetch("library/history", "DELETE"), "History cleared")
            }
          >
            Clear history
          </button>
          <button
            onClick={() =>
              confirm("Remove every bookmark and saved work?") &&
              void run(() => readingFetch("library/bookmarks", "DELETE"), "Bookmarks removed")
            }
          >
            Remove all bookmarks
          </button>
        </div>
      </section>
      <section className="rd-list">
        <h2>Privacy and settings</h2>
        <form
          className="rd-form"
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => readingFetch("library/settings", "PUT", reader), "Settings saved");
          }}
        >
          <label>
            Name shown on your comments
            <input
              required
              maxLength={80}
              value={reader.name}
              onChange={(e) => edit({ ...reader, name: e.target.value })}
            />
          </label>
          <label className="rd-check">
            <input
              type="checkbox"
              checked={reader.keep_history}
              onChange={(e) => edit({ ...reader, keep_history: e.target.checked })}
            />
            Keep my reading history and place
          </label>
          <label className="rd-check">
            <input
              type="checkbox"
              checked={reader.show_mature}
              onChange={(e) => edit({ ...reader, show_mature: e.target.checked })}
            />
            I am an adult. Show mature work
          </label>
          <p>
            Creators see how many people read each chapter, never who. With history off, reads are
            still counted, without a link to your account.
          </p>
          <button>Save settings</button>
        </form>
      </section>
    </>
  );
}
