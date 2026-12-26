import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { addClip, clip, shot, split, total, type World } from "../motion/reel";
import { loop, onTimeline, placeLine, toReel, type Line, type Studio, type Take } from "./mix";
import { SoundStudio } from "./studio";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
afterEach(() => vi.unstubAllGlobals());

const take = (id: string, delta: Partial<Take> = {}): Take => ({
  id,
  line_id: "l1",
  character_id: "mira",
  status: "approved",
  provider: "gemini",
  model: "tts",
  voice: "Kore",
  text: "You came back?",
  style: "",
  attempts: 1,
  run_after: null,
  error: null,
  usage: null,
  duration_ms: 1500,
  processing_ms: 10,
  asset_id: `asset-${id}`,
  created_at: "2026-01-01T00:00:00Z",
  ...delta,
});
const line = (delta: Partial<Line> = {}): Line => ({
  id: "l1",
  revision: 1,
  section_id: null,
  recording_id: "t1",
  speaker: "Mira",
  narrator: false,
  character_id: "mira",
  text: "You came back?",
  delivery: "",
  recordings: [take("t1")],
  ...delta,
});

describe("mix", () => {
  it("always offers the three track types in order", () => {
    expect(toReel({ tracks: [] }).tracks.map((t) => t.kind)).toEqual([
      "dialogue",
      "sound",
      "music",
    ]);
  });
  it("places approved lines in sequence and swaps newer takes in place", () => {
    let r = placeLine(toReel({ tracks: [] }), line());
    r = placeLine(r, line({ id: "l2" }));
    expect(onTimeline(r, "l2")).toMatchObject({ start: 1800, length: 1500 });
    const newer = line({
      recording_id: "t2",
      recordings: [take("t2", { duration_ms: 900 }), take("t1")],
    });
    r = placeLine(r, newer);
    expect(onTimeline(r, "l1")).toMatchObject({ start: 0, length: 900, asset_id: "asset-t2" });
    expect(onTimeline(r, "l2")!.start).toBe(1800);
    expect(placeLine(r, newer)).toBe(r);
  });
  it("replaces every piece of a split line", () => {
    let r = placeLine(toReel({ tracks: [] }), line());
    r = split(r, onTimeline(r, "l1")!.id, 700);
    expect(r.tracks[0].clips).toHaveLength(2);
    const locked = { ...r, tracks: r.tracks.map((t) => ({ ...t, locked: true })) };
    const newer = line({ recording_id: "t2", recordings: [take("t2")] });
    expect(placeLine(locked, newer)).toBe(locked);
    r = placeLine(r, line({ recording_id: "t2", recordings: [take("t2"), take("t1")] }));
    expect(r.tracks[0].clips.map((c) => c.asset_id)).toEqual(["asset-t2"]);
  });
  it("keeps the planned shots when only sound is on the timeline", () => {
    const r = { ...placeLine(toReel({ tracks: [] }), line()), shots: [shot("A")] };
    expect(total(r)).toBe(3000);
  });
  it("skips lines without an approved recording", () => {
    const r = toReel({ tracks: [] });
    expect(placeLine(r, line({ recording_id: null }))).toBe(r);
  });
  it("loops music to the end of the scene without overlapping", () => {
    const bed = clip("Bed", 0, 2000, { asset_id: "m" });
    let r = addClip(toReel({ tracks: [] }), "music", bed);
    expect(loop(r, bed.id)).toBe(r);
    r = loop(addClip(r, "dialogue", clip("Talk", 0, 5000, { asset_id: "d" })), bed.id);
    const music = r.tracks.find((t) => t.kind === "music")!.clips;
    expect(music.map((c) => [c.start, c.length])).toEqual([
      [0, 2000],
      [2000, 2000],
      [4000, 1000],
    ]);
    expect(total(r)).toBe(5000);
  });
});

