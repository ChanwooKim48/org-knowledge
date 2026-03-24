import { describe, it, expect } from "vitest";
import { narrativeToMarkdownWithFootnotes } from "./use-narrative-actions";

describe("narrativeToMarkdownWithFootnotes", () => {
  it("converts inline citations to footnote markers", () => {
    const result = narrativeToMarkdownWithFootnotes(
      "The claims team [1] restructured [2].",
      []
    );
    expect(result).toContain("[^1]");
    expect(result).toContain("[^2]");
    expect(result).not.toContain("[1]");
    expect(result).not.toContain("[2]");
  });

  it("appends footnote definitions with sources", () => {
    const result = narrativeToMarkdownWithFootnotes(
      "The claims team [1] restructured.",
      [
        {
          citation_number: 1,
          source_type: "meeting",
          title: "Claims Weekly",
          snippet: "Discussion about restructuring",
        },
      ]
    );
    expect(result).toContain("Sources:");
    expect(result).toContain("[^1]: meeting — Claims Weekly");
    expect(result).toContain('("Discussion about restructuring")');
  });

  it("handles empty sources array", () => {
    const result = narrativeToMarkdownWithFootnotes(
      "No citations here.",
      []
    );
    expect(result).toBe("No citations here.");
    expect(result).not.toContain("Sources:");
  });

  it("handles multiple sources", () => {
    const result = narrativeToMarkdownWithFootnotes(
      "Claim [1] and evidence [2].",
      [
        { citation_number: 1, source_type: "slack", title: "#claims-ops" },
        { citation_number: 2, source_type: "document", title: "Policy Doc" },
      ]
    );
    expect(result).toContain("[^1]: slack — #claims-ops");
    expect(result).toContain("[^2]: document — Policy Doc");
  });

  it("uses default values for missing source fields", () => {
    const result = narrativeToMarkdownWithFootnotes("Test [1].", [
      { citation_number: 1 },
    ]);
    expect(result).toContain("[^1]: Source — Untitled");
  });
});
