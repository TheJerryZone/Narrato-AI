import { afterEach, describe, it, expect, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import {
  section,
  manuscript,
  importText,
  reorder,
  ordered,
  type Book,
  type World,
} from "./book";
import { Studio } from "./studio";

afterEach(() => vi.unstubAllGlobals());
const pages = () =>
  importText(
    "## First\r\nA *signal*.\n### Door\n  Silence.\n## Second\n### EXT. SHORE - DAY\nARI\nListen.",
    "Sea",
  );
describe("Manuscript exchange", () => {
  it("exports custom child headings even when the type matches a split style", () => {
    const parent = section("chapter", "Act I");
    const child = {
      ...section("chapter", "Descent"),
      style: "Inline continuation",
      parent_id: parent.id,
    };
    expect(manuscript([parent, child], "md")).toContain("## Descent");
  });
  it("preserves a split paragraph after edits without separating a split word", () => {
    const items = importText("x".repeat(499999) + "\nNext.", "Novel");
    items[0].body = "New paragraph.";
    for (const format of ["txt", "md", "fountain"] as const) {
      expect(manuscript(items, format)).toContain("New paragraph.\n\nNext.");
    }
    const unbroken = "x".repeat(499999) + "word";
    expect(
      manuscript(importText(unbroken, "Novel"), "txt").endsWith("word\n"),
    ).toBe(true);
  });
  it("does not parse leading periods as forced scenes outside Fountain", () => {
    expect(importText("## One\n.Keep the punctuation", "Sea")[0].body).toBe(
      ".Keep the punctuation\n",
    );
  });
  it("keeps chapter continuations before child scenes even in chapter-only exports", () => {
    const items = importText(
      "## One\n" + "x".repeat(500000) + "End of chapter\n### Night\nAt sea.",
      "Sea",
    );
    for (const format of ["md", "fountain"] as const) {
      const parsed = importText(
        manuscript(items, format),
        "Sea",
        format === "fountain",
      );
      expect(parsed.find((p) => p.title === "Night")?.parent_id).toBe(
        parsed[0].id,
      );
      expect(items[0].body).toHaveLength(500000);
    }
    for (const chapter of [undefined, items[0]]) {
      const text = manuscript(items, "md", chapter);
      expect(text).toContain("End of chapter");
      expect(text.indexOf("At sea.")).toBeGreaterThan(
        text.indexOf("End of chapter"),
      );
    }
  });
  it("moves a standalone scene past a chapter and its children", () => {
    const scene = section("scene", "Prologue");
    const items = [scene, ...pages()];
    const ids = reorder(items, scene, 1)!;
    expect(ordered(ids.map((id) => items.find((i) => i.id === id)!))[2]).toBe(
      scene,
    );
  });
  it("splits long novels without losing prose or splitting surrogate pairs", () => {
    const novel = "a".repeat(499999) + "𐀀" + "b".repeat(500002);
    const parts = importText(novel, "Novel");
    expect(parts).toHaveLength(3);
    expect(parts.every((p) => p.body.length <= 500000)).toBe(true);
    expect(parts[1].body.startsWith("𐀀")).toBe(true);
    expect(parts.map((p) => p.body).join("")).toBe(novel + "\n");
  });
  it("preserves formatting, hierarchy and speaker breaks", () => {
    const items = pages();
    expect(items).toHaveLength(4);
    expect(items[1].parent_id).toBe(items[0].id);
    expect(manuscript(items, "md")).toContain("A *signal*.");
    expect(manuscript(items, "txt", items[0])).not.toContain("Listen");
    expect(manuscript(items, "fountain")).toContain("ARI\nListen.");
    const result = importText(manuscript(items, "fountain"), "Sea", true);
    expect(result.map((x) => [x.kind, x.title])).toEqual(
      items.map((x) => [x.kind, x.title]),
    );
    expect(result[1].parent_id).toBe(result[0].id);
  });
  it("moves a chapter with all its scenes", () => {
    const items = pages();
    const order = reorder(items, items[0], 1)!;
    expect(ordered(order.map((id) => items.find((i) => i.id === id)!))).toEqual(
      [items[2], items[3], items[0], items[1]],
    );
  });
});
function setup(edit = true) {
  const items = [section("brief", "Sea"), ...pages()];
  const book = {
    items,
    branches: [
      {
        id: "b",
        name: "Original",
        official: true,
        version: 1,
        abandoned: false,
        fork_id: null,
      },
    ],
    branch_id: "b",
    head: {
      id: "v",
      version: 1,
      author: "Ari",
      note: "Draft",
      created_at: "2026-01-01",
      changed: [],
    },
    history: [],
    notes: [],
  } satisfies Book;
  const world: World = {
    id: "u",
    name: "World",
    calendar: "Solar",
    ai: false,
    entities: [],
    relations: [],
    can: { edit, review: false, approve: false, create: edit },
  };
  render(<Studio initial={book} world={world} storyId="s" />);
  return book;
}
describe("Writing desk", () => {
  it("guards shell links between edits and autosave", () => {
    setup();
    const confirm = vi.fn(() => false),
      leave = vi.fn();
    vi.stubGlobal("confirm", confirm);
    render(
      <a href="/deck" onClick={leave}>
        Leave desk
      </a>,
    );
    const body = screen.getByLabelText("Manuscript");
    fireEvent.change(body, { target: { value: "unsaved" } });
    fireEvent.click(screen.getByText("Leave desk"));
    expect(confirm).toHaveBeenCalledOnce();
    expect(leave).not.toHaveBeenCalled();
    expect(body).toHaveValue("unsaved");
  });
  it("does not carry a replacement into a different review target", () => {
    const book = setup();
    fireEvent.click(screen.getByText("Review"));
    fireEvent.click(screen.getByText("Suggest edit"));
    expect(screen.getByText("Send suggestion")).toBeVisible();
    fireEvent.change(screen.getByLabelText("Focus"), {
      target: { value: book.items[2].id },
    });
    expect(screen.queryByText("Send suggestion")).toBeNull();
  });
  it("supports undo, redo and a version-bound save", async () => {
    const book = setup();
    const mock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          branch_id: "b",
          version: 2,
          revision: { ...book.head, version: 2 },
        }),
      ),
    );
    vi.stubGlobal("fetch", mock);
    const body = screen.getByLabelText("Manuscript");
    fireEvent.change(body, { target: { value: "The end." } });
    fireEvent.click(screen.getByText("Undo"));
    expect(body).toHaveValue(book.items[1].body);
    fireEvent.click(screen.getByText("Redo"));
    expect(body).toHaveValue("The end.");
    fireEvent.click(screen.getByText("Save"));
    await screen.findByText(/· v2/);
    expect(JSON.parse(mock.mock.calls[0][1].body)).toMatchObject({
      expected_version: 1,
      item: { body: "The end." },
    });
  });
  it("keeps unsaved text on a concurrent change", async () => {
    setup();
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(
            JSON.stringify({ error: { message: "Newer revision" } }),
            { status: 409 },
          ),
        ),
    );
    const body = screen.getByLabelText("Manuscript");
    fireEvent.change(body, { target: { value: "Keep me" } });
    fireEvent.click(screen.getByText("Save"));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("Newer revision"),
    );
    expect(body).toHaveValue("Keep me");
    expect(screen.getByText("Story Forge")).toBeDisabled();
  });
  it("does not expose editing controls to viewers", () => {
    setup(false);
    expect(screen.getByLabelText("Manuscript")).toBeDisabled();
    expect(screen.queryByText("Save")).toBeNull();
    fireEvent.click(screen.getByText("Review"));
    expect(screen.queryByText("Suggest edit")).toBeNull();
  });
});
