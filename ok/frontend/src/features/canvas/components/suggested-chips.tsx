"use client";

import { cn } from "@/lib/utils";

const SUGGESTED_QUESTIONS = [
  "What happened in the last leadership review?",
  "Who is working on the claims automation project?",
  "Why did we change the risk assessment model?",
  "What decisions were made about Q4 planning?",
] as const;

interface SuggestedChipsProps {
  onSelect: (question: string) => void;
  className?: string;
}

export function SuggestedChips({ onSelect, className }: SuggestedChipsProps) {
  return (
    <div
      className={cn("flex flex-wrap items-center justify-center gap-2", className)}
    >
      {SUGGESTED_QUESTIONS.map((question) => (
        <button
          key={question}
          type="button"
          onClick={() => onSelect(question)}
          className={cn(
            "rounded-full border border-border px-3 py-1.5 text-body-small text-muted-foreground",
            "transition-colors duration-150",
            "hover:border-ok-orange hover:bg-accent hover:text-foreground",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2"
          )}
        >
          {question}
        </button>
      ))}
    </div>
  );
}
