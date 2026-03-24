import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("@/components/ui/button", () => ({
  Button: ({
    children,
    onClick,
    variant,
    ...props
  }: {
    children: React.ReactNode;
    onClick?: () => void;
    variant?: string;
  }) => (
    <button data-variant={variant} onClick={onClick} {...props}>
      {children}
    </button>
  ),
}));

const mockCopyNarrative = vi.fn().mockResolvedValue(undefined);
const mockShareNarrative = vi.fn().mockResolvedValue(undefined);
vi.mock("@/features/canvas/hooks/use-narrative-actions", () => ({
  useNarrativeActions: () => ({
    copyNarrative: mockCopyNarrative,
    shareNarrative: mockShareNarrative,
  }),
}));

const mockToastInfo = vi.fn();
vi.mock("@/lib/utils/toast", () => ({
  toastInfo: (...args: unknown[]) => mockToastInfo(...args),
}));

import { NarrativeActionBar } from "./narrative-action-bar";

describe("NarrativeActionBar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    Object.assign(navigator, {
      clipboard: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
  });

  it("renders Copy, Share, and Correct buttons", () => {
    render(<NarrativeActionBar visible narrativeText="text" />);

    expect(screen.getByText("Copy")).toBeDefined();
    expect(screen.getByText("Share")).toBeDefined();
    expect(screen.getByText("Correct")).toBeDefined();
  });

  it("Copy button uses secondary variant", () => {
    render(<NarrativeActionBar visible narrativeText="text" />);

    const copyBtn = screen.getByText("Copy");
    expect(copyBtn.getAttribute("data-variant")).toBe("secondary");
  });

  it("Correct button uses ghost variant", () => {
    render(<NarrativeActionBar visible narrativeText="text" />);

    const correctBtn = screen.getByText("Correct");
    expect(correctBtn.getAttribute("data-variant")).toBe("ghost");
  });

  it("calls copyNarrative on Copy click", async () => {
    render(
      <NarrativeActionBar
        visible
        narrativeText="The narrative [1]."
        sources={[{ citation_number: 1, source_type: "meeting", title: "Weekly" }]}
      />
    );

    fireEvent.click(screen.getByText("Copy"));

    await vi.waitFor(() => {
      expect(mockCopyNarrative).toHaveBeenCalledWith("The narrative [1].", [
        { citation_number: 1, source_type: "meeting", title: "Weekly" },
      ]);
    });
  });

  it("calls shareNarrative when narrativeId is provided", async () => {
    render(
      <NarrativeActionBar
        visible
        narrativeText="text"
        narrativeId="nr_123"
      />
    );

    fireEvent.click(screen.getByText("Share"));

    await vi.waitFor(() => {
      expect(mockShareNarrative).toHaveBeenCalledWith("nr_123");
    });
  });

  it("falls back to copying current URL when no narrativeId", async () => {
    render(<NarrativeActionBar visible narrativeText="text" />);

    fireEvent.click(screen.getByText("Share"));

    await vi.waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalled();
    });
  });

  it("shows toast on Correct click", () => {
    render(<NarrativeActionBar visible narrativeText="text" />);

    fireEvent.click(screen.getByText("Correct"));

    expect(mockToastInfo).toHaveBeenCalledWith("Correction mode coming soon");
  });

  it("applies opacity-0 when not visible", () => {
    const { container } = render(
      <NarrativeActionBar visible={false} narrativeText="text" />
    );

    const wrapper = container.firstElementChild as HTMLElement;
    expect(wrapper.className).toContain("opacity-0");
  });
});
