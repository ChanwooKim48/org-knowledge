"use client";

import { useQuery } from "@tanstack/react-query";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface SourceMetadataAPI {
  citation_number: number;
  source_type: string;
  title: string;
  people: string[];
  date: string;
  snippet: string;
  ingestion_source_id: string;
}

export interface EntityReferenceAPI {
  entity_id: string;
  name: string;
  entity_type: string;
  description: string | null;
}

interface NarrativeMetadataAPI {
  sources: SourceMetadataAPI[];
  entities: EntityReferenceAPI[];
}

// TODO: Migrate to generated API client from @hey-api/openapi-ts when available
async function fetchNarrativeMetadata(
  narrativeResponseId: string,
  token: string | null
): Promise<NarrativeMetadataAPI> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/narratives/${narrativeResponseId}/metadata`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    }
  );
  if (!res.ok) {
    throw new Error(`Failed to fetch narrative metadata: ${res.status}`);
  }
  return res.json();
}

export function useNarrativeMetadata(narrativeResponseId: string | undefined, enabled: boolean) {
  const { getToken } = useAuth();

  return useQuery({
    queryKey: ["narrativeMetadata", narrativeResponseId],
    queryFn: async () => {
      const token = await getToken();
      return fetchNarrativeMetadata(narrativeResponseId!, token);
    },
    enabled: enabled && !!narrativeResponseId,
    staleTime: 5 * 60 * 1000, // 5 minutes
    retry: 1,
  });
}
