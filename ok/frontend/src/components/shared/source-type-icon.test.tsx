import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { SourceTypeIcon, getSourceTypeConfig } from "./source-type-icon";

describe("getSourceTypeConfig", () => {
  it("returns correct config for meeting", () => {
    const config = getSourceTypeConfig("meeting");
    expect(config.label).toBe("Meeting");
    expect(config.colorClass).toContain("blue");
  });

  it("returns correct config for slack", () => {
    const config = getSourceTypeConfig("slack");
    expect(config.label).toBe("Slack");
    expect(config.colorClass).toContain("purple");
  });

  it("returns correct config for email", () => {
    const config = getSourceTypeConfig("email");
    expect(config.label).toBe("Email");
    expect(config.colorClass).toContain("amber");
  });

  it("returns correct config for google_drive", () => {
    const config = getSourceTypeConfig("google_drive");
    expect(config.label).toBe("Document");
    expect(config.colorClass).toContain("green");
  });

  it("returns correct config for confluence", () => {
    const config = getSourceTypeConfig("confluence");
    expect(config.label).toBe("Confluence");
  });

  it("returns default config for unknown type", () => {
    const config = getSourceTypeConfig("unknown_type");
    expect(config.label).toBe("Source");
  });
});

describe("SourceTypeIcon", () => {
  it("renders source type badge with label", () => {
    render(<SourceTypeIcon sourceType="slack" />);
    expect(screen.getByText("Slack")).toBeDefined();
    expect(screen.getByTestId("source-type-icon")).toBeDefined();
  });
});
