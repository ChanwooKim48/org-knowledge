"use client";

import { useEffect, useMemo, useRef } from "react";
import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport } from "ai";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";

import { useCanvasStore } from "@/lib/stores/canvas-store";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const CITATION_REGEX = /\[(\d+)\]/g;

function countUniqueCitations(text: string): number {
  const matches = text.match(CITATION_REGEX);
  if (!matches) return 0;
  const unique = new Set(matches.map((m) => m));
  return unique.size;
}

export function useNarrativeStream() {
  const { getToken } = useAuth();
  const { threadId, setThreadId, responseMode } = useCanvasStore();
  const responseModeRef = useRef(responseMode);
  const threadIdRef = useRef(threadId);

  // Keep refs in sync with store
  useEffect(() => {
    responseModeRef.current = responseMode;
  }, [responseMode]);
  useEffect(() => {
    threadIdRef.current = threadId;
  }, [threadId]);

  const transport = useMemo(
    () =>
      new DefaultChatTransport({
        api: `${API_BASE_URL}/api/v1/narratives/query`,
        headers: () =>
          getToken().then(
            (token): Record<string, string> =>
              token ? { Authorization: `Bearer ${token}` } : {}
          ),
        credentials: "include",
        prepareSendMessagesRequest: ({ messages, body }) => {
          const lastUserMsg = [...messages]
            .reverse()
            .find((m) => m.role === "user");
          const queryText =
            lastUserMsg?.parts?.find(
              (p): p is { type: "text"; text: string } => p.type === "text"
            )?.text || "";

          // Build conversation history from messages
          const conversationHistory = messages.map((m) => ({
            role: m.role,
            content: m.parts
              .filter(
                (p): p is { type: "text"; text: string } => p.type === "text"
              )
              .map((p) => p.text)
              .join(""),
          }));

          return {
            body: {
              query_text: queryText,
              response_mode:
                (body as Record<string, unknown> | undefined)?.response_mode ??
                responseModeRef.current,
              thread_id:
                (body as Record<string, unknown> | undefined)?.thread_id ??
                threadIdRef.current,
              conversation_history: conversationHistory,
            },
          };
        },
      }),
    // getToken identity is stable from Clerk
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  );

  const { messages, status, error, sendMessage, stop, regenerate, clearError } =
    useChat({
      transport,
      onFinish: ({ message }) => {
        // Extract thread_id from the first response if not already set
        if (!threadIdRef.current && message.id) {
          setThreadId(message.id);
        }
      },
    });

  useEffect(() => {
    if (error) {
      console.error("[OK] Narrative stream error:", error.message, error);
    }
  }, [error]);

  const lastAssistantMessage = useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].role === "assistant") return messages[i];
    }
    return undefined;
  }, [messages]);

  const sourceCount = useMemo(() => {
    if (!lastAssistantMessage) return 0;
    const allText = lastAssistantMessage.parts
      .filter((p): p is { type: "text"; text: string } => p.type === "text")
      .map((p) => p.text)
      .join("");
    return countUniqueCitations(allText);
  }, [lastAssistantMessage]);

  return {
    messages,
    status,
    error,
    sendMessage,
    stop,
    regenerate,
    clearError,
    lastAssistantMessage,
    sourceCount,
    threadId,
    responseMode,
  };
}
