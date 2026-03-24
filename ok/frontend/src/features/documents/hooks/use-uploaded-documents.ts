"use client";

import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";
import type { UploadedDocumentsResponse } from "@/features/documents/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function useUploadedDocuments() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();
  const prevCompletedIdsRef = useRef<Set<string>>(new Set());

  const query = useQuery({
    queryKey: ["uploaded-documents"],
    queryFn: async (): Promise<UploadedDocumentsResponse> => {
      const token = await getToken();
      const res = await fetch(`${API_BASE_URL}/api/v1/documents/uploads`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        credentials: "include",
      });
      if (!res.ok) throw new Error("Failed to fetch uploads");
      return res.json() as Promise<UploadedDocumentsResponse>;
    },
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return 10_000;
      const hasProcessing = data.items.some(
        (item) => item.processing_status !== "completed" && item.processing_status !== "failed"
      );
      return hasProcessing ? 3_000 : 10_000; // 3s when processing, 10s when idle
    },
  });

  // Invalidate graph cache when documents transition to completed
  useEffect(() => {
    if (!query.data) return;
    const currentCompletedIds = new Set(
      query.data.items
        .filter((item) => item.processing_status === "completed")
        .map((item) => item.id)
    );
    const prevIds = prevCompletedIdsRef.current;
    const hasNewlyCompleted = [...currentCompletedIds].some((id) => !prevIds.has(id));
    if (hasNewlyCompleted && prevIds.size > 0) {
      queryClient.invalidateQueries({ queryKey: ["graph-overview"] });
    }
    prevCompletedIdsRef.current = currentCompletedIds;
  }, [query.data, queryClient]);

  return query;
}
