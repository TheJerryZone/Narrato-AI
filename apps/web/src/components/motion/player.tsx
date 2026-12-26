"use client";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Pause, Play, SkipBack, Volume2, VolumeX } from "lucide-react";
import { draw, type Art } from "./stage";
import { clock, isMedia, total, type Reel } from "./reel";

/** Playhead kept outside React state so playback does not re-render the studio. */
export class Transport {
  time = 0;
  playing = false;
  end = 0;
  private stopAt = 0;
  private listeners = new Set<() => void>();
  private last = 0;
  private handle = 0;
  subscribe = (fn: () => void) => {
    this.listeners.add(fn);
    return () => void this.listeners.delete(fn);
  };
  private emit() {
    this.listeners.forEach((fn) => fn());
  }
  seek(at: number) {
    this.time = Math.max(0, Math.min(at, this.end));
    this.emit();
  }
  fit(end: number) {
    this.end = end;
    if (this.time > end) this.seek(end);
  }
  play(from?: number, to?: number) {
    if (!this.end) return;
    if (from !== undefined) this.time = from;
    else if (this.time >= this.end) this.time = 0;
    this.stopAt = to ?? 0;
    cancelAnimationFrame(this.handle);
    this.playing = true;
    this.last = performance.now();
    const tick = (now: number) => {
      const stop = Math.min(this.stopAt || this.end, this.end);
      this.time = Math.min(stop, this.time + Math.max(0, now - this.last));
      this.last = now;
      if (this.time >= stop) this.playing = false;
      else this.handle = requestAnimationFrame(tick);
      this.emit();
    };
    this.handle = requestAnimationFrame(tick);
    this.emit();
  }
  pause() {
    cancelAnimationFrame(this.handle);
    this.playing = false;
    this.emit();
  }
}
export function useTransport(t: Transport) {
  const time = useSyncExternalStore(t.subscribe, () => t.time, () => 0);
  const playing = useSyncExternalStore(t.subscribe, () => t.playing, () => false);
  return { time, playing };
}

const content = (universe: string, id: string) =>
  `/api/architect/universes/${universe}/assets/${id}/content`;

