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

vi.mock("@/components/ui/input", () => ({
  Input: (props: React.InputHTMLAttributes<HTMLInputElement>) => (
    <input {...props} />
  ),
}));

vi.mock("@/components/ui/skeleton", () => ({
  Skeleton: ({ className }: { className?: string }) => (
    <div data-testid="skeleton" className={className} />
  ),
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

vi.mock("lucide-react", () => ({
  Search: () => <span data-testid="search-icon" />,
  X: () => <span data-testid="x-icon" />,
}));

const mockUseQueryHistory = vi.fn();
vi.mock("@/features/canvas/hooks/use-query-history", () => ({
  useQueryHistory: (...args: unknown[]) => mockUseQueryHistory(...args),
}));

vi.mock("@/features/canvas/components/query-history-card", () => ({
  QueryHistoryCard: ({ item }: { item: { id: string; query_text: string } }) => (
    <div data-testid={`card-${item.id}`}>{item.query_text}</div>
  ),
}));

import { QueryHistoryList } from "./query-history-list";

describe("QueryHistoryList", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows loading skeletons while loading", () => {
    mockUseQueryHistory.mockReturnValue({
      threads: [],
      fetchNextPage: vi.fn(),
      hasNextPage: false,
      isFetchingNextPage: false,
      isLoading: true,
      isError: false,
    });

    render(<QueryHistoryList />);
    expect(screen.getByTestId("history-skeletons")).toBeDefined();
  });

  it("shows empty state when no history", () => {
    mockUseQueryHistory.mockReturnValue({
      threads: [],
      fetchNextPage: vi.fn(),
      hasNextPage: false,
      isFetchingNextPage: false,
      isLoading: false,
      isError: false,
    });

    render(<QueryHistoryList />);
    expect(screen.getByTestId("history-empty")).toBeDefined();
    expect(screen.getByText(/No queries yet/)).toBeDefined();
  });

  it("renders thread cards when data available", () => {
    mockUseQueryHistory.mockReturnValue({
      threads: [
        {
          id: "q1",
          query_text: "First query",
          created_at: new Date().toISOString(),
          source_count: 3,
          narrative_preview: "Preview...",
          thread_id: "q1",
          response_mode: "standard",
        },
        {
          id: "q2",
          query_text: "Second query",
          created_at: new Date().toISOString(),
          source_count: 1,
          narrative_preview: "Another preview",
          thread_id: "q2",
          response_mode: "quick",
        },
      ],
      fetchNextPage: vi.fn(),
      hasNextPage: false,
      isFetchingNextPage: false,
      isLoading: false,
      isError: false,
    });

    render(<QueryHistoryList />);
    expect(screen.getByTestId("history-list")).toBeDefined();
    expect(screen.getByTestId("card-q1")).toBeDefined();
    expect(screen.getByTestId("card-q2")).toBeDefined();
  });

  it("renders search input", () => {
    mockUseQueryHistory.mockReturnValue({
      threads: [],
      fetchNextPage: vi.fn(),
      hasNextPage: false,
      isFetchingNextPage: false,
      isLoading: false,
      isError: false,
    });

    render(<QueryHistoryList />);
    expect(screen.getByPlaceholderText("Search your questions...")).toBeDefined();
  });

  it("shows error state", () => {
    mockUseQueryHistory.mockReturnValue({
      threads: [],
      fetchNextPage: vi.fn(),
      hasNextPage: false,
      isFetchingNextPage: false,
      isLoading: false,
      isError: true,
    });

    render(<QueryHistoryList />);
    expect(screen.getByText(/Something went wrong/)).toBeDefined();
  });
});
