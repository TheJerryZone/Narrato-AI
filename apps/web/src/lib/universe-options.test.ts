import { describe, expect, it } from "vitest";
import { UNIVERSE_GENRES, UNIVERSE_TYPES } from "@narrato/contracts";
import {
  GENRE_LABELS,
  languageLabel,
  UNIVERSE_STATUS_LABELS,
  UNIVERSE_TYPE_OPTIONS,
} from "@/lib/universe-options";

describe("universe options", () => {
  it("covers every genre and universe type in the contracts", () => {
    expect(Object.keys(GENRE_LABELS).sort()).toEqual([...UNIVERSE_GENRES].sort());
    expect(Object.keys(UNIVERSE_TYPE_OPTIONS).sort()).toEqual(
      [...UNIVERSE_TYPES].sort(),
    );
  });

  it("shows language labels and preserves unknown tags", () => {
    expect(languageLabel("en")).toBe("English");
    expect(languageLabel("pt-BR")).toBe("Portuguese (Brazil)");
    expect(languageLabel("xx")).toBe("xx");
  });

  it("shows human-readable universe statuses", () => {
    expect(UNIVERSE_STATUS_LABELS).toEqual({
      draft: "Draft",
      active: "Active",
      archived: "Archived",
    });
  });
});
