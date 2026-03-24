"use client";

import { useEffect, useMemo, useRef, useSyncExternalStore } from "react";
import { cn } from "@/lib/utils";
import { SourceAttribution, type SourceMetadata } from "@/components/shared/source-attribution";
import { EntityMention, type EntityMentionData, type EntityDetailsData } from "@/components/shared/entity-mention";
import type { SourceMetadataAPI, EntityReferenceAPI } from "@/features/canvas/hooks/use-narrative-metadata";
import type { EntityDetailsAPI } from "@/features/canvas/hooks/use-entity-details";

interface MessagePart {
  type: string;
  text?: string;
  state?: string;
}

interface Message {
  id: string;
  role: string;
  parts: MessagePart[];
}

interface NarrativeViewerProps {
  message: Message;
  status: string;
  sourceCount: number;
  className?: string;
  /** Enriched source metadata from backend (loaded after stream completes) */
  sourcesMetadata?: SourceMetadataAPI[];
  /** Enriched entity references from backend (loaded after stream completes) */
  entitiesMetadata?: EntityReferenceAPI[];
  /** Entity details for popover (loaded on demand) */
  entityDetails?: EntityDetailsAPI | null;
  isLoadingEntityDetails?: boolean;
  entityDetailsError?: boolean;
  /** Whether metadata has been loaded */
  isMetadataLoaded?: boolean;
  /** Current response depth mode */
  responseMode?: "quick" | "standard" | "deep";
  /** Callbacks */
  onAskMore?: (question: string) => void;
  onRequestEntityDetails?: (entityId: string) => void;
  onRetryEntityDetails?: () => void;
}

type RenderSegment =
  | { type: "text"; content: string }
  | { type: "citation"; number: number }
  | { type: "entity"; entity: EntityMentionData };

const CITATION_REGEX = /\[(\d+)\]/g;

function parseTextWithCitations(text: string): Array<{ type: "text" | "citation"; content?: string; number?: number }> {
  const segments: Array<{ type: "text" | "citation"; content?: string; number?: number }> = [];
  let lastIndex = 0;
  const regex = new RegExp(CITATION_REGEX.source, "g");
  let match: RegExpExecArray | null;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      segments.push({ type: "text", content: text.slice(lastIndex, match.index) });
    }
    segments.push({ type: "citation", number: parseInt(match[1], 10) });
    lastIndex = match.index + match[0].length;
  }
  if (lastIndex < text.length) {
    segments.push({ type: "text", content: text.slice(lastIndex) });
  }
  return segments;
}

function detectEntityMentions(
  text: string,
  entities: EntityReferenceAPI[]
): RenderSegment[] {
  if (entities.length === 0) return [{ type: "text", content: text }];

  // Sort by name length (longest first) to prevent partial matches
  const sorted = [...entities].sort((a, b) => b.name.length - a.name.length);

  // Build regex for all entity names (word boundary matching)
  const escapedNames = sorted.map((e) => e.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = new RegExp(`\\b(${escapedNames.join("|")})\\b`, "gi");

  const nameToEntity = new Map<string, EntityReferenceAPI>();
  for (const e of sorted) {
    nameToEntity.set(e.name.toLowerCase(), e);
  }

  const segments: RenderSegment[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      segments.push({ type: "text", content: text.slice(lastIndex, match.index) });
    }
    const entityRef = nameToEntity.get(match[1].toLowerCase());
    if (entityRef) {
      segments.push({
        type: "entity",
        entity: {
          entityId: entityRef.entity_id,
          entityName: match[1], // Preserve original casing from text
          entityType: entityRef.entity_type,
          description: entityRef.description ?? undefined,
        },
      });
    } else {
      segments.push({ type: "text", content: match[1] });
    }
    lastIndex = match.index + match[0].length;
  }
  if (lastIndex < text.length) {
    segments.push({ type: "text", content: text.slice(lastIndex) });
  }
  return segments;
}

