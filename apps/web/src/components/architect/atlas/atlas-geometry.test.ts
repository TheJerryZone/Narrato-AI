import { describe, expect, it } from "vitest";
import {
  anchorOf,
  centroid,
  fitTransform,
  niceStep,
  pathFor,
  toMap,
} from "@/components/architect/atlas/atlas-geometry";

describe("atlas-geometry", () => {
  it("computes polygon centroid and path strings", () => {
    const square: [number, number][] = [
      [0, 0],
      [100, 0],
      [100, 100],
      [0, 100],
    ];
    expect(centroid(square)).toEqual([50, 50]);
    expect(pathFor(square, true)).toBe("M0.00 0.00 L100.00 0.00 L100.00 100.00 L0.00 100.00 Z");
  });

  it("fits map coordinates and round-trips screen-to-map transform", () => {
    const t = fitTransform(1000, 1000, 600, 600, 50);
    expect(t.k).toBeCloseTo(0.5);
    expect(toMap(t, t.x + 250 * t.k, t.y + 400 * t.k)).toEqual([250, 400]);
  });

  it("returns anchor point and clean grid step", () => {
    expect(
      anchorOf({
        entityId: "1",
        layerId: "l",
        geometryType: "point",
        coordinates: [42, 84],
        name: "Capital",
        entityType: "location",
        canonStatus: "canon",
      }),
    ).toEqual([42, 84]);
    expect(niceStep(1000, 8)).toBe(100);
  });
});
