import { describe, expect, it } from "vitest";
import { UNIVERSE_GENRES, UNIVERSE_TYPES } from "@narrato/contracts";
import { GENRE_LABELS, UNIVERSE_TYPE_OPTIONS } from "@/lib/universe-options";

describe("universe options", () => {
  it("covers every genre and universe type in the contracts", () => {
    expect(Object.keys(GENRE_LABELS).sort()).toEqual([...UNIVERSE_GENRES].sort());
    expect(Object.keys(UNIVERSE_TYPE_OPTIONS).sort()).toEqual(
      [...UNIVERSE_TYPES].sort(),
    );
  });
});
