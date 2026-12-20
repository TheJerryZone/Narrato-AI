"use client";

import { Crosshair, Hand, MapPin, Minus, Plus, Route, Scan, Shapes } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  anchorOf,
  clamp,
  fitTransform,
  niceStep,
  pathFor,
  toMap,
  type ViewTransform,
} from "@/components/architect/atlas/atlas-geometry";
import type {
  AtlasFeatureView,
  AtlasLayerView,
  AtlasMapView,
  AtlasRouteView,
  AtlasTool,
  Point,
} from "@/components/architect/atlas/atlas-types";

const TOOLS: Array<{ id: AtlasTool; label: string; hint: string; icon: typeof Hand }> = [
  { id: "select", label: "Select & pan", hint: "Drag to pan, click a feature to open it", icon: Hand },
  { id: "place", label: "Place location", hint: "Click the map to place a new location", icon: MapPin },
  { id: "territory", label: "Draw territory", hint: "Click to add vertices · Enter or double-click to finish · Esc to cancel", icon: Shapes },
  { id: "route", label: "Connect", hint: "Click two locations to connect them with a route", icon: Route },
];

export interface AtlasCanvasProps {
  map: AtlasMapView;
  layers: AtlasLayerView[];
  features: AtlasFeatureView[];
  routes: AtlasRouteView[];
  selectedEntityId?: string | null;
  editable: boolean;
  onSelect: (entityId: string | null) => void;
  onPlace?: (point: Point) => void;
  onTerritory?: (points: Point[]) => void;
  onRoute?: (sourceEntityId: string, targetEntityId: string) => void;
  onMoveFeature?: (entityId: string, point: Point) => void;
}

