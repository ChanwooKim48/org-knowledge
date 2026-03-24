"use client";

import { useCallback, useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

interface QueryInputProps {
  onSubmit: (query: string) => void;
  value?: string;
  onChange?: (value: string) => void;
  autoFocus?: boolean;
  disabled?: boolean;
  compact?: boolean;
  className?: string;
  threadId?: string | null;
  onNewQuestion?: () => void;
}

export function QueryInput({
  onSubmit,
  value,
  onChange,
  autoFocus = false,
  disabled = false,
  compact = false,
  className,
  threadId,
  onNewQuestion,
}: QueryInputProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const isControlled = value !== undefined;
  const isInThread = !!threadId;

  useEffect(() => {
    if (autoFocus && textareaRef.current) {
      textareaRef.current.focus();
    }
  }, [autoFocus]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        const text = isControlled
          ? value
          : textareaRef.current?.value ?? "";
        const trimmed = text.trim();
        if (trimmed) {
          onSubmit(trimmed);
          if (!isControlled && textareaRef.current) {
            textareaRef.current.value = "";
          }
        }
      }
    },
    [isControlled, value, onSubmit]
  );

  const handleChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      onChange?.(e.target.value);
    },
    [onChange]
  );

  return (
    <div className="w-full">
      {/* Thread continuation indicator */}
      {isInThread && (
        <div
          className="mb-1.5 flex items-center justify-between"
          aria-live="polite"
        >
          <span className="text-sm text-muted-foreground">
            Follow-up in this thread
          </span>
          {onNewQuestion && (
            <button
              type="button"
              onClick={onNewQuestion}
              className={cn(
                "text-sm font-medium text-ok-orange",
                "hover:underline",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2 rounded"
              )}
            >
              New question
            </button>
          )}
        </div>
      )}
      <textarea
        ref={textareaRef}
        placeholder="Ask anything about your organization..."
        disabled={disabled}
        rows={1}
        onKeyDown={handleKeyDown}
        className={cn(
          "w-full resize-none rounded-xl border border-input bg-transparent px-4 py-3 text-body text-foreground transition-all duration-200 ease-out",
          "placeholder:text-muted-foreground placeholder:transition-opacity placeholder:duration-200",
          "focus:placeholder:opacity-50",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2",
          "disabled:cursor-not-allowed disabled:opacity-50",
          compact ? "text-base" : "text-display",
          "field-sizing-content min-h-[3rem]",
          className
        )}
        {...(isControlled
          ? { value, onChange: handleChange }
          : { defaultValue: "", onChange: handleChange })}
      />
    </div>
  );
}
