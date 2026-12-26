"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { Choices, Field, Picture, Select } from "../visual/fields";
import {
  Media,
  Range,
  Seconds,
  ShotPicker,
  images,
  post,
  provider,
  type Desk,
} from "./desk";
import {
  addClip,
  clip,
  clock,
  findClip,
  shotStart,
  total,
  type Reel,
  type Schema,
} from "./reel";

type Take = Schema["MotionTakeRead"];
function useBlob(path: string | null) {
  const [url, set] = useState<string | null>(null);
  const [failed, fail] = useState(false);
  useEffect(() => {
    if (!path) return;
    let live = true,
      made = "";
    fetch(`/api/architect/${path}`)
      .then((r) => (r.ok ? r.blob() : Promise.reject(r)))
      .then((blob) => {
        if (!live) return;
        made = URL.createObjectURL(blob);
        set(made);
      })
      .catch(() => live && fail(true));
    return () => {
      live = false;
      if (made) URL.revokeObjectURL(made);
    };
  }, [path]);
  return { url, failed };
}
function Film({ path, kind }: { path: string; kind: string }) {
  const { url, failed } = useBlob(path);
  if (failed) return <p role="alert">This preview could not be loaded.</p>;
  if (!url) return <p>Loading preview…</p>;
  return kind === "video" || kind === "mp4" ? (
    <video controls playsInline src={url} />
  ) : (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={url} alt="Result preview" />
  );
}

