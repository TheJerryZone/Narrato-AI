import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  addClip,
  aim,
  blank,
  cameraKeys,
  clip,
  findClip,
  key,
  moveClip,
  movements,
  newTrack,
  noise,
  perform,
  regionKeys,
  relayout,
  sample,
  shot,
  split,
  stage,
  total,
  trim,
  type Keyframe,
  type Reel,
  type Studio,
  type Tools,
  type World,
} from "./reel";
import { wrap } from "./stage";
import { MotionStudio } from "./studio";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
afterEach(() => vi.unstubAllGlobals());

const valid = (keys: Keyframe[], length: number) => {
  const at = keys.map((k) => k.at);
  expect(at).toEqual([...new Set(at)].sort((a, b) => a - b));
  expect(at.every((t) => t >= 0 && t <= length)).toBe(true);
  expect(keys.length).toBeLessThanOrEqual(120);
};

describe("motion math", () => {
  it("matches the exporter's reference values", () => {
    // Printed by apps/api/app/motion/compose.py for the same inputs.
    expect(
      [[1, 2], [999983, 1500], [7, 0]].map(([s, i]) => Number(noise(s, i).toFixed(9))),
    ).toEqual([0.88308569, 0.324721504, 0.343094782]);
    const keys = [
      key(0, { x: -0.2 }),
      key(1000, { x: 0.4, scale: 2, ease: "out" }),
      key(3000, { rotation: 90 }),
    ];
    expect(sample(keys, 250).x).toBeCloseTo(-0.10625, 6);
    expect(sample(keys, 1500)).toMatchObject({ scale: 1.5625, rotation: 39.375 });
    expect(sample(keys, 4000).rotation).toBe(90);
  });
  it("produces keyframes the API accepts for every movement and camera", () => {
    for (const length of [400, 3000, 120000]) {
      for (const m of Object.keys(movements) as (keyof typeof movements)[])
        valid(perform(m, length, 1), length);
      for (const r of ["sway", "blink", "tremble"] as const)
        valid(regionKeys(r, length, 1), length);
      valid(cameraKeys("Close-up", "Handheld", length), length - 1);
    }
  });
});

