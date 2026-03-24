"use client";

import { useCallback, useRef, useState } from "react";
import { Upload, FileText, CheckCircle2, AlertCircle, X, Loader2 } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { useUploadDocument } from "@/features/documents/hooks/use-upload-document";
import { useUploadedDocuments } from "@/features/documents/hooks/use-uploaded-documents";
import { useDeleteDocument } from "@/features/documents/hooks/use-delete-document";
import { toastSuccess, toastError } from "@/lib/utils/toast";
import type { UploadedDocument, ProcessingStatus } from "@/features/documents/types";

const ACCEPTED_EXTENSIONS = [".txt", ".pdf", ".docx"];
const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB

let fileIdCounter = 0;

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

const PIPELINE_STEPS: { key: ProcessingStatus; label: string }[] = [
  { key: "queued", label: "Queued" },
  { key: "extracting_entities", label: "Extracting entities" },
  { key: "generating_embeddings", label: "Generating embeddings" },
  { key: "completed", label: "Complete" },
];

function ProcessingSteps({ status }: { status: ProcessingStatus }) {
  if (status === "failed") {
    return (
      <div className="flex items-center gap-1.5 text-xs text-destructive font-medium">
        <AlertCircle className="size-3.5" />
        Failed
      </div>
    );
  }

  if (status === "completed") {
    return (
      <div className="flex items-center gap-1.5 text-xs text-ok-teal font-medium">
        <CheckCircle2 className="size-3.5" />
        Complete
      </div>
    );
  }

  const currentIdx = PIPELINE_STEPS.findIndex((s) => s.key === status);

  // Unknown status — show generic spinner
  if (currentIdx === -1) {
    return (
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Loader2 className="size-3 animate-spin" />
        Processing...
      </div>
    );
  }

  const currentLabel = PIPELINE_STEPS[currentIdx].label;

  return (
    <div className="flex items-center gap-2">
      {/* Step dots */}
      <div className="flex items-center gap-1">
        {PIPELINE_STEPS.map((step, i) => (
          <div
            key={step.key}
            className={cn(
              "size-1.5 rounded-full transition-colors",
              i < currentIdx
                ? "bg-ok-teal"
                : i === currentIdx
                  ? "bg-ok-orange animate-pulse"
                  : "bg-border"
            )}
          />
        ))}
      </div>
      <div className="flex items-center gap-1 text-xs text-muted-foreground">
        <Loader2 className="size-3 animate-spin text-ok-orange" />
        {currentLabel}
      </div>
    </div>
  );
}

