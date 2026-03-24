"use client";

import { QueryHistoryList } from "@/features/canvas/components/query-history-list";

export default function HistoryPage() {
  return (
    <div className="mx-auto max-w-[680px] px-6 py-12">
      <h1 className="text-h1 text-foreground">History</h1>
      <p className="mt-2 mb-6 text-body text-muted-foreground">
        View your previous questions and narrative responses.
      </p>
      <QueryHistoryList />
    </div>
  );
}