/** Parse text into a combined list of text, citation, and entity segments */
function parseInteractiveText(
  text: string,
  entities: EntityReferenceAPI[]
): RenderSegment[] {
  // First pass: split by citations
  const citationSegments = parseTextWithCitations(text);

  // Second pass: detect entities within text segments
  const result: RenderSegment[] = [];
  for (const seg of citationSegments) {
    if (seg.type === "citation") {
      result.push({ type: "citation", number: seg.number! });
    } else if (seg.content) {
      const entitySegments = detectEntityMentions(seg.content, entities);
      result.push(...entitySegments);
    }
  }
  return result;
}

function StaticNarrativeSegments({ text }: { text: string }) {
  const segments = parseTextWithCitations(text);

  return (
    <>
      {segments.map((seg, i) => {
        if (seg.type === "citation") {
          return (
            <sup
              key={i}
              className="ml-0.5 cursor-pointer text-[14px] font-medium text-ok-orange"
              aria-label={`Source ${seg.number}`}
            >
              {seg.number}
            </sup>
          );
        }
        return <span key={i}>{seg.content}</span>;
      })}
    </>
  );
}

function InteractiveNarrativeSegments({
  text,
  sourcesMetadata,
  entitiesMetadata,
  entityDetails,
  isLoadingEntityDetails,
  entityDetailsError,
  onAskMore,
  onRequestEntityDetails,
  onRetryEntityDetails,
}: {
  text: string;
  sourcesMetadata: SourceMetadataAPI[];
  entitiesMetadata: EntityReferenceAPI[];
  entityDetails?: EntityDetailsAPI | null;
  isLoadingEntityDetails?: boolean;
  entityDetailsError?: boolean;
  onAskMore: (question: string) => void;
  onRequestEntityDetails?: (entityId: string) => void;
  onRetryEntityDetails?: () => void;
}) {
  const segments = useMemo(
    () => parseInteractiveText(text, entitiesMetadata),
    [text, entitiesMetadata]
  );

  // Build citation number → source metadata lookup
  const sourcesByNumber = useMemo(() => {
    const map = new Map<number, SourceMetadata>();
    for (const s of sourcesMetadata) {
      map.set(s.citation_number, {
        citationNumber: s.citation_number,
        sourceType: s.source_type,
        title: s.title,
        people: s.people,
        date: s.date,
        snippet: s.snippet,
        ingestionSourceId: s.ingestion_source_id,
      });
    }
    return map;
  }, [sourcesMetadata]);

  // Map entity details from API format to component format
  const mappedDetails: EntityDetailsData | undefined = useMemo(() => {
    if (!entityDetails) return undefined;
    return {
      entityId: entityDetails.entity_id,
      name: entityDetails.name,
      entityType: entityDetails.entity_type,
      description: entityDetails.description,
      connectedEntities: entityDetails.connected_entities.map((c) => ({
        entityId: c.entity_id,
        name: c.name,
        entityType: c.entity_type,
        relationshipType: c.relationship_type,
      })),
      relatedNarratives: entityDetails.related_narratives.map((n) => ({
        queryId: n.query_id,
        queryText: n.query_text,
        createdAt: n.created_at,
      })),
    };
  }, [entityDetails]);

  return (
    <>
      {segments.map((seg, i) => {
        if (seg.type === "citation") {
          return (
            <SourceAttribution
              key={`c-${i}`}
              citationNumber={seg.number}
              sourceMetadata={sourcesByNumber.get(seg.number)}
              isInteractive={true}
            />
          );
        }
        if (seg.type === "entity") {
          return (
            <EntityMention
              key={`e-${i}-${seg.entity.entityId}`}
              entity={seg.entity}
              details={
                mappedDetails?.entityId === seg.entity.entityId
                  ? mappedDetails
                  : undefined
              }
              isLoadingDetails={isLoadingEntityDetails}
              detailsError={entityDetailsError}
              onAskMore={onAskMore}
              onRequestDetails={onRequestEntityDetails}
              onRetryDetails={onRetryEntityDetails}
            />
          );
        }
        return <span key={`t-${i}`}>{seg.content}</span>;
      })}
    </>
  );
}

