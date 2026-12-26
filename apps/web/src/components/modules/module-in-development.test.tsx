import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ModuleInDevelopment } from "@/components/modules/module-in-development";

describe("ModuleInDevelopment", () => {
  it("explains the module status and planned capabilities without controls", () => {
    render(<ModuleInDevelopment moduleId="canon-intelligence" />);

    expect(
      screen.getByRole("heading", { name: "Canon Intelligence" }),
    ).toBeInTheDocument();
    expect(screen.getByText("In development")).toBeInTheDocument();
    expect(
      screen.getByText("Canon validation"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/will not create or save module content/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
