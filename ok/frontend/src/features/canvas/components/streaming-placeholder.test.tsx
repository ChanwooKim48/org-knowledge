import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("@/components/ui/skeleton", () => ({
  Skeleton: ({ className, ...props }: { className?: string }) => (
    <div data-testid="skeleton" className={className} {...props} />
  ),
}));

import { StreamingPlaceholder } from "./streaming-placeholder";

describe("StreamingPlaceholder", () => {
  it("renders thinking indicator text", () => {
    render(<StreamingPlaceholder />);
    expect(
      screen.getByText("Searching organizational memory...")
    ).toBeDefined();
  });

  it("renders skeleton blocks", () => {
    render(<StreamingPlaceholder />);
    const skeletons = screen.getAllByTestId("skeleton");
    expect(skeletons.length).toBeGreaterThanOrEqual(3);
  });

  it("applies pulsing animation to thinking text", () => {
    render(<StreamingPlaceholder />);
    const text = screen.getByText("Searching organizational memory...");
    expect(text.className).toContain("animate-pulse");
  });
});
