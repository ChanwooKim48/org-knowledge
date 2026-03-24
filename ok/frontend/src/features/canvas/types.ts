export type QueryViewState = "idle" | "submitting" | "streaming" | "complete" | "error";

/** Maps useChat status to the legacy QueryViewState for backward compatibility */
export type ChatStatus = "ready" | "submitted" | "streaming" | "error";

/** Response depth mode for adaptive Q&A */
export type ResponseMode = "quick" | "standard" | "deep";

export interface SuggestedQuestion {
  id: string;
  text: string;
}

export interface QuerySubmission {
  query: string;
  timestamp: number;
}

export interface NarrativeQueryRequest {
  query: string;
}

export interface NarrativeQueryResponse {
  id: string;
  query: string;
  narrative: string;
  sources: unknown[];
}

export interface TextSegment {
  type: "text" | "citation";
  content?: string;
  number?: number;
}

/** Query history list item from GET /api/v1/narratives/history */
export interface QueryHistoryItem {
  id: string;
  query_text: string;
  created_at: string;
  source_count: number;
  narrative_preview: string;
  thread_id: string;
  response_mode: string;
}

/** Cursor-paginated response for query history */
export interface QueryHistoryResponse {
  items: QueryHistoryItem[];
  next_cursor: string | null;
  has_more: boolean;
}

/** A single Q&A pair within a thread detail */
export interface ThreadQueryItem {
  id: string;
  query_text: string;
  created_at: string;
  response_mode: string;
  narrative: {
    query_id: string;
    narrative_response_id: string;
    narrative_text: string;
    sources: Array<{ ingestion_source_id: string; citation_number: number; snippet: string }>;
    entities_referenced: Array<{ entity_id: string; name: string; entity_type: string }>;
    created_at: string;
  };
}

/** Full thread detail response */
export interface ThreadDetailResponse {
  thread_id: string;
  queries: ThreadQueryItem[];
}

/** Share link response */
export interface ShareNarrativeResponse {
  share_url: string;
}
