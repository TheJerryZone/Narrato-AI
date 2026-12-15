import { describe, expect, it } from "vitest";
import { safeInternalPath } from "@/lib/auth/redirects";

describe("safeInternalPath", () => {
  it("normalizes control characters without escaping the internal origin", () => {
    expect(safeInternalPath("/\t/evil.com")).toBe("/%09/evil.com");
    expect(safeInternalPath("/\n/evil.com")).toBe("/%0A/evil.com");
    expect(safeInternalPath("/%2F%2Fevil.com")).toBe("/%2F%2Fevil.com");
  });

  it("rejects external redirect destinations", () => {
    expect(safeInternalPath("//evil.com")).toBeUndefined();
    expect(safeInternalPath("https://x")).toBeUndefined();
    expect(safeInternalPath("/.//evil.com")).toBeUndefined();
    expect(safeInternalPath("/a/..//evil.com")).toBeUndefined();
    expect(safeInternalPath("/%2e//evil.com")).toBeUndefined();
  });

  it("preserves internal path, query, and fragment", () => {
    expect(safeInternalPath("/settings?a=1#b")).toBe("/settings?a=1#b");
  });
});
