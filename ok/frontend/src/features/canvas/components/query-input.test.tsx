import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

import { QueryInput } from "./query-input";

describe("QueryInput", () => {
  const mockOnSubmit = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders textarea with placeholder", () => {
    render(<QueryInput onSubmit={mockOnSubmit} />);
    const textarea = screen.getByPlaceholderText(
      "Ask anything about your organization..."
    );
    expect(textarea).toBeDefined();
    expect(textarea.tagName).toBe("TEXTAREA");
  });

  it("auto-focuses on mount when autoFocus is true", () => {
    render(<QueryInput onSubmit={mockOnSubmit} autoFocus />);
    const textarea = screen.getByPlaceholderText(
      "Ask anything about your organization..."
    );
    expect(document.activeElement).toBe(textarea);
  });

  it("calls onSubmit when Enter is pressed with text", () => {
    render(<QueryInput onSubmit={mockOnSubmit} />);
    const textarea = screen.getByPlaceholderText(
      "Ask anything about your organization..."
    );
    fireEvent.change(textarea, { target: { value: "What happened?" } });
    fireEvent.keyDown(textarea, { key: "Enter", shiftKey: false });
    expect(mockOnSubmit).toHaveBeenCalledWith("What happened?");
  });

  it("does not submit on Enter when input is empty", () => {
    render(<QueryInput onSubmit={mockOnSubmit} />);
    const textarea = screen.getByPlaceholderText(
      "Ask anything about your organization..."
    );
    fireEvent.keyDown(textarea, { key: "Enter", shiftKey: false });
    expect(mockOnSubmit).not.toHaveBeenCalled();
  });

  it("allows newline on Shift+Enter", () => {
    render(<QueryInput onSubmit={mockOnSubmit} />);
    const textarea = screen.getByPlaceholderText(
      "Ask anything about your organization..."
    );
    fireEvent.change(textarea, { target: { value: "Line 1" } });
    fireEvent.keyDown(textarea, { key: "Enter", shiftKey: true });
    expect(mockOnSubmit).not.toHaveBeenCalled();
  });

  it("applies focus ring styles on focus", () => {
    render(<QueryInput onSubmit={mockOnSubmit} />);
    const textarea = screen.getByPlaceholderText(
      "Ask anything about your organization..."
    );
    expect(textarea.className).toContain("focus-visible:ring-ok-orange");
  });

  it("can be controlled with value and onChange", () => {
    const mockChange = vi.fn();
    render(
      <QueryInput
        onSubmit={mockOnSubmit}
        value="test query"
        onChange={mockChange}
      />
    );
    const textarea = screen.getByDisplayValue("test query");
    expect(textarea).toBeDefined();
  });

  it("is disabled when disabled prop is true", () => {
    render(<QueryInput onSubmit={mockOnSubmit} disabled />);
    const textarea = screen.getByPlaceholderText(
      "Ask anything about your organization..."
    );
    expect(textarea.hasAttribute("disabled")).toBe(true);
  });
});
