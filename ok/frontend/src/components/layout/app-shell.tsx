"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";
import {
  MessageCircleQuestion,
  LayoutList,
  Clock,
  Settings,
  FileUp,
  Network,
  Menu,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { SkipLink } from "@/components/shared/skip-link";
import { SidebarNav } from "@/components/shared/sidebar-nav";
import { CommandPalette } from "@/components/shared/command-palette";
import { ToastProvider } from "@/components/shared/toast-provider";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetTrigger,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { ThemeToggle } from "@/components/shared/theme-toggle";

const mobileNavItems = [
  { href: "/", icon: MessageCircleQuestion, label: "Ask", adminOnly: false },
  { href: "/documents", icon: FileUp, label: "Documents", adminOnly: false },
  { href: "/graph", icon: Network, label: "Graph", adminOnly: false },
  { href: "/summary", icon: LayoutList, label: "Daily Summary", adminOnly: false },
  { href: "/history", icon: Clock, label: "History", adminOnly: false },
  { href: "/admin", icon: Settings, label: "Admin", adminOnly: true },
] as const;

export function AppShell({ children }: { children: React.ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const pathname = usePathname();
  const { orgRole } = useAuth();

  const isAdmin = orgRole === "org:admin" || orgRole === "org:member"
    ? orgRole === "org:admin"
    : true;

  return (
    <>
      <SkipLink />
      <div className="flex h-full min-h-screen">
        {/* Desktop sidebar */}
        <aside className="hidden lg:block shrink-0">
          <SidebarNav />
        </aside>

        {/* Mobile hamburger */}
        <div className="fixed top-3 left-3 z-40 lg:hidden">
          <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
            <SheetTrigger
              render={
                <Button
                  variant="outline"
                  size="icon"
                  aria-label="Open navigation menu"
                />
              }
            >
              <Menu className="size-5" />
            </SheetTrigger>
            <SheetContent side="left" className="w-[260px] p-0">
              <SheetHeader className="border-b border-border p-4">
                <SheetTitle>OK</SheetTitle>
              </SheetHeader>
              <nav aria-label="Mobile navigation" className="flex flex-col gap-1 p-3">
                {mobileNavItems.map((item) => {
                  if (item.adminOnly && !isAdmin) return null;

                  const isActive =
                    item.href === "/"
                      ? pathname === "/"
                      : pathname.startsWith(item.href);

                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      className={cn(
                        "relative flex items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium transition-colors min-h-[48px]",
                        "hover:bg-accent hover:text-accent-foreground",
                        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2",
                        isActive && "bg-accent text-accent-foreground"
                      )}
                    >
                      {isActive && (
                        <span className="absolute left-0 top-1 bottom-1 w-0.5 rounded-r-full bg-ok-orange" />
                      )}
                      <item.icon className="size-5 shrink-0" />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </nav>
              <div className="mt-auto border-t border-border p-3">
                <ThemeToggle />
              </div>
            </SheetContent>
          </Sheet>
        </div>

        {/* Main content area */}
        <main
          id="main-content"
          className="flex-1 overflow-y-auto"
        >
          {children}
        </main>
      </div>

      {/* Command palette (global) */}
      <CommandPalette />

      {/* Toast notifications */}
      <ToastProvider />
    </>
  );
}
