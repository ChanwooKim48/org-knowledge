import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    className,
    ...props
  }: {
    href: string;
    children: React.ReactNode;
    className?: string;
  }) => (
    <a href={href} className={className} {...props}>
      {children}
    </a>
  ),
}));

import { QueryHistoryCard } from "./query-history-card";

const mockItem = {
  id: "q1",
  query_text: "Why did we restructure the risk models?",
  created_at: new Date(Date.now() - 3600_000).toISOString(), // 1 hour ago
  source_count: 5,
  narrative_preview: "The risk models were restructured due to regulatory changes...",
  thread_id: "q1",
  response_mode: "standard",
};

describe("QueryHistoryCard", () => {
  it("renders query text", () => {
    render(<QueryHistoryCard item={mockItem} />);
    expect(screen.getByText(mockItem.query_text)).toBeDefined();
  });

  it("renders source count", () => {
    render(<QueryHistoryCard item={mockItem} />);
    expect(screen.getByText(/5 sources/)).toBeDefined();
  });

  it("renders narrative preview", () => {
    render(<QueryHistoryCard item={mockItem} />);
    expect(screen.getByText(mockItem.narrative_preview)).toBeDefined();
  });

  it("links to thread detail page", () => {
    render(<QueryHistoryCard item={mockItem} />);
    const link = screen.getByRole("listitem");
    expect(link.getAttribute("href")).toBe("/history/q1");
  });

  it("renders relative date", () => {
    render(<QueryHistoryCard item={mockItem} />);
    expect(screen.getByText(/1h ago/)).toBeDefined();
  });

  it("handles singular source", () => {
    render(
      <QueryHistoryCard item={{ ...mockItem, source_count: 1 }} />
    );
    expect(screen.getByText(/1 source/)).toBeDefined();
  });
});
