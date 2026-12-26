import {
  useEffect,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from "react";
import { move, replace, uid, type Layer, type Page, type Desk } from "./board";
import { paint } from "./draw";
import {
  appendLayer,
  newPage,
  fitBox,
  clamp,
  resizePage,
  boxDrag,
  arrange,
  slices,
} from "./layout";
import {
  Field,
  Choices,
  NumberField,
  Select,
  ImageSelect,
  Picture,
} from "./fields";

function Surface({
  d,
  page,
  y,
  height,
}: {
  d: Desk;
  page: Page;
  y: number;
  height: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const cache = useRef(new Map<string, Promise<HTMLImageElement>>());
  const [error, fail] = useState("");
  const { board, world } = d;
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    let active = true;
    void paint(
      canvas,
      page,
      board,
      world,
      Math.min(1, 1500 / page.width),
      y,
      height,
      false,
      () => active,
      cache.current,
    )
      .then(() => {
        if (active) fail("");
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [page, board, world, y, height]);
  return (
    <>
      <canvas
        ref={ref}
        style={{ width: "100%", height: `${(height / page.height) * 100}%` }}
        aria-label={`${page.title} · ${y}`}
      />
      {error && <p role="alert">{error}</p>}
    </>
  );
}
export function Sheet({ d, page }: { d: Desk; page: Page }) {
  return (
    <>
      {slices(page.height, 1800).map(({ y, height }) => (
        <Surface key={y} d={d} page={page} y={y} height={height} />
      ))}
    </>
  );
}
export function Composer({ d }: { d: Desk }) {
  const { room, board: b, edit, change, choose, page: p } = d;
  const available = b.pages.filter(
    (x) => room === "letter" || x.vertical === (room === "strip"),
  );
  const [preview, show] = useState(false);
  function create(vertical: boolean) {
    const next = newPage(vertical, available.length);
    if (!vertical && b.layout.toLowerCase().includes("cinematic")) {
      next.width = 1600;
      next.height = 900;
    }
    change({ pages: [...b.pages, next] });
    choose(next.id);
    show(false);
  }
  return (
    <>
      <div className="vp-tools">
        {edit && (
          <>
            {room !== "strip" && (
              <button className="vp-main" onClick={() => create(false)}>
                + Page
              </button>
            )}
            {room !== "canvas" && (
              <button className="vp-main" onClick={() => create(true)}>
                + Episode
              </button>
            )}
          </>
        )}
        {available.map((page) => (
          <button
            key={page.id}
            aria-pressed={page === p}
            onClick={() => choose(page.id)}
          >
            {page.title}
          </button>
        ))}
        {p && (
          <button onClick={() => show(!preview)}>
            {preview ? "Return to editor" : "Reader preview"}
          </button>
        )}
      </div>
      {!p ? (
        <div className="vp-intro">
          <h2>
            {room === "strip" ? "Set the scroll rhythm." : "Compose a page."}
          </h2>
          <p>
            {room === "strip"
              ? "Create a continuous episode with breathing room between reveals."
              : "Place frames from the shot list and add independent lettering layers."}
          </p>
        </div>
      ) : preview ? (
        <div className="vp-reader">
          {available.map((pg) => (
            <div
              key={pg.id}
              style={{
                aspectRatio: `${pg.width}/${pg.height}`,
                marginBottom: pg.vertical ? 0 : 24,
              }}
            >
              <Sheet page={pg} d={d} />
            </div>
          ))}
        </div>
      ) : (
        <Editor key={p.id} d={d} page={p} />
      )}
    </>
  );
}
type Drag = {
  x: number;
  y: number;
  layer?: Layer;
  resize: boolean;
  left: number;
  top: number;
  scale: number;
};
function Editor({ d, page: p }: { d: Desk; page: Page }) {
  const { board: b, edit } = d;
  const [id, select] = useState(""),
    [zoom, magnify] = useState(100),
    [pan, hand] = useState(false),
    [live, drag] = useState<Layer>(),
    [columns, setCols] = useState("2"),
    [message, report] = useState("");
  const viewport = useRef<HTMLDivElement>(null),
    paper = useRef<HTMLDivElement>(null),
    start = useRef<Drag | null>(null);
  const selected = p.layers.find((l) => l.id === id) ?? p.layers.at(-1);
  const index = selected ? p.layers.indexOf(selected) : -1;
  const rendered = live ? { ...p, layers: replace(p.layers, live) } : p;
  function update(patch: Partial<Page>) {
    if (edit) d.change({ pages: replace(b.pages, { ...p, ...patch }) });
  }
  function patch(l: Layer, delta: Partial<Layer>) {
    update({ layers: replace(p.layers, fitBox(p, { ...l, ...delta })) });
  }
  function add(kind: Layer["kind"], options: Partial<Layer> = {}) {
    if (!edit) return;
    try {
      const next = appendLayer(p, kind, options);
      const l = next.layers.at(-1)!;
      update(next);
      select(l.id);
      report("");
      requestAnimationFrame(() => reveal(l));
    } catch (e) {
      report((e as Error).message);
    }
  }
  function reveal(l: Layer) {
    const box = viewport.current,
      s = paper.current;
    if (box && s) {
      box.scrollTop = (l.y * s.clientWidth) / p.width - 50;
      box.scrollLeft = (l.x * s.clientWidth) / p.width - 50;
    }
  }
  function begin(e: ReactPointerEvent<HTMLDivElement>) {
    const box = viewport.current,
      s = paper.current;
    if (!box || !s || !edit || d.busy || e.button !== 0) return;
    const element = e.target as HTMLElement;
    const layer = p.layers.find(
      (l) =>
        l.id === element.closest<HTMLElement>("[data-layer]")?.dataset.layer,
    );
    if (!pan && layer) {
      select(layer.id);
      if (layer.locked) return;
    }
    start.current = {
      x: e.clientX,
      y: e.clientY,
      layer: pan ? undefined : layer,
      resize: !!element.dataset.handle,
      left: box.scrollLeft,
      top: box.scrollTop,
      scale: s.getBoundingClientRect().width / p.width,
    };
    e.currentTarget.setPointerCapture(e.pointerId);
    e.preventDefault();
  }
  function motion(e: ReactPointerEvent<HTMLDivElement>, done = false) {
    const box = viewport.current,
      a = start.current;
    if (!a || !box) return;
    const dx = e.clientX - a.x,
      dy = e.clientY - a.y;
    if (a.layer) {
      const next = boxDrag(p, a.layer, dx / a.scale, dy / a.scale, a.resize);
      if (done) {
        if ((dx || dy) && !d.busy) patch(a.layer, next);
        drag(undefined);
      } else drag(next);
    } else {
      box.scrollLeft = a.left - dx;
      box.scrollTop = a.top - dy;
    }
    if (done) start.current = null;
  }
  const pageIndex = b.pages.indexOf(p);
  const hasArt = b.panels.length > 0;
  function addText(kind: Layer["kind"]) {
    const target = b.panels.find((x) => x.id === selected?.panel_id) ?? d.panel;
    const text =
      kind === "effect"
        ? target?.effects
        : kind === "narration" || kind === "caption"
          ? target?.narration
          : target?.dialogue;
    const position = selected ? { x: selected.x + 10, y: selected.y + 12 } : {};
    add(kind, { panel_id: target?.id, ...position, ...(text ? { text } : {}) });
  }
  return (
    <div className="vp-editor">
      <section className="vp-stage">
        <div className="vp-tools">
          <button onClick={() => magnify(Math.max(25, zoom - 25))}>−</button>
          <button onClick={() => magnify(100)}>{zoom}% · Fit</button>
          <button onClick={() => magnify(Math.min(400, zoom + 25))}>+</button>
          <button aria-pressed={pan} onClick={() => hand(!pan)}>
            {pan ? "Pan on" : "Pan"}
          </button>
          <small>
            {p.width} × {p.height}
          </small>
        </div>
        <div className="vp-viewport" ref={viewport}>
          <div
            ref={paper}
            className="vp-paper"
            style={{
              width: `${zoom}%`,
              aspectRatio: `${p.width}/${p.height}`,
              touchAction: edit ? "none" : "auto",
              cursor: pan ? "grab" : "default",
            }}
            onPointerDown={begin}
            onPointerMove={motion}
            onPointerUp={(e) => motion(e, true)}
            onPointerCancel={() => {
              start.current = null;
              drag(undefined);
            }}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const panel_id = e.dataTransfer.getData("application/x-panel");
              if (!b.panels.some((x) => x.id === panel_id)) return;
              const rect = e.currentTarget.getBoundingClientRect();
              add("frame", {
                panel_id,
                x: ((e.clientX - rect.left) * p.width) / rect.width,
                y: ((e.clientY - rect.top) * p.height) / rect.height,
              });
            }}
          >
            <Sheet page={rendered} d={d} />
            {rendered.layers
              .filter((l) => !l.hidden)
              .map((l) => (
                <div
                  key={l.id}
                  data-layer={l.id}
                  className={`vp-hit ${l.id === selected?.id ? "vp-selected" : ""}`}
                  style={{
                    pointerEvents: pan ? "none" : "auto",
                    left: `${(100 * l.x) / p.width}%`,
                    top: `${(100 * l.y) / p.height}%`,
                    width: `${(100 * l.w) / p.width}%`,
                    height: `${(100 * l.h) / p.height}%`,
                    cursor: l.locked ? "not-allowed" : "move",
                  }}
                >
                  {l.id === selected?.id && edit && !l.locked && (
                    <span data-handle="resize" aria-label="Resize layer" />
                  )}
                </div>
              ))}
          </div>
        </div>
        <p>
          Drag to move. Pull the corner to resize. Pan to scroll through
          artwork. Red dashes indicate lettering overflow.
        </p>
        <fieldset disabled={!edit} className="vp-tools">
          {(
            ["speech", "thought", "narration", "caption", "effect"] as const
          ).map((k) => (
            <button key={k} onClick={() => addText(k)}>
              + {k === "effect" ? "SFX" : k}
            </button>
          ))}
        </fieldset>
        <small>Drag a shot onto the sheet or tap to place</small>
        <div className="vp-film">
          {b.panels.map((shot, i) => (
            <button
              key={shot.id}
              disabled={!edit}
              draggable
              onDragStart={(e) =>
                e.dataTransfer.setData("application/x-panel", shot.id)
              }
              onClick={() => add("frame", { panel_id: shot.id })}
            >
              <Picture world={d.world} id={shot.asset_id} alt={shot.title} />
              {i + 1} / {shot.title}
            </button>
          ))}
          {!hasArt && (
            <button onClick={() => d.go("story")}>
              Add storyboard panels →
            </button>
          )}
        </div>
        {message && <p role="alert">{message}</p>}
      </section>
      <aside>
        <fieldset disabled={!edit}>
          <details open={!p.layers.length}>
            <summary>{p.vertical ? "Episode & scroll" : "Page setup"}</summary>
            <Field
              label={p.vertical ? "Episode title" : "Page title"}
              value={p.title}
              set={(title) => update({ title })}
            />
            <div className="vp-fields">
              {(["width", "height"] as const).map((k) => (
                <label key={k}>
                  {k}
                  <input
                    type="number"
                    key={p[k]}
                    defaultValue={p[k]}
                    min="240"
                    max={k === "width" ? 4096 : p.vertical ? 40000 : 8192}
                    onBlur={(e) => {
                      const n = clamp(
                        Math.round(Number(e.target.value)),
                        240,
                        Number(e.target.max),
                      );
                      const w = k === "width" ? n : p.width,
                        h = k === "height" ? n : p.height;
                      if (!p.vertical && w * h > 16000000) {
                        report("Limit a page to 16 megapixels.");
                        e.target.value = String(p[k]);
                        return;
                      }
                      update(resizePage(p, w, h));
                    }}
                  />
                </label>
              ))}
              {(["start", "end"] as const).map((k) => (
                <label key={k}>
                  Background {k}
                  <input
                    type="color"
                    value={p[k]}
                    onChange={(e) => update({ [k]: e.target.value })}
                  />
                </label>
              ))}
              <NumberField
                label="Gutter"
                value={p.gutter}
                set={(v) =>
                  update({ gutter: clamp(Math.round(v || 0), 0, 300) })
                }
              />
              {!p.vertical && (
                <Choices
                  label="Columns"
                  value={columns}
                  list={["1", "2", "3", "4"]}
                  set={setCols}
                />
              )}
            </div>
            <Field
              label="Transition / pacing"
              value={p.transition}
              set={(transition) => update({ transition })}
            />
            <div className="vp-tools">
              <button
                disabled={!hasArt}
                onClick={() => {
                  if (
                    p.layers.length &&
                    !confirm(
                      "Replace the current layout and lettering with all storyboard panels?",
                    )
                  )
                    return;
                  try {
                    update(
                      arrange(
                        p,
                        b.panels,
                        Number(columns),
                        b.layout.toLowerCase().includes("manga"),
                      ),
                    );
                    report("");
                  } catch (e) {
                    report((e as Error).message);
                  }
                }}
              >
                {p.vertical ? "Flow all shots" : "Arrange all shots"}
              </button>
              <button
                disabled={!pageIndex}
                onClick={() =>
                  d.change({ pages: move(b.pages, pageIndex, pageIndex - 1) })
                }
              >
                Earlier
              </button>
              <button
                disabled={pageIndex === b.pages.length - 1}
                onClick={() =>
                  d.change({ pages: move(b.pages, pageIndex, pageIndex + 1) })
                }
              >
                Later
              </button>
              <button
                onClick={() => {
                  if (confirm("Delete this sheet?"))
                    d.change({ pages: b.pages.filter((x) => x !== p) });
                }}
              >
                Delete sheet
              </button>
            </div>
          </details>
          <ImageSelect
            d={d}
            label="Add art layer"
            set={(asset_id) => {
              if (asset_id) add("art", { asset_id });
            }}
          />
        </fieldset>
        <h3>Layers · front to back</h3>
        <div className="vp-layers">
          {p.layers.toReversed().map((l, i) => (
            <button
              key={l.id}
              aria-pressed={selected === l}
              onClick={() => {
                select(l.id);
                reveal(l);
              }}
            >
              {p.layers.length - i} / {l.kind} ·{" "}
              {l.text.slice(0, 26) ||
                b.panels.find((x) => x.id === l.panel_id)?.title ||
                "Artwork"}{" "}
              {l.hidden ? " · Hidden" : ""} {l.locked ? " · Locked" : ""}
            </button>
          ))}
        </div>
        {selected && (
          <fieldset disabled={!edit} key={selected.id}>
            <div className="vp-tools">
              <button
                onClick={() => patch(selected, { locked: !selected.locked })}
              >
                {selected.locked ? "Unlock" : "Lock"}
              </button>
              <button
                disabled={selected.locked}
                onClick={() => patch(selected, { hidden: !selected.hidden })}
              >
                {selected.hidden ? "Show" : "Hide"}
              </button>
            </div>
            <fieldset disabled={selected.locked}>
              <div className="vp-tools">
                <button
                  disabled={index === p.layers.length - 1}
                  onClick={() =>
                    update({ layers: move(p.layers, index, index + 1) })
                  }
                >
                  Forward
                </button>
                <button
                  disabled={index <= 0}
                  onClick={() =>
                    update({ layers: move(p.layers, index, index - 1) })
                  }
                >
                  Backward
                </button>
                <button
                  onClick={() =>
                    add(selected.kind, {
                      ...selected,
                      id: uid(),
                      x: selected.x + 18,
                      y: selected.y + 18,
                    })
                  }
                >
                  Duplicate
                </button>
                <button
                  onClick={() =>
                    update({ layers: p.layers.filter((l) => l !== selected) })
                  }
                >
                  Delete layer
                </button>
              </div>
              <Inspector
                d={d}
                page={p}
                layer={selected}
                set={(delta) => patch(selected, delta)}
              />
            </fieldset>
          </fieldset>
        )}
      </aside>
    </div>
  );
}
function Inspector({
  d,
  page,
  layer: l,
  set,
}: {
  d: Desk;
  page: Page;
  layer: Layer;
  set: (v: Partial<Layer>) => void;
}) {
  const picture = l.kind === "frame" || l.kind === "art";
  const panel = d.board.panels.find((x) => x.id === l.panel_id);
  const scene = d.board.scenes.find((x) => x.id === panel?.scene_id);
  const source = d.script.find((x) => x.id === scene?.section_id);
  const approved = d.studio.approved_sections;
  return (
    <>
      {!picture && (
        <>
          <Field
            large
            label="Lettering text"
            value={l.text}
            set={(text) => set({ text })}
          />
          <Select
            label="Linked panel"
            empty="Independent"
            value={l.panel_id}
            items={d.board.panels.map((x) => ({ id: x.id, name: x.title }))}
            set={(v) => set({ panel_id: v || null })}
          />
          {panel?.dialogue && (
            <button onClick={() => set({ text: panel.dialogue })}>
              Use panel dialogue
            </button>
          )}
          {source?.dialogue &&
            (approved.includes(null) || approved.includes(source.id!)) && (
              <button onClick={() => set({ text: source.dialogue })}>
                Use approved script dialogue
              </button>
            )}
          <div className="vp-fields">
            <Choices
              label="Font"
              value={l.font}
              list={["sans-serif", "serif", "monospace", "cursive", "fantasy"]}
              set={(v) => set({ font: v as Layer["font"] })}
            />
            <NumberField
              label="Size"
              value={l.size}
              set={(v) => set({ size: clamp(Math.round(v || 6), 6, 512) })}
            />
            <Choices
              label="Alignment"
              list={["left", "center", "right"]}
              value={l.align}
              set={(v) => set({ align: v as Layer["align"] })}
            />
            <Choices
              label="Tail"
              list={["none", "left", "right", "up", "down"]}
              value={l.tail}
              set={(v) => set({ tail: v as Layer["tail"] })}
            />
          </div>
          <div className="vp-tools">
            {(["bold", "italic", "rtl"] as const).map((k) => (
              <button
                aria-pressed={l[k]}
                key={k}
                onClick={() => set({ [k]: !l[k] })}
              >
                {k}
              </button>
            ))}
          </div>
        </>
      )}
      {picture && (
        <>
          <button
            onClick={() => set({ x: 0, y: 0, w: page.width, h: page.height })}
          >
            Full bleed
          </button>
          <button onClick={() => set({ x: 0, w: page.width })}>
            Full width
          </button>
          <Choices
            label="Image fit"
            list={["cover", "contain", "stretch"]}
            value={l.fit}
            set={(v) => set({ fit: v as Layer["fit"] })}
          />
        </>
      )}
      <div className="vp-fields">
        {(["x", "y", "w", "h"] as const).map((k) => (
          <NumberField
            key={k}
            label={{ x: "X", y: "Y", w: "Width", h: "Height" }[k]}
            value={l[k]}
            set={(v) => set({ [k]: v ?? 0 })}
          />
        ))}
        <Choices
          label="Shape"
          value={l.shape}
          list={["box", "oval", "round", "diamond", "slash", "reverse"]}
          set={(v) => set({ shape: v as Layer["shape"] })}
        />
        <NumberField
          label="Border"
          value={l.border}
          set={(v) => set({ border: clamp(Math.round(v || 0), 0, 64) })}
        />
        {(["fill", "ink"] as const).map((k) => (
          <label key={k}>
            {k}
            <input
              type="color"
              value={l[k]}
              onChange={(e) => set({ [k]: e.target.value })}
            />
          </label>
        ))}
      </div>
    </>
  );
}
