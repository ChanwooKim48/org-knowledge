"use client";

import { cn } from "@/lib/utils";
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
  TooltipProvider,
} from "@/components/ui/tooltip";
import {
  Popover,
  PopoverTrigger,
  PopoverContent,
} from "@/components/ui/popover";
import { SourceTypeIcon, getSourceTypeConfig } from "@/components/shared/source-type-icon";

export interface SourceMetadata {
  citationNumber: number;
  sourceType: string;
  title: string;
  people: string[];
  date: string;
  snippet: string;
  ingestionSourceId: string;
}

interface SourceAttributionProps {
  citationNumber: number;
  sourceMetadata?: SourceMetadata;
  isInteractive: boolean;
}

function formatDate(dateStr: string): string {
  try {
    const date = new Date(dateStr);
    return date.toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

export function SourceAttribution({
  citationNumber,
  sourceMetadata,
  isInteractive,
}: SourceAttributionProps) {
  // Non-interactive mode: static superscript (during streaming or no metadata)
  if (!isInteractive || !sourceMetadata) {
    return (
      <sup
        className="ml-0.5 cursor-default text-[14px] font-medium text-ok-orange"
        aria-label={`Source ${citationNumber}`}
      >
        {citationNumber}
      </sup>
    );
  }

  const config = getSourceTypeConfig(sourceMetadata.sourceType);
  const formattedDate = formatDate(sourceMetadata.date);
  const tooltipText = `${config.label} — ${sourceMetadata.title}, ${formattedDate}`;
  const ariaLabel = `Source ${citationNumber}: ${config.label} — ${sourceMetadata.title}, ${formattedDate}`;

  return (
    <TooltipProvider delay={300}>
      <Popover>
        <Tooltip>
          <TooltipTrigger
            render={
              <PopoverTrigger
                render={
                  <button
                    type="button"
                    className={cn(
                      "ml-0.5 inline-flex cursor-pointer align-super text-[14px] font-medium text-ok-orange",
                      "transition-transform duration-150 hover:scale-110 motion-reduce:hover:scale-100",
                      "focus-visible:rounded-sm focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2 focus-visible:outline-none"
                    )}
                    aria-label={ariaLabel}
                    aria-haspopup="dialog"
                  />
                }
              />
            }
          >
            {citationNumber}
          </TooltipTrigger>
          <TooltipContent side="top" sideOffset={4}>
            {tooltipText}
          </TooltipContent>
        </Tooltip>
        <PopoverContent side="bottom" sideOffset={8} className="w-80 p-4">
          <div className="space-y-2">
            {/* Row 1: Source type badge + date */}
            <div className="flex items-center justify-between">
              <SourceTypeIcon sourceType={sourceMetadata.sourceType} />
              <span className="text-sm text-muted-foreground">{formattedDate}</span>
            </div>

            {/* Row 2: Title */}
            <p className="font-semibold">{sourceMetadata.title}</p>

            {/* Row 3: People involved */}
            {sourceMetadata.people.length > 0 && (
              <p className="text-sm text-muted-foreground">
                {sourceMetadata.people.join(", ")}
              </p>
            )}

            {/* Row 4: Snippet preview */}
            {sourceMetadata.snippet && (
              <p className="line-clamp-2 text-sm italic text-muted-foreground">
                {sourceMetadata.snippet}
              </p>
            )}
          </div>
        </PopoverContent>
      </Popover>
    </TooltipProvider>
  );
}
