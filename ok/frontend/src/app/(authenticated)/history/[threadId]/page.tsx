"use client";

import { use } from "react";
import { ThreadDetailView } from "@/features/canvas/components/thread-detail-view";

export default function ThreadDetailPage({
  params,
}: {
  params: Promise<{ threadId: string }>;
}) {
  const { threadId } = use(params);

  return (
    <div className="mx-auto max-w-[680px] px-6 py-12">
      <ThreadDetailView threadId={threadId} />
    </div>
  );
}
