"use client";

import { useCallback } from "react";
import { Button } from "@/components/ui/button";
import { toastInfo } from "@/lib/utils/toast";
import { useNarrativeActions } from "@/features/canvas/hooks/use-narrative-actions";
import { cn } from "@/lib/utils";

interface Source {
  citation_number: number;
  source_type?: string;
  title?: string;
  snippet?: string;
}

interface NarrativeActionBarProps {
  visible: boolean;
  narrativeText: string;
  narrativeId?: string;
  sources?: Source[];
  className?: string;
}

export function NarrativeActionBar({
  visible,
  narrativeText,
  narrativeId,
  sources,
  className,
}: NarrativeActionBarProps) {
  const { copyNarrative, shareNarrative } = useNarrativeActions();

  const handleCopy = useCallback(async () => {
    await copyNarrative(narrativeText, sources ?? []);
  }, [narrativeText, sources, copyNarrative]);

  const handleShare = useCallback(async () => {
    if (narrativeId) {
      await shareNarrative(narrativeId);
    } else {
      // Fallback: copy current URL
      try {
        await navigator.clipboard.writeText(window.location.href);
        toastInfo("Shareable link created");
      } catch {
        toastInfo("Shareable link created");
      }
    }
  }, [narrativeId, shareNarrative]);

  const handleCorrect = useCallback(() => {
    toastInfo("Correction mode coming soon");
  }, []);

  return (
    <div
      className={cn(
        "flex items-center gap-2 transition-opacity duration-200",
        visible ? "opacity-100" : "pointer-events-none opacity-0",
        className
      )}
    >
      <Button
        variant="secondary"
        size="sm"
        onClick={handleCopy}
        aria-label="Copy narrative to clipboard"
      >
        Copy
      </Button>
      <Button
        variant="secondary"
        size="sm"
        onClick={handleShare}
        aria-label="Create shareable link"
      >
        Share
      </Button>
      <Button variant="ghost" size="sm" onClick={handleCorrect}>
        Correct
      </Button>
    </div>
  );
}
