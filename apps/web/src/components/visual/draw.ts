import { image, type Layer, type Board, type Page, type World } from "./board";

type Pen = CanvasRenderingContext2D;
export function wrapText(
  ctx: Pick<Pen, "measureText">,
  text: string,
  width: number,
) {
  const lines: string[] = [];
  for (const paragraph of text.split(/\r?\n/)) {
    let current = "";
    for (const word of paragraph.split(/(\s+)/u)) {
      if (ctx.measureText(current + word).width <= width) {
        current += word;
        continue;
      }
      if (current.trim()) lines.push(current.trimEnd());
      current = "";
      if (!word.trim()) continue;
      for (const glyph of new Intl.Segmenter(undefined, {
        granularity: "grapheme",
      }).segment(word)) {
        if (current && ctx.measureText(current + glyph.segment).width > width) {
          lines.push(current);
          current = "";
        }
        current += glyph.segment;
      }
    }
    lines.push(current.trimEnd());
  }
  return lines;
}
function outline(l: Layer) {
  const { w, h } = l;
  const path = new Path2D();
  switch (l.shape) {
    case "oval":
      path.ellipse(w / 2, h / 2, w / 2, h / 2, 0, 0, Math.PI * 2);
      break;
    case "diamond":
      path.moveTo(w / 2, 0);
      path.lineTo(w, h / 2);
      path.lineTo(w / 2, h);
      path.lineTo(0, h / 2);
      path.closePath();
      break;
    case "slash":
    case "reverse": {
      const x = l.shape === "slash" ? w * 0.18 : 0;
      path.moveTo(x, 0);
      path.lineTo(w * 0.82 + x, 0);
      path.lineTo(w - x, h);
      path.lineTo(w * 0.18 - x, h);
      path.closePath();
      break;
    }
    default:
      path.roundRect(
        0,
        0,
        w,
        h,
        l.shape === "round" ? Math.min(w, h) * 0.16 : 0,
      );
  }
  return path;
}
function tail(ctx: Pen, l: Layer) {
  if (l.tail === "none") return;
  ctx.save();
  ctx.translate(l.w / 2, l.h / 2);
  const vertical = l.tail === "up" || l.tail === "down";
  const length = (vertical ? l.h : l.w) / 2;
  ctx.rotate(
    { left: Math.PI, right: 0, up: -Math.PI / 2, down: Math.PI / 2 }[l.tail],
  );
  const u = Math.min(l.w, l.h) * 0.13;
  ctx.beginPath();
  if (l.kind === "thought") {
    ctx.arc(length + u * 1.25, 0, u * 0.68, 0, Math.PI * 2);
    ctx.moveTo(length + u * 3.1, u);
    ctx.arc(length + u * 2.7, u, u * 0.4, 0, Math.PI * 2);
  } else {
    ctx.moveTo(length * 0.66, -u);
    ctx.lineTo(length + 3 * u, u * 1.7);
    ctx.lineTo(length * 0.67, u);
  }
  ctx.fill();
  if (l.border) ctx.stroke();
  ctx.restore();
}
function drawLayer(
  ctx: Pen,
  l: Layer,
  img: HTMLImageElement | undefined,
  strict: boolean,
) {
  ctx.save();
  ctx.translate(l.x, l.y);
  ctx.lineJoin = "round";
  ctx.fillStyle = l.fill;
  ctx.strokeStyle = l.ink;
  ctx.lineWidth = l.border || 1;
  const path = outline(l);
  const art = l.kind === "art" || l.kind === "frame";
  if (!art) tail(ctx, l);
  if (l.kind !== "effect") ctx.fill(path);
  if (art) {
    ctx.save();
    ctx.clip(path);
    if (img) {
      const factor = (l.fit === "cover" ? Math.max : Math.min)(
        l.w / img.naturalWidth,
        l.h / img.naturalHeight,
      );
      const w = l.fit === "stretch" ? l.w : img.naturalWidth * factor,
        h = l.fit === "stretch" ? l.h : img.naturalHeight * factor;
      ctx.drawImage(img, (l.w - w) / 2, (l.h - h) / 2, w, h);
    } else {
      if (strict)
        throw Error(
          "A visible frame is missing artwork. Assign artwork or hide the layer.",
        );
      ctx.fillStyle = "#dcdbe3";
      ctx.fillRect(0, 0, l.w, l.h);
      ctx.fillStyle = "#414053";
      ctx.font = `${Math.min(l.w * 0.06, l.h * 0.15)}px sans-serif`;
      ctx.textAlign = "center";
      ctx.fillText("Awaiting artwork", l.w / 2, l.h / 2);
    }
    ctx.restore();
  }
  if (l.border && l.kind !== "effect") ctx.stroke(path);
  if (!art && l.text) {
    ctx.font = `${l.italic ? "italic " : ""}${l.bold ? "bold " : ""}${l.size}px ${l.font}`;
    ctx.textAlign = l.align;
    ctx.direction = l.rtl ? "rtl" : "ltr";
    ctx.textBaseline = "middle";
    ctx.fillStyle = l.ink;
    const pad =
      l.shape === "diamond"
        ? 0.27
        : l.shape === "oval"
          ? 0.17
          : ["slash", "reverse"].includes(l.shape)
            ? 0.21
            : 0.07;
    const width = l.w * (1 - 2 * pad),
      lines = wrapText(ctx, l.text, width),
      lh = l.size * 1.19;
    const overflow =
      lines.length * lh > l.h * (1 - 2 * Math.min(0.22, pad)) ||
      lines.some((line) => ctx.measureText(line).width > width + 1);
    if (strict && overflow)
      throw Error(
        `Lettering does not fit: “${l.text.slice(0, 35)}”. Enlarge the layer or reduce the font.`,
      );
    const x =
      l.align === "center"
        ? l.w / 2
        : l.align === "left"
          ? l.w * pad
          : l.w * (1 - pad);
    lines.forEach((line, i) => {
      const y = l.h / 2 + (i - (lines.length - 1) / 2) * lh;
      if (l.kind === "effect" && l.border) {
        ctx.strokeStyle = l.fill;
        ctx.strokeText(line, x, y);
      }
      ctx.fillText(line, x, y);
    });
    if (overflow && !strict) {
      ctx.strokeStyle = "#ef3451";
      ctx.lineWidth = 4;
      ctx.setLineDash([10, 5]);
      ctx.strokeRect(0, 0, l.w, l.h);
    }
  }
  ctx.restore();
}
async function fetchArt(url: string) {
  const img = new Image();
  img.src = url;
  await img.decode();
  return img;
}
export function artwork(l: Layer, b: Board) {
  return l.kind === "frame"
    ? b.panels.find((p) => p.id === l.panel_id)?.asset_id
    : l.asset_id;
}
export async function paint(
  canvas: HTMLCanvasElement,
  p: Page,
  b: Board,
  world: World,
  scale: number,
  y: number,
  height: number,
  strict: boolean,
  active = () => true,
  cache = new Map<string, Promise<HTMLImageElement>>(),
) {
  const layers = p.layers.filter(
    (l) => !l.hidden && l.y - l.h * 0.5 < y + height && l.y + l.h * 1.5 > y,
  );
  const ids = [
    ...new Set(
      layers.map((l) => artwork(l, b)).filter((id): id is string => !!id),
    ),
  ];
  const images = new Map<string, HTMLImageElement>();
  for (const key of cache.keys()) if (!ids.includes(key)) cache.delete(key);
  for (const id of ids) {
    if (!active()) return;
    try {
      const pending = cache.get(id) ?? fetchArt(image(world, id));
      cache.set(id, pending);
      images.set(id, await pending);
    } catch {
      cache.delete(id);
      if (strict) throw Error("An image could not be loaded. Check the vault.");
    }
  }
  if (!active()) return;
  canvas.width = Math.round(p.width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d");
  if (!ctx) throw Error("Canvas rendering is unavailable");
  ctx.scale(scale, scale);
  ctx.translate(0, -y);
  ctx.imageSmoothingQuality = "high";
  const gradient = ctx.createLinearGradient(0, 0, 0, p.height);
  gradient.addColorStop(0, p.start);
  gradient.addColorStop(1, p.end);
  ctx.fillStyle = gradient;
  ctx.fillRect(0, y, p.width, height);
  for (const l of layers)
    drawLayer(ctx, l, images.get(artwork(l, b) || ""), strict);
}
