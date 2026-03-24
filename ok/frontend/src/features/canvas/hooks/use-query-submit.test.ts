import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, act, waitFor } from "@testing-library/react";
import { createElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useQuerySubmit } from "./use-query-submit";

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return createElement(
      QueryClientProvider,
      { client: queryClient },
      children
    );
  };
}

describe("useQuerySubmit", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.restoreAllMocks();
  });

  it("starts in idle state", () => {
    const { result } = renderHook(() => useQuerySubmit(), {
      wrapper: createWrapper(),
    });
    expect(result.current.viewState).toBe("idle");
    expect(result.current.submittedQuery).toBe("");
    expect(result.current.error).toBeNull();
  });

  it("transitions to submitting on submit", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      () => new Promise(() => {})
    );

    const { result } = renderHook(() => useQuerySubmit(), {
      wrapper: createWrapper(),
    });

    act(() => {
      result.current.submit("What happened?");
    });

    expect(result.current.submittedQuery).toBe("What happened?");
    expect(result.current.viewState).toBe("submitting");
  });

  it("transitions to error when API returns 404", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(null, { status: 404 })
    );

    const { result } = renderHook(() => useQuerySubmit(), {
      wrapper: createWrapper(),
    });

    act(() => {
      result.current.submit("test query");
    });

    await waitFor(() => {
      expect(result.current.viewState).toBe("error");
    });

    expect(result.current.error).toBe(
      "Q&A backend is not available yet. This feature is coming soon."
    );
  });

  it("transitions to streaming on success", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          id: "1",
          query: "test",
          narrative: "response",
          sources: [],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    const { result } = renderHook(() => useQuerySubmit(), {
      wrapper: createWrapper(),
    });

    act(() => {
      result.current.submit("test query");
    });

    await waitFor(() => {
      expect(result.current.viewState).toBe("streaming");
    });
  });

  it("resets state", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      () => new Promise(() => {})
    );

    const { result } = renderHook(() => useQuerySubmit(), {
      wrapper: createWrapper(),
    });

    act(() => {
      result.current.submit("test");
    });

    act(() => {
      result.current.reset();
    });

    expect(result.current.viewState).toBe("idle");
    expect(result.current.submittedQuery).toBe("");
    expect(result.current.error).toBeNull();
  });
});
