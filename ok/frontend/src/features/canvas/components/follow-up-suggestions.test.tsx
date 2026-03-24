import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

import { FollowUpSuggestions } from "./follow-up-suggestions";

describe("FollowUpSuggestions", () => {
  it("renders suggestion chips when visible", () => {
    render(<FollowUpSuggestions visible onSelect={() => {}} />);

    expect(screen.getByText("Want to know more about who was involved?")).toBeDefined();
    expect(screen.getByText("Trace what happened after this decision?")).toBeDefined();
    expect(screen.getByText("What related changes followed?")).toBeDefined();
  });

  it("applies opacity-0 when not visible", () => {
    const { container } = render(
      <FollowUpSuggestions visible={false} onSelect={() => {}} />
    );

    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper.className).toContain("opacity-0");
  });

  it("applies opacity-100 when visible", () => {
    const { container } = render(
      <FollowUpSuggestions visible onSelect={() => {}} />
    );

    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper.className).toContain("opacity-100");
  });

  it("calls onSelect with suggestion text when clicked", () => {
    const onSelect = vi.fn();
    render(<FollowUpSuggestions visible onSelect={onSelect} />);

    fireEvent.click(screen.getByText("What related changes followed?"));

    expect(onSelect).toHaveBeenCalledWith("What related changes followed?");
  });
});