export function Motion({ d }: { d: Desk }) {
  const caps = provider(d, "video"),
    list = (k: string) => (caps?.capabilities[k] as string[]) ?? [];
  const [r, set] = useState({
    kind: "video" as "image" | "video",
    prompt: "",
    avoid: "",
    start_id: null as string | null,
    end_id: null as string | null,
    references: [] as string[],
    seconds: 5,
    resolution: "720p",
    aspect: d.reel.height > d.reel.width ? "9:16" : "16:9",
    intensity: 0.5,
    ...(d.draft as object),
  });
  const [style, show] = useState("");
  const alter = (delta: Partial<typeof r>) => set({ ...r, ...delta });
  const tool = provider(d, r.kind);
  const options = images(d).map((a) => ({
    id: a.id,
    name: a.title || a.original_filename,
  }));
  const decide = (t: Take, approve: boolean) =>
    void d.action(async () => {
      await architectFetch(`${d.path}/generations/${t.id}/review`, {
        method: "POST",
        body: JSON.stringify({ approve }),
      });
    }, true);
  return (
    <>
      <Media
        d={d}
        set={(a) => a.content_type.startsWith("video/") && placeVideo(d, a.id, a.title)}
      />
      {d.assets
        .filter((a) => a.content_type.startsWith("video/"))
        .map((a) => (
          <button
            key={a.id}
            disabled={!d.edit}
            onClick={() => placeVideo(d, a.id, a.title || a.original_filename)}
          >
            Place {a.title || a.original_filename} at playhead
          </button>
        ))}
      <h3>New take</h3>
      <Choices
        label="Make"
        value={r.kind}
        list={["video", "image"]}
        set={(v) => alter({ kind: v as typeof r.kind })}
      />
      {tool?.last_error && (
        <p role="alert">The last {r.kind} request failed: {tool.last_error}</p>
      )}
      <ShotPicker d={d} />
      <button
        disabled={d.dirty}
        onClick={() =>
          void d.action(async () => {
            const b = await post<Schema["GenerationBrief"]>(d, "brief", {
              kind: r.kind,
              shot_id: d.shot?.id ?? null,
            });
            show(b.style);
            alter({
              prompt: b.prompt,
              avoid: b.avoid,
              references: b.references.slice(0, 6),
            });
          })
        }
      >
        {d.dirty ? "Save to fill from the shot" : "Fill from shot and approved references"}
      </button>
      <Field large label="Prompt" value={r.prompt} set={(prompt) => alter({ prompt })} />
      <Field
        large
        label="Avoid (sent as written guidance; the model may not follow it)"
        value={r.avoid}
        set={(avoid) => alter({ avoid })}
      />
      {style && (
        <details>
          <summary>Style instructions sent with this take</summary>
          <p>{style}</p>
        </details>
      )}
      <Select
        label={r.kind === "video" ? "Start frame" : "Image to work from"}
        empty="None"
        value={r.start_id}
        items={options}
        set={(id) => alter({ start_id: id || null, ...(id ? {} : { end_id: null }) })}
      />
      {r.kind === "video" && (
        <>
          {!!caps?.capabilities.end_frame && r.start_id && (
            <Select
              label="End frame"
              empty="None"
              value={r.end_id}
              items={options}
              set={(id) => alter({ end_id: id || null })}
            />
          )}
          <Seconds
            label="Length"
            value={r.seconds * 1000}
            min={Number(caps?.capabilities.min_seconds ?? 1) * 1000}
            max={
              Number(
                caps?.capabilities[r.end_id ? "end_frame_max_seconds" : "max_seconds"] ??
                  60,
              ) * 1000
            }
            set={(ms) => alter({ seconds: Math.round(ms / 1000) })}
          />
          <Choices
            label="Resolution"
            value={r.resolution}
            list={list("resolutions").length ? list("resolutions") : ["720p"]}
            set={(resolution) => alter({ resolution })}
          />
          <Range
            label="Motion intensity"
            value={r.intensity}
            set={(intensity) => alter({ intensity })}
          />
        </>
      )}
      <Choices
        label="Aspect"
        value={r.aspect}
        list={r.kind === "video" && list("aspects").length ? list("aspects") : ["16:9", "9:16", "1:1", "4:3"]}
        set={(aspect) => alter({ aspect })}
      />
      <Select
        label="Add reference"
        empty="Choose artwork…"
        items={options.filter((o) => !r.references.includes(o.id))}
        set={(id) =>
          id &&
          r.references.length < 6 &&
          alter({ references: [...r.references, id] })
        }
      />
      <div className="vp-grid">
        {r.references.map((id) => (
          <button
            key={id}
            aria-label="Remove reference"
            onClick={() => alter({ references: r.references.filter((x) => x !== id) })}
          >
            <Picture world={d.world} id={id} alt="Reference" /> Remove
          </button>
        ))}
      </div>
      <button
        className="vp-main"
        disabled={!tool?.configured || !r.prompt.trim() || d.dirty || !d.edit}
        onClick={() =>
          void d.action(async () => {
            await post(d, "generations", { ...r, shot_id: d.shot?.id ?? null });
          }, true)
        }
      >
        {!tool?.configured
          ? `No ${r.kind} provider connected`
          : d.dirty
            ? "Save before generating"
            : `Generate ${r.kind}`}
      </button>
      <h3>Takes</h3>
      {!d.studio.generations.length && <p>No takes yet.</p>}
      {d.studio.generations.map((t) => (
        <div key={t.id} className="ms-shot ms-take">
          <small>
            {t.kind} · {t.status} · {t.model} · attempt {t.attempts}
            {t.cost && ` · ${t.cost}`}
          </small>
          {t.error && <p role="alert">{t.error}</p>}
          {t.status === "pending" && (
            <>
              <Film path={`${d.path}/generations/${t.id}`} kind={t.kind} />
              {d.world.can.approve ? (
                <div className="vp-tools">
                  <button className="vp-main" onClick={() => decide(t, true)}>
                    Approve
                  </button>
                  <button onClick={() => decide(t, false)}>Reject</button>
                </div>
              ) : (
                <p>Waiting for someone who can approve content.</p>
              )}
              {(d.world.can.review || d.edit) && provider(d, "inspection")?.configured && (
                <button
                  onClick={() => {
                    void d.action(async () => {
                      await post(d, "inspect", { generation_id: t.id });
                    }, true);
                    d.go("check");
                  }}
                >
                  Check for visual drift
                </button>
              )}
            </>
          )}
          {t.result_id && (
            <>
              <Film
                path={`universes/${d.world.id}/assets/${t.result_id}/content`}
                kind={t.kind}
              />
              <button
                disabled={!d.edit}
                onClick={() =>
                  t.kind === "video"
                    ? placeVideo(
                        d,
                        t.result_id!,
                        "Generated clip",
                        t.shot_id,
                        Number(t.settings.seconds) * 1000,
                      )
                    : placeStill(d, t.result_id!, t.shot_id)
                }
              >
                Place on timeline as a new layer
              </button>
            </>
          )}
          <details>
            <summary>Request</summary>
            <p>{t.prompt}</p>
          </details>
          <button
            onClick={() => {
              alter({ kind: t.kind as "image" | "video", ...(t.settings as Partial<typeof r>) });
              if (t.shot_id) d.pick(t.shot_id);
            }}
          >
            {t.status === "failed" ? "Load to retry" : "Load these settings"}
          </button>
        </div>
      ))}
    </>
  );
}
function spot(d: Desk, id?: string | null) {
  const s = d.reel.shots.find((x) => x.id === id);
  return s
    ? { at: shotStart(d.reel.shots, s.id), length: s.duration, shot_id: s.id }
    : { at: Math.min(d.transport.time, 590000), length: 3000, shot_id: null };
}
function placeStill(d: Desk, asset_id: string, shot?: string | null) {
  const { at, length, shot_id } = spot(d, shot);
  const c = clip("Generated image", at, length, { asset_id, shot_id });
  d.change(addClip(d.reel, "image", c));
  d.select(c.id);
}
function placeVideo(
  d: Desk,
  asset_id: string,
  title: string,
  shot?: string | null,
  known?: number,
) {
  void d.action(async () => {
    const { at, shot_id } = spot(d, shot);
    const node = document.createElement("video");
    node.preload = "metadata";
    node.src = `/api/architect/universes/${d.world.id}/assets/${asset_id}/content`;
    const length = await new Promise<number>((done, reject) => {
      node.onloadedmetadata = () =>
        done(Number.isFinite(node.duration) ? node.duration * 1000 : (known ?? 5000));
      node.onerror = () => reject(Error("This browser cannot read that video file."));
    });
    const c = clip(title || "Video", at, Math.max(40, Math.min(length, 600000 - at)), {
      asset_id,
      shot_id,
    });
    d.change(addClip(d.reel, "video", c));
    d.select(c.id);
  });
}

