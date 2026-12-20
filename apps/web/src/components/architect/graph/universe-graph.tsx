"use client";

import {
  forceCenter,
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from "d3-force";
import { Minus, Plus, Scan, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ENTITY_TYPE_META,
  type EntityType,
  type GraphResponse,
} from "@/components/architect/architect-client";

interface SimNode extends SimulationNodeDatum {
  id: string;
  name: string;
  entityType: EntityType;
  canonStatus: string;
  degree: number;
}

interface SimLink extends SimulationLinkDatum<SimNode> {
  id: string;
  relationshipType: string;
  label: string | null;
}

export function UniverseGraph({
  graph,
  selectedId,
  onSelect,
}: {
  graph: GraphResponse;
  selectedId: string | null;
  onSelect: (entityId: string) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ width: 800, height: 540 });
  const [query, setQuery] = useState("");
  const [showIsolated, setShowIsolated] = useState(true);
  const [activeTypes, setActiveTypes] = useState<Set<EntityType>>(new Set());
  const [view, setView] = useState({ x: 0, y: 0, k: 1 });
  const panRef = useRef<{ sx: number; sy: number; ox: number; oy: number } | null>(
    null,
  );

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => {
      setSize({
        width: Math.max(320, entry.contentRect.width),
        height: Math.max(420, entry.contentRect.height),
      });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const presentTypes = useMemo(() => {
    const set = new Set<EntityType>();
    for (const n of graph.nodes) set.add(n.entity_type);
    return [...set];
  }, [graph.nodes]);

  const filteredNodes = useMemo(() => {
    return graph.nodes.filter((n) => {
      if (!showIsolated && n.degree === 0) return false;
      if (activeTypes.size > 0 && !activeTypes.has(n.entity_type)) return false;
      return true;
    });
  }, [graph.nodes, showIsolated, activeTypes]);

  const nodeSet = useMemo(
    () => new Set(filteredNodes.map((n) => n.id)),
    [filteredNodes],
  );

  const filteredEdges = useMemo(
    () =>
      graph.edges.filter((e) => nodeSet.has(e.source) && nodeSet.has(e.target)),
    [graph.edges, nodeSet],
  );

  const positions = useMemo(() => {
    const next = new Map<string, { x: number; y: number }>();
    if (filteredNodes.length === 0) return next;
    const simNodes: SimNode[] = filteredNodes.map((n, idx) => ({
      id: n.id,
      name: n.name,
      entityType: n.entity_type,
      canonStatus: n.canon_status,
      degree: n.degree,
      x: size.width / 2 + Math.cos(idx * 1.1) * 140,
      y: size.height / 2 + Math.sin(idx * 1.1) * 140,
    }));
    const simLinks: SimLink[] = filteredEdges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      relationshipType: e.relationship_type,
      label: e.label ?? null,
    }));

    const sim = forceSimulation(simNodes)
      .force(
        "link",
        forceLink<SimNode, SimLink>(simLinks)
          .id((d) => d.id)
          .distance(105),
      )
      .force("charge", forceManyBody().strength(-260))
      .force("center", forceCenter(size.width / 2, size.height / 2))
      .force("collide", forceCollide(34))
      .stop();

    for (let i = 0; i < 160; i++) sim.tick();
    sim.stop();

    for (const node of simNodes) {
      next.set(node.id, { x: node.x ?? size.width / 2, y: node.y ?? size.height / 2 });
    }
    return next;
  }, [filteredNodes, filteredEdges, size.width, size.height]);

  const toggleType = (type: EntityType) => {
    setActiveTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });
  };

  const normalizedQuery = query.trim().toLowerCase();

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative min-w-[220px] flex-1 max-w-sm">
          <Search
            size={14}
            className="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-silver-500"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Highlight entities in graph..."
            className="w-full rounded-xl border border-white/10 bg-ink-900/70 py-2 pr-3 pl-9 text-xs text-silver-100 placeholder:text-silver-500 focus:border-electric-400/50 focus:outline-none"
          />
        </div>
        <label className="flex items-center gap-2 text-xs text-silver-300">
          <input
            type="checkbox"
            checked={showIsolated}
            onChange={(e) => setShowIsolated(e.target.checked)}
            className="rounded border-white/20 bg-ink-900"
          />
          Show isolated entities
        </label>
      </div>

      {presentTypes.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {presentTypes.map((type) => {
            const meta = ENTITY_TYPE_META[type];
            const active = activeTypes.size === 0 || activeTypes.has(type);
            return (
              <button
                key={type}
                type="button"
                onClick={() => toggleType(type)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] transition ${
                  active
                    ? "border-white/15 bg-white/[0.06] text-silver-100"
                    : "border-white/5 bg-transparent text-silver-500 opacity-50"
                }`}
              >
                <span
                  className="size-2 rounded-full"
                  style={{ backgroundColor: meta.color }}
                />
                {meta.label}
              </button>
            );
          })}
          {activeTypes.size > 0 && (
            <button
              type="button"
              onClick={() => setActiveTypes(new Set())}
              className="rounded-full px-2.5 py-1 text-[11px] text-silver-400 hover:text-silver-100"
            >
              Reset
            </button>
          )}
        </div>
      )}

      <div
        ref={containerRef}
        className="relative h-[540px] w-full overflow-hidden rounded-[26px] border border-white/[0.07] bg-[#040812]"
        onPointerDown={(e) => {
          if ((e.target as Element).closest("[data-graph-node]")) return;
          panRef.current = {
            sx: e.clientX,
            sy: e.clientY,
            ox: view.x,
            oy: view.y,
          };
        }}
        onPointerMove={(e) => {
          if (!panRef.current) return;
          const dx = e.clientX - panRef.current.sx;
          const dy = e.clientY - panRef.current.sy;
          setView((v) => ({ ...v, x: panRef.current!.ox + dx, y: panRef.current!.oy + dy }));
        }}
        onPointerUp={() => {
          panRef.current = null;
        }}
      >
        {filteredNodes.length === 0 ? (
          <div className="grid size-full place-items-center p-8 text-center">
            <div>
              <p className="font-display text-xl text-silver-200">
                No entities in the graph yet
              </p>
              <p className="mt-1 text-xs text-silver-400">
                Create worlds, civilizations, events, or rules in the World Forge — or generate proposals with Universe Intelligence.
              </p>
            </div>
          </div>
        ) : (
          <svg width={size.width} height={size.height} className="block cursor-grab active:cursor-grabbing">
            <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
              {filteredEdges.map((edge) => {
                const a = positions.get(edge.source);
                const b = positions.get(edge.target);
                if (!a || !b) return null;
                const isConnected =
                  selectedId !== null &&
                  (edge.source === selectedId || edge.target === selectedId);
                const isContains = edge.relationship_type === "contains";
                return (
                  <g key={edge.id}>
                    <line
                      x1={a.x}
                      y1={a.y}
                      x2={b.x}
                      y2={b.y}
                      stroke={isConnected ? "#f5b454" : isContains ? "#5c7cfa" : "#8fb4ff"}
                      strokeOpacity={isConnected ? 0.9 : isContains ? 0.35 : 0.45}
                      strokeWidth={isConnected ? 1.8 : 1.1}
                      strokeDasharray={isContains ? "4 4" : undefined}
                    />
                    {isConnected && (
                      <text
                        x={(a.x + b.x) / 2}
                        y={(a.y + b.y) / 2 - 4}
                        textAnchor="middle"
                        fill="#f5b454"
                        className="pointer-events-none font-mono text-[9px] uppercase"
                      >
                        {edge.label || edge.relationship_type.replaceAll("_", " ")}
                      </text>
                    )}
                  </g>
                );
              })}

              {filteredNodes.map((node) => {
                const pos = positions.get(node.id);
                if (!pos) return null;
                const meta = ENTITY_TYPE_META[node.entity_type];
                const isSelected = node.id === selectedId;
                const matches =
                  !normalizedQuery ||
                  node.name.toLowerCase().includes(normalizedQuery);
                const radius = Math.min(18, 8 + node.degree * 1.4);
                return (
                  <g
                    key={node.id}
                    data-graph-node={node.id}
                    transform={`translate(${pos.x} ${pos.y})`}
                    opacity={matches ? 1 : 0.22}
                    className="cursor-pointer"
                    role="button"
                    tabIndex={0}
                    aria-label={`${node.name} (${meta.label})`}
                    onClick={() => onSelect(node.id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        onSelect(node.id);
                      }
                    }}
                  >
                    {isSelected && (
                      <circle
                        r={radius + 6}
                        fill="none"
                        stroke="#ffffff"
                        strokeOpacity={0.7}
                        strokeWidth={1.5}
                      />
                    )}
                    <circle
                      r={radius}
                      fill="#070d1c"
                      stroke={meta.color}
                      strokeWidth={isSelected ? 2.4 : 1.6}
                    />
                    <circle r={3} fill={meta.color} />
                    <text
                      y={radius + 14}
                      textAnchor="middle"
                      fill={isSelected ? "#ffffff" : "#cfd6e6"}
                      className="pointer-events-none text-[11px] font-medium"
                    >
                      {node.name}
                    </text>
                  </g>
                );
              })}
            </g>
          </svg>
        )}

        <div className="absolute right-4 bottom-4 flex flex-col gap-1 rounded-2xl border border-white/10 bg-ink-950/80 p-1 backdrop-blur">
          <button
            type="button"
            onClick={() => setView((v) => ({ ...v, k: Math.min(3, v.k * 1.25) }))}
            aria-label="Zoom in graph"
            className="grid size-8 place-items-center rounded-xl text-silver-300 hover:bg-white/[0.06]"
          >
            <Plus size={15} />
          </button>
          <button
            type="button"
            onClick={() => setView((v) => ({ ...v, k: Math.max(0.4, v.k / 1.25) }))}
            aria-label="Zoom out graph"
            className="grid size-8 place-items-center rounded-xl text-silver-300 hover:bg-white/[0.06]"
          >
            <Minus size={15} />
          </button>
          <button
            type="button"
            onClick={() => setView({ x: 0, y: 0, k: 1 })}
            aria-label="Reset graph view"
            className="grid size-8 place-items-center rounded-xl text-silver-300 hover:bg-white/[0.06]"
          >
            <Scan size={15} />
          </button>
        </div>

        <div className="pointer-events-none absolute bottom-4 left-4 rounded-xl border border-white/10 bg-ink-950/75 px-3 py-1.5 font-mono text-[10px] text-silver-400 backdrop-blur">
          {filteredNodes.length} nodes · {filteredEdges.length} links
          {graph.truncated ? " (truncated)" : ""}
        </div>
      </div>
    </div>
  );
}