export function Player({
  reel,
  universe,
  types,
  transport,
  audioOnly = false,
}: {
  reel: Reel;
  universe: string;
  types: Map<string, string>;
  transport: Transport;
  audioOnly?: boolean;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const latest = useRef(reel);
  const media = useRef(
    new Map<string, { node: HTMLImageElement | HTMLMediaElement; url?: string }>(),
  );
  const [failed, fail] = useState<string[]>([]);
  const [muted, mute] = useState(false);
  const { time, playing } = useTransport(transport);
  const end = total(reel);

  const paint = useCallback(() => {
    const pen = canvas.current?.getContext("2d");
    if (!pen) return;
    const r = latest.current;
    // Match the exporter, which samples on whole frames.
    const at = (Math.floor((transport.time * r.fps) / 1000 + 1e-6) * 1000) / r.fps;
    const last = Math.max(0, Math.min(at, total(r) - 1));
    draw(pen, r, last, (c) => {
      const node = media.current.get(
        c.asset_id && types.get(c.asset_id)?.startsWith("image/") ? c.asset_id : c.id,
      )?.node;
      if (node instanceof HTMLImageElement) return node.complete && node.naturalWidth ? node : null;
      return node instanceof HTMLVideoElement && node.readyState >= 2 ? (node as Art) : null;
    });
  }, [transport, types]);

  // Images are shared per asset; video and audio get one element per clip.
  const wanted = JSON.stringify(
    reel.tracks.flatMap((t) =>
      t.clips.flatMap((c) =>
        c.asset_id ? [[isMedia(t.kind) ? c.id : c.asset_id, c.asset_id]] : [],
      ),
    ),
  );
  useEffect(() => {
    const needs = new Map(JSON.parse(wanted) as [string, string][]);
    const pool = media.current;
    const missed = (asset: string) =>
      fail((prev) => (prev.includes(asset) ? prev : [...prev, asset]));
    for (const [id, entry] of pool)
      if (!needs.has(id)) {
        if (entry.node instanceof HTMLMediaElement) entry.node.pause();
        if (entry.url) URL.revokeObjectURL(entry.url);
        pool.delete(id);
      }
    for (const [id, asset] of needs) {
      if (pool.has(id)) continue;
      const type = types.get(asset) ?? "";
      if (type.startsWith("image/")) {
        const node = new Image();
        node.onload = paint;
        node.onerror = () => missed(asset);
        node.src = content(universe, asset);
        pool.set(id, { node });
      } else if (type.startsWith("video/") || type.startsWith("audio/")) {
        const node = document.createElement(type.startsWith("video/") ? "video" : "audio");
        const entry: { node: HTMLMediaElement; url?: string } = { node };
        node.preload = "auto";
        if (node instanceof HTMLVideoElement) {
          node.muted = true;
          node.playsInline = true;
          node.onloadedmetadata = () => {
            node.width = node.videoWidth;
            node.height = node.videoHeight;
          };
          node.onloadeddata = node.onseeked = paint;
        }
        pool.set(id, entry);
        // A local copy lets the browser seek; the API sends whole files.
        fetch(content(universe, asset))
          .then((r) => (r.ok ? r.blob() : Promise.reject(r)))
          .then((blob) => {
            if (pool.get(id) !== entry) return;
            entry.url = URL.createObjectURL(blob);
            node.src = entry.url;
          })
          .catch(() => missed(asset));
      }
    }
  }, [wanted, types, universe, paint]);
  useEffect(() => {
    const pool = media.current;
    return () => {
      transport.pause();
      for (const { node, url } of pool.values()) {
        if (node instanceof HTMLMediaElement) node.pause();
        if (url) URL.revokeObjectURL(url);
      }
      pool.clear();
    };
  }, [transport]);

  const sync = useCallback(() => {
    const at = transport.time;
    for (const t of latest.current.tracks)
      for (const c of t.clips) {
        const node = media.current.get(c.id)?.node;
        if (!(node instanceof HTMLMediaElement) || !node.src) continue;
        const local = at - c.start;
        const live = !t.hidden && local >= 0 && local < c.length;
        const target = (c.offset + local) / 1000;
        if (!live) {
          if (!node.paused) node.pause();
          continue;
        }
        if (Math.abs(node.currentTime - target) > (transport.playing ? 0.18 : 0.02))
          node.currentTime = target;
        if (node instanceof HTMLAudioElement) {
          const fade = Math.min(
            1,
            c.fade_in ? local / c.fade_in : 1,
            c.fade_out ? (c.length - local) / c.fade_out : 1,
          );
          node.volume = muted ? 0 : Math.max(0, Math.min(1, c.volume * fade));
        }
        if (transport.playing && node.paused) void node.play().catch(() => {});
        if (!transport.playing && !node.paused) node.pause();
      }
  }, [transport, muted]);

  useEffect(() => {
    latest.current = reel;
    transport.fit(end);
    sync();
    paint();
  }, [reel, end, transport, paint, sync]);
  useEffect(
    () =>
      transport.subscribe(() => {
        sync();
        paint();
      }),
    [transport, paint, sync],
  );
  const ratio = Math.min(1, 960 / Math.max(reel.width, reel.height));
  const size = {
    width: Math.round(reel.width * ratio),
    height: Math.round(reel.height * ratio),
  };
  useEffect(paint, [paint, size.width, size.height]);
  return (
    <section className="ms-player" aria-label="Preview">
      {!audioOnly && (
        <canvas ref={canvas} {...size} role="img" aria-label={`Preview at ${clock(time)}`} />
      )}
      <div className="ms-transport">
        <button aria-label="Back to start" onClick={() => transport.seek(0)}>
          <SkipBack size={16} />
        </button>
        <button
          className="vp-main"
          aria-label={playing ? "Pause" : "Play"}
          disabled={!end}
          onClick={() => (playing ? transport.pause() : transport.play())}
        >
          {playing ? <Pause size={16} /> : <Play size={16} />}
        </button>
        <input
          type="range"
          aria-label="Playhead"
          min={0}
          max={Math.max(1, end)}
          step={Math.round(1000 / reel.fps)}
          value={time}
          onChange={(e) => {
            transport.pause();
            transport.seek(Number(e.target.value));
          }}
        />
        <output>
          {clock(time)} / {clock(end)}
        </output>
        <button
          aria-label={muted ? "Turn sound on" : "Mute"}
          aria-pressed={muted}
          onClick={() => mute(!muted)}
        >
          {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
        </button>
      </div>
      {!!failed.length && (
        <p role="alert">
          {failed.length} file{failed.length > 1 ? "s" : ""} could not be loaded, so the
          preview is incomplete.
        </p>
      )}
    </section>
  );
}
