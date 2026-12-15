import { describe, expect, it } from "vitest";
import { deriveGettingStarted } from "@/lib/getting-started";

describe("deriveGettingStarted", () => {
  it("offers creation before a universe exists and labels later steps", () => {
    const items = deriveGettingStarted(0);

    expect(items[0]).toMatchObject({
      label: "Create your first universe",
      href: "/universes/new",
      status: "available",
    });
    expect(items[1]).toMatchObject({
      label: "Review workspace settings",
      href: "/settings",
      status: "informational",
    });
    expect(items.slice(2).every((item) => item.phase === "Available in a later phase")).toBe(true);
  });

  it("marks universe setup complete when the API reports a universe", () => {
    expect(deriveGettingStarted(1)[0].status).toBe("complete");
  });
});
