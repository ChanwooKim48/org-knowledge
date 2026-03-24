import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";

// Mock Next.js
vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({
    push: vi.fn(),
  }),
}));

vi.mock("next/link", () => ({
  default: ({ children, href, ...props }: { children: React.ReactNode; href: string; [key: string]: unknown }) => (
    <a href={href} {...props}>{children}</a>
  ),
}));

// Mock Clerk
vi.mock("@clerk/nextjs", () => ({
  useAuth: () => ({
    orgRole: "org:admin",
  }),
}));

// Mock sidebar store
vi.mock("@/lib/stores/sidebar-store", () => ({
  useSidebarStore: () => ({
    isExpanded: false,
    toggle: vi.fn(),
    setExpanded: vi.fn(),
  }),
}));

// Mock theme store
vi.mock("@/lib/stores/theme-store", () => ({
  useThemeStore: () => ({
    theme: "system" as const,
    setTheme: vi.fn(),
  }),
}));

// Mock next-themes
vi.mock("next-themes", () => ({
  useTheme: () => ({
    theme: "system",
    setTheme: vi.fn(),
  }),
}));

// Mock Tooltip components
vi.mock("@/components/ui/tooltip", () => ({
  TooltipProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  Tooltip: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  TooltipTrigger: ({ render: renderProp, children }: { render?: React.ReactElement; children?: React.ReactNode }) =>
    renderProp ? renderProp : <>{children}</>,
  TooltipContent: ({ children }: { children: React.ReactNode }) => <span>{children}</span>,
}));

// Mock Sheet/Dialog components
vi.mock("@/components/ui/sheet", () => ({
  Sheet: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SheetTrigger: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SheetContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetHeader: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SheetTitle: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

// Mock command components
vi.mock("@/components/ui/command", () => ({
  CommandDialog: () => null,
  CommandInput: () => null,
  CommandList: () => null,
  CommandEmpty: () => null,
  CommandGroup: () => null,
  CommandItem: () => null,
  CommandShortcut: () => null,
}));

import { AppShell } from "./app-shell";

describe("AppShell", () => {
  it("renders main content area with correct id", () => {
    render(<AppShell><div>Test Content</div></AppShell>);
    const main = screen.getByRole("main");
    expect(main).toBeDefined();
    expect(main.id).toBe("main-content");
  });

  it("renders children in main content area", () => {
    render(<AppShell><div>Test Content</div></AppShell>);
    expect(screen.getByText("Test Content")).toBeDefined();
  });

  it("renders skip link for accessibility", () => {
    render(<AppShell><div>Content</div></AppShell>);
    const skipLink = screen.getByText("Skip to main content");
    expect(skipLink).toBeDefined();
    expect(skipLink.getAttribute("href")).toBe("#main-content");
  });

  it("renders sidebar navigation", () => {
    render(<AppShell><div>Content</div></AppShell>);
    const nav = screen.getByRole("navigation", { name: /main navigation/i });
    expect(nav).toBeDefined();
  });
});
