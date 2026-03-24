"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function useDeleteDocument() {
  const { getToken } = useAuth();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (sourceId: string): Promise<void> => {
      const token = await getToken();
      const res = await fetch(
        `${API_BASE_URL}/api/v1/documents/uploads/${sourceId}`,
        {
          method: "DELETE",
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          credentials: "include",
        }
      );
      if (!res.ok) {
        throw new Error(`Delete failed (${res.status})`);
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["uploaded-documents"] });
      queryClient.invalidateQueries({ queryKey: ["graph-overview"] });
    },
  });
}
