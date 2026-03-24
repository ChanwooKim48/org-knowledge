"use client";

import { useCallback } from "react";
import { MessageSquare, Telescope, Zap } from "lucide-react";
import { cn } from "@/lib/utils";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { ResponseMode } from "@/features/canvas/types";

const MODES: Array<{
  value: ResponseMode;
  label: string;
  description: string;
  Icon: typeof Zap;
}> = [
  {
    value: "quick",
    label: "Quick",
    description: "Fast, concise answer",
    Icon: Zap,
  },
  {
    value: "standard",
    label: "Standard",
    description: "Balanced with sources",
    Icon: MessageSquare,
  },
  {
    value: "deep",
    label: "Deep",
    description: "Comprehensive analysis",
    Icon: Telescope,
  },
];

interface DepthSelectorProps {
  value: ResponseMode;
  onChange: (mode: ResponseMode) => void;
  disabled?: boolean;
  className?: string;
}

export function DepthSelector({
  value,
  onChange,
  disabled = false,
  className,
}: DepthSelectorProps) {
  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      const currentIndex = MODES.findIndex((m) => m.value === value);
      let nextIndex = currentIndex;

      if (e.key === "ArrowRight" || e.key === "ArrowDown") {
        e.preventDefault();
        nextIndex = (currentIndex + 1) % MODES.length;
      } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
        e.preventDefault();
        nextIndex = (currentIndex - 1 + MODES.length) % MODES.length;
      }

      if (nextIndex !== currentIndex) {
        onChange(MODES[nextIndex].value);
      }
    },
    [value, onChange]
  );

  return (
    <div
      role="radiogroup"
      aria-label="Response depth"
      className={cn(
        "inline-flex items-center gap-1 rounded-lg border border-border p-0.5",
        disabled && "pointer-events-none opacity-50",
        className
      )}
      onKeyDown={handleKeyDown}
    >
      {MODES.map(({ value: modeValue, label, description, Icon }) => {
        const isActive = value === modeValue;

        return (
          <Tooltip key={modeValue}>
            <TooltipTrigger asChild>
              <button
                type="button"
                role="radio"
                aria-checked={isActive}
                aria-label={`${label} — ${description}`}
                tabIndex={isActive ? 0 : -1}
                disabled={disabled}
                onClick={() => onChange(modeValue)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-sm font-medium transition-all duration-150",
                  isActive
                    ? "bg-ok-orange/10 text-ok-orange border border-ok-orange"
                    : "bg-transparent text-muted-foreground border border-transparent hover:bg-muted",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2"
                )}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{label}</span>
              </button>
            </TooltipTrigger>
            <TooltipContent>
              <p>
                {label} — {description}
              </p>
            </TooltipContent>
          </Tooltip>
        );
      })}
    </div>
  );
}
