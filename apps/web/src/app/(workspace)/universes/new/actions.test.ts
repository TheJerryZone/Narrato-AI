import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api/errors";

const { createUniverseMock, getWorkspaceContextMock, redirectMock } =
  vi.hoisted(() => ({
    createUniverseMock: vi.fn(),
    getWorkspaceContextMock: vi.fn(),
    redirectMock: vi.fn((destination: string) => {
      throw new Error(`NEXT_REDIRECT:${destination}`);
    }),
  }));

vi.mock("@/lib/api/data", () => ({ createUniverse: createUniverseMock }));
vi.mock("@/lib/workspace-context", () => ({
  getWorkspaceContext: getWorkspaceContextMock,
}));
vi.mock("next/navigation", () => ({ redirect: redirectMock }));

import { createUniverseAction } from "./actions";

function universeFormData() {
  const formData = new FormData();
  formData.set("workspace_id", "rendered-workspace");
  formData.set("name", "The Glass Meridian");
  formData.set("description", "");
  formData.set("genre", "science_fiction");
  formData.set("universe_type", "expansion");
  formData.set("primary_language", "ja");
  return formData;
}

describe("createUniverseAction", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    getWorkspaceContextMock.mockResolvedValue({
      status: "ready",
      workspace: { id: "active-workspace" },
    });
    createUniverseMock.mockRejectedValue(
      new ApiError(404, "workspace_not_found", "Workspace not found."),
    );
  });

  it("uses the workspace id rendered in the form", async () => {
    const result = await createUniverseAction(
      { fieldErrors: {} },
      universeFormData(),
    );

    expect(createUniverseMock).toHaveBeenCalledWith("rendered-workspace", {
      name: "The Glass Meridian",
      description: null,
      genre: "science_fiction",
      universe_type: "expansion",
      primary_language: "ja",
    });
    expect(result.formError).toBe("Workspace not found.");
  });

  it("uses the rendered workspace when the active context has none", async () => {
    getWorkspaceContextMock.mockResolvedValue({ status: "no_workspace" });

    const result = await createUniverseAction(
      { fieldErrors: {} },
      universeFormData(),
    );

    expect(createUniverseMock).toHaveBeenCalledWith(
      "rendered-workspace",
      expect.any(Object),
    );
    expect(result.formError).toBe("Workspace not found.");
  });
});
