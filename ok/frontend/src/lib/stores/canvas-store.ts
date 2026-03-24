import { create } from "zustand";

import type { ResponseMode } from "@/features/canvas/types";

interface CanvasState {
  pendingQuery: string | null;
  setPendingQuery: (query: string | null) => void;
  threadId: string | null;
  setThreadId: (threadId: string | null) => void;
  responseMode: ResponseMode;
  setResponseMode: (mode: ResponseMode) => void;
  resetThread: () => void;
}

export const useCanvasStore = create<CanvasState>((set) => ({
  pendingQuery: null,
  setPendingQuery: (query) => set({ pendingQuery: query }),
  threadId: null,
  setThreadId: (threadId) => set({ threadId }),
  responseMode: "standard",
  setResponseMode: (mode) => set({ responseMode: mode }),
  resetThread: () => set({ threadId: null, responseMode: "standard" }),
}));
