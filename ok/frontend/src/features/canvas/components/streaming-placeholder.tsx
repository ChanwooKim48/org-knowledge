"use client";

import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";

interface StreamingPlaceholderProps {
  visible?: boolean;
  className?: string;
}

export function StreamingPlaceholder({
  visible = true,
  className,
}: StreamingPlaceholderProps) {
  return (
    <div
      className={cn(
        "w-full space-y-6 transition-opacity duration-200",
        visible ? "opacity-100" : "pointer-events-none opacity-0",
        className
      )}
    >
      <p className="animate-pulse text-body-small text-muted-foreground">
        Searching organizational memory...
      </p>
      <div className="space-y-4">
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-[85%]" />
        </div>
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-[90%]" />
          <Skeleton className="h-4 w-[70%]" />
        </div>
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-[75%]" />
        </div>
      </div>
    </div>
  );
}
