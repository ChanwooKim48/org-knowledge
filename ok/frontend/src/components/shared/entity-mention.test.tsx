import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import React from "react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("@/components/ui/tooltip", () => ({
  Tooltip: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  TooltipTrigger: ({ children, render: renderProp }: React.PropsWithChildren<{ render?: React.ReactElement }>) => {
    if (renderProp) return React.cloneElement(renderProp, {}, children);
    return <div>{children}</div>;
  },
  TooltipContent: ({ children }: { children: React.ReactNode }) => <div data-testid="tooltip-content">{children}</div>,
  TooltipProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

vi.mock("@/components/ui/popover", () => ({
  Popover: ({ children }: { children: React.ReactNode; open?: boolean; onOpenChange?: (open: boolean) => void }) => <>{children}</>,
  PopoverTrigger: ({ children, render: renderProp }: React.PropsWithChildren<{ render?: React.ReactElement }>) => {
    if (renderProp) return React.cloneElement(renderProp, {}, children);
    return <div>{children}</div>;
  },
  PopoverContent: ({ children }: { children: React.ReactNode }) => <div data-testid="entity-popover-content">{children}</div>,
}));

vi.mock("@/components/shared/entity-type-badge", () => ({
  EntityTypeBadge: ({ entityType }: { entityType: string }) => <span data-testid="entity-badge">{entityType}</span>,
}));

import { EntityMention } from "./entity-mention";

describe("EntityMention", () => {
  const defaultEntity = {
    entityId: "ent-1",
    entityName: "Park Sunwoo",
    entityType: "person",
    description: "VP of Claims",
  };

  it("renders entity name as a button", () => {
    render(
      <EntityMention entity={defaultEntity} onAskMore={vi.fn()} />
    );

    const button = screen.getByRole("button", { name: /Park Sunwoo/i });
    expect(button).toBeDefined();
    expect(button.textContent).toContain("Park Sunwoo");
  });

  it("has correct aria-label", () => {
    render(
      <EntityMention entity={defaultEntity} onAskMore={vi.fn()} />
    );

    const button = screen.getByRole("button", { name: /person: Park Sunwoo/ });
    expect(button.getAttribute("aria-label")).toBe("person: Park Sunwoo");
  });

  it("renders popover with entity details", () => {
    const details = {
      entityId: "ent-1",
      name: "Park Sunwoo",
      entityType: "person",
      description: "VP of Claims Operations",
      connectedEntities: [
        { entityId: "ent-2", name: "Claims Team", entityType: "project", relationshipType: "leads" },
      ],
      relatedNarratives: [
        { queryId: "q-1", queryText: "Why restructure?", createdAt: "2026-03-20" },
      ],
    };

    render(
      <EntityMention
        entity={defaultEntity}
        details={details}
        onAskMore={vi.fn()}
      />
    );

    const popover = screen.getByTestId("entity-popover-content");
    expect(popover.textContent).toContain("Park Sunwoo");
    expect(popover.textContent).toContain("VP of Claims Operations");
    expect(popover.textContent).toContain("Claims Team");
    expect(popover.textContent).toContain("Why restructure?");
    expect(popover.textContent).toContain("Ask more about this");
  });

  it("shows loading state when details are loading", () => {
    render(
      <EntityMention
        entity={defaultEntity}
        isLoadingDetails={true}
        onAskMore={vi.fn()}
      />
    );

    expect(screen.getByText("Loading details...")).toBeDefined();
  });

  it("shows error state with retry button", () => {
    const retryFn = vi.fn();
    render(
      <EntityMention
        entity={defaultEntity}
        detailsError={true}
        onRetryDetails={retryFn}
        onAskMore={vi.fn()}
      />
    );

    expect(screen.getByText("Could not load details")).toBeDefined();
    const retryButton = screen.getByText("Retry");
    fireEvent.click(retryButton);
    expect(retryFn).toHaveBeenCalled();
  });

  it("calls onAskMore with correct question when Ask more is clicked", () => {
    const askMoreFn = vi.fn();
    render(
      <EntityMention entity={defaultEntity} onAskMore={askMoreFn} />
    );

    const askMoreButton = screen.getByText("Ask more about this");
    fireEvent.click(askMoreButton);
    expect(askMoreFn).toHaveBeenCalledWith("Tell me more about Park Sunwoo");
  });
});
