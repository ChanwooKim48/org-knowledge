import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PendingInvitationsList } from "./pending-invitations-list";

// Mock sonner
vi.mock("sonner", () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}));

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
  };
}

describe("PendingInvitationsList", () => {
  it("renders loading state initially", () => {
    render(<PendingInvitationsList orgId="org_123" />, {
      wrapper: createWrapper(),
    });
    expect(screen.getByText("Loading invitations...")).toBeDefined();
  });
});
