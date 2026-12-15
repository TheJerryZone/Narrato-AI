import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { UniverseForm } from "@/components/universes/universe-form";

vi.mock("@/app/(workspace)/universes/new/actions", () => ({
  createUniverseAction: vi.fn(),
}));

describe("UniverseForm", () => {
  it("renders contract options and displays server field errors", () => {
    render(
      <UniverseForm
        initialState={{
          fieldErrors: {
            name: "Enter a universe name.",
            description: "Description is too long.",
          },
        }}
      />,
    );

    expect(screen.getByLabelText("Universe name")).toBeInTheDocument();
    expect(screen.getByLabelText("Description")).toBeInTheDocument();
    expect(screen.getByLabelText("Primary genre")).toBeInTheDocument();
    expect(screen.getByLabelText("Primary language")).toBeInTheDocument();
    expect(screen.getAllByRole("radio")).toHaveLength(4);
    expect(screen.getByText("Enter a universe name.")).toBeInTheDocument();
    expect(screen.getByText("Description is too long.")).toBeInTheDocument();
    expect(screen.getByLabelText("Universe name")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(screen.getByText("Science fiction")).toBeInTheDocument();
    expect(screen.getByText("Portuguese (Brazil)")).toBeInTheDocument();
  });
});