export function Guardian({ d }: { d: Desk }) {
  const [note, write] = useState("");
  const [advice, hear] = useState("");
  const hit = findClip(d.reel, d.clip);
  const look = hit && ["video", "image", "character", "background"].includes(hit.track.kind);
  const allowed = (d.edit || d.world.can.review) && !d.dirty;
  const run = (data: object) =>
    void d.action(async () => {
      const reply = await post<Schema["InspectReply"]>(d, "inspect", data);
      hear(`${reply.advice} Found ${reply.findings}.`);
    }, true);
  const decide = (target: string, action: string) =>
    void d.action(async () => {
      await post(d, "review", { target, action });
    }, true);
  return (
    <>
      {d.dirty && <p>Save your changes to run checks.</p>}
      <div className="vp-tools">
        <button disabled={!allowed} onClick={() => run({})}>
          Check timing and shots
        </button>
        <button
          className="vp-main"
          disabled={!allowed || !look || !provider(d, "inspection")?.configured}
          onClick={() => run({ clip_id: d.clip })}
        >
          {look ? `Inspect ${hit.clip.title}` : "Select a picture or video clip to inspect"}
        </button>
      </div>
      <p>
        Clip inspection sends up to eight frames and the approved references to the vision
        model. It can miss problems between those frames. Nothing is replaced for you.
      </p>
      {advice && <p role="status">{advice}</p>}
      {d.studio.findings.map((f) => (
        <div key={f.id} className="ms-shot">
          <small>
            {f.at_ms !== null ? clock(f.at_ms) : "Project"} · {f.status} · {f.origin} · v
            {f.version}
          </small>
          <p>{f.evidence}</p>
          <p>{f.remedy}</p>
          <div className="vp-tools">
            {f.at_ms !== null && (
              <button
                onClick={() => {
                  d.transport.seek(f.at_ms!);
                  if (findClip(d.reel, f.clip_id)) d.select(f.clip_id);
                }}
              >
                Go to moment
              </button>
            )}
            {f.status === "open" && (
              <>
                <button
                  onClick={() => {
                    if (f.shot_id) d.pick(f.shot_id);
                    d.prepare({ kind: "video", avoid: f.evidence, prompt: f.remedy });
                    d.go("motion");
                  }}
                >
                  Set up a new take
                </button>
                {d.world.can.approve && (
                  <>
                    <button onClick={() => decide(f.id, "correct")}>Mark corrected</button>
                    <button onClick={() => decide(f.id, "dismiss")}>Dismiss</button>
                  </>
                )}
              </>
            )}
          </div>
        </div>
      ))}
      {allowed && (
        <>
          <Field large label="Note a problem at the playhead" value={note} set={write} />
          <button
            disabled={!note.trim()}
            onClick={() =>
              void d.action(async () => {
                await post(d, "findings", {
                  evidence: note,
                  at_ms: Math.round(d.transport.time),
                  clip_id: d.clip,
                });
                write("");
              }, true)
            }
          >
            Add note
          </button>
        </>
      )}
    </>
  );
}

