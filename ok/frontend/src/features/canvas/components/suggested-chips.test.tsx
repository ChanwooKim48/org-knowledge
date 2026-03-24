import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

import { SuggestedChips } from "./suggested-chips";

describe("SuggestedChips", () => {
  const mockOnSelect = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders all suggested question chips", () => {
    render(<SuggestedChips onSelect={mockOnSelect} />);
    expect(
      screen.getByText("What happened in the last leadership review?")
    ).toBeDefined();
    expect(
      screen.getByText("Who is working on the claims automation project?")
    ).toBeDefined();
    expect(
      screen.getByText("Why did we change the risk assessment model?")
    ).toBeDefined();
    expect(
      screen.getByText("What decisions were made about Q4 planning?")
    ).toBeDefined();
  });

  it("calls onSelect with question text when chip is clicked", () => {
    render(<SuggestedChips onSelect={mockOnSelect} />);
    const chip = screen.getByText(
      "What happened in the last leadership review?"
    );
    fireEvent.click(chip);
    expect(mockOnSelect).toHaveBeenCalledWith(
      "What happened in the last leadership review?"
    );
  });

  it("renders chips as buttons", () => {
    render(<SuggestedChips onSelect={mockOnSelect} />);
    const buttons = screen.getAllByRole("button");
    expect(buttons.length).toBe(4);
  });
});
