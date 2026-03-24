import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("@/components/ui/tooltip", () => ({
  Tooltip: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  TooltipTrigger: ({
    children,
  }: {
    children: React.ReactNode;
    asChild?: boolean;
  }) => <>{children}</>,
  TooltipContent: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="tooltip-content">{children}</div>
  ),
}));

import { DepthSelector } from "./depth-selector";

describe("DepthSelector", () => {
  it("renders three mode options", () => {
    render(<DepthSelector value="standard" onChange={() => {}} />);
    expect(screen.getByText("Quick")).toBeDefined();
    expect(screen.getByText("Standard")).toBeDefined();
    expect(screen.getByText("Deep")).toBeDefined();
  });

  it("has radiogroup role with correct aria-label", () => {
    render(<DepthSelector value="standard" onChange={() => {}} />);
    const group = screen.getByRole("radiogroup");
    expect(group.getAttribute("aria-label")).toBe("Response depth");
  });

  it("marks active mode with aria-checked true", () => {
    render(<DepthSelector value="quick" onChange={() => {}} />);
    const radios = screen.getAllByRole("radio");
    const quickRadio = radios.find((r) =>
      r.getAttribute("aria-label")?.startsWith("Quick")
    );
    expect(quickRadio?.getAttribute("aria-checked")).toBe("true");
  });

  it("marks inactive modes as not checked", () => {
    render(<DepthSelector value="quick" onChange={() => {}} />);
    const radios = screen.getAllByRole("radio");
    const standardRadio = radios.find((r) =>
      r.getAttribute("aria-label")?.startsWith("Standard")
    );
    expect(standardRadio?.getAttribute("aria-checked")).toBe("false");
  });

  it("calls onChange when clicking a different mode", () => {
    const onChange = vi.fn();
    render(<DepthSelector value="standard" onChange={onChange} />);

    fireEvent.click(screen.getByText("Deep"));
    expect(onChange).toHaveBeenCalledWith("deep");
  });

  it("navigates with arrow keys", () => {
    const onChange = vi.fn();
    render(<DepthSelector value="standard" onChange={onChange} />);

    const group = screen.getByRole("radiogroup");
    fireEvent.keyDown(group, { key: "ArrowRight" });
    expect(onChange).toHaveBeenCalledWith("deep");
  });

  it("wraps around from deep to quick with ArrowRight", () => {
    const onChange = vi.fn();
    render(<DepthSelector value="deep" onChange={onChange} />);

    const group = screen.getByRole("radiogroup");
    fireEvent.keyDown(group, { key: "ArrowRight" });
    expect(onChange).toHaveBeenCalledWith("quick");
  });

  it("disables all buttons when disabled prop is true", () => {
    render(<DepthSelector value="standard" onChange={() => {}} disabled />);
    const radios = screen.getAllByRole("radio");
    radios.forEach((radio) => {
      expect(radio.hasAttribute("disabled")).toBe(true);
    });
  });
});
