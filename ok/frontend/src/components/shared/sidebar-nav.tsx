"use client";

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
  PanelLeftClose,
  PanelLeftOpen,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useSidebarStore } from "@/lib/stores/sidebar-store";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
} from "@/components/ui/tooltip";
import { Button } from "@/components/ui/button";

const navItems = [
  { href: "/", icon: MessageCircleQuestion, label: "Ask", adminOnly: false },
  { href: "/documents", icon: FileUp, label: "Documents", adminOnly: false },
  { href: "/graph", icon: Network, label: "Graph", adminOnly: false },
  { href: "/summary", icon: LayoutList, label: "Daily Summary", adminOnly: false },
  { href: "/history", icon: Clock, label: "History", adminOnly: false },
  { href: "/admin", icon: Settings, label: "Admin", adminOnly: true },
] as const;

export function SidebarNav() {
  const pathname = usePathname();
  const { orgRole } = useAuth();
  const { isExpanded, toggle } = useSidebarStore();

  const isAdmin = orgRole === "org:admin" || orgRole === "org:member"
    ? orgRole === "org:admin"
    : true; // Default to showing admin for owner role

  return (
    <nav
      aria-label="Main navigation"
      className={cn(
        "hidden lg:flex flex-col h-full bg-sidebar text-sidebar-foreground transition-[width] duration-200 ease-in-out",
        isExpanded ? "w-[200px]" : "w-[56px]"
      )}
    >
      <div className="flex flex-col flex-1 gap-1 py-3 px-2">
        {navItems.map((item) => {
          if (item.adminOnly && !isAdmin) return null;

          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);

          const linkContent = (
            <Link
              href={item.href}
              className={cn(
                "relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                "hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ok-orange focus-visible:ring-offset-2 focus-visible:ring-offset-sidebar",
                isActive && "bg-sidebar-accent text-sidebar-accent-foreground"
              )}
            >
              {isActive && (
                <span className="absolute left-0 top-1 bottom-1 w-0.5 rounded-r-full bg-ok-orange" />
              )}
              <item.icon className="size-5 shrink-0" />
              {isExpanded && <span>{item.label}</span>}
            </Link>
          );

          if (!isExpanded) {
            return (
              <Tooltip key={item.href}>
                <TooltipTrigger render={linkContent} />
                <TooltipContent side="right">{item.label}</TooltipContent>
              </Tooltip>
            );
          }

          return <div key={item.href}>{linkContent}</div>;
        })}
      </div>

      <div className="flex flex-col gap-1 border-t border-sidebar-border px-2 py-3">
        <ThemeToggle />
        <Button
          variant="ghost"
          size="icon"
          onClick={toggle}
          aria-label={isExpanded ? "Collapse sidebar" : "Expand sidebar"}
          className="text-sidebar-foreground hover:bg-sidebar-accent"
        >
          {isExpanded ? (
            <PanelLeftClose className="size-4" />
          ) : (
            <PanelLeftOpen className="size-4" />
          )}
        </Button>
      </div>
    </nav>
  );
}