const world: World = {
  id: "u",
  name: "Moon",
  calendar: "",
  ai: true,
  relations: [],
  entities: [
    { id: "mira", name: "Mira", entity_type: "character", sort_key: null, display_date: null },
  ],
  can: { edit: true, create: true, review: true, approve: true },
};
const studio = (delta: Partial<Studio> = {}): Studio => ({
  project: {
    id: "p",
    title: "Jetty",
    version: 1,
    story_id: null,
    source_id: null,
    section_id: null,
    animation_id: null,
    archived_at: null,
    updated_at: "2026-01-01T00:00:00Z",
  },
  mix: { tracks: [] },
  lines: [line()],
  cuts: [],
  profiles: [
    {
      id: "v",
      provider: "gemini",
      character_id: "mira",
      voice: "Kore",
      voice_name: "Kore",
      language: "en-US",
      delivery: "",
      pace: "natural",
      pitch: "natural",
    },
  ],
  previews: [],
  speech: { configured: true, provider: "gemini", model: "tts", last_error: null },
  ...delta,
});
function open(state: Studio) {
  const calls: { path: string; method: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const method = init.method ?? "GET";
      if (method !== "GET")
        calls.push({ path: url, method, body: JSON.parse(String(init.body)) });
      const reply = url.endsWith("/cuts")
        ? { ...state.project, version: 2 }
        : url.endsWith("/sound/p")
          ? state
          : [];
      return new Response(JSON.stringify(reply), {
        headers: { "content-type": "application/json" },
      });
    }),
  );
  render(
    <SoundStudio
      world={world}
      initial={state}
      files={[]}
      effects={[{ key: "rain", title: "Rain", asset_id: null }]}
      reels={[]}
      script={[]}
      upload
    />,
  );
  return calls;
}

describe("SoundStudio", () => {
  it("places an approved recording and saves it", async () => {
    const calls = open(studio());
    fireEvent.click(await screen.findByRole("button", { name: "Place 1 approved on timeline" }));
    const save = screen.getByRole("button", { name: "Save timeline" });
    await waitFor(() => expect(save).toBeEnabled());
    fireEvent.click(save);
    await waitFor(() => expect(calls).toHaveLength(1));
    const { mix, version } = calls[0].body as unknown as { mix: Studio["mix"]; version: number };
    expect(version).toBe(1);
    expect(mix.tracks[0].clips[0]).toMatchObject({ asset_id: "asset-t1", line_id: "l1" });
    await waitFor(() => expect(save).toBeDisabled());
  });
  it("records only the chosen line and reviews its take", async () => {
    const calls = open(
      studio({
        lines: [line({ recording_id: null, recordings: [take("t1", { status: "pending", asset_id: null })] })],
      }),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Record again" }));
    await waitFor(() => expect(calls[0]?.body).toEqual({ lines: ["l1"] }));
    const approve = screen.getByRole("button", { name: "Approve" });
    await waitFor(() => expect(approve).toBeEnabled());
    fireEvent.click(approve);
    await waitFor(() => expect(calls[1]?.body).toEqual({ approve: true }));
  });
  it("asks for a save before recording edited wording", async () => {
    const calls = open(studio());
    fireEvent.change(await screen.findByLabelText("Line"), { target: { value: "Really?" } });
    expect(screen.getByRole("button", { name: "Record again" })).toBeDisabled();
    const save = screen.getByRole("button", { name: "Save line" });
    await waitFor(() => expect(save).toBeEnabled());
    fireEvent.click(save);
    await waitFor(() =>
      expect(calls[0]).toMatchObject({ method: "PUT", body: { text: "Really?", revision: 1 } }),
    );
  });
  it("leaves lines with unsaved wording out of a bulk recording", async () => {
    open(studio({ lines: [line({ recording_id: null, recordings: [] })] }));
    expect(await screen.findByRole("button", { name: "Record 1 remaining" })).toBeVisible();
    fireEvent.change(screen.getByLabelText("Line"), { target: { value: "Really?" } });
    expect(screen.getByRole("button", { name: "Record 0 remaining" })).toBeDisabled();
  });
  it("says what is missing when no voice provider is set up", async () => {
    open(
      studio({ speech: { configured: false, provider: null, model: null, last_error: null } }),
    );
    expect(await screen.findByText(/Voice generation is not set up/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Record again" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /Animation/ }));
    expect(screen.getByText(/Lip-sync is not available/)).toBeVisible();
  });
});
