import type { AtlasFeatureView, Point } from "@/components/architect/atlas/atlas-types";

export interface ViewTransform {
  x: number;
  y: number;
  k: number;
}

export function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

export function anchorOf(feature: AtlasFeatureView): Point {
  if (feature.geometryType === "point") return feature.coordinates as Point;
  const points = feature.coordinates as Point[];
  if (feature.geometryType === "polyline") return points[Math.floor(points.length / 2)];
  return centroid(points);
}

export function centroid(points: Point[]): Point {
  let area = 0;
  let cx = 0;
  let cy = 0;
  for (let i = 0; i < points.length; i++) {
    const [x0, y0] = points[i];
    const [x1, y1] = points[(i + 1) % points.length];
    const cross = x0 * y1 - x1 * y0;
    area += cross;
    cx += (x0 + x1) * cross;
    cy += (y0 + y1) * cross;
  }
  if (Math.abs(area) < 1e-9) {
    const sx = points.reduce((sum, p) => sum + p[0], 0);
    const sy = points.reduce((sum, p) => sum + p[1], 0);
    return [sx / points.length, sy / points.length];
  }
  area *= 0.5;
  return [cx / (6 * area), cy / (6 * area)];
}

export function fitTransform(
  mapWidth: number,
  mapHeight: number,
  viewWidth: number,
  viewHeight: number,
  padding = 48,
): ViewTransform {
  const k = Math.min((viewWidth - padding * 2) / mapWidth, (viewHeight - padding * 2) / mapHeight);
  return {
    k,
    x: (viewWidth - mapWidth * k) / 2,
    y: (viewHeight - mapHeight * k) / 2,
  };
}

export function toMap(t: ViewTransform, sx: number, sy: number): Point {
  return [(sx - t.x) / t.k, (sy - t.y) / t.k];
}

export function pathFor(points: Point[], closed: boolean) {
  if (!points.length) return "";
  const d = points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`).join(" ");
  return closed ? `${d} Z` : d;
}

export function niceStep(span: number, target = 8) {
  const raw = span / target;
  const power = 10 ** Math.floor(Math.log10(raw));
  const unit = raw / power;
  const nice = unit < 1.5 ? 1 : unit < 3.5 ? 2 : unit < 7.5 ? 5 : 10;
  return nice * power;
}
