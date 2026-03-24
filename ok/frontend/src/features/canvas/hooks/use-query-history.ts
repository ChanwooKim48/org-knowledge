"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";

import type { QueryHistoryResponse } from "@/features/canvas/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function useQueryHistory(search: string) {
  const { getToken } = useAuth();

  const {
    data,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
    isError,
  } = useInfiniteQuery({
    queryKey: ["query-history", { search }] as const,
    queryFn: async ({ pageParam }) => {
      const params = new URLSearchParams();
      if (pageParam) params.set("cursor", pageParam);
      if (search) params.set("search", search);
      params.set("limit", "20");

      const token = await getToken();
      const res = await fetch(
        `${API_BASE_URL}/api/v1/narratives/history?${params}`,
        {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          credentials: "include",
        }
      );
      if (!res.ok) throw new Error("Failed to fetch history");
      return res.json() as Promise<QueryHistoryResponse>;
    },
    getNextPageParam: (lastPage) =>
      lastPage.has_more ? lastPage.next_cursor : undefined,
    initialPageParam: undefined as string | undefined,
  });

  const threads = data?.pages.flatMap((p) => p.items) ?? [];

  return {
    threads,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
    isError,
  };
}
