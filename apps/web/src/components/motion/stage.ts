import {
  envelope,
  noise,
  sample,
  seedOf,
  type Clip,
  type Keyframe,
  type Reel,
} from "./reel";

/* Browser preview of apps/api/app/motion/compose.py. Change both together. */
export type Art = CanvasImageSource & { width: number; height: number };
export type Source = (c: Clip, at: number) => Art | null;
type Pen = CanvasRenderingContext2D;

const lifted = new WeakMap<object, Map<string, HTMLCanvasElement>>();
function surface(w: number, h: number) {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w));
  c.height = Math.max(1, Math.round(h));
  return c;
}
function lift(art: Art, c: Clip): Art {
  const cut = c.cutout!,
    still = art instanceof HTMLImageElement,
    id = JSON.stringify(cut);
  const known = still ? lifted.get(art)?.get(id) : undefined;
  if (known) return known;
  const ratio = Math.min(1, 1600 / Math.max(art.width, art.height));
  const out = surface(art.width * ratio, art.height * ratio),
    pen = out.getContext("2d")!,
    w = cut.w * out.width,
    h = cut.h * out.height,
    soft = ((cut.feather ?? 0.3) * Math.min(w, h)) / 4;
  pen.filter = soft >= 0.5 ? `blur(${soft}px)` : "none";
  pen.beginPath();
  pen.ellipse(
    (cut.x + cut.w / 2) * out.width,
    (cut.y + cut.h / 2) * out.height,
    Math.max(1, w / 2 - soft),
    Math.max(1, h / 2 - soft),
    0,
    0,
    Math.PI * 2,
  );
  pen.fill();
  pen.filter = "none";
  pen.globalCompositeOperation = "source-in";
  pen.drawImage(art, 0, 0, out.width, out.height);
  if (still) {
    if (!lifted.has(art)) lifted.set(art, new Map());
    const cache = lifted.get(art)!;
    if (cache.size > 12) cache.clear();
    cache.set(id, out);
  }
  return out;
}
function place(
  pen: Pen,
  art: Art,
  k: Keyframe,
  camera: Keyframe,
  c: Clip,
  alpha: number,
) {
  const { width: w, height: h } = pen.canvas,
    d = c.depth;
  const cx = c.cutout ? c.cutout.x + c.cutout.w / 2 : 0.5,
    cy = c.cutout ? c.cutout.y + c.cutout.h / 2 : 0.5;
  const image = c.cutout ? lift(art, c) : art;
  const fit = Math.min(w / image.width, h / image.height),
    zoom = Math.max(0.05, 1 + (camera.scale - 1) * d);
  pen.save();
  pen.globalAlpha = alpha;
  pen.translate(w / 2, h / 2);
  pen.rotate((camera.rotation * d * Math.PI) / 180);
  pen.scale(zoom, zoom);
  pen.translate(
    (k.x - camera.x * d) * w + (cx - 0.5) * image.width * fit,
    (k.y - camera.y * d) * h + (cy - 0.5) * image.height * fit,
  );
  pen.rotate((k.rotation * Math.PI) / 180);
  pen.scale(fit * k.scale, fit * k.scale);
  pen.drawImage(
    image,
    -cx * image.width,
    -cy * image.height,
    image.width,
    image.height,
  );
  pen.restore();
}
function copy(canvas: HTMLCanvasElement) {
  const out = surface(canvas.width, canvas.height);
  out.getContext("2d")!.drawImage(canvas, 0, 0);
  return out;
}
function effect(pen: Pen, c: Clip, at: number, k: Keyframe, alpha: number) {
  const { width: w, height: h } = pen.canvas,
    power = c.intensity * alpha,
    kind = c.effect;
  if (power <= 0) return;
  if (kind === "motion_blur") {
    const blur = Math.max(1, Math.trunc(power * w * 0.02)),
      was = copy(pen.canvas);
    [-2, -1, 0, 1, 2].forEach((i, n) => {
      pen.globalAlpha = 1 / (n + 1);
      pen.drawImage(was, Math.floor((i * blur) / 2), 0);
    });
    pen.globalAlpha = 1;
    return;
  }
  const beat = Math.floor(at / 83),
    cx = w * (0.5 + k.x),
    cy = h * (0.5 + k.y),
    seed = seedOf(c.id),
    reach = Math.hypot(w, h),
    turn = Math.PI * 2;
  pen.save();
  pen.fillStyle = pen.strokeStyle = c.color;
  if (kind === "speed_lines" || kind === "impact") {
    if (kind === "impact" && at < 120) {
      const was = copy(pen.canvas);
      pen.save();
      pen.globalAlpha = Math.min(1, 0.6 + power * 0.4);
      pen.filter = "invert(1)";
      pen.drawImage(was, 0, 0);
      pen.restore();
    }
    pen.globalAlpha = 0.9 * alpha;
    for (let i = 0; i < Math.trunc(30 + power * 90); i++) {
      const a = noise(seed + beat, i) * turn,
        inner = reach * (0.2 + 0.2 * noise(seed + beat, i + 500)) * k.scale,
        wide = 0.004 + 0.012 * noise(seed + beat, i + 900) * power;
      pen.beginPath();
      pen.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
      pen.lineTo(
        cx + Math.cos(a - wide) * reach,
        cy + Math.sin(a - wide) * reach,
      );
      pen.lineTo(
        cx + Math.cos(a + wide) * reach,
        cy + Math.sin(a + wide) * reach,
      );
      pen.fill();
    }
  } else if (kind === "glow" || kind === "energy" || kind === "light") {
    const pulse = kind === "energy" ? 1 + 0.12 * Math.sin(at / 90) : 1,
      radius = reach * (kind === "light" ? 0.5 : 0.28) * k.scale * pulse;
    const spot = pen.createRadialGradient(cx, cy, 0, cx, cy, radius * 0.707);
    for (const t of [0, 0.25, 0.5, 0.75, 1])
      spot.addColorStop(
        t,
        c.color +
          Math.round((1 - t) ** 2 * 255 * power)
            .toString(16)
            .padStart(2, "0"),
      );
    pen.fillStyle = spot;
    pen.fillRect(0, 0, w, h);
    if (kind === "energy") {
      pen.globalAlpha = 0.86 * alpha;
      pen.lineWidth = Math.max(1, w / 400);
      for (let i = 0; i < Math.trunc(6 + power * 14); i++) {
        const a = noise(seed + beat, i) * turn,
          r0 = radius * 0.35,
          r1 = radius * (0.6 + 0.5 * noise(seed + beat, i + 50));
        pen.beginPath();
        pen.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
        pen.lineTo(cx + Math.cos(a + 0.2) * r1, cy + Math.sin(a + 0.2) * r1);
        pen.stroke();
      }
    }
  } else if (kind === "lightning") {
    pen.globalAlpha = alpha;
    pen.lineWidth = Math.max(2, w * 0.006);
    let x = cx,
      y = 0;
    pen.beginPath();
    pen.moveTo(x, y);
    for (let i = 0; i < 12; i++) {
      x += (noise(seed + beat, i) - 0.5) * w * 0.12;
      y += h / 12;
      pen.lineTo(x, y);
    }
    pen.stroke();
  } else if (kind === "rain" || kind === "wind") {
    pen.globalAlpha = 0.51 * alpha;
    pen.lineWidth = Math.max(1, w / 900);
    for (let i = 0; i < Math.trunc(40 + power * 260); i++) {
      const speed = 0.9 + 0.6 * noise(seed, i),
        along = (noise(seed, i + 1000) + (at / 1000) * speed) % 1,
        across = noise(seed, i + 2000);
      pen.beginPath();
      if (kind === "rain") {
        const x = across * w * 1.1,
          y = along * h * 1.1;
        pen.moveTo(x, y);
        pen.lineTo(x - w * 0.008, y + h * 0.05);
      } else {
        const x = along * w * 1.2 - w * 0.1,
          y = across * h;
        pen.moveTo(x, y);
        pen.lineTo(x + w * 0.09, y + Math.sin(at / 300 + i) * h * 0.01);
      }
      pen.stroke();
    }
  } else if (kind && kind !== "shake") {
    const size =
        { smoke: 0.07, dust: 0.012, sparks: 0.003, fire: 0.03 }[
          kind as string
        ] ?? 0.005,
      rise =
        { smoke: 0.35, fire: 0.4, sparks: 0.6, dust: 0.08 }[kind as string] ??
        0.2;
    const soft = kind === "smoke" || kind === "fire",
      layer = soft ? surface(w, h) : null,
      ink = layer?.getContext("2d") ?? pen;
    ink.fillStyle = c.color;
    const count = Math.trunc(12 + power * (kind === "smoke" ? 60 : 150));
    for (let i = 0; i < count; i++) {
      const life =
          (noise(seed, i) + (at / 1000) * (0.4 + noise(seed, i + 300))) % 1,
        a = noise(seed, i + 600) * turn,
        spread = (0.04 + life * 0.25) * k.scale;
      ink.globalAlpha =
        (1 - life) * alpha * (kind === "smoke" || kind === "dust" ? 0.35 : 0.9);
      ink.beginPath();
      ink.arc(
        cx + Math.cos(a) * spread * w,
        cy + Math.sin(a) * spread * h * 0.5 - life * rise * h,
        size * w * (0.4 + noise(seed, i + 800)) * (1 + life),
        0,
        turn,
      );
      ink.fill();
    }
    if (layer) {
      pen.filter = `blur(${w * 0.012}px)`;
      pen.drawImage(layer, 0, 0);
    }
  }
  pen.restore();
}
function shaken(r: Reel, at: number, camera: Keyframe): Keyframe {
  let { x, y } = camera;
  for (const t of r.tracks) {
    if (t.hidden) continue;
    for (const c of t.clips) {
      if (c.effect !== "shake" || at < c.start || at >= c.start + c.length)
        continue;
      const power = c.intensity * envelope(c, at - c.start) * 0.04,
        seed = seedOf(c.id) + Math.floor(at / 42);
      x += (noise(seed, 1) - 0.5) * power;
      y += (noise(seed, 2) - 0.5) * power;
    }
  }
  return { ...camera, x, y };
}
export function wrap(pen: Pick<Pen, "measureText">, text: string, max: number) {
  const lines: string[] = [];
  const fits = (s: string) => pen.measureText(s).width <= max;
  for (const part of text.split("\n")) {
    let line = "";
    for (const word of part.split(/\s+/).filter(Boolean)) {
      const trial = `${line} ${word}`.trim();
      if (line && !fits(trial)) {
        lines.push(line);
        line = word;
      } else line = trial;
      while (!fits(line) && line.length > 1) {
        let cut = line.length - 1;
        while (cut > 1 && !fits(line.slice(0, cut))) cut--;
        lines.push(line.slice(0, cut));
        line = line.slice(cut);
      }
    }
    lines.push(line);
  }
  return lines;
}
function caption(pen: Pen, c: Clip, alpha: number, row: number) {
  const { width: w, height: h } = pen.canvas,
    size = Math.max(12, Math.floor(h / 22));
  pen.save();
  pen.globalAlpha = alpha;
  pen.font = `${size}px "Noto Sans CJK JP", "Noto Sans JP", sans-serif`;
  pen.textAlign = "center";
  pen.lineJoin = "round";
  pen.lineWidth = Math.max(2, h / 240) * 2;
  pen.strokeStyle = "#000";
  pen.fillStyle = c.color;
  const lines = wrap(pen, c.text, w * 0.84).slice(-4);
  lines.forEach((line, i) => {
    const y = h * 0.93 - (row + lines.length - 1 - i) * size * 1.25;
    pen.strokeText(line, w / 2, y);
    pen.fillText(line, w / 2, y);
  });
  pen.restore();
  return lines.length;
}
function transition(pen: Pen, r: Reel, at: number) {
  let start = 0;
  for (const [i, s] of r.shots.entries()) {
    if (i && at >= start && at < start + 400 && s.transition !== "cut") {
      const t = (at - start) / 400,
        { width: w, height: h } = pen.canvas;
      pen.save();
      pen.fillStyle = s.transition === "flash" ? "#fff" : r.background;
      if (s.transition === "wipe") pen.fillRect(w * t, 0, w, h);
      else {
        pen.globalAlpha = 1 - t;
        pen.fillRect(0, 0, w, h);
      }
      pen.restore();
      return;
    }
    start += s.duration;
  }
}
export function draw(pen: Pen, r: Reel, at: number, source: Source) {
  pen.save();
  pen.fillStyle = r.background;
  pen.fillRect(0, 0, pen.canvas.width, pen.canvas.height);
  pen.restore();
  const camera = shaken(r, at, sample(r.camera, at)),
    lines: [Clip, number][] = [];
  for (const t of r.tracks) {
    if (t.hidden || t.kind === "sound" || t.kind === "music") continue;
    for (const c of t.clips) {
      const local = at - c.start;
      if (local < 0 || local >= c.length) continue;
      const k = sample(c.keys, local),
        alpha = k.opacity * envelope(c, local);
      if (t.kind === "dialogue") {
        if (c.text.trim()) lines.push([c, alpha]);
      } else if (t.kind === "effect") effect(pen, c, local, k, alpha);
      else {
        const art = alpha > 0 ? source(c, local) : null;
        if (art?.width) place(pen, art, k, camera, c, alpha);
      }
    }
  }
  transition(pen, r, at);
  // Overlapping captions stack, with the newest at the bottom.
  let row = 0;
  for (const [c, alpha] of lines.sort((a, b) => b[0].start - a[0].start))
    row += caption(pen, c, alpha, row);
}
