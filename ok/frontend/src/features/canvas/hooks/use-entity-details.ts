"use client";

import { useQuery } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface EntityDetailsAPI {
  entity_id: string;
  name: string;
  entity_type: string;
  description: string | null;
  connected_entities: Array<{
    entity_id: string;
    name: string;
    entity_type: string;
    relationship_type: string;
  }>;
  related_narratives: Array<{
    query_id: string;
    query_text: string;
    created_at: string;
  }>;
}

// TODO: Migrate to generated API client from @hey-api/openapi-ts when available
async function fetchEntityDetails(
  entityId: string,
  token: string | null
): Promise<EntityDetailsAPI> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/entities/${entityId}`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    }
  );
  if (!res.ok) {
    throw new Error(`Failed to fetch entity details: ${res.status}`);
  }
  return res.json();
}

export function useEntityDetails(entityId: string | undefined) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: ["entityDetails", entityId],
    queryFn: async () => {
      const token = await getToken();
      return fetchEntityDetails(entityId!, token);
    },
    enabled: !!entityId,
    staleTime: 5 * 60 * 1000,
    retry: 1,
  });
}