describe("timeline edits", () => {
  const video = clip("Take", 1000, 4000, {
    asset_id: "a",
    offset: 500,
    keys: [key(0), key(4000, { x: 1, ease: "linear" })],
  });
  const reel = addClip(blank(), "video", video);
  it("splits media without repeating or losing frames", () => {
    const [a, b] = split(reel, video.id, 3000).tracks[0].clips;
    expect([a.start, a.length, a.offset]).toEqual([1000, 2000, 500]);
    expect([b.start, b.length, b.offset]).toEqual([3000, 2000, 2500]);
    expect(sample(a.keys, 2000).x).toBeCloseTo(0.5);
    expect(sample(b.keys, 0).x).toBeCloseTo(0.5);
    valid(a.keys, a.length);
    valid(b.keys, b.length);
    expect(split(reel, video.id, 1010)).toBe(reel);
  });
  it("trims from either edge and cannot start before the file", () => {
    expect(trim(video, "start", 2000, true)).toMatchObject({
      start: 2000,
      length: 3000,
      offset: 1500,
    });
    expect(trim(video, "start", 0, true)).toMatchObject({ start: 500, offset: 0 });
    const short = trim(video, "end", 1500, true);
    expect(short.length).toBe(500);
    valid(short.keys!, 500);
    expect(sample(short.keys!, 500).x).toBeCloseTo(sample(video.keys, 500).x);
  });
  it("moves clips only onto unlocked tracks of a compatible kind", () => {
    const two = newTrack(newTrack(reel, "video"), "music");
    const other = two.tracks.find((t) => t.kind === "video" && !t.clips.length)!;
    const music = two.tracks.find((t) => t.kind === "music")!;
    expect(findClip(moveClip(two, video.id, 0, other.id), video.id)!.track.id).toBe(
      other.id,
    );
    expect(findClip(moveClip(two, video.id, 0, music.id), video.id)!.track.kind).toBe(
      "video",
    );
  });
  it("does not place new clips on a hidden track", () => {
    const hidden = {
      ...reel,
      tracks: reel.tracks.map((t) => ({ ...t, hidden: true })),
    };
    const next = addClip(hidden, "video", clip("New", 9000, 500, { asset_id: "b" }));
    expect(next.tracks.find((t) => t.clips.some((c) => c.title === "New"))!.hidden).toBe(
      false,
    );
  });
  it("puts overlapping clips on separate tracks", () => {
    const next = addClip(reel, "video", clip("Overlay", 2000, 500, { asset_id: "b" }));
    expect(next.tracks).toHaveLength(2);
  });
  it("carries clips and camera when shots are reordered, retimed or removed", () => {
    const a = shot("A", { duration: 1000 }),
      b = shot("B", { duration: 2000, camera: "Zoom in" });
    const r = stage(stage(blank(), a, { asset: "x" }), b, { asset: "y" });
    const starts = (x: Reel) =>
      Object.fromEntries(x.tracks[0].clips.map((c) => [c.title, [c.start, c.length]]));
    expect(starts(relayout(r, [r.shots[1], r.shots[0]]))).toEqual({
      A: [2000, 1000],
      B: [0, 2000],
    });
    const longer = relayout(r, [{ ...r.shots[0], duration: 1500 }, r.shots[1]]);
    expect(starts(longer)).toEqual({ A: [0, 1500], B: [1500, 2000] });
    valid(longer.camera, 3499);
    expect(longer.camera.at(-1)!.at).toBe(3499);
    expect(total(relayout(r, [r.shots[1]]))).toBe(2000);
  });
  it("keeps a camera move inside its own shot", () => {
    const [a, b] = [shot("A"), shot("B")];
    const r = aim(
      { ...blank(), shots: [a, b] },
      b.id,
      cameraKeys("Close-up", "Pan left", 3000),
    );
    expect(sample(r.camera, 2999).scale).toBe(1);
    expect(sample(r.camera, 3000).scale).toBe(1.55);
  });
  it("wraps text without spaces", () => {
    const pen = { measureText: (s: string) => ({ width: s.length }) as TextMetrics };
    expect(wrap(pen, "月明かりの道", 3)).toEqual(["月明か", "りの道"]);
    expect(wrap(pen, "to the end", 6)).toEqual(["to the", "end"]);
  });
});

const world: World = {
  id: "u",
  name: "Hollow",
  calendar: "",
  entities: [],
  relations: [],
  ai: true,
  can: { edit: true, create: true, review: true, approve: true },
};
const tools: Tools = {
  references: [],
  styles: [],
  providers: [
    { kind: "video", provider: null, model: null, configured: false, capabilities: {} },
    { kind: "render", provider: "ffmpeg", model: null, configured: true, capabilities: {} },
  ],
};
function studio(reel: Reel, delta: Partial<Studio> = {}): Studio {
  return {
    project: {
      id: "p",
      version: 3,
      title: "Moonrise",
      technique: "Motion comic",
      visual_project_id: null,
      story_id: null,
      source_id: null,
      archived_at: null,
      updated_at: "",
    },
    reel,
    cuts: [],
    generations: [],
    renders: [],
    findings: [],
    profiles: [],
    ...delta,
  };
}
function open(initial: Studio, can = world.can) {
  const calls: [string, RequestInit | undefined][] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push([url, init]);
      const body = url.endsWith("/tools")
        ? tools
        : url.endsWith("/assets")
          ? []
          : url.endsWith("/cuts")
            ? { ...initial.project, version: 4 }
            : initial;
      return new Response(JSON.stringify(body));
    }),
  );
  render(
    <MotionStudio
      world={{ ...world, can }}
      initial={initial}
      files={[]}
      upload
      tools={tools}
      book={{ panels: [], pages: [], script: [] }}
    />,
  );
  return calls;
}
const room = (name: RegExp) =>
  fireEvent.click(
    within(screen.getByRole("navigation", { name: "Motion Studio rooms" })).getByRole(
      "button",
      { name },
    ),
  );

