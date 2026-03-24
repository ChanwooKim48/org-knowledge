"use client";

import { useState } from "react";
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
import { EntityTypeBadge } from "@/components/shared/entity-type-badge";

export interface EntityMentionData {
  entityId: string;
  entityName: string;
  entityType: string;
  description?: string;
}

export interface ConnectedEntityData {
  entityId: string;
  name: string;
  entityType: string;
  relationshipType: string;
}

export interface RelatedNarrativeData {
  queryId: string;
  queryText: string;
  createdAt: string;
}

export interface EntityDetailsData {
  entityId: string;
  name: string;
  entityType: string;
  description?: string | null;
  connectedEntities: ConnectedEntityData[];
  relatedNarratives: RelatedNarrativeData[];
}

interface EntityMentionProps {
  entity: EntityMentionData;
  details?: EntityDetailsData | null;
  isLoadingDetails?: boolean;
  detailsError?: boolean;
  onAskMore: (question: string) => void;
  onRequestDetails?: (entityId: string) => void;
  onRetryDetails?: () => void;
}

export function EntityMention({
  entity,
  details,
  isLoadingDetails,
  detailsError,
  onAskMore,
  onRequestDetails,
  onRetryDetails,
}: EntityMentionProps) {
  const [isOpen, setIsOpen] = useState(false);

  const handleOpenChange = (open: boolean) => {
    setIsOpen(open);
    if (open && !details && onRequestDetails) {
      onRequestDetails(entity.entityId);
    }
  };

  return (
    <TooltipProvider delay={300}>
      <Popover open={isOpen} onOpenChange={handleOpenChange}>
        <Tooltip>
          <TooltipTrigger
            render={
              <PopoverTrigger
                render={
                  <button
                    type="button"
                    className={cn(
                      "inline cursor-pointer border-b border-dashed border-muted-foreground/40 font-medium",
                      "transition-all duration-150",
                      "hover:border-solid hover:text-ok-orange",
                      "focus-visible:rounded-sm focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2 focus-visible:outline-none"
                    )}
                    aria-label={`${entity.entityType}: ${entity.entityName}`}
                    aria-haspopup="dialog"
                    aria-expanded={isOpen}
                  />
                }
              />
            }
          >
            {entity.entityName}
          </TooltipTrigger>
          <TooltipContent side="top" sideOffset={4}>
            <div className="flex items-center gap-2">
              <EntityTypeBadge entityType={entity.entityType} size={10} />
              {entity.description && (
                <span className="max-w-[200px] truncate text-xs">{entity.description}</span>
              )}
            </div>
          </TooltipContent>
        </Tooltip>
        <PopoverContent side="bottom" sideOffset={8} className="w-[360px] p-4">
          <div className="space-y-3">
            {/* Header: type badge + name */}
            <div className="flex items-center gap-2">
              <EntityTypeBadge entityType={entity.entityType} />
              <span className="font-semibold">{entity.entityName}</span>
            </div>

            {/* Description */}
            {(details?.description || entity.description) && (
              <p className="line-clamp-3 text-sm text-muted-foreground">
                {details?.description || entity.description}
              </p>
            )}

            {/* Loading state */}
            {isLoadingDetails && (
              <p className="text-sm text-muted-foreground">Loading details...</p>
            )}

            {/* Error state */}
            {detailsError && (
              <div className="text-sm">
                <span className="text-destructive">Could not load details</span>
                {onRetryDetails && (
                  <button
                    type="button"
                    onClick={onRetryDetails}
                    className="ml-2 text-ok-orange underline"
                  >
                    Retry
                  </button>
                )}
              </div>
            )}

            {/* Connected entities */}
            {details && details.connectedEntities.length > 0 && (
              <>
                <div className="border-t pt-2">
                  <p className="mb-1 text-xs font-medium text-muted-foreground">Connected</p>
                  <div className="flex flex-wrap gap-1">
                    {details.connectedEntities.slice(0, 5).map((conn) => (
                      <span
                        key={conn.entityId}
                        className="inline-flex items-center rounded-full bg-muted px-2 py-0.5 text-xs"
                      >
                        {conn.name}
                      </span>
                    ))}
                  </div>
                </div>
              </>
            )}

            {/* Related narratives */}
            {details && details.relatedNarratives.length > 0 && (
              <div className="border-t pt-2">
                <p className="mb-1 text-xs font-medium text-muted-foreground">Mentioned in</p>
                <ul className="space-y-1">
                  {details.relatedNarratives.slice(0, 5).map((narrative) => (
                    <li key={narrative.queryId} className="truncate text-xs text-muted-foreground">
                      {narrative.queryText}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Ask more button */}
            <button
              type="button"
              onClick={() => {
                onAskMore(`Tell me more about ${entity.entityName}`);
                setIsOpen(false);
              }}
              className="w-full rounded-md py-1.5 text-sm font-medium text-ok-orange transition-colors hover:bg-ok-orange/10"
            >
              Ask more about this
            </button>
          </div>
        </PopoverContent>
      </Popover>
    </TooltipProvider>
  );
}
