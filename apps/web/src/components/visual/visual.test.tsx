import { render, screen, fireEvent, within } from "@testing-library/react";
import { it, expect, vi, describe, afterEach } from "vitest";
import {
  activeLook,
  restorePart,
  board,
  move,
  panel,
  scene,
  uid,
  type Look,
  type Desk,
  type Studio,
  type World,
} from "./board";
import {
  newLayer,
  appendLayer,
  newPage,
  boxDrag,
  arrange,
  resizePage,
  slices,
} from "./layout";
import { wrapText } from "./draw";
import { output } from "./export";
import { Production } from "./production";
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
afterEach(() => vi.unstubAllGlobals());
describe("Production geometry", () => {
  it("clamps drags and resizes in page coordinates", () => {
    const pg = newPage(false, 0);
    const l = newLayer(pg, "speech", { x: 120, y: 95, w: 500, h: 270 });
    expect(boxDrag(pg, l, -300, 2000, false)).toMatchObject({
      x: 0,
      y: 1430,
      w: 500,
      h: 270,
    });
    expect(boxDrag(pg, l, 3000, 50, true)).toMatchObject({
      x: 120,
      w: 1080,
      h: 320,
    });
    expect(
      resizePage({ ...pg, layers: [l] }, 600, 850).layers[0],
    ).toMatchObject({ x: 60, w: 250, h: 135 });
  });
  it("lays out manga in reading order and webtoons in a full-width strip", () => {
    const panels = [panel("a"), panel("b"), panel("c")];
    const page = arrange(newPage(false, 0), panels, 2, true);
    expect(page.layers[0].x).toBeGreaterThan(page.layers[1].x);
    expect(page.layers[2].y).toBeGreaterThan(page.layers[0].y);
    const scroll = arrange(newPage(true, 0), panels, 1);
    expect(scroll.layers[1].y - scroll.layers[0].h).toBe(scroll.gutter);
    expect(scroll.layers.at(-1)!.y + scroll.layers.at(-1)!.h).toBe(
      scroll.height,
    );
    expect(scroll.layers[1].w).toBe(scroll.width);
    expect(slices(scroll.height, 1280).reduce((n, x) => n + x.height, 0)).toBe(
      scroll.height,
    );
    expect(() =>
      arrange(newPage(true, 0), Array(100).fill(panels[0]), 1),
    ).toThrow();
  });
  it("keeps linked IDs across sequence edits", () => {
    const items = [panel("a"), panel("b")];
    expect(move(items, 1, 0)).toEqual([items[1], items[0]]);
  });
  it("wraps Japanese text and does not lose explicit breaks", () => {
    const ctx = {
      measureText: (s: string) =>
        ({ width: Array.from(s).length }) as TextMetrics,
    };
    expect(wrapText(ctx, "月明かりの道\n空", 3)).toEqual([
      "月明か",
      "りの道",
      "空",
    ]);
  });
  it("matches inclusive look ranges or the undated default", () => {
    const basic: Look = {
      character_id: "a",
      label: "Normal",
      references: [],
      rules: "",
      id: uid(),
    };
    const battle = { ...basic, id: uid(), label: "Battle", start: 4, end: 8 };
    const list = [basic, battle];
    expect(activeLook(list, "a", 4)).toBe(battle);
    expect(activeLook(list, "a", 8)).toBe(battle);
    expect(activeLook(list, "a", 9)).toBe(basic);
    expect(activeLook(list, "b", 5)).toBeUndefined();
  });
});
function mount(edit = true, latest = 1) {
  const b = board();
  b.title = "Moon";
  const sc = scene();
  b.scenes.push(sc);
  b.panels.push(panel(sc.id));
  const world: World = {
    id: "u",
    name: "Sky",
    calendar: "Tide",
    entities: [],
    relations: [],
    ai: false,
    can: { edit, create: edit, approve: false, review: false },
  };
  const initial: Studio = {
    board: b,
    project: {
      id: "p",
      title: "Moon",
      version: 1,
      format: "Comic",
      story_id: null,
      source_id: null,
      archived_at: null,
    },
    jobs: [],
    profiles: [],
    approvals: [],
    findings: [],
    cuts: [],
    approved_sections: [],
    image_model: null,
    vision: false,
    conditioning: false,
    editing: false,
  };
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            ...initial,
            project: { ...initial.project, version: latest },
          }),
        ),
      )
      .mockResolvedValueOnce(new Response("[]")),
  );
  render(
    <Production
      initial={initial}
      world={world}
      script={[]}
      images={[]}
      upload={false}
    />,
  );
  return initial;
}
it("round trips panel edits through undo, redo and version-bound save", async () => {
  const { project } = mount();
  const fetch = vi
    .fn()
    .mockResolvedValue(
      new Response(JSON.stringify({ ...project, version: 2 })),
    );
  vi.stubGlobal("fetch", fetch);
  const field = screen.getByLabelText("Panel title");
  fireEvent.change(field, { target: { value: "The inlet" } });
  fireEvent.click(screen.getByLabelText("Undo"));
  expect(field).toHaveValue("Opening shot");
  fireEvent.click(screen.getByLabelText("Redo"));
  fireEvent.click(screen.getByText("Save cut"));
  await screen.findByText(/v2 · Saved/);
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toMatchObject({
    version: 1,
    board: { panels: [{ title: "The inlet" }] },
  });
});
it("retains unsaved art direction after a write conflict", async () => {
  const initial = mount();
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ error: { message: "Conflict" } }), {
        status: 409,
      }),
    ),
  );
  fireEvent.change(screen.getByLabelText("Camera angle"), {
    target: { value: "From below" },
  });
  fireEvent.click(screen.getByText("Save cut"));
  await screen.findByText("Download draft");
  expect(screen.getByLabelText("Camera angle")).toHaveValue("From below");
  vi.stubGlobal("confirm", () => true);
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            ...initial,
            project: { ...initial.project, version: 2 },
          }),
        ),
      )
      .mockResolvedValueOnce(new Response("[]")),
  );
  fireEvent.click(screen.getByText("Discard local edits"));
  await screen.findByText(/v2 · Saved/);
  expect(screen.getByLabelText("Camera angle")).toHaveValue("Eye level");
});
it("keeps the reader out of write controls", () => {
  mount(false);
  expect(screen.getByLabelText("Panel title")).toBeDisabled();
  expect(screen.queryByText("Save cut")).toBeNull();
  fireEvent.click(
    within(screen.getByRole("navigation")).getByText(/Page Canvas/),
  );
  expect(screen.queryByText("+ Page")).toBeNull();
});

