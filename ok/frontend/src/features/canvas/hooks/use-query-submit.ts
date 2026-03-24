"use client";

import { useCallback, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import type { QueryViewState, NarrativeQueryResponse } from "../types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface UseQuerySubmitReturn {
  viewState: QueryViewState;
  submittedQuery: string;
  error: string | null;
  submit: (query: string) => void;
  reset: () => void;
}

async function postNarrativeQuery(
  query: string
): Promise<NarrativeQueryResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/narratives/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });

  if (!res.ok) {
    throw new Error(
      res.status === 404
        ? "Q&A backend is not available yet. This feature is coming soon."
        : `Query failed (${res.status})`
    );
  }

  return res.json();
}

export function useQuerySubmit(): UseQuerySubmitReturn {
  const [viewState, setViewState] = useState<QueryViewState>("idle");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: postNarrativeQuery,
    onMutate: () => {
      setViewState("submitting");
      setError(null);
    },
    onSuccess: () => {
      setViewState("streaming");
    },
    onError: (err: Error) => {
      setError(
        err.message.includes("fetch")
          ? "Q&A backend is not available yet. This feature is coming soon."
          : err.message
      );
      setViewState("error");
    },
  });

  const submit = useCallback(
    (query: string) => {
      setSubmittedQuery(query);
      setViewState("submitting");
      mutation.mutate(query);
    },
    [mutation]
  );

  const reset = useCallback(() => {
    setViewState("idle");
    setSubmittedQuery("");
    setError(null);
  }, []);

  return { viewState, submittedQuery, error, submit, reset };
}
