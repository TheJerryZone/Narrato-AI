import { uid, type Layer, type Page, type Panel } from "./board";
export function newPage(vertical: boolean, index: number): Page {
  return {
    id: uid(),
    title: `${vertical ? "Episode" : "Page"} ${index + 1}`,
    vertical,
    width: vertical ? 800 : 1200,
    height: vertical ? 4200 : 1700,
    gutter: vertical ? 100 : 24,
    start: "#ffffff",
    end: "#ffffff",
    transition: "",
    layers: [],
  };
}
export const clamp = (v: number, min: number, max: number) =>
  Math.max(min, Math.min(max, v));
export function fitBox<T extends Pick<Layer, "x" | "y" | "w" | "h">>(
  page: Page,
  l: T,
): T {
  const w = clamp(Math.round(l.w), 1, page.width),
    h = clamp(Math.round(l.h), 1, page.height);
  return {
    ...l,
    w,
    h,
    x: clamp(Math.round(l.x), 0, page.width - w),
    y: clamp(Math.round(l.y), 0, page.height - h),
  };
}
export function newLayer(
  p: Page,
  kind: Layer["kind"],
  patch: Partial<Layer> = {},
): Layer {
  const visual = kind === "frame" || kind === "art",
    round = kind === "thought" || kind === "speech";
  const index = p.layers.length;
  const width = visual
    ? p.vertical
      ? p.width
      : p.width * 0.64
    : p.width * 0.4;
  const bottom = Math.max(
    0,
    ...p.layers
      .filter((i) => i.kind === "frame" || i.kind === "art")
      .map((i) => i.y + i.h),
  );
  return fitBox(p, {
    id: uid(),
    kind,
    x:
      visual && p.vertical
        ? 0
        : Math.min(p.width * 0.26, p.width * 0.06 + index * 20),
    y:
      p.vertical && visual
        ? bottom
          ? bottom + p.gutter
          : 0
        : Math.min(p.height * 0.4, p.width * 0.08 + index * 50),
    w: width,
    h: Math.min(visual ? width * 0.74 : width * 0.52, p.height),
    text: visual ? "" : kind === "effect" ? "BAM!" : "New text",
    ink: "#151320",
    fill: "#ffffff",
    font: "sans-serif",
    fit: "cover",
    align: "center",
    bold: kind === "effect",
    italic: false,
    rtl: false,
    border: kind === "effect" ? 0 : 4,
    size: Math.round(p.width * (kind === "effect" ? 0.065 : 0.028)),
    shape: round ? "oval" : "box",
    tail: round ? "left" : "none",
    hidden: false,
    locked: false,
    ...patch,
  });
}
export function arrange(
  page: Page,
  panels: Panel[],
  columns: number,
  rtl = false,
): Page {
  if (!panels.length) throw Error("Create panels in the storyboard first.");
  const gap = page.gutter,
    count = panels.length,
    cols = page.vertical ? 1 : columns,
    rows = Math.ceil(count / cols);
  const w = page.vertical
      ? page.width
      : Math.floor((page.width - gap * (cols + 1)) / cols),
    h = page.vertical
      ? Math.round(page.width * 0.8)
      : Math.floor((page.height - gap * (rows + 1)) / rows);
  const height = page.vertical
    ? Math.max(240, (h + gap) * count - gap)
    : page.height;
  if (height > 40000 || w < 40 || h < 40 || count > 300)
    throw Error(
      "Too many panels or too much gutter. Split the sequence or reduce spacing.",
    );
  const target = { ...page, height };
  const layers = panels.map((panel, i) =>
    newLayer(target, "frame", {
      panel_id: panel.id,
      border: page.vertical ? 0 : 4,
      x: page.vertical
        ? 0
        : gap + (rtl ? cols - 1 - (i % cols) : i % cols) * (w + gap),
      y: (page.vertical ? 0 : gap) + Math.floor(i / cols) * (h + gap),
      w,
      h,
    }),
  );
  return { ...target, layers };
}
export function slices(height: number, limit: number) {
  return Array.from({ length: Math.ceil(height / limit) }, (_, i) => ({
    y: i * limit,
    height: Math.min(limit, height - i * limit),
  }));
}
export function resizePage(page: Page, width: number, height: number) {
  const next = { ...page, width, height };
  return {
    ...next,
    layers: page.layers.map((l) =>
      fitBox(next, {
        ...l,
        x: (l.x * width) / page.width,
        y: (l.y * height) / page.height,
        w: (l.w * width) / page.width,
        h: (l.h * height) / page.height,
        size: clamp(Math.round((l.size * width) / page.width), 6, 512),
      }),
    ),
  };
}
export function boxDrag(
  p: Page,
  l: Layer,
  dx: number,
  dy: number,
  resize: boolean,
) {
  return fitBox(
    p,
    resize
      ? {
          ...l,
          w: clamp(l.w + dx, 12, p.width - l.x),
          h: clamp(l.h + dy, 12, p.height - l.y),
        }
      : { ...l, x: l.x + dx, y: l.y + dy },
  );
}

export function appendLayer(
  p: Page,
  kind: Layer["kind"],
  options: Partial<Layer> = {},
) {
  const flow =
    p.vertical &&
    (kind === "frame" || kind === "art") &&
    options.y === undefined;
  const room = flow ? { ...p, height: 40000 } : p;
  const layer = newLayer(room, kind, options);
  if (
    flow &&
    p.layers.some(
      (l) =>
        (l.kind === "frame" || l.kind === "art") &&
        layer.y < l.y + l.h + p.gutter,
    )
  )
    throw Error("Episode height limit reached. Start a new episode.");
  return {
    ...p,
    height: Math.max(p.height, layer.y + layer.h),
    layers: [...p.layers, layer],
  };
}
