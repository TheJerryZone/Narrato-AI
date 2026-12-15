import { render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import userEvent from "@testing-library/user-event";
import { UniverseForm } from "@/components/universes/universe-form";

const { createUniverseActionMock } = vi.hoisted(() => ({
  createUniverseActionMock: vi.fn(),
}));

vi.mock("@/app/(workspace)/universes/new/actions", () => ({
  createUniverseAction: createUniverseActionMock,
}));

describe("UniverseForm", () => {
  it("renders contract options and displays server field errors", () => {
    render(
      <UniverseForm
        workspaceId="workspace-123"
        initialState={{
          fieldErrors: {
            name: "Enter a universe name.",
            description: "Description is too long.",
          },
          requestId: "request-123",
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
    expect(screen.queryByText("Request ID: request-123")).not.toBeInTheDocument();
  });

  it("includes the workspace that rendered the form", () => {
    const { container } = render(<UniverseForm workspaceId="workspace-123" />);

    expect(
      container.querySelector<HTMLInputElement>('input[name="workspace_id"]'),
    ).toHaveValue("workspace-123");
  });

  it("shows request IDs inside form-level error alerts", () => {
    render(
      <UniverseForm
        workspaceId="workspace-123"
        initialState={{
          fieldErrors: {},
          formError: "The universe could not be created.",
          requestId: "request-456",
        }}
      />,
    );

    expect(screen.getByText("Request ID: request-456")).toBeInTheDocument();
  });

  it("preserves selected options when the action returns an error", async () => {
    const user = userEvent.setup();
    createUniverseActionMock
      .mockReset()
      .mockResolvedValue({
        fieldErrors: {},
        formError: "The universe could not be created.",
      });

    const { container } = render(
      <UniverseForm workspaceId="workspace-123" />,
    );
    const form = within(container);
    const genre = container.querySelector<HTMLSelectElement>(
      'select[name="genre"]',
    );
    const universeType = container.querySelector<HTMLInputElement>(
      'input[name="universe_type"][value="expansion"]',
    );
    const language = container.querySelector<HTMLSelectElement>(
      'select[name="primary_language"]',
    );

    expect(genre).toBeInTheDocument();
    expect(universeType).toBeInTheDocument();
    expect(language).toBeInTheDocument();
    await user.selectOptions(genre as HTMLSelectElement, "science_fiction");
    await user.click(universeType as HTMLInputElement);
    await user.selectOptions(language as HTMLSelectElement, "ja");
    expect(genre).toHaveValue("science_fiction");
    expect(universeType).toBeChecked();
    expect(language).toHaveValue("ja");
    await user.click(form.getByRole("button", { name: "Create universe" }));

    await waitFor(() => {
      expect(
        form.getByText("The universe could not be created."),
      ).toBeInTheDocument();
    });
    expect(genre).toHaveValue("science_fiction");
    expect(universeType).toBeChecked();
    expect(language).toHaveValue("ja");
  });
});
