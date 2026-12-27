import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Page } from "../visual/board";
import { newPage } from "../visual/layout";
import { Builder } from "./builder";
import type { Chapter, Publication, World } from "./desk";
import { sheets } from "./pages";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));

const version = (id: string, n: number) => ({
  id,
  version: n,
  status: "ready",
  kind: "text",
  note: "",
  pages: 0,
  words: 9,
  audio: false,
  story_id: null,
  visual_id: null,
  animation_id: null,
  audio_id: null,
  created_at: "2026-01-01T00:00:00Z",
});
const chapter: Chapter = {
  id: "c1",
  title: "Jetty",
  number: "1",
  part: null,
  part_title: "",
  position: 0,
  status: "published",
  release_at: null,
  access: "free",
  live_id: "v1",
  versions: [version("v2", 2), version("v1", 1)],
};
const pub = {
  title: "Moon",
  author: "Ada",
  access: "free",
  chapters: [chapter],
  invites: [],
  series: [],
  card: {
    id: "p",
    universe_id: "u",
    slug: "moon-x",
    version: 3,
    kind: "novel",
    title: "Moon",
    status: "published",
    visibility: "public",
    release_at: "2026-01-01T00:00:00Z",
    has_cover: false,
    blocked: false,
    chapters: 1,
    updated_at: "2026-01-01T00:00:00Z",
  },
} as unknown as Publication;
const world = (approve: boolean): World => ({
  id: "u",
  name: "Mythos",
  calendar: "",
  entities: [],
  relations: [],
  ai: false,
  can: { edit: true, create: true, review: true, approve },
});
const open = (approve = true) =>
  render(
    <Builder
      world={world(approve)}
      pub={pub}
      sources={{ stories: [], visuals: [], reels: [], sounds: [] }}
      assets={[]}
      profile
    />,
  );

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("asks before replacing the version readers see", async () => {
  const ask = vi.fn(() => false);
  vi.stubGlobal("confirm", ask);
  open();
  fireEvent.click(screen.getByRole("button", { name: "1. Jetty" }));
  fireEvent.click(screen.getByText("Update release"));
  expect(ask).toHaveBeenCalledOnce();
  expect(fetch).not.toHaveBeenCalled();
  ask.mockReturnValue(true);
  fireEvent.click(screen.getByText("Update release"));
  await waitFor(() => expect(fetch).toHaveBeenCalledOnce());
  const body = JSON.parse(String(vi.mocked(fetch).mock.calls[0][1]?.body));
  expect(body).toMatchObject({ version_id: "v2", replace: true });
});

it("keeps publishing away from people who cannot approve", () => {
  open(false);
  fireEvent.click(screen.getByRole("button", { name: "1. Jetty" }));
  expect(screen.queryByText("Update release")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Release" }));
  expect(screen.getByText("Unpublish").closest("fieldset")!.disabled).toBe(true);
});

it("cuts long vertical pages into sheets without gaps", () => {
  const strip: Page = { ...newPage(true, 0), height: 4200 };
  expect(sheets([strip]).map((s) => [s.y, s.height])).toEqual([
    [0, 1600],
    [1600, 1600],
    [3200, 1000],
  ]);
  expect(sheets([newPage(false, 0)])).toHaveLength(1);
});
