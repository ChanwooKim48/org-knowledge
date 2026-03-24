"use client";

import { useMutation } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";
import type { DocumentUploadResponse } from "@/features/documents/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function useUploadDocument() {
  const { getToken } = useAuth();

  return useMutation({
    mutationFn: async (file: File): Promise<DocumentUploadResponse> => {
      const token = await getToken();
      const formData = new FormData();
      formData.append("file", file);

      const res = await fetch(`${API_BASE_URL}/api/v1/documents/upload`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        credentials: "include",
        body: formData,
      });

      if (!res.ok) {
        const body = await res.json().catch(() => null);
        throw new Error(body?.detail || `Upload failed (${res.status})`);
      }

      return res.json() as Promise<DocumentUploadResponse>;
    },
  });
}
