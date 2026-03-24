import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

// Mock next-themes
const mockSetTheme = vi.fn();
vi.mock("next-themes", () => ({
  useTheme: () => ({
    theme: "system",
    setTheme: mockSetTheme,
  }),
}));

// Mock zustand store
const mockSetStoreTheme = vi.fn();
vi.mock("@/lib/stores/theme-store", () => ({
  useThemeStore: () => ({
    theme: "system" as const,
    setTheme: mockSetStoreTheme,
  }),
}));

// Mock Tooltip components to just render children
vi.mock("@/components/ui/tooltip", () => ({
  TooltipProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  Tooltip: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  TooltipTrigger: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  TooltipContent: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

import { ThemeToggle } from "./theme-toggle";

describe("ThemeToggle", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders a button with aria-label", () => {
    render(<ThemeToggle />);
    const button = screen.getByRole("button", { name: /theme/i });
    expect(button).toBeDefined();
  });

  it("cycles to light mode when clicked from system mode", () => {
    render(<ThemeToggle />);
    const button = screen.getByRole("button", { name: /theme/i });
    fireEvent.click(button);
    expect(mockSetTheme).toHaveBeenCalledWith("light");
    expect(mockSetStoreTheme).toHaveBeenCalledWith("light");
  });
});
