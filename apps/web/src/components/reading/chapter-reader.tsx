"use client";
import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { readingFetch, saving, type ReadChapter } from "./client";

type Mode = "single" | "double" | "scroll";
const clamp = (n: number) => Math.min(1, Math.max(0, n));

export function ChapterReader({
  slug,
  data,
  signedIn,
  start,
  version,
}: {
  slug: string;
  data: ReadChapter;
  signedIn: boolean;
  start: number;
  /** A team preview of one version. Previews are never counted. */
  version?: string;
}) {
  const { chapter, chapters, format, pages } = data;
  const base = `works/${slug}/chapters/${chapter.id}`;
  const src = (name: string | number) =>
    `/api/reading/${base}/media/${name}?version=${data.version_id}`;
  const at = chapters.findIndex((c) => c.id === chapter.id);
  const previous = chapters[at - 1],
    next = chapters[at + 1];
  const rtl = data.direction === "rtl";

  const root = useRef<HTMLDivElement>(null);
  const flow = useRef<HTMLDivElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const place = useRef(start);
  const furthest = useRef(start);
  const sent = useRef<number | null>(null);
  const [mode, setMode] = useState<Mode>(data.vertical ? "scroll" : "single");
  const [page, turn] = useState(() =>
    Math.min(Math.max(0, Math.round(start * pages.length) - 1), Math.max(0, pages.length - 1)),
  );
  const [paper, setPaper] = useState(false);
  const [size, setSize] = useState(19);
  const [percent, show] = useState(Math.round(start * 100));
  const [note, say] = useState("");
  const [full, setFull] = useState(false);
  const scrolling = format === "text" || (format === "pages" && mode === "scroll");
  const paged = format === "pages" && mode !== "scroll";
  const step = mode === "double" ? 2 : 1;

  const move = useCallback((value: number) => {
    place.current = clamp(value);
    furthest.current = Math.max(furthest.current, place.current);
    show(Math.round(place.current * 100));
  }, []);

  const save = useCallback(
    (leaving = false) => {
      // Scrolling back up to leave a chapter must not lose the place.
      const value = scrolling ? furthest.current : place.current;
      if (version || !format || sent.current === value) return;
      sent.current = value;
      saving.last = readingFetch(`${base}/progress`, "PUT", { position: value }, leaving).catch(
        () => {
          sent.current = null;
        },
      );
    },
    [base, format, version, scrolling],
  );

  // Two seconds on the page counts as opening it.
  useEffect(() => {
    const first = setTimeout(() => save(), 2000);
    const often = setInterval(() => sent.current !== null && save(), 4000);
    const leave = () =>
      document.visibilityState === "hidden" && sent.current !== null && save(true);
    document.addEventListener("visibilitychange", leave);
    return () => {
      clearTimeout(first);
      clearInterval(often);
      document.removeEventListener("visibilitychange", leave);
      if (sent.current !== null) save(true);
    };
  }, [save]);

  useEffect(() => {
    if (!scrolling) return;
    // Count from here, not from the furthest page of another layout.
    furthest.current = place.current;
    // Changing full screen scrolls things before `jump` restores the place.
    let shown = document.fullscreenElement;
    const changing = () => document.fullscreenElement !== shown;
    const measure = () => {
      if (changing()) return;
      const box = flow.current?.getBoundingClientRect();
      if (box?.height) move((window.innerHeight - box.top) / box.height);
    };
    const jump = () => {
      shown = document.fullscreenElement;
      const box = flow.current?.getBoundingClientRect();
      if (!box || place.current <= 0) return;
      const top = box.top + box.height * place.current - window.innerHeight;
      (document.fullscreenElement ?? window).scrollBy({ top });
    };
    jump();
    measure();
    // A new width reflows the chapter, so return to the same place in it.
    let width = window.innerWidth;
    const resize = () => {
      if (window.innerWidth === width) return;
      width = window.innerWidth;
      if (!changing()) jump();
    };
    // Full screen scrolls the reader itself, and scroll events do not bubble.
    const options = { passive: true, capture: true };
    window.addEventListener("scroll", measure, options);
    window.addEventListener("resize", resize);
    document.addEventListener("fullscreenchange", jump);
    return () => {
      window.removeEventListener("scroll", measure, options);
      window.removeEventListener("resize", resize);
      document.removeEventListener("fullscreenchange", jump);
    };
  }, [scrolling, move]);

  useEffect(() => {
    if (paged) move(Math.min(page + step, pages.length) / pages.length);
  }, [paged, page, step, pages.length, move]);

  const go = useCallback(
    (by: number) =>
      turn((p) => (p + by < 0 ? 0 : p + by >= pages.length ? p : p + by)),
    [pages.length],
  );
  useEffect(() => {
    if (!paged) return;
    const key = (e: KeyboardEvent) => {
      if (e.target instanceof Element && e.target.closest("input, select, textarea, audio")) return;
      const forward = rtl ? "ArrowLeft" : "ArrowRight",
        back = rtl ? "ArrowRight" : "ArrowLeft";
      if (e.key === forward) go(step);
      else if (e.key === back) go(-step);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [paged, rtl, step, go]);

  useEffect(() => {
    const change = () => setFull(document.fullscreenElement === root.current);
    document.addEventListener("fullscreenchange", change);
    return () => document.removeEventListener("fullscreenchange", change);
  }, []);

  const mark = async () => {
    try {
      await readingFetch(`works/${slug}/bookmark`, "PUT", {
        chapter_id: chapter.id,
        position: place.current,
      });
      say(`Bookmarked at ${Math.round(place.current * 100)}%`);
    } catch (e) {
      say((e as Error).message);
    }
  };
  const ends = (
    <nav className="rd-ends" aria-label="Chapters">
      {previous ? (
        <Link href={`/read/${slug}/${previous.id}`}>← {previous.title}</Link>
      ) : (
        <span />
      )}
      <Link href={`/read/${slug}`}>All chapters</Link>
      {next ? <Link href={`/read/${slug}/${next.id}`}>{next.title} →</Link> : <span />}
    </nav>
  );
  const shown = pages.slice(page, page + step).map((p, i) => ({ ...p, n: page + i }));

  return (
    <div ref={root} className={`rd-reader${paper ? " rd-paper" : ""}`}>
      <header className="rd-bar">
        <Link href={`/read/${slug}`}>← {data.work}</Link>
        <strong>
          {chapter.number && `${chapter.number}. `}
          {chapter.title}
        </strong>
        <div className="rd-tools">
          {format === "pages" && !data.vertical && (
            <select
              aria-label="Page layout"
              value={mode}
              onChange={(e) => {
                const to = e.target.value as Mode;
                if (mode === "scroll")
                  turn(
                    Math.min(
                      pages.length - 1,
                      Math.max(0, Math.ceil(place.current * pages.length) - 1),
                    ),
                  );
                setMode(to);
              }}
            >
              <option value="single">One page</option>
              <option value="double">Two pages</option>
              <option value="scroll">Scroll</option>
            </select>
          )}
          {format === "text" && (
            <>
              <button aria-label="Smaller text" onClick={() => setSize((s) => Math.max(15, s - 2))}>
                A−
              </button>
              <button aria-label="Larger text" onClick={() => setSize((s) => Math.min(29, s + 2))}>
                A+
              </button>
            </>
          )}
          {format && format !== "video" && (
            <button aria-pressed={!paper} onClick={() => setPaper(!paper)}>
              Dark
            </button>
          )}
          {format && signedIn && !version && <button onClick={mark}>Bookmark</button>}
          {format && format !== "video" && (
            <button
              onClick={() =>
                full
                  ? void document.exitFullscreen()
                  : void root.current?.requestFullscreen?.().catch(() => say("Full screen is not available"))
              }
            >
              {full ? "Exit full screen" : "Full screen"}
            </button>
          )}
        </div>
      </header>
      {version && <p className="rd-note">Preview. Readers may see a different version.</p>}
      <p className="rd-status" role="status">
        {note}
      </p>
      {data.has_audio && (
        <audio className="rd-audio" controls preload="none" src={src("audio")}>
          <track kind="captions" />
        </audio>
      )}

      {!format && (
        <section className="rd-locked">
          <h1>This chapter is paid</h1>
          <p>
            Buying chapters is not available on Narrato yet. The creator can give your account
            access.
          </p>
          {!signedIn && (
            <Link href={`/login?next=/read/${slug}/${chapter.id}`}>Sign in if you have access</Link>
          )}
        </section>
      )}

      {format === "text" && (
        <article ref={flow} className="rd-text" style={{ fontSize: size }}>
          <h1>{chapter.title}</h1>
          {data.blocks.map((b, i) =>
            b.kind === "break" ? <hr key={i} /> : <p key={i}>{b.text}</p>,
          )}
        </article>
      )}

      {format === "pages" && mode === "scroll" && (
        <div ref={flow} className="rd-strip">
          {pages.map((p, i) => (
            <Image
              key={i}
              src={src(i)}
              alt={`Page ${i + 1}`}
              width={p.width}
              height={p.height}
              loading={i < 2 ? "eager" : "lazy"}
              unoptimized
            />
          ))}
        </div>
      )}
      {paged && (
        <>
          <div className="rd-spread" dir={rtl ? "rtl" : "ltr"} data-double={step === 2}>
            {shown.map((p) => (
              <Image
                key={p.n}
                src={src(p.n)}
                alt={`Page ${p.n + 1}`}
                width={p.width}
                height={p.height}
                loading="eager"
                unoptimized
              />
            ))}
            <button
              className="rd-tap rd-tap-start"
              aria-label="Previous page"
              disabled={page === 0}
              onClick={() => go(-step)}
            />
            <button
              className="rd-tap rd-tap-end"
              aria-label="Next page"
              disabled={page + step >= pages.length}
              onClick={() => go(step)}
            />
          </div>
          <label className="rd-pager">
            Page {page + 1}
            {shown.length > 1 && `–${page + 2}`} of {pages.length}
            <input
              type="range"
              dir={rtl ? "rtl" : "ltr"}
              min={0}
              max={pages.length - 1}
              value={page}
              onChange={(e) => turn(Number(e.target.value))}
            />
          </label>
        </>
      )}

      {format === "video" && (
        <figure className="rd-video">
          <video
            ref={video}
            controls
            playsInline
            preload="metadata"
            src={src("video")}
            onLoadedMetadata={(e) => {
              if (start > 0 && start < 0.98)
                e.currentTarget.currentTime = start * e.currentTarget.duration;
            }}
            onTimeUpdate={(e) => {
              const v = e.currentTarget;
              if (v.duration && !v.paused) move(v.currentTime / v.duration);
            }}
            onEnded={() => {
              move(1);
              save();
            }}
          >
            <track kind="captions" />
          </video>
          <figcaption>
            <button onClick={() => video.current && (video.current.currentTime -= 10)}>
              Back 10s
            </button>
            <button onClick={() => video.current && (video.current.currentTime += 10)}>
              Forward 10s
            </button>
            <label>
              Speed{" "}
              <select
                defaultValue="1"
                onChange={(e) => {
                  if (video.current) video.current.playbackRate = Number(e.target.value);
                }}
              >
                {["0.5", "0.75", "1", "1.25", "1.5", "2"].map((s) => (
                  <option key={s} value={s}>
                    {s}×
                  </option>
                ))}
              </select>
            </label>
          </figcaption>
        </figure>
      )}
      {format && (
        <progress className="rd-progress" max={100} value={percent} aria-label="Reading progress" />
      )}
      {ends}
    </div>
  );
}
