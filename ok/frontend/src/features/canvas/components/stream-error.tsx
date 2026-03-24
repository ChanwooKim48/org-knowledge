"use client";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface StreamErrorProps {
  onRetry: () => void;
  error?: Error | null;
  className?: string;
}

export function StreamError({ onRetry, error, className }: StreamErrorProps) {
  return (
    <div className={cn("mt-6 space-y-3", className)}>
      <p className="text-sm text-destructive">
        I ran into a problem generating this narrative. Try asking again.
      </p>
      {process.env.NODE_ENV === "development" && error?.message && (
        <pre className="rounded bg-muted p-3 text-xs text-muted-foreground overflow-auto max-h-32">
          {error.message}
        </pre>
      )}
      <Button variant="secondary" size="sm" onClick={onRetry}>
        Retry
      </Button>
    </div>
  );
}
