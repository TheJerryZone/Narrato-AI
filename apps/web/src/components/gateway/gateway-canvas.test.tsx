import { render, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GatewayCanvas } from "@/components/gateway/gateway-canvas";

describe("GatewayCanvas", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the static fallback when WebGL is unavailable", async () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    const { container } = render(
      <GatewayCanvas introDurationMs={1000} playIntro={false} animate={false} />,
    );

    await waitFor(() => {
      expect(container.querySelector("div.gateway-fallback")).toBeInTheDocument();
    });
    expect(container.querySelector("canvas")).toBeNull();
  });
});
