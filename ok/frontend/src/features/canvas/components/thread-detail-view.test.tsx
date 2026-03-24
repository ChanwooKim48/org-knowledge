import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...props
  }: {
    href: string;
    children: React.ReactNode;
  }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("lucide-react", () => ({
  ArrowLeft: () => <span data-testid="arrow-left" />,
}));

vi.mock("@/components/ui/skeleton", () => ({
  Skeleton: ({ className }: { className?: string }) => (
    <div data-testid="skeleton" className={className} />
  ),
}));

const mockSetThreadId = vi.fn();
vi.mock("@/lib/stores/canvas-store", () => ({
  useCanvasStore: () => ({
    setThreadId: mockSetThreadId,
  }),
}));

const mockUseThreadDetail = vi.fn();
vi.mock("@/features/canvas/hooks/use-thread-detail", () => ({
  useThreadDetail: (...args: unknown[]) => mockUseThreadDetail(...args),
}));

vi.mock("@/features/canvas/components/narrative-viewer", () => ({
  NarrativeViewer: ({ message }: { message: { id: string } }) => (
    <div data-testid={`narrative-${message.id}`}>Narrative</div>
  ),
}));

import { ThreadDetailView } from "./thread-detail-view";

const mockThread = {
  thread_id: "q1",
  queries: [
    {
      id: "q1",
      query_text: "Why did we restructure?",
      created_at: "2026-03-20T10:00:00Z",
      response_mode: "standard",
      narrative: {
        query_id: "q1",
        narrative_response_id: "nr1",
        narrative_text: "The restructuring happened...",
        sources: [],
        entities_referenced: [],
        created_at: "2026-03-20T10:00:01Z",
      },
    },
    {
      id: "q2",
      query_text: "Who was involved?",
      created_at: "2026-03-20T10:01:00Z",
      response_mode: "standard",
      narrative: {
        query_id: "q2",
        narrative_response_id: "nr2",
        narrative_text: "Park Sunwoo led...",
        sources: [],
        entities_referenced: [],
        created_at: "2026-03-20T10:01:01Z",
      },
    },
  ],
};

describe("ThreadDetailView", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows loading state", () => {
    mockUseThreadDetail.mockReturnValue({
      data: undefined,
      isLoading: true,
      isError: false,
    });

    render(<ThreadDetailView threadId="q1" />);
    expect(screen.getAllByTestId("skeleton").length).toBeGreaterThan(0);
  });

  it("shows error state with back link", () => {
    mockUseThreadDetail.mockReturnValue({
      data: undefined,
      isLoading: false,
      isError: true,
    });

    render(<ThreadDetailView threadId="q1" />);
    expect(screen.getByText(/couldn't be found/)).toBeDefined();
    expect(screen.getByText("Back to History")).toBeDefined();
  });

  it("renders Q&A pairs in conversation order", () => {
    mockUseThreadDetail.mockReturnValue({
      data: mockThread,
      isLoading: false,
      isError: false,
    });

    render(<ThreadDetailView threadId="q1" />);
    expect(screen.getByText("Why did we restructure?")).toBeDefined();
    expect(screen.getByText("Who was involved?")).toBeDefined();
    expect(screen.getByTestId("narrative-nr1")).toBeDefined();
    expect(screen.getByTestId("narrative-nr2")).toBeDefined();
  });

  it("shows back to history link", () => {
    mockUseThreadDetail.mockReturnValue({
      data: mockThread,
      isLoading: false,
      isError: false,
    });

    render(<ThreadDetailView threadId="q1" />);
    const backLink = screen.getByText("Back to History");
    expect(backLink.closest("a")?.getAttribute("href")).toBe("/history");
  });

  it("sets threadId in canvas-store", () => {
    mockUseThreadDetail.mockReturnValue({
      data: mockThread,
      isLoading: false,
      isError: false,
    });

    render(<ThreadDetailView threadId="q1" />);
    expect(mockSetThreadId).toHaveBeenCalledWith("q1");
  });
});