export function NarrativeViewer({
  message,
  status,
  sourceCount,
  className,
  sourcesMetadata,
  entitiesMetadata,
  isMetadataLoaded,
  entityDetails,
  isLoadingEntityDetails,
  entityDetailsError,
  responseMode,
  onAskMore,
  onRequestEntityDetails,
  onRetryEntityDetails,
}: NarrativeViewerProps) {
  const isStreaming = status === "streaming";
  const isInteractive = !isStreaming && !!isMetadataLoaded;
  const currentMode = responseMode ?? "standard";

  // Track long-running streaming via a ref + external store pattern to avoid setState in effect
  const longIndicatorRef = useRef(false);
  const subscribersRef = useRef(new Set<() => void>());

  useEffect(() => {
    const subs = subscribersRef.current;
    if (!isStreaming) {
      longIndicatorRef.current = false;
      subs.forEach((cb) => cb());
      return;
    }
    const timer = setTimeout(() => {
      longIndicatorRef.current = true;
      subs.forEach((cb) => cb());
    }, 30_000);
    return () => {
      clearTimeout(timer);
      longIndicatorRef.current = false;
      subs.forEach((cb) => cb());
    };
  }, [isStreaming]);

  const showLongIndicator = useSyncExternalStore(
    (cb) => {
      subscribersRef.current.add(cb);
      return () => subscribersRef.current.delete(cb);
    },
    () => longIndicatorRef.current,
    () => false
  );

  const textParts = message.parts.filter(
    (p): p is MessagePart & { text: string } => p.type === "text" && typeof p.text === "string"
  );

  const fullText = textParts.map((p) => p.text).join("");
  const paragraphs = fullText.split("\n\n").filter(Boolean);
  const hasStreamingPart = textParts.some((p) => p.state === "streaming");
  const showCursor = isStreaming || hasStreamingPart;

  return (
    <div
      data-testid="narrative-container"
      aria-live="polite"
      className={cn("max-w-[680px] mx-auto text-base leading-[1.65] text-foreground", className)}
    >
      {/* Source count bar */}
      {sourceCount > 0 && (
        <p className="mb-4 text-sm text-muted-foreground">
          Based on {sourceCount} {sourceCount === 1 ? "source" : "sources"}
        </p>
      )}

      {/* Depth-aware long query indicator */}
      {showLongIndicator && isStreaming && (
        <p className="mb-4 text-sm text-muted-foreground" data-testid="depth-indicator">
          {currentMode === "deep"
            ? `Tracing deeper connections across ${sourceCount} ${sourceCount === 1 ? "source" : "sources"}...`
            : `Tracing connections across ${sourceCount} ${sourceCount === 1 ? "source" : "sources"}...`}
        </p>
      )}

      {/* Narrative paragraphs */}
      {paragraphs.map((para, i) => (
        <p key={i} className="mb-[1.5em]">
          {isInteractive && sourcesMetadata && entitiesMetadata ? (
            <InteractiveNarrativeSegments
              text={para}
              sourcesMetadata={sourcesMetadata}
              entitiesMetadata={entitiesMetadata}
              entityDetails={entityDetails}
              isLoadingEntityDetails={isLoadingEntityDetails}
              entityDetailsError={entityDetailsError}
              onAskMore={onAskMore || (() => {})}
              onRequestEntityDetails={onRequestEntityDetails}
              onRetryEntityDetails={onRetryEntityDetails}
            />
          ) : (
            <StaticNarrativeSegments text={para} />
          )}
          {/* Show cursor at end of last paragraph while streaming */}
          {showCursor && i === paragraphs.length - 1 && (
            <span
              data-testid="streaming-cursor"
              aria-hidden="true"
              className="ml-0.5 inline-block animate-pulse motion-reduce:animate-none"
            >
              |
            </span>
          )}
        </p>
      ))}

      {/* Handle empty text while streaming */}
      {paragraphs.length === 0 && showCursor && (
        <p className="mb-[1.5em]">
          <span
            data-testid="streaming-cursor"
            aria-hidden="true"
            className="inline-block animate-pulse motion-reduce:animate-none"
          >
            |
          </span>
        </p>
      )}
    </div>
  );
}
