"use client";

import { Telescope } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ResponseMode } from "@/features/canvas/types";

const FOLLOW_UP_SUGGESTIONS = [
  "Want to know more about who was involved?",
  "Trace what happened after this decision?",
  "What related changes followed?",
] as const;

interface FollowUpSuggestionsProps {
  visible: boolean;
  onSelect: (suggestion: string) => void;
  onGoDeeper?: () => void;
  responseMode?: ResponseMode;
  className?: string;
}

export function FollowUpSuggestions({
  visible,
  onSelect,
  onGoDeeper,
  responseMode,
  className,
}: FollowUpSuggestionsProps) {
  const showGoDeeper = responseMode !== "deep" && onGoDeeper;

  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-center gap-2 transition-opacity duration-200",
        visible ? "opacity-100" : "pointer-events-none opacity-0",
        className
      )}
    >
      {showGoDeeper && (
        <button
          type="button"
          role="button"
          aria-label="Go deeper — run comprehensive analysis"
          onClick={onGoDeeper}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border border-dashed border-ok-orange/50 px-3 py-1.5 text-body-small text-ok-orange",
            "transition-colors duration-150",
            "hover:border-ok-orange hover:bg-ok-orange/5",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2"
          )}
        >
          <Telescope className="h-3.5 w-3.5" />
          Go deeper
        </button>
      )}
      {FOLLOW_UP_SUGGESTIONS.map((suggestion) => (
        <button
          key={suggestion}
          type="button"
          onClick={() => onSelect(suggestion)}
          className={cn(
            "rounded-full border border-border px-3 py-1.5 text-body-small text-muted-foreground",
            "transition-colors duration-150",
            "hover:border-ok-orange hover:bg-accent hover:text-foreground",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2"
          )}
        >
          {suggestion}
        </button>
      ))}
    </div>
  );
}
