"use client";

import { useQuery } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";

import type { ThreadDetailResponse } from "@/features/canvas/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function useThreadDetail(threadId: string | undefined) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: ["thread-detail", threadId],
    queryFn: async () => {
      const token = await getToken();
      const res = await fetch(
        `${API_BASE_URL}/api/v1/narratives/threads/${threadId}`,
        {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          credentials: "include",
        }
      );
      if (!res.ok) throw new Error("Thread not found");
      return res.json() as Promise<ThreadDetailResponse>;
    },
    enabled: !!threadId,
  });
}
