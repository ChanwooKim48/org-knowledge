import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook } from "@testing-library/react";

// Mock @ai-sdk/react
const mockSendMessage = vi.fn();
const mockStop = vi.fn();
const mockRegenerate = vi.fn();
const mockClearError = vi.fn();

interface MockMessage {
  id: string;
  role: string;
  parts: Array<{ type: string; text?: string; state?: string }>;
}

let mockUseChatReturn: {
  messages: MockMessage[];
  status: string;
  error: Error | undefined;
  sendMessage: typeof mockSendMessage;
  stop: typeof mockStop;
  regenerate: typeof mockRegenerate;
  clearError: typeof mockClearError;
};

vi.mock("@ai-sdk/react", () => ({
  useChat: () => mockUseChatReturn,
}));

vi.mock("ai", () => {
  function FakeTransport(this: Record<string, unknown>, config: unknown) {
    this._config = config;
  }
  return { DefaultChatTransport: FakeTransport };
});

vi.mock("@clerk/nextjs", () => ({
  useAuth: () => ({
    getToken: () => Promise.resolve("mock-token"),
  }),
}));

// Import after mocks are set up
import { useNarrativeStream } from "./use-narrative-stream";

describe("useNarrativeStream", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseChatReturn = {
      messages: [],
      status: "ready",
      error: undefined,
      sendMessage: mockSendMessage,
      stop: mockStop,
      regenerate: mockRegenerate,
      clearError: mockClearError,
    };
  });

  it("initializes with ready status and empty messages", () => {
    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.status).toBe("ready");
    expect(result.current.messages).toEqual([]);
    expect(result.current.error).toBeUndefined();
    expect(result.current.sourceCount).toBe(0);
  });

  it("passes useChat return values through", () => {
    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.sendMessage).toBe(mockSendMessage);
    expect(result.current.stop).toBe(mockStop);
    expect(result.current.regenerate).toBe(mockRegenerate);
    expect(result.current.clearError).toBe(mockClearError);
  });

  it("counts unique sources from citation markers", () => {
    mockUseChatReturn.messages = [
      {
        id: "msg-1",
        role: "assistant",
        parts: [
          {
            type: "text",
            text: "The policy changed [1] due to regulations [2] and also [1] was referenced again.",
            state: "done",
          },
        ],
      },
    ];

    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.sourceCount).toBe(2);
  });

  it("returns 0 source count when no citations present", () => {
    mockUseChatReturn.messages = [
      {
        id: "msg-1",
        role: "assistant",
        parts: [{ type: "text", text: "No citations here.", state: "done" }],
      },
    ];

    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.sourceCount).toBe(0);
  });

  it("exposes error from useChat", () => {
    mockUseChatReturn.error = new Error("Stream failed");
    mockUseChatReturn.status = "error";

    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.error).toEqual(new Error("Stream failed"));
    expect(result.current.status).toBe("error");
  });

  it("provides the last assistant message for rendering", () => {
    mockUseChatReturn.messages = [
      {
        id: "user-1",
        role: "user",
        parts: [{ type: "text", text: "What happened?" }],
      },
      {
        id: "assistant-1",
        role: "assistant",
        parts: [
          { type: "text", text: "Here is the narrative [1].", state: "streaming" },
        ],
      },
    ];

    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.lastAssistantMessage).toBeDefined();
    expect(result.current.lastAssistantMessage?.id).toBe("assistant-1");
  });

  it("returns undefined lastAssistantMessage when no messages", () => {
    mockUseChatReturn.messages = [];

    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.lastAssistantMessage).toBeUndefined();
  });

  it("counts sources across multiple text parts", () => {
    mockUseChatReturn.messages = [
      {
        id: "msg-1",
        role: "assistant",
        parts: [
          { type: "text", text: "First part [1] and [2].", state: "done" },
          { type: "text", text: "Second part [3].", state: "done" },
        ],
      },
    ];

    const { result } = renderHook(() => useNarrativeStream());

    expect(result.current.sourceCount).toBe(3);
  });
});
