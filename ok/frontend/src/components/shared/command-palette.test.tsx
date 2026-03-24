import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

// Mock Next.js
const mockPush = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: mockPush,
  }),
  usePathname: () => "/",
}));

// Mock Clerk
vi.mock("@clerk/nextjs", () => ({
  useAuth: () => ({
    orgRole: "org:admin",
  }),
}));

// Mock canvas store
const mockSetPendingQuery = vi.fn();
vi.mock("@/lib/stores/canvas-store", () => ({
  useCanvasStore: (selector: (state: { pendingQuery: null; setPendingQuery: typeof mockSetPendingQuery }) => unknown) =>
    selector({ pendingQuery: null, setPendingQuery: mockSetPendingQuery }),
}));

// Mock the shadcn command components with simplified versions
vi.mock("@/components/ui/command", () => ({
  CommandDialog: ({ open, onOpenChange, children, ...props }: {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    children: React.ReactNode;
    [key: string]: unknown;
  }) =>
    open ? (
      <div role="dialog" aria-label="Command Palette" data-testid="command-dialog" {...props}>
        <button onClick={() => onOpenChange(false)} aria-label="Close">Close</button>
        {children}
      </div>
    ) : null,
  CommandInput: ({ onValueChange, ...props }: Record<string, unknown>) => (
    <input
      data-testid="command-input"
      onChange={(e: React.ChangeEvent<HTMLInputElement>) => {
        if (typeof onValueChange === "function") onValueChange(e.target.value);
      }}
      {...props}
    />
  ),
  CommandList: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  CommandEmpty: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  CommandGroup: ({ children }: { children: React.ReactNode; heading?: string }) => <div>{children}</div>,
  CommandItem: ({ children, onSelect }: { children: React.ReactNode; onSelect?: () => void }) => (
    <div role="option" aria-selected={false} onClick={onSelect}>{children}</div>
  ),
  CommandShortcut: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
}));

import { CommandPalette } from "./command-palette";

describe("CommandPalette", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("does not render dialog initially", () => {
    render(<CommandPalette />);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("opens on Cmd+K keydown", () => {
    render(<CommandPalette />);
    fireEvent.keyDown(document, { key: "k", metaKey: true });
    expect(screen.getByRole("dialog")).toBeDefined();
  });

  it("opens on Ctrl+K keydown", () => {
    render(<CommandPalette />);
    fireEvent.keyDown(document, { key: "k", ctrlKey: true });
    expect(screen.getByRole("dialog")).toBeDefined();
  });

  it("shows navigation options when open", () => {
    render(<CommandPalette />);
    fireEvent.keyDown(document, { key: "k", metaKey: true });
    expect(screen.getByText("Ask")).toBeDefined();
    expect(screen.getByText("Daily Summary")).toBeDefined();
    expect(screen.getByText("History")).toBeDefined();
    expect(screen.getByText("Admin")).toBeDefined();
  });

  it("navigates and closes on item selection", () => {
    render(<CommandPalette />);
    fireEvent.keyDown(document, { key: "k", metaKey: true });
    const historyItem = screen.getByText("History");
    fireEvent.click(historyItem);
    expect(mockPush).toHaveBeenCalledWith("/history");
  });

  it("shows Ask OK option when input is question-like (>10 chars)", () => {
    render(<CommandPalette />);
    fireEvent.keyDown(document, { key: "k", metaKey: true });
    const input = screen.getByTestId("command-input");
    fireEvent.change(input, {
      target: { value: "What happened in the last meeting?" },
    });
    expect(screen.getByText(/Ask OK:/)).toBeDefined();
  });

  it("does not show Ask OK option for short input", () => {
    render(<CommandPalette />);
    fireEvent.keyDown(document, { key: "k", metaKey: true });
    const input = screen.getByTestId("command-input");
    fireEvent.change(input, { target: { value: "short" } });
    expect(screen.queryByText(/Ask OK:/)).toBeNull();
  });

  it("submits query via Ask OK option", () => {
    render(<CommandPalette />);
    fireEvent.keyDown(document, { key: "k", metaKey: true });
    const input = screen.getByTestId("command-input");
    fireEvent.change(input, {
      target: { value: "What happened in the last meeting?" },
    });
    const askOption = screen.getByText(/Ask OK:/);
    fireEvent.click(askOption);
    expect(mockSetPendingQuery).toHaveBeenCalledWith(
      "What happened in the last meeting?"
    );
  });
});