export function DocumentUpload() {
  const [pendingFiles, setPendingFiles] = useState<UploadedDocument[]>([]);
  const [isDragOver, setIsDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const { mutateAsync: uploadFile } = useUploadDocument();
  const { data: uploads, isLoading: isLoadingUploads } = useUploadedDocuments();
  const { mutateAsync: deleteDocument } = useDeleteDocument();
  const queryClient = useQueryClient();

  const addAndUpload = useCallback(
    async (fileList: File[]) => {
      const validFiles: UploadedDocument[] = [];

      for (const file of fileList) {
        const ext = file.name.substring(file.name.lastIndexOf(".")).toLowerCase();
        if (!ACCEPTED_EXTENSIONS.includes(ext)) {
          toastError(`Unsupported file type: ${ext}. Use .txt, .pdf, or .docx`);
          continue;
        }
        if (file.size > MAX_FILE_SIZE) {
          toastError(`${file.name} is too large (max 50MB)`);
          continue;
        }
        validFiles.push({
          id: `file-${++fileIdCounter}`,
          file,
          status: "pending",
        });
      }

      if (validFiles.length === 0) return;

      setPendingFiles((prev) => [...prev, ...validFiles]);

      for (const doc of validFiles) {
        setPendingFiles((prev) =>
          prev.map((f) =>
            f.id === doc.id ? { ...f, status: "uploading" as const } : f
          )
        );

        try {
          const result = await uploadFile(doc.file);
          setPendingFiles((prev) => prev.filter((f) => f.id !== doc.id));
          // Refresh the persisted list
          queryClient.invalidateQueries({ queryKey: ["uploaded-documents"] });
          toastSuccess(`${doc.file.name} uploaded — entity extraction queued`);
        } catch (err) {
          const message = err instanceof Error ? err.message : "Upload failed";
          setPendingFiles((prev) =>
            prev.map((f) =>
              f.id === doc.id
                ? { ...f, status: "error" as const, error: message }
                : f
            )
          );
          toastError(`${doc.file.name}: ${message}`);
        }
      }
    },
    [uploadFile, queryClient]
  );

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragOver(false);
      addAndUpload(Array.from(e.dataTransfer.files));
    },
    [addAndUpload]
  );

  const handleFileSelect = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      if (e.target.files) {
        addAndUpload(Array.from(e.target.files));
        e.target.value = "";
      }
    },
    [addAndUpload]
  );

  const removePending = useCallback((id: string) => {
    setPendingFiles((prev) => prev.filter((f) => f.id !== id));
  }, []);

  const uploadingCount = pendingFiles.filter((f) => f.status === "uploading").length;

  const handleDelete = useCallback(
    async (sourceId: string, filename: string | null) => {
      try {
        await deleteDocument(sourceId);
        toastSuccess(`${filename ?? "Document"} deleted`);
      } catch {
        toastError("Failed to delete document");
      }
    },
    [deleteDocument]
  );

  return (
    <div className="space-y-6">
      {/* Drop zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={cn(
          "flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-10 transition-colors cursor-pointer",
          isDragOver
            ? "border-ok-orange bg-ok-orange/5"
            : "border-border hover:border-ok-orange/50 hover:bg-muted/50"
        )}
      >
        <Upload
          className={cn(
            "size-10",
            isDragOver ? "text-ok-orange" : "text-muted-foreground"
          )}
        />
        <div className="text-center">
          <p className="text-body font-medium">
            Drop files here or click to browse
          </p>
          <p className="mt-1 text-body-small text-muted-foreground">
            .txt, .pdf, .docx — up to 50MB each
          </p>
        </div>
        <input
          ref={inputRef}
          type="file"
          accept=".txt,.pdf,.docx"
          multiple
          onChange={handleFileSelect}
          className="hidden"
        />
      </div>

      {/* Active uploads (in-progress) */}
      {pendingFiles.length > 0 && (
        <ul className="space-y-2">
          {pendingFiles.map((doc) => (
            <li
              key={doc.id}
              className="flex items-center gap-3 rounded-lg border border-border bg-card px-4 py-3"
            >
              <FileText className="size-5 shrink-0 text-muted-foreground" />
              <div className="flex-1 min-w-0">
                <p className="truncate text-sm font-medium">{doc.file.name}</p>
                <p className="text-xs text-muted-foreground">
                  {formatBytes(doc.file.size)}
                </p>
              </div>
              <div className="shrink-0">
                {doc.status === "uploading" && (
                  <Loader2 className="size-5 animate-spin text-ok-orange" />
                )}
                {doc.status === "error" && (
                  <AlertCircle className="size-5 text-destructive" />
                )}
              </div>
              {doc.status === "error" && (
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-7 shrink-0"
                  onClick={() => removePending(doc.id)}
                  aria-label={`Remove ${doc.file.name}`}
                >
                  <X className="size-4" />
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      {/* Persisted uploads from server */}
      {uploads && uploads.items.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-sm font-semibold text-muted-foreground">
            Uploaded Documents ({uploads.total})
          </h2>
          <ul className="space-y-2">
            {uploads.items.map((doc) => (
              <li
                key={doc.id}
                className="flex items-center gap-3 rounded-lg border border-border bg-card px-4 py-3"
              >
                <FileText className="size-5 shrink-0 text-muted-foreground" />
                <div className="flex-1 min-w-0">
                  <p className="truncate text-sm font-medium">
                    {doc.filename ?? "Unknown file"}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {doc.file_size_bytes != null && formatBytes(doc.file_size_bytes)}
                    {doc.file_size_bytes != null && " · "}
                    {timeAgo(doc.created_at)}
                    {doc.entity_count > 0 && (
                      <span className="ml-2 text-ok-teal font-medium">
                        {doc.entity_count} entities extracted
                      </span>
                    )}
                  </p>
                </div>
                <div className="shrink-0">
                  {doc.extraction_error ? (
                    <span title={doc.extraction_error}>
                      <ProcessingSteps status="failed" />
                    </span>
                  ) : (
                    <ProcessingSteps status={doc.processing_status ?? (doc.processed ? "completed" : "queued")} />
                  )}
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-7 shrink-0 text-muted-foreground hover:text-destructive"
                  onClick={() => handleDelete(doc.id, doc.filename)}
                  aria-label={`Delete ${doc.filename ?? "document"}`}
                >
                  <X className="size-4" />
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {isLoadingUploads && (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="size-4 animate-spin" />
          Loading uploads...
        </div>
      )}

      {uploads && uploads.items.length === 0 && !isLoadingUploads && pendingFiles.length === 0 && (
        <p className="text-sm text-muted-foreground text-center py-4">
          No documents uploaded yet. Upload files to start building the knowledge graph.
        </p>
      )}
    </div>
  );
}