const sizes: Record<string, [number, number]> = {
  "16:9 landscape": [1280, 720],
  "9:16 vertical": [720, 1280],
  "1:1 square": [1080, 1080],
  "4:3 classic": [1280, 960],
  "21:9 cinema": [1680, 720],
};
export function Screening({ d }: { d: Desk }) {
  const end = total(d.reel);
  const [kind, make] = useState("mp4");
  const [height, size] = useState("720");
  const [quality, grade] = useState("standard");
  const [from, open] = useState(0);
  const [to, close] = useState<number | null>(null);
  const [viewing, view] = useState("");
  const active = d.studio.renders.some((r) => ["queued", "running"].includes(r.status));
  const frame =
    Object.keys(sizes).find(
      (k) => sizes[k][0] === d.reel.width && sizes[k][1] === d.reel.height,
    ) ?? `${d.reel.width} × ${d.reel.height}`;
  return (
    <>
      <Choices
        label="Frame shape"
        value={frame}
        list={[...new Set([...Object.keys(sizes), frame])]}
        set={(v) =>
          sizes[v] && d.change({ ...d.reel, width: sizes[v][0], height: sizes[v][1] })
        }
      />
      <Choices
        label="Frames per second"
        value={String(d.reel.fps)}
        list={["12", "24", "25", "30"]}
        set={(v) => d.change({ ...d.reel, fps: Number(v) as Reel["fps"] })}
      />
      <label>
        Background
        <input
          type="color"
          value={d.reel.background}
          onChange={(e) => d.change({ ...d.reel, background: e.target.value })}
        />
      </label>
      <h3>Export</h3>
      <Choices
        label="Format"
        value={kind}
        list={["mp4", "gif"]}
        set={(v) => {
          make(v);
          if (v === "gif" && Number(height) > 480) size("480");
        }}
      />
      <Select
        label="Resolution"
        value={height}
        set={size}
        items={(kind === "gif" ? ["360", "480"] : ["360", "480", "720", "1080"]).map(
          (id) => ({ id, name: `${id}p` }),
        )}
      />
      {kind === "mp4" && (
        <Choices
          label="Quality"
          value={quality}
          list={["draft", "standard", "high"]}
          set={grade}
        />
      )}
      <Seconds label="From" value={from} max={Math.max(0, end - 40)} set={open} />
      <Seconds label="To" value={to ?? end} min={from + 40} max={Math.max(from + 40, end)} set={close} />
      {d.shot && (
        <button
          onClick={() => {
            const at = shotStart(d.reel.shots, d.shot!.id);
            open(at);
            close(at + d.shot!.duration);
          }}
        >
          Only {d.shot.title}
        </button>
      )}
      {kind === "gif" && <p>GIF exports are silent and limited to 30 seconds.</p>}
      <button
        className="vp-main"
        disabled={
          !d.edit || d.dirty || active || !end || !provider(d, "render")?.configured
        }
        onClick={() =>
          void d.action(async () => {
            await post(d, "renders", {
              kind,
              height: Number(height),
              quality,
              start: from,
              end: to,
            });
          }, true)
        }
      >
        {d.dirty ? "Save before rendering" : active ? "Rendering…" : "Render"}
      </button>
      <h3>Renders</h3>
      {!d.studio.renders.length && <p>No renders yet.</p>}
      {d.studio.renders.map((r) => (
        <div key={r.id} className="ms-shot">
          <small>
            v{r.version} · {String(r.settings.kind)} · {String(r.settings.height)}p ·{" "}
            {r.status}
            {r.size && ` · ${(r.size / 1048576).toFixed(1)} MiB`}
          </small>
          {["queued", "running"].includes(r.status) && (
            <>
              <progress max={100} value={r.progress} aria-label="Render progress" />
              {d.edit && (
                <button
                  onClick={() =>
                    void d.action(async () => {
                      await architectFetch(`${d.path}/renders/${r.id}`, {
                        method: "DELETE",
                      });
                    }, true)
                  }
                >
                  Cancel
                </button>
              )}
            </>
          )}
          {r.error && <p role="alert">{r.error}</p>}
          {r.status === "done" && (
            <>
              {viewing === r.id && (
                <Film path={`${d.path}/renders/${r.id}/file`} kind={String(r.settings.kind)} />
              )}
              <div className="vp-tools">
                <button onClick={() => view(viewing === r.id ? "" : r.id)}>
                  {viewing === r.id ? "Close" : "Watch"}
                </button>
                <a href={`/api/architect/${d.path}/renders/${r.id}/file`} download>
                  Download
                </a>
              </div>
            </>
          )}
        </div>
      ))}
    </>
  );
}

export function History({
  d,
  note,
  annotate,
}: {
  d: Desk;
  note: string;
  annotate: (s: string) => void;
}) {
  const router = useRouter();
  return (
    <>
      {d.edit && (
        <Field label="Note for the next save" value={note} set={(v) => annotate(v.slice(0, 120))} />
      )}
      {d.studio.cuts.map((c) => (
        <div key={c.version} className="vp-row">
          <span>
            v{c.version} · {c.note}
          </span>
          {d.edit && c.version !== d.studio.project.version && (
            <button
              onClick={() =>
                void d.action(async () => {
                  d.change(await architectFetch<Reel>(`${d.path}/cuts/${c.version}`));
                  annotate(`Restored v${c.version}`);
                })
              }
            >
              Load as draft
            </button>
          )}
        </div>
      ))}
      {d.world.can.approve && (
        <button
          disabled={d.dirty}
          onClick={() =>
            confirm("Archive this animation? You can reopen it from the shelf.") &&
            void d.action(async () => {
              await post(d, "review", { action: "archive" });
              router.push(`/universes/${d.world.id}/motion`);
            })
          }
        >
          Archive animation
        </button>
      )}
    </>
  );
}
