import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { EntityTypeBadge, getEntityTypeConfig } from "./entity-type-badge";

describe("getEntityTypeConfig", () => {
  it("returns correct config for person", () => {
    const config = getEntityTypeConfig("person");
    expect(config.label).toBe("Person");
    expect(config.colorClass).toContain("blue");
  });

  it("returns correct config for project", () => {
    const config = getEntityTypeConfig("project");
    expect(config.label).toBe("Project");
    expect(config.colorClass).toContain("violet");
  });

  it("returns correct config for decision", () => {
    const config = getEntityTypeConfig("decision");
    expect(config.label).toBe("Decision");
    expect(config.colorClass).toContain("amber");
  });

  it("returns correct config for event", () => {
    const config = getEntityTypeConfig("event");
    expect(config.label).toBe("Event");
    expect(config.colorClass).toContain("green");
  });

  it("returns default config for unknown type", () => {
    const config = getEntityTypeConfig("unknown");
    expect(config.label).toBe("Entity");
  });
});

describe("EntityTypeBadge", () => {
  it("renders entity type badge with label", () => {
    render(<EntityTypeBadge entityType="person" />);
    expect(screen.getByText("Person")).toBeDefined();
    expect(screen.getByTestId("entity-type-badge")).toBeDefined();
  });
});
