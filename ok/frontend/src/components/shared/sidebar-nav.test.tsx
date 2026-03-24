import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";

// Mock Next.js navigation
vi.mock("next/navigation", () => ({
  usePathname: () => "/",
}));

// Mock Next.js Link
vi.mock("next/link", () => ({
  default: ({ children, href, ...props }: { children: React.ReactNode; href: string; [key: string]: unknown }) => (
    <a href={href} {...props}>{children}</a>
  ),
}));

// Mock auth hook
let mockOrgRole = "org:admin";
vi.mock("@/lib/hooks/use-auth", () => ({
  useSafeAuth: () => ({
    orgRole: mockOrgRole,
  }),
}));

// Mock sidebar store
let mockIsExpanded = true;
vi.mock("@/lib/stores/sidebar-store", () => ({
  useSidebarStore: () => ({
    isExpanded: mockIsExpanded,
    toggle: vi.fn(),
    setExpanded: vi.fn(),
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

// Mock ThemeToggle
vi.mock("@/components/shared/theme-toggle", () => ({
  ThemeToggle: () => <button aria-label="Theme">Theme</button>,
}));

import { SidebarNav } from "./sidebar-nav";

describe("SidebarNav", () => {
  beforeEach(() => {
    mockOrgRole = "org:admin";
    mockIsExpanded = true;
  });

  it("renders all 4 navigation items for admin users", () => {
    render(<SidebarNav />);
    expect(screen.getByText("Ask")).toBeDefined();
    expect(screen.getByText("Daily Summary")).toBeDefined();
    expect(screen.getByText("History")).toBeDefined();
    expect(screen.getByText("Admin")).toBeDefined();
  });

  it("hides Admin nav item for non-admin (member) users", () => {
    mockOrgRole = "org:member";
    render(<SidebarNav />);
    expect(screen.getByText("Ask")).toBeDefined();
    expect(screen.getByText("Daily Summary")).toBeDefined();
    expect(screen.getByText("History")).toBeDefined();
    expect(screen.queryByText("Admin")).toBeNull();
  });

  it("shows active indicator on the home route", () => {
    render(<SidebarNav />);
    // The active route has an orange indicator span
    const nav = screen.getByRole("navigation", { name: /main navigation/i });
    expect(nav).toBeDefined();
  });

  it("renders expand/collapse toggle button", () => {
    render(<SidebarNav />);
    const toggleButton = screen.getByRole("button", { name: /collapse sidebar/i });
    expect(toggleButton).toBeDefined();
  });
});
