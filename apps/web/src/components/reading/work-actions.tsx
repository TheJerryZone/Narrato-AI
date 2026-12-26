"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { dateText, readingFetch, type Schema, type WorkPage } from "./client";

const REASONS = {
  spam: "Spam",
  harassment: "Harassment",
  sexual: "Sexual content",
  violence: "Violence",
  copyright: "Copyright",
  other: "Something else",
};

export function FollowButton({
  handle,
  following,
  signedIn,
  back,
}: {
  handle: string;
  following: boolean;
  signedIn: boolean;
  back: string;
}) {
  const router = useRouter();
  const [on, set] = useState(following);
  const [error, fail] = useState("");
  return (
    <>
      <button
        aria-pressed={on}
        onClick={async () => {
          if (!signedIn) return router.push(`/login?next=${encodeURIComponent(back)}`);
          try {
            await readingFetch(`creators/${handle}/follow`, on ? "DELETE" : "PUT");
            set(!on);
            router.refresh();
          } catch (e) {
            fail((e as Error).message);
          }
        }}
      >
        {on ? "Following" : "Follow"}
      </button>
      {error && <span role="alert">{error}</span>}
    </>
  );
}

function Report({
  slug,
  comment,
  done,
}: {
  slug: string;
  comment?: string;
  done: (message: string) => void;
}) {
  const [reason, pick] = useState<keyof typeof REASONS>("spam");
  const [detail, write] = useState("");
  return (
    <form
      className="rd-form"
      onSubmit={async (e) => {
        e.preventDefault();
        try {
          await readingFetch(`works/${slug}/reports`, "POST", {
            reason,
            detail,
            comment_id: comment ?? null,
          });
          done("Report sent to the creator");
        } catch (x) {
          done((x as Error).message);
        }
      }}
    >
      <label>
        Reason
        <select value={reason} onChange={(e) => pick(e.target.value as typeof reason)}>
          {Object.entries(REASONS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <label>
        Details
        <textarea maxLength={1000} value={detail} onChange={(e) => write(e.target.value)} />
      </label>
      <button>Send report</button>
    </form>
  );
}

export function WorkActions({ slug, page }: { slug: string; page: WorkPage }) {
  const router = useRouter();
  const [liked, like] = useState(page.liked);
  const [saved, keep] = useState(page.saved);
  const [likes, count] = useState(page.likes);
  const [report, open] = useState(false);
  const [note, say] = useState("");
  const login = `/login?next=/read/${slug}`;
  const flip = async (what: "like" | "bookmark", on: boolean) => {
    if (!page.signed_in) return router.push(login);
    try {
      await readingFetch(
        `works/${slug}/${what}`,
        on ? "DELETE" : "PUT",
        what === "bookmark" && !on ? {} : undefined,
      );
      if (what === "like") {
        like(!on);
        count((n) => n + (on ? -1 : 1));
      } else keep(!on);
    } catch (e) {
      say((e as Error).message);
    }
  };
  return (
    <>
      <div className="rd-tools">
        <button aria-pressed={liked} onClick={() => void flip("like", liked)}>
          {liked ? "Liked" : "Like"} · {likes}
        </button>
        <button aria-pressed={saved} onClick={() => void flip("bookmark", saved)}>
          {saved ? "In library" : "Save to library"}
        </button>
        <button
          aria-expanded={report}
          onClick={() => (page.signed_in ? open(!report) : router.push(login))}
        >
          Report
        </button>
      </div>
      {report && (
        <Report
          slug={slug}
          done={(m) => {
            say(m);
            open(false);
          }}
        />
      )}
      <p role="status">{note}</p>
    </>
  );
}

export function MatureGate({ slug, signedIn }: { slug: string; signedIn: boolean }) {
  const router = useRouter();
  const [error, fail] = useState("");
  return (
    <section className="rd-locked">
      <h2>Mature work</h2>
      <p>This work is marked for adults.</p>
      {signedIn ? (
        <button
          onClick={async () => {
            try {
              const { reader } = await readingFetch<Schema["Library"]>("library");
              await readingFetch("library/settings", "PUT", { ...reader, show_mature: true });
              router.refresh();
            } catch (e) {
              fail((e as Error).message);
            }
          }}
        >
          I am an adult. Show mature work
        </button>
      ) : (
        <Link href={`/login?next=/read/${slug}`}>Sign in to continue</Link>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

export function Comments({
  slug,
  chapter,
  open,
  signedIn,
}: {
  slug: string;
  chapter?: string;
  open: boolean;
  signedIn: boolean;
}) {
  const path = `works/${slug}/comments`;
  const [items, list] = useState<Schema["CommentRead"][] | null>(null);
  const [body, write] = useState("");
  const [note, say] = useState("");
  const [flag, report] = useState("");
  const [busy, wait] = useState(false);
  const load = () =>
    readingFetch<Schema["CommentRead"][]>(
      path + (chapter ? `?chapter_id=${chapter}` : ""),
    ).then(list, (e: Error) => say(e.message));
  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, chapter]);
  return (
    <section className="rd-comments">
      <h2>Comments</h2>
      {!open && <p>Comments are closed.</p>}
      {open && !signedIn && (
        <Link href={`/login?next=/read/${slug}${chapter ? `/${chapter}` : ""}`}>
          Sign in to comment
        </Link>
      )}
      {open && signedIn && (
        <form
          className="rd-form"
          onSubmit={async (e) => {
            e.preventDefault();
            wait(true);
            try {
              await readingFetch(path, "POST", { body, chapter_id: chapter ?? null });
              write("");
              say("");
              await load();
            } catch (x) {
              say((x as Error).message);
            } finally {
              wait(false);
            }
          }}
        >
          <label>
            Your comment
            <textarea
              required
              maxLength={2000}
              value={body}
              onChange={(e) => write(e.target.value)}
            />
          </label>
          <button disabled={busy || !body.trim()}>Post</button>
        </form>
      )}
      <p role="status">{note}</p>
      {items?.length === 0 && open && <p>No comments yet.</p>}
      <ul>
        {items?.map((c) => (
          <li key={c.id}>
            <strong>{c.name}</strong> <small>{dateText(c.created_at)}</small>
            <p>{c.body}</p>
            {c.mine ? (
              <button
                onClick={() =>
                  void readingFetch(`${path}/${c.id}`, "DELETE").then(load, (e: Error) =>
                    say(e.message),
                  )
                }
              >
                Delete
              </button>
            ) : (
              signedIn && (
                <button onClick={() => report(flag === c.id ? "" : c.id)}>Report</button>
              )
            )}
            {flag === c.id && (
              <Report
                slug={slug}
                comment={c.id}
                done={(m) => {
                  say(m);
                  report("");
                }}
              />
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
