import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { InviteUserDialog } from "./invite-user-dialog";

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

describe("InviteUserDialog", () => {
  it("renders the invite button", () => {
    render(<InviteUserDialog orgId="org_123" />, { wrapper: createWrapper() });
    expect(screen.getByText("Invite User")).toBeDefined();
  });
});
