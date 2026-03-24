"use client";

import { DocumentUpload } from "@/features/documents";

export default function DocumentsPage() {
  return (
    <div className="flex flex-1 flex-col px-6 py-8">
      <div className="mx-auto w-full max-w-[680px]">
        <h1 className="text-h1 font-semibold">Upload Documents</h1>
        <p className="mt-2 text-body text-muted-foreground">
          Upload meeting notes, project docs, or any organizational text.
          OK will extract entities and relationships into the knowledge graph.
        </p>
        <div className="mt-8">
          <DocumentUpload />
        </div>
      </div>
    </div>
  );
}
