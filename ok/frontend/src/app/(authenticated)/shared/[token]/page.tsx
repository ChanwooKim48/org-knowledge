"use client";

import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";
import { Skeleton } from "@/components/ui/skeleton";
import { NarrativeViewer } from "@/features/canvas/components/narrative-viewer";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface SharedNarrative {
  query_id: string;
  narrative_response_id: string;
  narrative_text: string;
  sources: Array<{ ingestion_source_id: string; citation_number: number; snippet: string }>;
  entities_referenced: Array<{ entity_id: string; name: string; entity_type: string }>;
  created_at: string;
}

export default function SharedNarrativePage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = use(params);
  const { getToken } = useAuth();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["shared-narrative", token],
    queryFn: async () => {
      const authToken = await getToken();
      const res = await fetch(
        `${API_BASE_URL}/api/v1/narratives/shared/${token}`,
        {
          headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
          credentials: "include",
        }
      );
      if (!res.ok) throw new Error("Not found");
      return res.json() as Promise<SharedNarrative>;
    },
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-[680px] px-6 py-12">
        <Skeleton className="h-6 w-48" />
        <Skeleton className="mt-4 h-32 w-full" />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="mx-auto max-w-[680px] px-6 py-12 text-center">
        <p className="text-sm text-muted-foreground">
          This link is no longer available or you don&apos;t have access.
        </p>
      </div>
    );
  }

  const message = {
    id: data.narrative_response_id,
    role: "assistant" as const,
    parts: [
      {
        type: "text" as const,
        text: data.narrative_text,
        state: "done" as const,
      },
    ],
  };

  return (
    <div className="mx-auto max-w-[680px] px-6 py-12">
      <p className="mb-4 text-sm text-muted-foreground">Shared narrative</p>
      <NarrativeViewer
        message={message}
        status="ready"
        sourceCount={data.sources.length}
      />
    </div>
  );
}