it("reconciles a cached project on return without discarding a local edit", async () => {
  mount(true, 3);
  await screen.findByText(/v3 · Saved/);
});
it("keeps a draft typed before background reconciliation finished", async () => {
  mount(true, 3);
  fireEvent.change(screen.getByLabelText("Panel title"), {
    target: { value: "Unsent" },
  });
  await screen.findByText("Download draft");
  expect(screen.getByLabelText("Panel title")).toHaveValue("Unsent");
});

it("guards same-document Back when a local draft is open", () => {
  const navigation = new EventTarget();
  vi.stubGlobal("navigation", navigation);
  vi.stubGlobal("confirm", () => false);
  mount();
  fireEvent.change(screen.getByLabelText("Panel title"), {
    target: { value: "Not saved" },
  });
  const back = Object.assign(new Event("navigate", { cancelable: true }), {
    navigationType: "traverse",
    destination: { sameDocument: true, url: "/universes" },
  });
  expect(navigation.dispatchEvent(back)).toBe(false);
  expect(screen.getByLabelText("Panel title")).toHaveValue("Not saved");
});

it("restores a sheet with missing panel, scene and appearance dependencies", () => {
  const old = board(),
    sc = scene(),
    shot = panel(sc.id),
    page = newPage(false, 0);
  const look = {
    id: uid(),
    character_id: "a",
    label: "Normal",
    references: [],
    rules: "",
  };
  shot.cast.push({
    character_id: "a",
    look_id: look.id,
    position: "",
    costume: "",
    gesture: "",
    expression: "",
  });
  page.layers.push(newLayer(page, "frame", { panel_id: shot.id }));
  old.pages = [page];
  old.panels = [shot];
  old.scenes = [sc];
  old.looks = [look];
  expect(restorePart(board(), old, page)).toMatchObject({
    pages: [page],
    panels: [shot],
    scenes: [sc],
    looks: [look],
  });
});

it("does not restore a shared appearance over another shot's automatic look", () => {
  const old = board(),
    current = board(),
    sc = scene();
  const shot = panel(sc.id),
    other = panel(sc.id, "Other shot");
  const look: Look = {
    id: uid(),
    character_id: "a",
    label: "Winter",
    references: [],
    rules: "",
  };
  const actor = {
    character_id: "a",
    position: "",
    costume: "",
    gesture: "",
    expression: "",
  };
  shot.cast = [{ ...actor, look_id: look.id }];
  other.cast = [actor];
  current.scenes = [sc];
  current.panels = [other];
  old.looks = [look];
  expect(() => restorePart(current, old, shot)).toThrow("Other shot");
  expect(current.looks).toEqual([]);
  look.start = 10;
  sc.section_id = uid();
  const script = [{ id: sc.section_id, moment: 10 }] as Desk["script"];
  expect(() => restorePart(current, old, shot, script)).toThrow("Other shot");
  sc.moment = 0;
  expect(restorePart(current, old, shot, script).looks).toEqual([look]);
});

it("grows a packed vertical sheet before placing another shot", () => {
  const p = arrange(newPage(true, 0), [panel("s")], 1);
  const next = appendLayer(p, "frame", { panel_id: "new" });
  expect(next.layers[1].y).toBe(p.height + p.gutter);
  expect(next.height).toBe(next.layers[1].y + next.layers[1].h);
  expect(() =>
    appendLayer(
      { ...next, height: 40000, layers: [{ ...next.layers[0], h: 40000 }] },
      "frame",
    ),
  ).toThrow();
});

it("packages an art-only project in PDF mode without deleted optional takes", async () => {
  const b = board();
  b.vault.push({ asset_id: "asset", category: "Concept", notes: "" });
  const d = {
    board: b,
    world: { id: "u" },
    studio: { jobs: [{ result_id: "gone" }] },
    assets: [],
  } as unknown as Desk;
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      new Response("image", { headers: { "Content-Type": "image/png" } }),
    )
    .mockResolvedValueOnce(new Response(null, { status: 404 }));
  vi.stubGlobal("fetch", fetch);
  const result = await output(d, "Full project", "PDF", 1, "", 1280);
  expect(result.filename).toBe("production.zip");
  expect(result.blob.size).toBeGreaterThan(100);
  expect(fetch).toHaveBeenCalledTimes(2);
});
