"use client";

import { useCallback } from "react";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";

import { toastInfo, toastError } from "@/lib/utils/toast";
import type { ShareNarrativeResponse } from "@/features/canvas/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Source {
  citation_number: number;
  source_type?: string;
  title?: string;
  snippet?: string;
}

/**
 * Convert narrative text with inline [1] citations to markdown with footnotes.
 */
export function narrativeToMarkdownWithFootnotes(
  narrativeText: string,
  sources: Source[]
): string {
  let markdown = narrativeText.replace(/\[(\d+)\]/g, "[^$1]");

  if (sources.length > 0) {
    markdown += "\n\n---\n\nSources:\n";
    for (const source of sources) {
      const sourceType = source.source_type ?? "Source";
      const title = source.title ?? "Untitled";
      markdown += `[^${source.citation_number}]: ${sourceType} — ${title}`;
      if (source.snippet) markdown += ` ("${source.snippet}")`;
      markdown += "\n";
    }
  }
  return markdown;
}

export function useNarrativeActions() {
  const { getToken } = useAuth();

  const copyNarrative = useCallback(
    async (narrativeText: string, sources: Source[]) => {
      try {
        const markdown = narrativeToMarkdownWithFootnotes(narrativeText, sources);
        await navigator.clipboard.writeText(markdown);
        toastInfo("Copied to clipboard");
      } catch {
        toastError("Failed to copy");
      }
    },
    []
  );

  const shareNarrative = useCallback(
    async (narrativeId: string) => {
      try {
        const token = await getToken();
        const res = await fetch(
          `${API_BASE_URL}/api/v1/narratives/${narrativeId}/share`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              ...(token ? { Authorization: `Bearer ${token}` } : {}),
            },
            credentials: "include",
          }
        );
        if (!res.ok) throw new Error("Share failed");

        const data = (await res.json()) as ShareNarrativeResponse;
        const fullUrl = `${window.location.origin}${data.share_url}`;
        await navigator.clipboard.writeText(fullUrl);
        toastInfo("Shareable link created");
      } catch {
        toastError("Failed to create share link");
      }
    },
    [getToken]
  );

  return { copyNarrative, shareNarrative };
}
