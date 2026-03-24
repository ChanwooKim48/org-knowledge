"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { useEffect } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { NarrativeViewer } from "@/features/canvas/components/narrative-viewer";
import { cn } from "@/lib/utils";
import { useThreadDetail } from "@/features/canvas/hooks/use-thread-detail";
import { useCanvasStore } from "@/lib/stores/canvas-store";
import type { ThreadQueryItem, ResponseMode } from "@/features/canvas/types";

interface ThreadDetailViewProps {
  threadId: string;
  className?: string;
}

/**
 * Convert a ThreadQueryItem's narrative into a Message-like object
 * compatible with NarrativeViewer's expected props.
 */
function toViewerMessage(item: ThreadQueryItem) {
  return {
    id: item.narrative.narrative_response_id,
    role: "assistant" as const,
    parts: [
      {
        type: "text" as const,
        text: item.narrative.narrative_text,
        state: "done" as const,
      },
    ],
  };
}

export function ThreadDetailView({ threadId, className }: ThreadDetailViewProps) {
  const { data: thread, isLoading, isError } = useThreadDetail(threadId);
  const { setThreadId } = useCanvasStore();

  // Set threadId in canvas-store when viewing a thread (for follow-up continuity)
  useEffect(() => {
    if (threadId) {
      setThreadId(threadId);
    }
  }, [threadId, setThreadId]);

  if (isLoading) {
    return (
      <div className={cn("space-y-6", className)}>
        <Skeleton className="h-4 w-32" />
        <div className="ml-auto max-w-[80%]">
          <Skeleton className="h-10 w-full rounded-lg" />
        </div>
        <Skeleton className="h-32 w-full" />
      </div>
    );
  }

  if (isError || !thread) {
    return (
      <div className={cn("py-12 text-center", className)}>
        <p className="text-sm text-muted-foreground">
          This thread couldn&apos;t be found.
        </p>
        <Link
          href="/history"
          className="mt-2 inline-block text-sm font-medium text-ok-orange hover:underline"
        >
          Back to History
        </Link>
      </div>
    );
  }

  return (
    <div className={className} aria-label="Conversation thread">
      {/* Back link */}
      <Link
        href="/history"
        className="mb-6 inline-flex items-center gap-1 text-sm text-muted-foreground transition-colors hover:text-foreground"
        aria-label="Back to query history"
      >
        <ArrowLeft className="size-4" />
        Back to History
      </Link>

      {/* Q&A pairs */}
      <div className="space-y-6">
        {thread.queries.map((item) => (
          <div key={item.id}>
            {/* User query bubble */}
            <div className="mb-4 flex justify-end">
              <div className="max-w-[80%] rounded-lg bg-muted p-3">
                <p className="text-sm text-foreground">{item.query_text}</p>
              </div>
            </div>

            {/* Narrative response */}
            <NarrativeViewer
              message={toViewerMessage(item)}
              status="ready"
              sourceCount={item.narrative.sources.length}
              responseMode={item.response_mode as ResponseMode}
            />
          </div>
        ))}
      </div>
    </div>
  );
}
