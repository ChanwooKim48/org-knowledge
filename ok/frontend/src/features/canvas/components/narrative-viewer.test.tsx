import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act } from "@testing-library/react";

vi.mock("@/lib/utils", () => ({
  cn: (...args: unknown[]) => args.filter(Boolean).join(" "),
}));

vi.mock("@/components/shared/source-attribution", () => ({
  SourceAttribution: ({ citationNumber, isInteractive }: { citationNumber: number; isInteractive: boolean }) => (
    <sup data-testid={`citation-${citationNumber}`} data-interactive={isInteractive}>
      {citationNumber}
    </sup>
  ),
}));

vi.mock("@/components/shared/entity-mention", () => ({
  EntityMention: ({ entity }: { entity: { entityName: string } }) => (
    <span data-testid={`entity-${entity.entityName}`}>{entity.entityName}</span>
  ),
}));

import { NarrativeViewer } from "./narrative-viewer";

interface MockPart {
  type: string;
  text?: string;
  state?: string;
}

interface MockMessage {
  id: string;
  role: string;
  parts: MockPart[];
}

describe("NarrativeViewer", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("renders narrative text from message parts", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "The policy was changed in 2021.", state: "done" }],
    };

    render(<NarrativeViewer message={message} status="ready" sourceCount={0} />);

    expect(screen.getByText(/The policy was changed in 2021\./)).toBeDefined();
  });

  it("renders static citation markers during streaming", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [
        { type: "text", text: "The policy changed [1] due to regulations.", state: "streaming" },
      ],
    };

    render(<NarrativeViewer message={message} status="streaming" sourceCount={1} />);

    const citation = screen.getByText("1");
    expect(citation.tagName).toBe("SUP");
  });

  it("shows source count bar when sources exist", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Some text [1] and [2].", state: "done" }],
    };

    render(<NarrativeViewer message={message} status="ready" sourceCount={2} />);

    expect(screen.getByText("Based on 2 sources")).toBeDefined();
  });

  it("uses singular source when count is 1", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Text [1].", state: "done" }],
    };

    render(<NarrativeViewer message={message} status="ready" sourceCount={1} />);

    expect(screen.getByText("Based on 1 source")).toBeDefined();
  });

  it("shows streaming cursor when streaming", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Generating...", state: "streaming" }],
    };

    render(<NarrativeViewer message={message} status="streaming" sourceCount={0} />);

    const cursor = screen.getByTestId("streaming-cursor");
    expect(cursor).toBeDefined();
    expect(cursor.getAttribute("aria-hidden")).toBe("true");
  });

  it("hides streaming cursor when complete", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Complete.", state: "done" }],
    };

    render(<NarrativeViewer message={message} status="ready" sourceCount={0} />);

    expect(screen.queryByTestId("streaming-cursor")).toBeNull();
  });

  it("splits text into paragraphs on double newlines", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "First paragraph.\n\nSecond paragraph.", state: "done" }],
    };

    render(<NarrativeViewer message={message} status="ready" sourceCount={0} />);

    expect(screen.getByText("First paragraph.")).toBeDefined();
    expect(screen.getByText("Second paragraph.")).toBeDefined();
  });

  it("has aria-live polite on the container", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Narrative.", state: "done" }],
    };

    render(<NarrativeViewer message={message} status="ready" sourceCount={0} />);

    const container = screen.getByTestId("narrative-container");
    expect(container.getAttribute("aria-live")).toBe("polite");
  });

  it("shows long query indicator after 30 seconds of streaming", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Streaming text [1]...", state: "streaming" }],
    };

    render(<NarrativeViewer message={message} status="streaming" sourceCount={1} />);

    expect(screen.queryByText(/Tracing connections/)).toBeNull();

    act(() => {
      vi.advanceTimersByTime(30_000);
    });

    expect(screen.getByText(/Tracing connections across 1 source/)).toBeDefined();
  });

  it("does not render non-text parts", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [
        { type: "text", text: "Visible text.", state: "done" },
        { type: "reasoning", text: "Hidden reasoning." },
      ],
    };

    render(<NarrativeViewer message={message} status="ready" sourceCount={0} />);

    expect(screen.getByText("Visible text.")).toBeDefined();
    expect(screen.queryByText("Hidden reasoning.")).toBeNull();
  });

  // Interactive mode tests
  it("renders interactive SourceAttribution when metadata is loaded", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "The policy changed [1].", state: "done" }],
    };

    const sources = [
      {
        citation_number: 1,
        source_type: "meeting",
        title: "Claims Weekly",
        people: ["Park Sunwoo"],
        date: "2026-03-05T10:00:00Z",
        snippet: "Discussed changes",
        ingestion_source_id: "src-1",
      },
    ];

    render(
      <NarrativeViewer
        message={message}
        status="ready"
        sourceCount={1}
        sourcesMetadata={sources}
        entitiesMetadata={[]}
        isMetadataLoaded={true}
      />
    );

    // Should render interactive citation (mocked as data-interactive=true)
    const citation = screen.getByTestId("citation-1");
    expect(citation.getAttribute("data-interactive")).toBe("true");
  });

  it("renders EntityMention when entities are detected in text", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Park Sunwoo led the initiative.", state: "done" }],
    };

    const entities = [
      {
        entity_id: "ent-1",
        name: "Park Sunwoo",
        entity_type: "person",
        description: "VP of Claims",
      },
    ];

    render(
      <NarrativeViewer
        message={message}
        status="ready"
        sourceCount={0}
        sourcesMetadata={[]}
        entitiesMetadata={entities}
        isMetadataLoaded={true}
        onAskMore={vi.fn()}
      />
    );

    expect(screen.getByTestId("entity-Park Sunwoo")).toBeDefined();
  });

  it("uses static rendering during streaming even when metadata exists", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Text [1].", state: "streaming" }],
    };

    render(
      <NarrativeViewer
        message={message}
        status="streaming"
        sourceCount={1}
        sourcesMetadata={[]}
        entitiesMetadata={[]}
        isMetadataLoaded={true}
      />
    );

    // Static <sup> during streaming (not mocked SourceAttribution)
    const citation = screen.getByText("1");
    expect(citation.tagName).toBe("SUP");
  });

  it("falls back to static rendering when metadata not loaded", () => {
    const message: MockMessage = {
      id: "msg-1",
      role: "assistant",
      parts: [{ type: "text", text: "Text [1].", state: "done" }],
    };

    render(
      <NarrativeViewer
        message={message}
        status="ready"
        sourceCount={1}
        isMetadataLoaded={false}
      />
    );

    const citation = screen.getByText("1");
    expect(citation.tagName).toBe("SUP");
  });
});
