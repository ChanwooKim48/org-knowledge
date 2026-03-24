import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import React from "react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

// Simple passthrough mocks for Tooltip
vi.mock("@/components/ui/tooltip", () => ({
  Tooltip: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  TooltipTrigger: ({ children, render: renderProp, ...props }: React.PropsWithChildren<{ render?: React.ReactElement }>) => {
    // When render is used, clone it and inject children
    if (renderProp) {
      return React.cloneElement(renderProp, {}, children);
    }
    return <div {...props}>{children}</div>;
  },
  TooltipContent: ({ children }: { children: React.ReactNode }) => <div data-testid="tooltip-content">{children}</div>,
  TooltipProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

// Simple passthrough mocks for Popover
vi.mock("@/components/ui/popover", () => ({
  Popover: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  PopoverTrigger: ({ children, render: renderProp, ...props }: React.PropsWithChildren<{ render?: React.ReactElement }>) => {
    if (renderProp) {
      return React.cloneElement(renderProp, {}, children);
    }
    return <div {...props}>{children}</div>;
  },
  PopoverContent: ({ children }: { children: React.ReactNode }) => <div data-testid="popover-content">{children}</div>,
}));

vi.mock("@/components/shared/source-type-icon", () => ({
  SourceTypeIcon: ({ sourceType }: { sourceType: string }) => <span data-testid="source-icon">{sourceType}</span>,
  getSourceTypeConfig: (type: string) => ({
    label: type === "slack" ? "Slack" : "Meeting",
    colorClass: "bg-blue-100",
    icon: () => null,
  }),
}));

import { SourceAttribution } from "./source-attribution";

describe("SourceAttribution", () => {
  it("renders static superscript when not interactive", () => {
    render(
      <SourceAttribution citationNumber={1} isInteractive={false} />
    );
    const sup = screen.getByText("1");
    expect(sup.tagName).toBe("SUP");
    expect(sup.getAttribute("aria-label")).toBe("Source 1");
  });

  it("renders static superscript when metadata is undefined", () => {
    render(
      <SourceAttribution citationNumber={2} isInteractive={true} />
    );
    const sup = screen.getByText("2");
    expect(sup.tagName).toBe("SUP");
  });

  it("renders interactive button with aria-label when metadata is provided", () => {
    const metadata = {
      citationNumber: 1,
      sourceType: "slack",
      title: "Claims Channel",
      people: ["Park Sunwoo"],
      date: "2026-03-05T10:00:00Z",
      snippet: "The policy was discussed",
      ingestionSourceId: "src-1",
    };

    render(
      <SourceAttribution
        citationNumber={1}
        sourceMetadata={metadata}
        isInteractive={true}
      />
    );

    const button = screen.getByRole("button");
    expect(button).toBeDefined();
    expect(button.getAttribute("aria-label")).toContain("Source 1");
    expect(button.getAttribute("aria-label")).toContain("Slack");
    expect(button.getAttribute("aria-label")).toContain("Claims Channel");
  });

  it("renders popover with source details", () => {
    const metadata = {
      citationNumber: 1,
      sourceType: "meeting",
      title: "Claims Team Weekly",
      people: ["Park Sunwoo", "Kim Jiyeon"],
      date: "2026-03-05T10:00:00Z",
      snippet: "Discussed restructuring risk model",
      ingestionSourceId: "src-1",
    };

    render(
      <SourceAttribution
        citationNumber={1}
        sourceMetadata={metadata}
        isInteractive={true}
      />
    );

    const popover = screen.getByTestId("popover-content");
    expect(popover.textContent).toContain("Claims Team Weekly");
    expect(popover.textContent).toContain("Park Sunwoo, Kim Jiyeon");
    expect(popover.textContent).toContain("Discussed restructuring risk model");
  });
});
