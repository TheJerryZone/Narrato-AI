import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ChapterReader } from "./chapter-reader";
import type { ReadChapter } from "./client";

const card = (id: string, title: string) => ({
  id,
  title,
  number: "",
  part: null,
  part_title: "",
  released_at: null,
  locked: false,
  live: true,
  progress: 0,
  completed: false,
});
const chapter = (over: Partial<ReadChapter>): ReadChapter => ({
  work: "Moon",
  kind: "manga",
  direction: "rtl",
  chapter: card("b", "Two"),
  version_id: "v",
  format: "pages",
  vertical: false,
  blocks: [],
  pages: [1, 2, 3, 4].map(() => ({ width: 60, height: 90 })),
  has_audio: false,
  bookmarks: [],
  chapters: [card("a", "One"), card("b", "Two"), card("c", "Three")],
  ...over,
});
const calls = () =>
  vi.mocked(fetch).mock.calls.map(([url, init]) => [url, init?.body && JSON.parse(String(init.body))]);

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
  window.scrollTo = vi.fn() as never;
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("turns manga pages right to left and records the place after two seconds", async () => {
  render(<ChapterReader slug="moon" data={chapter({})} signedIn start={0} />);
  expect(screen.getByAltText("Page 1")).toBeTruthy();
  fireEvent.keyDown(window, { key: "ArrowRight" });
  expect(screen.getByAltText("Page 1")).toBeTruthy();
  fireEvent.keyDown(window, { key: "ArrowLeft" });
  expect(screen.getByAltText("Page 2")).toBeTruthy();
  expect(calls()).toEqual([]);
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(calls()).toEqual([["/api/reading/works/moon/chapters/b/progress", { position: 0.5 }]]);
  fireEvent.click(screen.getByLabelText("Next page"));
  fireEvent.click(screen.getByLabelText("Next page"));
  await act(() => vi.advanceTimersByTimeAsync(4000));
  expect(calls().at(-1)![1]).toEqual({ position: 1 });
});

it("resumes at the saved page and shows spreads", () => {
  render(<ChapterReader slug="moon" data={chapter({})} signedIn start={0.75} />);
  expect(screen.getByAltText("Page 3")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Page layout"), { target: { value: "double" } });
  expect(screen.getByAltText("Page 4")).toBeTruthy();
  expect(screen.getByText(/One$/).getAttribute("href")).toBe("/read/moon/a");
  expect(screen.getByText(/^Three/).getAttribute("href")).toBe("/read/moon/c");
});

it("never records previews or locked chapters", async () => {
  render(<ChapterReader slug="moon" data={chapter({})} signedIn start={0} version="v" />);
  await act(() => vi.advanceTimersByTimeAsync(9000));
  cleanup();
  render(
    <ChapterReader
      slug="moon"
      data={chapter({ format: null, version_id: null, pages: [] })}
      signedIn={false}
      start={0}
    />,
  );
  expect(screen.getByText("This chapter is paid")).toBeTruthy();
  expect(screen.queryByText("Bookmark")).toBeNull();
  await act(() => vi.advanceTimersByTimeAsync(9000));
  expect(calls()).toEqual([]);
});
