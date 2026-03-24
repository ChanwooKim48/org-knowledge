"use client";

import Link from "next/link";
import { cn } from "@/lib/utils";
import type { QueryHistoryItem } from "@/features/canvas/types";

interface QueryHistoryCardProps {
  item: QueryHistoryItem;
  className?: string;
}

function formatRelativeDate(isoDate: string): string {
  const date = new Date(isoDate);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMin = Math.floor(diffMs / 60_000);
  const diffHrs = Math.floor(diffMs / 3_600_000);
  const diffDays = Math.floor(diffMs / 86_400_000);

  if (diffMin < 1) return "Just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  if (diffHrs < 24) return `${diffHrs}h ago`;
  if (diffDays === 1) return "Yesterday";
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

export function QueryHistoryCard({ item, className }: QueryHistoryCardProps) {
  return (
    <Link
      href={`/history/${item.thread_id}`}
      className={cn(
        "block rounded-lg border border-border p-4 transition-colors duration-150",
        "hover:bg-muted",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2",
        className
      )}
      role="listitem"
    >
      <p className="line-clamp-2 text-base font-medium text-foreground">
        {item.query_text}
      </p>
      <p className="mt-1 text-sm text-muted-foreground">
        {formatRelativeDate(item.created_at)}
        {" · "}
        {item.source_count} {item.source_count === 1 ? "source" : "sources"}
      </p>
      {item.narrative_preview && (
        <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">
          {item.narrative_preview}
        </p>
      )}
    </Link>
  );
}
