import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("@/components/ui/button", () => ({
  Button: ({
    children,
    onClick,
    ...props
  }: {
    children: React.ReactNode;
    onClick?: () => void;
  }) => (
    <button onClick={onClick} {...props}>
      {children}
    </button>
  ),
}));

import { StreamError } from "./stream-error";

describe("StreamError", () => {
  it("renders the error message", () => {
    render(<StreamError onRetry={() => {}} />);

    expect(
      screen.getByText(
        "I ran into a problem generating this narrative. Try asking again."
      )
    ).toBeDefined();
  });

  it("renders a Retry button", () => {
    render(<StreamError onRetry={() => {}} />);

    expect(screen.getByText("Retry")).toBeDefined();
  });

  it("calls onRetry when Retry button is clicked", () => {
    const onRetry = vi.fn();
    render(<StreamError onRetry={onRetry} />);

    fireEvent.click(screen.getByText("Retry"));

    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("renders error text with destructive styling", () => {
    render(<StreamError onRetry={() => {}} />);

    const errorText = screen.getByText(
      "I ran into a problem generating this narrative. Try asking again."
    );
    expect(errorText.className).toContain("text-destructive");
  });
});
