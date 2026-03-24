"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { QueryInput } from "@/features/canvas/components/query-input";
import { SuggestedChips } from "@/features/canvas/components/suggested-chips";
import { StreamingPlaceholder } from "@/features/canvas/components/streaming-placeholder";
import { NarrativeViewer } from "@/features/canvas/components/narrative-viewer";
import { FollowUpSuggestions } from "@/features/canvas/components/follow-up-suggestions";
import { NarrativeActionBar } from "@/features/canvas/components/narrative-action-bar";
import { StreamError } from "@/features/canvas/components/stream-error";
import { useNarrativeStream } from "@/features/canvas/hooks/use-narrative-stream";
import { useNarrativeMetadata } from "@/features/canvas/hooks/use-narrative-metadata";
import { useEntityDetails } from "@/features/canvas/hooks/use-entity-details";
import { useCanvasStore } from "@/lib/stores/canvas-store";
import { cn } from "@/lib/utils";

export default function HomePage() {
  const [queryValue, setQueryValue] = useState("");
  const [activeEntityId, setActiveEntityId] = useState<string | undefined>();
  const {
    messages,
    status,
    error,
    sendMessage,
    regenerate,
    lastAssistantMessage,
    sourceCount,
  } = useNarrativeStream();

  const isIdle = status === "ready" && messages.length === 0;
  const isSubmitted = !isIdle;
  const isComplete =
    status === "ready" && lastAssistantMessage !== undefined;
  const isStreaming = status === "streaming";
  const isWaiting = status === "submitted";
  const isError = status === "error";

  // Get narrative response ID from the assistant message (maps to backend's narrative_response_id)
  const narrativeResponseId = lastAssistantMessage?.id;

  // Fetch narrative metadata after stream completes
  const {
    data: metadata,
    isSuccess: isMetadataLoaded,
  } = useNarrativeMetadata(narrativeResponseId, isComplete);

  // Fetch entity details on demand
  const {
    data: entityDetails,
    isLoading: isLoadingEntityDetails,
    isError: entityDetailsError,
    refetch: refetchEntityDetails,
  } = useEntityDetails(activeEntityId);

  const handleSubmit = useCallback(
    (query: string) => {
      setQueryValue(query);
      sendMessage({ text: query });
    },
    [sendMessage]
  );

  const handleChipSelect = useCallback(
    (question: string) => {
      setQueryValue(question);
      sendMessage({ text: question });
    },
    [sendMessage]
  );

  const handleFollowUp = useCallback(
    (suggestion: string) => {
      sendMessage({ text: suggestion });
    },
    [sendMessage]
  );

  const handleRetry = useCallback(() => {
    regenerate();
  }, [regenerate]);

  const handleAskMore = useCallback(
    (question: string) => {
      sendMessage({ text: question });
    },
    [sendMessage]
  );

  const handleRequestEntityDetails = useCallback((entityId: string) => {
    setActiveEntityId(entityId);
  }, []);

  const handleRetryEntityDetails = useCallback(() => {
    refetchEntityDetails();
  }, [refetchEntityDetails]);

  // Narrative text for Copy action
  const narrativeText = useMemo(() => {
    if (!lastAssistantMessage) return "";
    return lastAssistantMessage.parts
      .filter((p): p is { type: "text"; text: string } => p.type === "text")
      .map((p) => p.text)
      .join("");
  }, [lastAssistantMessage]);

  // Subscribe to pending queries from command palette
  const submitRef = useRef(handleSubmit);
  useEffect(() => {
    submitRef.current = handleSubmit;
  }, [handleSubmit]);

  useEffect(() => {
    return useCanvasStore.subscribe((state) => {
      if (state.pendingQuery) {
        const query = state.pendingQuery;
        state.setPendingQuery(null);
        submitRef.current(query);
      }
    });
  }, []);

  return (
    <div className="flex flex-1 flex-col items-center px-6">
      <div
        className={cn(
          "flex w-full max-w-[680px] flex-col items-center transition-all duration-200 ease-out",
          isSubmitted ? "pt-6" : "justify-center pt-[20vh]"
        )}
      >
        {/* OK Logo */}
        {!isSubmitted && (
          <h1 className="mb-8 text-display font-semibold tracking-tight text-secondary">
            OK
          </h1>
        )}

        {/* Query Input */}
        <div className="w-full">
          <QueryInput
            onSubmit={handleSubmit}
            value={queryValue}
            onChange={setQueryValue}
            autoFocus={!isSubmitted}
            disabled={isWaiting || isStreaming}
            compact={isSubmitted}
          />
        </div>

        {/* Suggested Chips — only in idle state */}
        {!isSubmitted && (
          <SuggestedChips onSelect={handleChipSelect} className="mt-4" />
        )}

        {/* Keyboard hint — only in idle state */}
        {!isSubmitted && (
          <p className="mt-6 text-body-small text-muted-foreground">
            ⌘K from anywhere
          </p>
        )}

        {/* Streaming placeholder — only during submitted (waiting) phase */}
        {isWaiting && (
          <div className="mt-8 w-full">
            <StreamingPlaceholder />
          </div>
        )}

        {/* Narrative Viewer — during streaming and after completion */}
        {lastAssistantMessage && (isStreaming || isComplete || isError) && (
          <div className="mt-8 w-full">
            <NarrativeViewer
              message={lastAssistantMessage}
              status={status}
              sourceCount={sourceCount}
              sourcesMetadata={metadata?.sources}
              entitiesMetadata={metadata?.entities}
              isMetadataLoaded={isMetadataLoaded}
              entityDetails={entityDetails ?? null}
              isLoadingEntityDetails={isLoadingEntityDetails}
              entityDetailsError={entityDetailsError}
              onAskMore={handleAskMore}
              onRequestEntityDetails={handleRequestEntityDetails}
              onRetryEntityDetails={handleRetryEntityDetails}
            />
          </div>
        )}

        {/* Stream Error — show below partial narrative */}
        {isError && (
          <StreamError onRetry={handleRetry} error={error} />
        )}

        {/* Follow-up suggestions — only when complete */}
        {isComplete && (
          <div className="mt-6 w-full">
            <FollowUpSuggestions
              visible={isComplete}
              onSelect={handleFollowUp}
            />
          </div>
        )}

        {/* Action bar — only when complete */}
        {isComplete && (
          <div className="mt-4 w-full">
            <NarrativeActionBar
              visible={isComplete}
              narrativeText={narrativeText}
              narrativeId={narrativeResponseId}
              sources={metadata?.sources?.map((s) => ({
                citation_number: s.citation_number,
                source_type: s.source_type,
                title: s.title,
                snippet: s.snippet,
              }))}
            />
          </div>
        )}
      </div>
    </div>
  );
}
