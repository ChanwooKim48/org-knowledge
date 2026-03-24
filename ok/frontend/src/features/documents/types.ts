export interface DocumentUploadResponse {
  ingestion_source_id: string;
}

export interface UploadedDocument {
  id: string;
  file: File;
  status: "pending" | "uploading" | "success" | "error";
  ingestionSourceId?: string;
  error?: string;
}

export type ProcessingStatus =
  | "queued"
  | "extracting_entities"
  | "generating_embeddings"
  | "completed"
  | "failed";

export interface UploadedDocumentItem {
  id: string;
  filename: string | null;
  content_type: string | null;
  file_size_bytes: number | null;
  processed: boolean;
  processing_status: ProcessingStatus;
  extraction_error: string | null;
  entity_count: number;
  created_at: string;
}

export interface UploadedDocumentsResponse {
  items: UploadedDocumentItem[];
  total: number;
}