describe("Motion Studio", () => {
  let reel: Reel;
  beforeEach(() => {
    HTMLCanvasElement.prototype.getContext = vi.fn(() => null) as never;
    reel = stage({ ...blank(), title: "Moonrise" }, shot("Jetty", { dialogue: "Go." }));
  });
  it("records edits for undo, redo and saving", async () => {
    const calls = open(studio(reel));
    await waitFor(() => expect(calls.length).toBeGreaterThan(2));
    fireEvent.click(screen.getByRole("button", { name: "+ Add shot" }));
    expect(screen.getByText("v3 · Unsaved")).toBeVisible();
    expect(screen.getByRole("button", { name: "2. Shot 2" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(screen.getByText("v3 · Saved")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Redo" }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByText("v4 · Saved");
    const sent = JSON.parse(calls.find(([u]) => u.endsWith("/cuts"))![1]!.body as string);
    expect(sent.version).toBe(3);
    expect(sent.reel.shots).toHaveLength(2);
  });
  it("nudges and deletes the selected clip from the keyboard", async () => {
    open(studio(reel));
    const line = await screen.findByRole("button", { name: /^Line · Jetty, 00:00/ });
    act(() => line.focus());
    fireEvent.keyDown(line, { key: "ArrowRight", shiftKey: true });
    expect(screen.getByRole("button", { name: /^Line · Jetty, 00:00.42/ })).toBeVisible();
    fireEvent.keyDown(screen.getByRole("button", { name: /^Line · Jetty/ }), {
      key: "Delete",
    });
    expect(screen.queryByRole("button", { name: /^Line · Jetty/ })).toBeNull();
  });
  it("does not edit clips on a locked track", async () => {
    const locked = {
      ...reel,
      tracks: reel.tracks.map((t) => ({ ...t, locked: true })),
    };
    open(studio(locked));
    const line = await screen.findByRole("button", { name: /^Line · Jetty/ });
    act(() => line.focus());
    fireEvent.keyDown(line, { key: "Delete" });
    expect(screen.getByRole("button", { name: /^Line · Jetty/ })).toBeVisible();
    expect(screen.getByRole("group", { name: "Clip settings" })).toBeDisabled();
  });
  it("says so when no video provider is connected", async () => {
    open(studio(reel));
    room(/Frame-to-Motion/);
    expect(screen.getByRole("button", { name: "No video provider connected" })).toBeDisabled();
  });
  it("shows render failures and requires a save before rendering", async () => {
    open(
      studio(reel, {
        renders: [
          {
            id: "r",
            version: 3,
            status: "failed",
            settings: { kind: "mp4", height: 720 },
            progress: 40,
            attempts: 1,
            error: "Audio could not be read",
            size: null,
            created_at: "",
          },
        ],
      }),
    );
    room(/Screening Room/);
    expect(screen.getByText("Audio could not be read")).toBeVisible();
    expect(screen.getByRole("button", { name: "Render" })).toBeEnabled();
    fireEvent.change(screen.getByLabelText("Frames per second"), {
      target: { value: "12" },
    });
    expect(screen.getByRole("button", { name: "Save before rendering" })).toBeDisabled();
  });
  it("approves a take with only the decision the API accepts", async () => {
    const calls = open(
      studio(reel, {
        generations: [
          {
            id: "g",
            version: 3,
            kind: "image",
            shot_id: null,
            status: "pending",
            provider: "x",
            model: "x",
            prompt: "",
            settings: {},
            attempts: 1,
            error: null,
            cost: null,
            result_id: null,
            created_at: "",
          },
        ],
      }),
    );
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    room(/Frame-to-Motion/);
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() =>
      expect(calls.find(([u]) => u.endsWith("/generations/g/review"))?.[1]?.body).toBe(
        '{"approve":true}',
      ),
    );
  });
  it("is read only without edit permission", async () => {
    open(studio(reel), { ...world.can, edit: false });
    expect(screen.getByText("v3 · Read only")).toBeVisible();
    expect(screen.queryByRole("button", { name: "+ Add shot" })).toBeNull();
  });
});
