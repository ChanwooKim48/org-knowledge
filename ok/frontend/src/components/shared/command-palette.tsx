"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";
import {
  MessageCircleQuestion,
  LayoutList,
  Clock,
  Settings,
  Search,
} from "lucide-react";
import {
  CommandDialog,
  CommandInput,
  CommandList,
  CommandEmpty,
  CommandGroup,
  CommandItem,
  CommandShortcut,
} from "@/components/ui/command";
import { useCanvasStore } from "@/lib/stores/canvas-store";

const navigationItems = [
  { href: "/", icon: MessageCircleQuestion, label: "Ask", shortcut: "Home", adminOnly: false },
  { href: "/summary", icon: LayoutList, label: "Daily Summary", adminOnly: false },
  { href: "/history", icon: Clock, label: "History", adminOnly: false },
  { href: "/admin", icon: Settings, label: "Admin", adminOnly: true },
] as const;

const NAV_LABELS = new Set(navigationItems.map((item) => item.label.toLowerCase()));

function isQuestionLike(input: string): boolean {
  const trimmed = input.trim().toLowerCase();
  return trimmed.length > 10 && !NAV_LABELS.has(trimmed);
}

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const router = useRouter();
  const pathname = usePathname();
  const { orgRole } = useAuth();
  const setPendingQuery = useCanvasStore((s) => s.setPendingQuery);

  const isAdmin = orgRole === "org:admin" || orgRole === "org:member"
    ? orgRole === "org:admin"
    : true;

  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        setOpen((prev) => !prev);
      }
    },
    []
  );

  useEffect(() => {
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  function navigate(href: string) {
    router.push(href);
    setOpen(false);
    setSearch("");
  }

  function askQuestion(query: string) {
    setPendingQuery(query);
    if (pathname !== "/") {
      router.push("/");
    }
    setOpen(false);
    setSearch("");
  }

  const showAskOption = isQuestionLike(search);

  return (
    <CommandDialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        if (!value) setSearch("");
      }}
      title="Command Palette"
      description="Navigate to any section of OK"
      className="max-w-[560px]"
    >
      <CommandInput
        placeholder="Type a command or search..."
        value={search}
        onValueChange={setSearch}
      />
      <CommandList>
        <CommandEmpty>No results found.</CommandEmpty>
        {showAskOption && (
          <CommandGroup heading="Ask OK">
            <CommandItem onSelect={() => askQuestion(search.trim())}>
              <Search className="size-4" />
              <span>Ask OK: &ldquo;{search.trim()}&rdquo;</span>
            </CommandItem>
          </CommandGroup>
        )}
        <CommandGroup heading="Navigation">
          {navigationItems.map((item) => {
            if (item.adminOnly && !isAdmin) return null;
            return (
              <CommandItem
                key={item.href}
                onSelect={() => navigate(item.href)}
              >
                <item.icon className="size-4" />
                <span>{item.label}</span>
                {"shortcut" in item && item.shortcut && (
                  <CommandShortcut>{item.shortcut}</CommandShortcut>
                )}
              </CommandItem>
            );
          })}
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}