export function AtlasCanvas({
  map,
  layers,
  features,
  routes,
  selectedEntityId,
  editable,
  onSelect,
  onPlace,
  onTerritory,
  onRoute,
  onMoveFeature,
}: AtlasCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [customView, setView] = useState<ViewTransform | null>(null);
  const view = useMemo(
    () =>
      customView ??
      (size.width && size.height
        ? fitTransform(map.width, map.height, size.width, size.height)
        : null),
    [customView, map.height, map.width, size.height, size.width],
  );
  const [tool, setTool] = useState<AtlasTool>("select");
  const [draft, setDraft] = useState<Point[]>([]);
  const [routeSource, setRouteSource] = useState<string | null>(null);
  const [cursor, setCursor] = useState<Point | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [dragging, setDragging] = useState<{ entityId: string; point: Point } | null>(null);
  const gesture = useRef<{
    mode: "pan" | "drag" | null;
    startX: number;
    startY: number;
    origin: ViewTransform;
    moved: boolean;
    entityId?: string;
  } | null>(null);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinch = useRef<{ distance: number; origin: ViewTransform; cx: number; cy: number } | null>(null);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSize({ width, height });
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const fit = useCallback(() => {
    if (size.width && size.height) setView(fitTransform(map.width, map.height, size.width, size.height));
  }, [map.height, map.width, size.height, size.width]);

  const visibleLayers = useMemo(() => new Set(layers.filter((l) => l.visible).map((l) => l.id)), [layers]);
  const layerColor = useMemo(() => new Map(layers.map((l) => [l.id, l.color])), [layers]);
  const shown = features.filter((f) => visibleLayers.has(f.layerId));
  const featureById = useMemo(() => new Map(features.map((f) => [f.entityId, f])), [features]);

  const zoomAt = useCallback(
    (factor: number, sx: number, sy: number) => {
      setView((current) => {
        if (!current) return current;
        const base = fitTransform(map.width, map.height, size.width || 1, size.height || 1).k;
        const k = clamp(current.k * factor, base * 0.5, base * 40);
        const ratio = k / current.k;
        return { k, x: sx - (sx - current.x) * ratio, y: sy - (sy - current.y) * ratio };
      });
    },
    [map.height, map.width, size.height, size.width],
  );

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const rect = element.getBoundingClientRect();
      zoomAt(Math.exp(-event.deltaY * 0.0015), event.clientX - rect.left, event.clientY - rect.top);
    };
    element.addEventListener("wheel", onWheel, { passive: false });
    return () => element.removeEventListener("wheel", onWheel);
  }, [zoomAt]);

  const finishTerritory = useCallback(() => {
    if (draft.length >= 3) onTerritory?.(draft);
    setDraft([]);
  }, [draft, onTerritory]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if (event.key === "Escape") {
        setDraft([]);
        setRouteSource(null);
        if (tool !== "select") setTool("select");
      }
      if (tool === "territory" && event.key === "Enter") finishTerritory();
      if (tool === "territory" && event.key === "Backspace") setDraft((d) => d.slice(0, -1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [finishTerritory, tool]);

  const localPoint = (event: React.PointerEvent | React.MouseEvent) => {
    const rect = containerRef.current!.getBoundingClientRect();
    return { sx: event.clientX - rect.left, sy: event.clientY - rect.top };
  };

  const inBounds = ([x, y]: Point) => x >= 0 && y >= 0 && x <= map.width && y <= map.height;

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!view) return;
    const { sx, sy } = localPoint(event);
    pointers.current.set(event.pointerId, { x: sx, y: sy });
    (event.target as Element).setPointerCapture?.(event.pointerId);
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      pinch.current = { distance: Math.hypot(a.x - b.x, a.y - b.y), origin: view, cx: (a.x + b.x) / 2, cy: (a.y + b.y) / 2 };
      gesture.current = null;
      return;
    }
    const featureId = (event.target as Element).closest("[data-entity-id]")?.getAttribute("data-entity-id") ?? undefined;
    const feature = featureId ? featureById.get(featureId) : undefined;
    const draggable = editable && tool === "select" && feature?.geometryType === "point" && featureId === selectedEntityId;
    gesture.current = { mode: draggable ? "drag" : tool === "select" || event.button === 1 ? "pan" : null, startX: sx, startY: sy, origin: view, moved: false, entityId: featureId };
  };

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!view) return;
    const { sx, sy } = localPoint(event);
    setCursor(toMap(view, sx, sy));
    if (pointers.current.has(event.pointerId)) pointers.current.set(event.pointerId, { x: sx, y: sy });
    if (pinch.current && pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      const factor = Math.hypot(a.x - b.x, a.y - b.y) / pinch.current.distance;
      const { origin, cx, cy } = pinch.current;
      const k = origin.k * factor;
      setView({ k, x: cx - (cx - origin.x) * factor, y: cy - (cy - origin.y) * factor });
      return;
    }
    const g = gesture.current;
    if (!g) return;
    const dx = sx - g.startX;
    const dy = sy - g.startY;
    if (Math.hypot(dx, dy) > 3) g.moved = true;
    if (g.mode === "pan" && g.moved) setView({ ...g.origin, x: g.origin.x + dx, y: g.origin.y + dy });
    if (g.mode === "drag" && g.moved && g.entityId) {
      const p = toMap(view, sx, sy);
      setDragging({ entityId: g.entityId, point: [clamp(p[0], 0, map.width), clamp(p[1], 0, map.height)] });
    }
  };

  const onPointerUp = (event: React.PointerEvent<HTMLDivElement>) => {
    pointers.current.delete(event.pointerId);
    if (pointers.current.size < 2) pinch.current = null;
    const g = gesture.current;
    gesture.current = null;
    if (!g || !view) return;
    if (g.mode === "drag" && dragging) {
      onMoveFeature?.(dragging.entityId, dragging.point);
      setDragging(null);
      return;
    }
    if (g.moved) return;
    const { sx, sy } = localPoint(event);
    const point = toMap(view, sx, sy);
    if (tool === "select") onSelect(g.entityId ?? null);
    if (tool === "place" && inBounds(point)) onPlace?.(point);
    if (tool === "territory" && inBounds(point)) setDraft((d) => [...d, point]);
    if (tool === "route" && g.entityId && featureById.get(g.entityId)?.geometryType === "point") {
      if (!routeSource) setRouteSource(g.entityId);
      else if (routeSource !== g.entityId) {
        onRoute?.(routeSource, g.entityId);
        setRouteSource(null);
      }
    }
  };

  const k = view?.k ?? 1;
  const baseK = size.width ? fitTransform(map.width, map.height, size.width, size.height).k : 1;
  const zoomLevel = k / baseK;
  const visibleSpan = size.width / k;
  const step = niceStep(visibleSpan);
  const scaleUnits = niceStep(120 / k, 1);
  const activeTool = TOOLS.find((t) => t.id === tool)!;

  const anchor = (f: AtlasFeatureView): Point =>
    dragging?.entityId === f.entityId ? dragging.point : anchorOf(f);

  const gridLines = [];
  if (view) {
    for (let x = 0; x <= map.width + 1e-6; x += step) gridLines.push(<line key={`x${x}`} x1={x} y1={0} x2={x} y2={map.height} />);
    for (let y = 0; y <= map.height + 1e-6; y += step) gridLines.push(<line key={`y${y}`} x1={0} y1={y} x2={map.width} y2={y} />);
  }

  return (
    <div className="atlas-root relative size-full overflow-hidden rounded-[28px] border border-white/[0.07] bg-[#040811]">
      <div
        ref={containerRef}
        className="absolute inset-0 touch-none select-none"
        style={{ cursor: tool === "select" ? "grab" : "crosshair" }}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerLeave={() => setCursor(null)}
        onDoubleClick={() => tool === "territory" && finishTerritory()}
        role="application"
        aria-label={`Living Atlas, ${features.length} mapped features. ${activeTool.hint}`}
      >
        {view && (
          <svg width={size.width} height={size.height} className="block">
            <defs>
              <radialGradient id="atlas-sea" cx="50%" cy="45%" r="75%">
                <stop offset="0" stopColor="#0c1a33" />
                <stop offset="1" stopColor="#050a16" />
              </radialGradient>
              <filter id="atlas-relief" x="0" y="0" width="100%" height="100%">
                <feTurbulence type="fractalNoise" baseFrequency="0.012" numOctaves="4" seed="7" />
                <feColorMatrix values="0 0 0 0 0.35  0 0 0 0 0.5  0 0 0 0 0.85  0 0 0 0.55 -0.18" />
              </filter>
              <filter id="atlas-glow" x="-50%" y="-50%" width="200%" height="200%">
                <feGaussianBlur stdDeviation="3" result="b" />
                <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
              </filter>
            </defs>
            <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
              <rect width={map.width} height={map.height} fill="url(#atlas-sea)" />
              {map.backgroundUrl ? (
                <image href={map.backgroundUrl} width={map.width} height={map.height} preserveAspectRatio="xMidYMid slice" opacity={0.55} />
              ) : (
                <rect width={map.width} height={map.height} filter="url(#atlas-relief)" opacity={0.5} />
              )}
              <g stroke="rgba(143,180,255,0.07)" strokeWidth={1} vectorEffect="non-scaling-stroke">{gridLines}</g>
              <rect width={map.width} height={map.height} fill="none" stroke="rgba(143,180,255,0.35)" strokeWidth={1} vectorEffect="non-scaling-stroke" />

              {shown.filter((f) => f.geometryType !== "point").map((f) => {
                const color = f.color ?? layerColor.get(f.layerId) ?? "#8fb4ff";
                const selected = f.entityId === selectedEntityId;
                const pts = f.coordinates as Point[];
                return (
                  <g key={f.entityId} data-entity-id={f.entityId} className="atlas-feature" onPointerEnter={() => setHovered(f.entityId)} onPointerLeave={() => setHovered(null)}>
                    <path
                      d={pathFor(pts, f.geometryType === "polygon")}
                      fill={f.geometryType === "polygon" ? color : "none"}
                      fillOpacity={selected ? 0.22 : hovered === f.entityId ? 0.16 : 0.09}
                      stroke={color}
                      strokeOpacity={selected ? 1 : 0.7}
                      strokeWidth={selected ? 2.2 : 1.3}
                      strokeDasharray={f.canonStatus === "canon" ? undefined : "6 4"}
                      vectorEffect="non-scaling-stroke"
                      filter={selected ? "url(#atlas-glow)" : undefined}
                    />
                  </g>
                );
              })}

              {routes.map((r) => {
                const a = featureById.get(r.sourceEntityId);
                const b = featureById.get(r.targetEntityId);
                if (!a || !b || !visibleLayers.has(a.layerId) || !visibleLayers.has(b.layerId)) return null;
                const [x1, y1] = anchor(a);
                const [x2, y2] = anchor(b);
                return <line key={r.id} x1={x1} y1={y1} x2={x2} y2={y2} className="atlas-route" stroke="#f5b454" strokeOpacity={0.75} strokeWidth={1.4} vectorEffect="non-scaling-stroke" />;
              })}

              {draft.length > 0 && (
                <g pointerEvents="none">
                  <path d={pathFor(cursor ? [...draft, cursor] : draft, false)} fill="#8fb4ff" fillOpacity={0.08} stroke="#8fb4ff" strokeWidth={1.5} strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
                  {draft.map(([x, y], i) => (
                    <circle key={i} cx={x} cy={y} r={4 / k} fill="#05070f" stroke="#8fb4ff" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
                  ))}
                </g>
              )}
            </g>

            {shown.map((f) => {
              const [mx, my] = anchor(f);
              const sx = view.x + mx * view.k;
              const sy = view.y + my * view.k;
              const selected = f.entityId === selectedEntityId;
              const isPoint = f.geometryType === "point";
              const color = f.color ?? layerColor.get(f.layerId) ?? "#8fb4ff";
              const showLabel = !isPoint || selected || hovered === f.entityId || zoomLevel > 1.6 || shown.length < 18;
              return (
                <g
                  key={`m-${f.entityId}`}
                  data-entity-id={f.entityId}
                  transform={`translate(${sx} ${sy})`}
                  className="atlas-feature"
                  role="button"
                  tabIndex={0}
                  aria-label={`${f.name}, ${f.entityType.replaceAll("_", " ")}`}
                  aria-pressed={selected}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelect(f.entityId);
                    }
                  }}
                  onPointerEnter={() => setHovered(f.entityId)}
                  onPointerLeave={() => setHovered(null)}
                >
                  {isPoint && (
                    <>
                      {selected && <circle r={14} fill="none" stroke={color} strokeOpacity={0.6} className="atlas-pulse" />}
                      {routeSource === f.entityId && <circle r={11} fill="none" stroke="#f5b454" strokeWidth={1.5} />}
                      <rect x={-5} y={-5} width={10} height={10} transform="rotate(45)" fill="#05070f" stroke={color} strokeWidth={selected ? 2 : 1.4} />
                      <circle r={1.8} fill={color} />
                      <circle r={16} fill="transparent" />
                    </>
                  )}
                  {showLabel && (
                    <text
                      y={isPoint ? -12 : 0}
                      textAnchor="middle"
                      className={isPoint ? "atlas-label" : "atlas-label atlas-label-region"}
                      fill={selected ? "#ffffff" : isPoint ? "#d5dae6" : color}
                    >
                      {f.name}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        )}
      </div>

      <div className="pointer-events-none absolute inset-x-0 top-0 flex items-start justify-between gap-3 p-4">
        <div className="pointer-events-auto flex items-center gap-1 rounded-2xl border border-white/10 bg-ink-950/80 p-1 backdrop-blur-xl" role="toolbar" aria-label="Atlas tools">
          {TOOLS.filter((t) => editable || t.id === "select").map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setTool(id);
                setDraft([]);
                setRouteSource(null);
              }}
              aria-pressed={tool === id}
              title={label}
              className="grid size-9 place-items-center rounded-xl text-silver-400 transition hover:bg-white/[0.06] hover:text-silver-50 aria-pressed:bg-electric-500/20 aria-pressed:text-silver-50"
            >
              <Icon size={16} aria-hidden="true" />
              <span className="sr-only">{label}</span>
            </button>
          ))}
        </div>
        <p className="pointer-events-none hidden max-w-sm rounded-xl border border-white/10 bg-ink-950/70 px-3 py-2 text-xs text-silver-400 backdrop-blur md:block" aria-live="polite">
          {tool === "route" && routeSource ? `From ${featureById.get(routeSource)?.name ?? ""} — choose the destination` : activeTool.hint}
          {tool === "territory" && draft.length > 0 && ` · ${draft.length} vertices`}
        </p>
      </div>

      <div className="absolute right-4 bottom-4 flex flex-col gap-1 rounded-2xl border border-white/10 bg-ink-950/80 p-1 backdrop-blur-xl">
        <button type="button" onClick={() => zoomAt(1.4, size.width / 2, size.height / 2)} className="grid size-9 place-items-center rounded-xl text-silver-300 hover:bg-white/[0.06]" aria-label="Zoom in"><Plus size={16} /></button>
        <button type="button" onClick={() => zoomAt(1 / 1.4, size.width / 2, size.height / 2)} className="grid size-9 place-items-center rounded-xl text-silver-300 hover:bg-white/[0.06]" aria-label="Zoom out"><Minus size={16} /></button>
        <button type="button" onClick={fit} className="grid size-9 place-items-center rounded-xl text-silver-300 hover:bg-white/[0.06]" aria-label="Fit map"><Scan size={16} /></button>
      </div>

      <div className="pointer-events-none absolute bottom-4 left-4 flex items-end gap-4">
        <div className="rounded-xl border border-white/10 bg-ink-950/70 px-3 py-2 backdrop-blur">
          <div className="h-1.5 border-x border-b border-silver-200/70" style={{ width: scaleUnits * k }} />
          <p className="mt-1 font-mono text-[10px] text-silver-400">
            {scaleUnits} {map.unitLabel}
            {scaleUnits === 1 ? "" : "s"}
          </p>
        </div>
        <p className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-ink-950/70 px-3 py-2 font-mono text-[10px] text-silver-400 backdrop-blur">
          <Crosshair size={11} aria-hidden="true" />
          {cursor ? `${cursor[0].toFixed(1)}, ${cursor[1].toFixed(1)}` : "—"} · ×{zoomLevel.toFixed(1)}
        </p>
      </div>
    </div>
  );
}
