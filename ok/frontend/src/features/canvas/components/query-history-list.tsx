"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Search, X } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useQueryHistory } from "@/features/canvas/hooks/use-query-history";
import { QueryHistoryCard } from "@/features/canvas/components/query-history-card";

interface QueryHistoryListProps {
  className?: string;
}

export function QueryHistoryList({ className }: QueryHistoryListProps) {
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const sentinelRef = useRef<HTMLDivElement>(null);

  // Debounce search input
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchInput), 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const {
    threads,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
    isError,
  } = useQueryHistory(debouncedSearch);

  // Infinite scroll with IntersectionObserver
  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel || !hasNextPage) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && hasNextPage && !isFetchingNextPage) {
          fetchNextPage();
        }
      },
      { threshold: 0.1 }
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

  return (
    <div className={cn("space-y-4", className)}>
      {/* Search input */}
      <div className="relative">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          type="search"
          placeholder="Search your questions..."
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          aria-label="Search query history"
          className="pl-9 pr-9"
        />
        {searchInput && (
          <Button
            variant="ghost"
            size="icon"
            className="absolute right-1 top-1/2 size-7 -translate-y-1/2"
            onClick={() => setSearchInput("")}
            aria-label="Clear search"
          >
            <X className="size-4" />
          </Button>
        )}
      </div>

      {/* Loading skeletons */}
      {isLoading && (
        <div className="space-y-3" data-testid="history-skeletons">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="rounded-lg border border-border p-4">
              <Skeleton className="h-5 w-3/4" />
              <Skeleton className="mt-2 h-4 w-1/3" />
              <Skeleton className="mt-2 h-4 w-full" />
            </div>
          ))}
        </div>
      )}

      {/* Error state */}
      {isError && (
        <p className="py-8 text-center text-sm text-muted-foreground">
          Something went wrong loading your history.
        </p>
      )}

      {/* Empty state */}
      {!isLoading && !isError && threads.length === 0 && (
        <div className="py-12 text-center" data-testid="history-empty">
          {debouncedSearch ? (
            <p className="text-sm text-muted-foreground">
              No matches found for &ldquo;{debouncedSearch}&rdquo;. Try a different search.
            </p>
          ) : (
            <>
              <p className="text-sm text-muted-foreground">
                No queries yet. Ask OK anything to get started.
              </p>
              <Link
                href="/"
                className="mt-2 inline-block text-sm font-medium text-ok-orange hover:underline"
              >
                Go to Ask
              </Link>
            </>
          )}
        </div>
      )}

      {/* Thread list */}
      {threads.length > 0 && (
        <div role="list" className="space-y-3" data-testid="history-list">
          {threads.map((item) => (
            <QueryHistoryCard key={item.id} item={item} />
          ))}
        </div>
      )}

      {/* Loading more indicator */}
      {isFetchingNextPage && (
        <div className="space-y-3">
          <div className="rounded-lg border border-border p-4">
            <Skeleton className="h-5 w-3/4" />
            <Skeleton className="mt-2 h-4 w-1/3" />
          </div>
        </div>
      )}

      {/* Infinite scroll sentinel */}
      <div ref={sentinelRef} className="h-4" aria-hidden="true" />
    </div>
  );
}
